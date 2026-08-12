import { afterEach, describe, expect, it } from "vitest";
import { mkdir, mkdtemp, rm, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { evaluateBundleBudget } from "./check-bundle-budget.mjs";

const tempDirs = [];

afterEach(async () => {
  await Promise.all(tempDirs.splice(0).map((dir) => rm(dir, { recursive: true, force: true })));
});

async function bundleFixture(sizes) {
  const root = await mkdtemp(path.join(os.tmpdir(), "opensquad-bundle-test-"));
  tempDirs.push(root);
  await mkdir(path.join(root, ".vite"), { recursive: true });
  await mkdir(path.join(root, "assets"), { recursive: true });
  await writeFile(
    path.join(root, ".vite", "manifest.json"),
    JSON.stringify({
      "index.html": {
        file: "assets/index-a.js",
        isEntry: true,
        imports: ["_react.js"],
        dynamicImports: ["office.tsx"],
      },
      "_react.js": { file: "assets/react-vendor-a.js" },
      "office.tsx": {
        file: "assets/office-a.js",
        isDynamicEntry: true,
        imports: ["_phaser.js"],
      },
      "_phaser.js": { file: "assets/phaser-a.js" },
    }),
  );
  for (const [name, size] of Object.entries(sizes)) {
    await writeFile(path.join(root, "assets", name), Buffer.alloc(size));
  }
  return root;
}

const budget = {
  initial_max_bytes: 225,
  initial_max_gzip_bytes: 225,
  total_js_max_bytes: 3_000,
  total_js_max_gzip_bytes: 2_000,
  default_chunk_max_bytes: 500,
  default_chunk_max_gzip_bytes: 500,
  static_assets_max_bytes: 250,
  backup_files_max: 0,
  chunk_limits: { phaser: { bytes: 1_550, gzip_bytes: 1_550 } },
};

describe("bundle budget", () => {
  it("counts static imports as initial and permits the explicit Phaser exception", async () => {
    const dist = await bundleFixture({
      "index-a.js": 20,
      "react-vendor-a.js": 180,
      "office-a.js": 50,
      "phaser-a.js": 1_500,
    });

    const report = await evaluateBundleBudget(dist, budget);
    expect(report.passed).toBe(true);
    expect(report.initial.actual).toBe(200);
    expect(report.chunks.find((chunk) => chunk.file.includes("phaser"))?.initial).toBe(false);
  });

  it("reports initial and individual chunk regressions", async () => {
    const dist = await bundleFixture({
      "index-a.js": 60,
      "react-vendor-a.js": 180,
      "office-a.js": 600,
      "phaser-a.js": 1_500,
    });

    const report = await evaluateBundleBudget(dist, budget);
    expect(report.passed).toBe(false);
    expect(report.issues.map((issue) => issue.code)).toEqual([
      "INITIAL_BUDGET_EXCEEDED",
      "CHUNK_BUDGET_EXCEEDED",
    ]);
  });

  it("rejects backup files in production assets", async () => {
    const dist = await bundleFixture({
      "index-a.js": 20,
      "react-vendor-a.js": 180,
      "office-a.js": 50,
      "phaser-a.js": 1_500,
      "duplicate.png.bak": 10,
    });

    const report = await evaluateBundleBudget(dist, budget);
    expect(report.passed).toBe(false);
    expect(report.backup_files.actual).toBe(1);
    expect(report.issues).toEqual([
      expect.objectContaining({ code: "BACKUP_FILES_EXCEEDED", actual: 1 }),
    ]);
  });
});
