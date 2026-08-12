#!/usr/bin/env node
import { fileURLToPath } from 'node:url';
import { lookup } from 'node:dns/promises';
import { isIP } from 'node:net';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import {
  PublisherError,
  acquireLedgerLock,
  buildPreview,
  parseArgs,
  readLedger,
  updateLedger,
  validatePublicationContracts,
  writeJsonAtomic,
} from './publisher-core.js';

function graphBase(version) {
  if (!/^v\d+\.\d+$/.test(version ?? '')) {
    throw new PublisherError('GRAPH_VERSION_REQUIRED', 'Set INSTAGRAM_GRAPH_VERSION explicitly, for example vXX.X, after checking Meta documentation.');
  }
  return `https://graph.facebook.com/${version}`;
}

async function graphRequest(url, operation, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) throw new PublisherError('GRAPH_API_ERROR', `Instagram Graph API ${operation} failed with HTTP ${response.status}.`);
  return response.json();
}

export function isPrivateAddress(address) {
  if (address === '::1' || address === '::' || /^(?:fc|fd|fe[89ab])/i.test(address)) return true;
  const mapped = address.match(/^::ffff:(\d+\.\d+\.\d+\.\d+)$/i)?.[1];
  const ipv4 = mapped || (isIP(address) === 4 ? address : null);
  if (!ipv4) return false;
  const [a, b] = ipv4.split('.').map(Number);
  return a === 10
    || a === 127
    || a === 0
    || a >= 224
    || (a === 100 && b >= 64 && b <= 127)
    || (a === 169 && b === 254)
    || (a === 172 && b >= 16 && b <= 31)
    || (a === 192 && (b === 0 || b === 168))
    || (a === 198 && (b === 18 || b === 19));
}

export async function assertPublicUrl(rawUrl) {
  const url = new URL(rawUrl);
  if (url.protocol !== 'https:' || url.username || url.password) {
    throw new PublisherError('PUBLIC_URL_UNSAFE', 'Image URLs must use HTTPS without embedded credentials.');
  }
  const hostname = url.hostname.toLowerCase();
  if (hostname === 'localhost' || hostname.endsWith('.local')) {
    throw new PublisherError('PUBLIC_URL_UNSAFE', 'Image URL points to a local hostname.');
  }
  let addresses;
  try {
    addresses = await lookup(hostname, { all: true });
  } catch {
    throw new PublisherError('PUBLIC_URL_UNREACHABLE', 'Image URL hostname could not be resolved.');
  }
  if (!addresses.length || addresses.some(item => isPrivateAddress(item.address))) {
    throw new PublisherError('PUBLIC_URL_UNSAFE', 'Image URL resolves to a non-public address.');
  }
  return url;
}

async function fetchPublicImage(rawUrl, maxRedirects = 3) {
  let url = await assertPublicUrl(rawUrl);
  for (let redirects = 0; redirects <= maxRedirects; redirects += 1) {
    const response = await fetch(url, { redirect: 'manual' });
    if (response.status >= 300 && response.status < 400) {
      const location = response.headers.get('location');
      if (!location || redirects === maxRedirects) throw new PublisherError('PUBLIC_IMAGE_REDIRECT', 'Public image redirect could not be validated.');
      url = await assertPublicUrl(new URL(location, url).toString());
      continue;
    }
    if (!response.ok) throw new PublisherError('PUBLIC_IMAGE_FETCH_FAILED', `Public image fetch failed with HTTP ${response.status}.`);
    return Buffer.from(await response.arrayBuffer());
  }
  throw new PublisherError('PUBLIC_IMAGE_REDIRECT', 'Too many public image redirects.');
}

async function verifyPublicImages(contract) {
  for (let index = 0; index < contract.imageUrls.length; index += 1) {
    const remote = await fetchPublicImage(contract.imageUrls[index]);
    const local = createHash('sha256').update(readFileSync(contract.imagePaths[index])).digest('hex');
    const remoteHash = createHash('sha256').update(remote).digest('hex');
    if (remoteHash !== local) throw new PublisherError('PUBLIC_IMAGE_HASH_MISMATCH', `Public image ${index + 1} differs from the approved local JPEG.`);
  }
}

async function createChild(base, userId, imageUrl, token) {
  const params = new URLSearchParams({ image_url: imageUrl, is_carousel_item: 'true', access_token: token });
  return (await graphRequest(`${base}/${userId}/media?${params}`, 'create child container', { method: 'POST' })).id;
}

async function status(base, containerId, token) {
  const params = new URLSearchParams({ fields: 'status_code', access_token: token });
  return (await graphRequest(`${base}/${containerId}?${params}`, 'read container status')).status_code;
}

async function waitUntilFinished(base, containerId, token, timeoutMs = 60000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const current = await status(base, containerId, token);
    if (current === 'FINISHED') return;
    if (current === 'ERROR' || current === 'EXPIRED') throw new PublisherError('CONTAINER_FAILED', `Instagram container entered ${current}.`);
    await new Promise(resolve => setTimeout(resolve, 3000));
  }
  throw new PublisherError('CONTAINER_TIMEOUT', 'Instagram container processing timed out.');
}

async function publishCarousel(contract, credentials, progress) {
  const base = graphBase(credentials.version);
  const childIds = await Promise.all(contract.imageUrls.map(url => createChild(base, credentials.userId, url, credentials.token)));
  progress({ child_container_ids: childIds });
  await Promise.all(childIds.map(id => waitUntilFinished(base, id, credentials.token)));
  const params = new URLSearchParams({
    media_type: 'CAROUSEL',
    children: childIds.join(','),
    caption: contract.caption,
    access_token: credentials.token,
  });
  const carouselId = (await graphRequest(`${base}/${credentials.userId}/media?${params}`, 'create carousel container', { method: 'POST' })).id;
  progress({ child_container_ids: childIds, carousel_container_id: carouselId });
  await waitUntilFinished(base, carouselId, credentials.token);
  const publishParams = new URLSearchParams({ creation_id: carouselId, access_token: credentials.token });
  const postId = (await graphRequest(`${base}/${credentials.userId}/media_publish?${publishParams}`, 'publish carousel', { method: 'POST' })).id;
  progress({ child_container_ids: childIds, carousel_container_id: carouselId, post_id: postId });
  const permalinkParams = new URLSearchParams({ fields: 'permalink', access_token: credentials.token });
  let permalink = null;
  try {
    permalink = (await graphRequest(`${base}/${postId}?${permalinkParams}`, 'read permalink')).permalink ?? null;
  } catch {
    // A missing permalink does not make a successful publication uncertain.
  }
  return { postId, permalink, carouselId, childIds };
}

function emit(receipt, resultPath) {
  if (resultPath) writeJsonAtomic(resultPath, receipt);
  process.stdout.write(`${JSON.stringify(receipt, null, 2)}\n`);
}

export async function run(argv = process.argv, environment = process.env) {
  const args = parseArgs(argv);
  const contract = validatePublicationContracts(args);
  const preview = buildPreview(contract);
  if (!args.publish) {
    emit(preview, args.result);
    return preview;
  }
  if (args.confirm !== contract.confirmationToken) {
    throw new PublisherError('CONFIRMATION_REQUIRED', 'Run preview and pass its exact confirmation_token with --confirm.');
  }
  const ledgerPath = args.ledger || `${args.approval}.publication-ledger.json`;
  const release = acquireLedgerLock(ledgerPath);
  try {
    const existing = readLedger(ledgerPath).entries[contract.idempotencyKey];
    if (existing?.status === 'published') {
      const duplicate = {
        idempotency_key: contract.idempotencyKey,
        mode: 'publish',
        original_post_id: existing.post_id,
        original_permalink: existing.permalink ?? null,
        schema_version: '1.0',
        status: 'duplicate_blocked',
      };
      emit(duplicate, args.result);
      return duplicate;
    }
    if (existing) throw new PublisherError('UNCERTAIN_PREVIOUS_ATTEMPT', 'A previous attempt is pending or uncertain; reconcile it manually before retrying.');

    const credentials = {
      token: environment.INSTAGRAM_ACCESS_TOKEN,
      userId: environment.INSTAGRAM_USER_ID,
      version: environment.INSTAGRAM_GRAPH_VERSION,
    };
    if (!credentials.token || !credentials.userId) throw new PublisherError('CREDENTIALS_REQUIRED', 'Instagram credentials are required only for confirmed publication.');
    graphBase(credentials.version);
    await verifyPublicImages(contract);

    let progress = {
      fingerprint: contract.fingerprint,
      started_at: new Date().toISOString(),
      status: 'pending',
    };
    updateLedger(ledgerPath, contract.idempotencyKey, progress);
    try {
      const result = await publishCarousel(contract, credentials, partial => {
        progress = { ...progress, ...partial };
        updateLedger(ledgerPath, contract.idempotencyKey, progress);
      });
      const entry = {
        ...progress,
        completed_at: new Date().toISOString(),
        permalink: result.permalink,
        post_id: result.postId,
        status: 'published',
      };
      updateLedger(ledgerPath, contract.idempotencyKey, entry);
      const receipt = {
        graph_version: credentials.version,
        idempotency_key: contract.idempotencyKey,
        mode: 'publish',
        permalink: result.permalink,
        post_id: result.postId,
        published_at: entry.completed_at,
        schema_version: '1.0',
        status: 'published',
      };
      emit(receipt, args.result);
      return receipt;
    } catch (error) {
      updateLedger(ledgerPath, contract.idempotencyKey, {
        ...progress,
        status: 'uncertain',
        updated_at: new Date().toISOString(),
      });
      throw error;
    }
  } finally {
    release();
  }
}

const isMain = process.argv[1] === fileURLToPath(import.meta.url);
if (isMain) {
  run().catch(error => {
    const code = error instanceof PublisherError ? error.code : 'PUBLISHER_FAILURE';
    process.stderr.write(`${JSON.stringify({ code, status: 'error', message: error.message })}\n`);
    process.exitCode = 2;
  });
}
