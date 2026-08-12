#!/usr/bin/env node
// Instagram Carousel Publisher
// Usage: node --env-file=.env publish.js --images "slide1.jpg,slide2.jpg" --caption "..." [--dry-run]

import { resolve, dirname, basename } from 'node:path';
import { fileURLToPath } from 'node:url';
import express from 'express';
import localtunnel from 'localtunnel';

// ── Argument parsing ──────────────────────────────────────────

export function parseArgs(argv) {
  const args = { images: [], caption: '', dryRun: false };
  for (let i = 2; i < argv.length; i++) {
    if (argv[i] === '--images') {
      if (i + 1 < argv.length) args.images = argv[++i].split(',').map(s => s.trim());
    }
    else if (argv[i] === '--caption') {
      if (i + 1 < argv.length) args.caption = argv[++i];
    }
    else if (argv[i] === '--dry-run') args.dryRun = true;
  }
  return args;
}

// ── Instagram Graph API ───────────────────────────────────────

const IG_BASE = 'https://graph.facebook.com/v21.0';

export async function createChildContainer(userId, imageUrl, accessToken) {
  const params = new URLSearchParams({
    image_url: imageUrl,
    is_carousel_item: 'true',
    access_token: accessToken,
  });
  const res = await fetch(`${IG_BASE}/${userId}/media?${params.toString()}`, { method: 'POST' });
  if (!res.ok) throw new Error(`createChildContainer failed [${res.status}]: ${await res.text()}`);
  return (await res.json()).id;
}

export async function getContainerStatus(containerId, accessToken) {
  const params = new URLSearchParams({ fields: 'status_code', access_token: accessToken });
  const res = await fetch(`${IG_BASE}/${containerId}?${params.toString()}`);
  if (!res.ok) throw new Error(`getContainerStatus failed [${res.status}]: ${await res.text()}`);
  return (await res.json()).status_code;
}

export async function pollUntilFinished(containerId, accessToken, timeoutMs = 60000, intervalMs = 3000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const status = await getContainerStatus(containerId, accessToken);
    if (status === 'FINISHED') return;
    if (status === 'ERROR') throw new Error(`Container ${containerId} entered ERROR state`);
    await new Promise(r => setTimeout(r, intervalMs));
  }
  throw new Error(`Container ${containerId} timed out after ${timeoutMs}ms`);
}

export async function createCarouselContainer(userId, childIds, caption, accessToken) {
  const params = new URLSearchParams({
    media_type: 'CAROUSEL',
    children: childIds.join(','),
    caption,
    access_token: accessToken,
  });
  const res = await fetch(`${IG_BASE}/${userId}/media?${params.toString()}`, { method: 'POST' });
  if (!res.ok) throw new Error(`createCarouselContainer failed [${res.status}]: ${await res.text()}`);
  return (await res.json()).id;
}

export async function publishMedia(userId, containerId, accessToken) {
  const params = new URLSearchParams({ creation_id: containerId, access_token: accessToken });
  const res = await fetch(`${IG_BASE}/${userId}/media_publish?${params.toString()}`, { method: 'POST' });
  if (!res.ok) throw new Error(`publishMedia failed [${res.status}]: ${await res.text()}`);
  return (await res.json()).id;
}

export async function getPermalink(mediaId, accessToken) {
  const params = new URLSearchParams({ fields: 'permalink', access_token: accessToken });
  const res = await fetch(`${IG_BASE}/${mediaId}?${params.toString()}`);
  if (!res.ok) return null; // non-fatal
  const json = await res.json();
  return json.permalink ?? null;
}

// ── Main ──────────────────────────────────────────────────────

async function main() {
  const { images, caption, dryRun } = parseArgs(process.argv);

  if (!images.length) throw new Error('--images is required (e.g. --images "slide1.jpg,slide2.jpg")');
  if (!caption) throw new Error('--caption is required');
  if (images.length < 2 || images.length > 10) {
    throw new Error(`Instagram carousels require 2-10 images (got ${images.length})`);
  }
  if (caption.length > 2200) {
    throw new Error(`Caption exceeds Instagram 2200-character limit`);
  }

  const { INSTAGRAM_ACCESS_TOKEN, INSTAGRAM_USER_ID } = process.env;
  if (!INSTAGRAM_ACCESS_TOKEN) throw new Error('INSTAGRAM_ACCESS_TOKEN is not set in environment');
  if (!INSTAGRAM_USER_ID) throw new Error('INSTAGRAM_USER_ID is not set in environment');

  console.log(`🚀 Starting local server to host images...`);
  const app = express();
  
  // Serve the directory of the first image
  const firstImageDir = dirname(resolve(images[0]));
  app.use(express.static(firstImageDir));
  
  const server = app.listen(0, async () => {
    const port = server.address().port;
    console.log(`   Local server listening on port ${port}`);
    
    let tunnel;
    try {
      console.log(`🔗 Creating localtunnel...`);
      tunnel = await localtunnel({ port });
      console.log(`   Tunnel URL: ${tunnel.url}`);
      
      const imageUrls = images.map(img => tunnel.url + '/' + basename(img));
      imageUrls.forEach((url, i) => console.log(`   [${i+1}] ${url}`));

      console.log('\n📦 Creating Instagram media containers...');
      const childIds = await Promise.all(
        imageUrls.map(url => createChildContainer(INSTAGRAM_USER_ID, url, INSTAGRAM_ACCESS_TOKEN))
      );
      console.log(`   Container IDs: ${childIds.join(', ')}`);

      console.log('\n⏳ Waiting for containers to finish processing...');
      await Promise.all(childIds.map(id => pollUntilFinished(id, INSTAGRAM_ACCESS_TOKEN)));
      console.log('   All containers ready.');

      console.log('\n🎠 Creating carousel container...');
      const carouselId = await createCarouselContainer(
        INSTAGRAM_USER_ID, childIds, caption, INSTAGRAM_ACCESS_TOKEN
      );
      await pollUntilFinished(carouselId, INSTAGRAM_ACCESS_TOKEN);
      console.log(`   Carousel container ID: ${carouselId}`);

      if (dryRun) {
        console.log('\n✅ DRY RUN complete - skipping final publish call.');
        console.log(`   Carousel container ready: ${carouselId}`);
      } else {
        console.log('\n🚀 Publishing to Instagram...');
        const postId = await publishMedia(INSTAGRAM_USER_ID, carouselId, INSTAGRAM_ACCESS_TOKEN);
        const permalink = await getPermalink(postId, INSTAGRAM_ACCESS_TOKEN);
        console.log(`\n✅ Published successfully!`);
        console.log(`   Post ID: ${postId}`);
        if (permalink) console.log(`   URL: ${permalink}`);
      }
    } finally {
      if (tunnel) tunnel.close();
      server.close();
    }
  });
}

const isMain = process.argv[1] === fileURLToPath(import.meta.url);
if (isMain) {
  main().catch(err => {
    console.error(`\n❌ ` + err.message);
    process.exit(1);
  });
}
