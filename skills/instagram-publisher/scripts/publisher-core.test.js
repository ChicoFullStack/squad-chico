import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import {
  PublisherError,
  acquireLedgerLock,
  buildPreview,
  computePublicationFingerprint,
  parseArgs,
  readLedger,
  sha256File,
  updateLedger,
  validatePublicationContracts,
} from './publisher-core.js';
import { assertPublicUrl, isPrivateAddress, run } from './publish.js';

function fixture() {
  const root = mkdtempSync(join(tmpdir(), 'publisher-test-'));
  const content = join(root, 'content.md');
  const qualityReport = join(root, 'quality.json');
  const review = join(root, 'review.md');
  const approval = join(root, 'approval.yaml');
  const imageUrlsFile = join(root, 'urls.json');
  const images = [join(root, 'slide_01.jpg'), join(root, 'slide_02.jpg')];
  writeFileSync(content, 'approved content');
  images.forEach((path, index) => writeFileSync(path, `jpeg-${index}`));
  const fingerprint = computePublicationFingerprint(content, images);
  writeFileSync(qualityReport, JSON.stringify({
    schema_version: '1.0',
    passed: true,
    scope: 'publication',
    input_fingerprint: fingerprint,
    content_sha256: sha256File(content),
    normalized: { caption: 'Approved caption' },
  }));
  writeFileSync(content, '```yaml\ninstagram_feed:\n  legenda_do_post: Approved caption\n```\n');
  const reboundFingerprint = computePublicationFingerprint(content, images);
  const quality = {
    schema_version: '1.0',
    passed: true,
    scope: 'publication',
    input_fingerprint: reboundFingerprint,
    content_sha256: sha256File(content),
    checks: [{ id: 'ALL', level: 'error', passed: true }],
    summary: { checks: 1, errors: 0, warnings: 0 },
    normalized: { caption: 'Approved caption' },
  };
  writeFileSync(qualityReport, JSON.stringify(quality));
  writeFileSync(review, `review_report:\n  resultado: "Aprovado"\n  nota: 9\n  quality_fingerprint: "${reboundFingerprint}"\n  quality_report_sha256: "${sha256File(qualityReport)}"\n`);
  writeFileSync(approval, `approval:\n  decision: approved\n  subject_sha256: ${sha256File(review)}\n`);
  writeFileSync(imageUrlsFile, JSON.stringify(['https://cdn.example/1.jpg', 'https://cdn.example/2.jpg']));
  return { root, content, qualityReport, review, approval, imageUrlsFile, images, fingerprint: reboundFingerprint };
}

function argsFor(item) {
  return {
    content: item.content,
    qualityReport: item.qualityReport,
    review: item.review,
    approval: item.approval,
    imageUrlsFile: item.imageUrlsFile,
    images: item.images,
    publish: false,
  };
}

function argvFor(item, extras = []) {
  return [
    'node',
    'publish.js',
    '--content', item.content,
    '--images', item.images.join(','),
    '--quality-report', item.qualityReport,
    '--review', item.review,
    '--approval', item.approval,
    '--image-urls-file', item.imageUrlsFile,
    ...extras,
  ];
}

test('preview validates all gates without network or credentials', () => {
  const item = fixture();
  const contract = validatePublicationContracts(argsFor(item));
  const preview = buildPreview(contract);
  assert.equal(preview.status, 'ready_for_confirmation');
  assert.equal(preview.network_calls, 0);
  assert.match(preview.confirmation_token, /^PUBLISH-[A-F0-9]{12}$/);
  assert.equal(preview.input_fingerprint, item.fingerprint);
});

test('changed image invalidates quality fingerprint', () => {
  const item = fixture();
  writeFileSync(item.images[0], 'changed');
  assert.throws(
    () => validatePublicationContracts(argsFor(item)),
    error => error instanceof PublisherError && error.code === 'QUALITY_FINGERPRINT_MISMATCH',
  );
});

test('quality report edits after review invalidate the approval chain', () => {
  const item = fixture();
  const quality = JSON.parse(readFileSync(item.qualityReport, 'utf8'));
  quality.tampered_after_review = true;
  writeFileSync(item.qualityReport, JSON.stringify(quality));
  assert.throws(
    () => validatePublicationContracts(argsFor(item)),
    error => error instanceof PublisherError && error.code === 'REVIEW_QUALITY_HASH_MISMATCH',
  );
});

test('rejected review and stale approval block publication', () => {
  const item = fixture();
  writeFileSync(item.review, readFileSync(item.review, 'utf8').replace('Aprovado', 'Reprovado'));
  assert.throws(
    () => validatePublicationContracts(argsFor(item)),
    error => error instanceof PublisherError && error.code === 'REVIEW_NOT_APPROVED',
  );
});

test('preview may omit public URLs but publish mode may not', () => {
  const item = fixture();
  const args = argsFor(item);
  delete args.imageUrlsFile;
  const preview = buildPreview(validatePublicationContracts(args));
  assert.equal(preview.status, 'preview_only');
  assert.equal(preview.confirmation_token, null);
  args.publish = true;
  assert.throws(
    () => validatePublicationContracts(args),
    error => error instanceof PublisherError && error.code === 'PUBLIC_URLS_REQUIRED',
  );
});

test('ledger persists idempotency and exclusive lock blocks concurrency', () => {
  const item = fixture();
  const ledgerPath = join(item.root, 'ledger.json');
  updateLedger(ledgerPath, 'key', { status: 'published', post_id: '123' });
  assert.equal(readLedger(ledgerPath).entries.key.post_id, '123');
  const release = acquireLedgerLock(ledgerPath);
  assert.throws(
    () => acquireLedgerLock(ledgerPath),
    error => error instanceof PublisherError && error.code === 'LEDGER_LOCKED',
  );
  release();
});

test('removed dry-run fails closed and unknown flags are rejected', () => {
  assert.throws(
    () => parseArgs(['node', 'publish.js', '--dry-run']),
    error => error instanceof PublisherError && error.code === 'DRY_RUN_REMOVED',
  );
  assert.throws(() => parseArgs(['node', 'publish.js', '--wat']), PublisherError);
});

test('run blocks a duplicate before credentials or network are used', async () => {
  const item = fixture();
  const contract = validatePublicationContracts(argsFor(item));
  const ledgerPath = join(item.root, 'ledger.json');
  updateLedger(ledgerPath, contract.idempotencyKey, {
    status: 'published',
    post_id: 'existing-post',
    permalink: 'https://www.instagram.com/p/existing/',
  });

  const receipt = await run(
    argvFor(item, ['--publish', '--confirm', contract.confirmationToken, '--ledger', ledgerPath]),
    {},
  );

  assert.equal(receipt.status, 'duplicate_blocked');
  assert.equal(receipt.original_post_id, 'existing-post');
});

test('run requires exact preview confirmation before reading credentials', async () => {
  const item = fixture();
  await assert.rejects(
    run(argvFor(item, ['--publish', '--confirm', 'PUBLISH-WRONG']), {}),
    error => error instanceof PublisherError && error.code === 'CONFIRMATION_REQUIRED',
  );
});

test('public URL guard rejects local and private destinations', async () => {
  assert.equal(isPrivateAddress('127.0.0.1'), true);
  assert.equal(isPrivateAddress('169.254.169.254'), true);
  assert.equal(isPrivateAddress('10.0.0.1'), true);
  assert.equal(isPrivateAddress('192.168.1.2'), true);
  assert.equal(isPrivateAddress('8.8.8.8'), false);
  await assert.rejects(
    assertPublicUrl('https://localhost/image.jpg'),
    error => error instanceof PublisherError && error.code === 'PUBLIC_URL_UNSAFE',
  );
});
