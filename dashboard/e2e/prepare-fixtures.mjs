import { cp, mkdir, rm } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const e2eDir = path.dirname(fileURLToPath(import.meta.url));
const source = path.join(e2eDir, "fixtures");
const artifactsRoot = path.resolve(e2eDir, "..", "test-results");
const target = path.resolve(artifactsRoot, "runtime-squads");

if (path.dirname(target) !== artifactsRoot) {
  throw new Error(`Unsafe E2E fixture target: ${target}`);
}

await mkdir(artifactsRoot, { recursive: true });
await rm(target, { recursive: true, force: true });
await cp(source, target, { recursive: true });

console.log(`[e2e] isolated squads: ${target}`);
