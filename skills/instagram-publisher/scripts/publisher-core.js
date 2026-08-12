import { createHash } from 'node:crypto';
import { closeSync, existsSync, mkdirSync, openSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, extname, resolve } from 'node:path';
import { parse as parseYaml } from 'yaml';

export class PublisherError extends Error {
  constructor(code, message) {
    super(message);
    this.name = 'PublisherError';
    this.code = code;
  }
}

export function parseArgs(argv) {
  const args = { images: [], publish: false };
  const valueFlags = new Map([
    ['--images', 'images'],
    ['--content', 'content'],
    ['--quality-report', 'qualityReport'],
    ['--review', 'review'],
    ['--approval', 'approval'],
    ['--image-urls-file', 'imageUrlsFile'],
    ['--ledger', 'ledger'],
    ['--result', 'result'],
    ['--confirm', 'confirm'],
  ]);
  for (let index = 2; index < argv.length; index += 1) {
    const flag = argv[index];
    if (flag === '--publish') {
      args.publish = true;
      continue;
    }
    if (flag === '--dry-run') {
      throw new PublisherError('DRY_RUN_REMOVED', '--dry-run was removed because it created remote containers; preview is now the safe default.');
    }
    const property = valueFlags.get(flag);
    if (!property) throw new PublisherError('UNKNOWN_ARGUMENT', `Unknown argument: ${flag}`);
    if (index + 1 >= argv.length) throw new PublisherError('ARGUMENT_VALUE_MISSING', `Missing value for ${flag}`);
    const value = argv[++index];
    args[property] = property === 'images' ? value.split(',').map(item => item.trim()).filter(Boolean) : value;
  }
  return args;
}

export function sha256(value) {
  return createHash('sha256').update(value).digest('hex');
}

export function sha256File(path) {
  return sha256(readFileSync(path));
}

export function computePublicationFingerprint(contentPath, imagePaths) {
  const digest = createHash('sha256');
  digest.update(Buffer.from('content\0'));
  digest.update(readFileSync(contentPath));
  const sorted = [...imagePaths].sort((left, right) => basenameLower(left).localeCompare(basenameLower(right)));
  for (const path of sorted) {
    digest.update(Buffer.from('\0image\0'));
    digest.update(Buffer.from(basename(path), 'utf8'));
    digest.update(Buffer.from('\0'));
    digest.update(readFileSync(path));
  }
  return digest.digest('hex');
}

function basename(path) {
  return resolve(path).split(/[\\/]/).at(-1);
}

function basenameLower(path) {
  return basename(path).toLowerCase();
}

export function readJson(path, code = 'JSON_INVALID') {
  try {
    return JSON.parse(readFileSync(path, 'utf8'));
  } catch {
    throw new PublisherError(code, `Invalid JSON file: ${path}`);
  }
}

export function readImageUrls(path) {
  if (!path) return [];
  const parsed = readJson(path, 'IMAGE_URLS_INVALID');
  const urls = Array.isArray(parsed) ? parsed : parsed.urls;
  if (!Array.isArray(urls) || urls.some(value => typeof value !== 'string')) {
    throw new PublisherError('IMAGE_URLS_INVALID', 'Image URLs file must contain a JSON array or {"urls": [...]}.');
  }
  return urls;
}

function readYaml(path) {
  const text = readFileSync(path, 'utf8');
  const match = text.match(/`{1,3}ya?ml\s*(.*?)`{1,3}/is);
  try {
    const parsed = parseYaml(match ? match[1] : text);
    if (!parsed || typeof parsed !== 'object') throw new Error('root');
    return parsed;
  } catch {
    throw new PublisherError('YAML_INVALID', `Invalid YAML file: ${path}`);
  }
}

export function validatePublicationContracts(args) {
  const required = ['content', 'qualityReport', 'review', 'approval'];
  for (const name of required) {
    if (!args[name]) throw new PublisherError('REQUIRED_ARGUMENT', `--${name.replace(/[A-Z]/g, letter => `-${letter.toLowerCase()}`)} is required.`);
    if (!existsSync(args[name])) throw new PublisherError('FILE_NOT_FOUND', `Required file not found: ${args[name]}`);
  }
  if (!Array.isArray(args.images) || args.images.length < 2 || args.images.length > 10) {
    throw new PublisherError('IMAGE_COUNT', `Instagram carousels require 2-10 local images (got ${args.images?.length ?? 0}).`);
  }
  for (const path of args.images) {
    if (!existsSync(path)) throw new PublisherError('IMAGE_NOT_FOUND', `Image not found: ${path}`);
    if (!['.jpg', '.jpeg'].includes(extname(path).toLowerCase())) throw new PublisherError('IMAGE_FORMAT', `Only JPEG images are accepted: ${path}`);
  }

  const quality = readJson(args.qualityReport, 'QUALITY_REPORT_INVALID');
  const qualityChecksValid = Array.isArray(quality.checks)
    && quality.checks.length > 0
    && quality.checks.every(item => item && typeof item === 'object' && (item.level !== 'error' || item.passed === true));
  if (
    quality.schema_version !== '1.0'
    || quality.passed !== true
    || quality.scope !== 'publication'
    || quality.summary?.errors !== 0
    || !qualityChecksValid
  ) {
    throw new PublisherError('QUALITY_GATE_FAILED', 'Quality report must use schema 1.0, publication scope, and passed=true.');
  }
  const fingerprint = computePublicationFingerprint(args.content, args.images);
  if (quality.input_fingerprint !== fingerprint) {
    throw new PublisherError('QUALITY_FINGERPRINT_MISMATCH', 'Content or images changed after the quality evaluation.');
  }
  const caption = quality.normalized?.caption;
  if (typeof caption !== 'string' || caption.length < 1 || caption.length > 2200) {
    throw new PublisherError('CAPTION_INVALID', 'The quality report does not contain a valid caption.');
  }
  if (quality.content_sha256 !== sha256File(args.content)) {
    throw new PublisherError('CONTENT_HASH_MISMATCH', 'Quality report is not bound to the current content file.');
  }
  const content = readYaml(args.content);
  if (content.instagram_feed?.legenda_do_post !== caption) {
    throw new PublisherError('CAPTION_MISMATCH', 'Normalized caption differs from the approved content file.');
  }

  const review = readYaml(args.review).review_report;
  if (!review || String(review.resultado).toLowerCase() !== 'aprovado' || Number(review.nota) < 8) {
    throw new PublisherError('REVIEW_NOT_APPROVED', 'Reviewer result must be Aprovado.');
  }
  if (review.quality_fingerprint !== fingerprint) {
    throw new PublisherError('REVIEW_FINGERPRINT_MISMATCH', 'Review does not reference the current quality fingerprint.');
  }
  if (review.quality_report_sha256 !== sha256File(args.qualityReport)) {
    throw new PublisherError('REVIEW_QUALITY_HASH_MISMATCH', 'Review does not reference the current quality report bytes.');
  }

  const approval = readYaml(args.approval).approval;
  if (!approval || String(approval.decision).toLowerCase() !== 'approved') {
    throw new PublisherError('APPROVAL_REQUIRED', 'Final approval decision must be approved.');
  }
  if (approval.subject_sha256 !== sha256File(args.review)) {
    throw new PublisherError('APPROVAL_FINGERPRINT_MISMATCH', 'Approval is not bound to the current review report.');
  }

  const imageUrls = readImageUrls(args.imageUrlsFile);
  const validUrls = imageUrls.length === args.images.length && imageUrls.every(value => {
    try {
      return new URL(value).protocol === 'https:';
    } catch {
      return false;
    }
  });
  if (args.publish && !validUrls) {
    throw new PublisherError('PUBLIC_URLS_REQUIRED', 'Publishing requires one HTTPS public URL per approved local image.');
  }

  const idempotencyKey = sha256(Buffer.from(`instagram-carousel\0${fingerprint}`));
  const confirmationDigest = sha256(Buffer.from(`${fingerprint}\0${imageUrls.join('\0')}`));
  return {
    caption,
    confirmationToken: validUrls ? `PUBLISH-${confirmationDigest.slice(0, 12).toUpperCase()}` : null,
    fingerprint,
    idempotencyKey,
    imageNames: args.images.map(basename),
    imagePaths: args.images.map(path => resolve(path)),
    imageUrls,
    publicationReady: validUrls,
  };
}

export function buildPreview(contract) {
  return {
    caption_length: contract.caption.length,
    confirmation_token: contract.confirmationToken,
    idempotency_key: contract.idempotencyKey,
    image_count: contract.imageNames.length,
    images: contract.imageNames,
    input_fingerprint: contract.fingerprint,
    mode: 'preview',
    network_calls: 0,
    publication_ready: contract.publicationReady,
    schema_version: '1.0',
    status: contract.publicationReady ? 'ready_for_confirmation' : 'preview_only',
  };
}

export function readLedger(path) {
  if (!existsSync(path)) return { schema_version: '1.0', entries: {} };
  const parsed = readJson(path, 'LEDGER_INVALID');
  if (parsed.schema_version !== '1.0' || typeof parsed.entries !== 'object' || parsed.entries === null) {
    throw new PublisherError('LEDGER_INVALID', `Invalid publication ledger: ${path}`);
  }
  return parsed;
}

export function writeJsonAtomic(path, value) {
  const target = resolve(path);
  mkdirSync(dirname(target), { recursive: true });
  const temporary = `${target}.tmp-${process.pid}`;
  writeFileSync(temporary, `${JSON.stringify(value, null, 2)}\n`, { encoding: 'utf8', mode: 0o600 });
  renameSync(temporary, target);
}

export function updateLedger(path, idempotencyKey, entry) {
  const ledger = readLedger(path);
  ledger.entries[idempotencyKey] = entry;
  writeJsonAtomic(path, ledger);
  return ledger;
}

export function acquireLedgerLock(ledgerPath) {
  const lockPath = `${resolve(ledgerPath)}.lock`;
  mkdirSync(dirname(lockPath), { recursive: true });
  let descriptor;
  try {
    descriptor = openSync(lockPath, 'wx', 0o600);
  } catch {
    throw new PublisherError('LEDGER_LOCKED', 'Another publication attempt is active; do not retry concurrently.');
  }
  return () => {
    closeSync(descriptor);
    rmSync(lockPath);
  };
}
