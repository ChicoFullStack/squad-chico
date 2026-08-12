import { readFile, readdir, stat } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { gzipSync } from "node:zlib";

async function readJson(filePath) {
  return JSON.parse(await readFile(filePath, "utf-8"));
}

function chunkLimit(file, budget) {
  const basename = path.basename(file, ".js");
  for (const [prefix, limit] of Object.entries(budget.chunk_limits ?? {})) {
    if (basename === prefix || basename.startsWith(`${prefix}-`)) return limit;
  }
  return {
    bytes: budget.default_chunk_max_bytes,
    gzip_bytes: budget.default_chunk_max_gzip_bytes,
  };
}

async function listFiles(root, directory = root) {
  const files = [];
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const fullPath = path.join(directory, entry.name);
    if (entry.isDirectory()) files.push(...await listFiles(root, fullPath));
    else if (entry.isFile()) files.push(path.relative(root, fullPath).replace(/\\/g, "/"));
  }
  return files;
}

function collectInitialFiles(manifest) {
  const entryKey = Object.keys(manifest).find((key) => manifest[key]?.isEntry);
  if (!entryKey) throw new Error("Vite manifest has no entry chunk.");

  const files = new Set();
  const pending = [entryKey];
  while (pending.length > 0) {
    const key = pending.pop();
    const chunk = manifest[key];
    if (!chunk) throw new Error(`Vite manifest references missing chunk: ${key}`);
    if (typeof chunk.file === "string" && chunk.file.endsWith(".js")) files.add(chunk.file);
    for (const importedKey of chunk.imports ?? []) pending.push(importedKey);
  }
  return files;
}

export async function evaluateBundleBudget(distDir, budget) {
  const manifest = await readJson(path.join(distDir, ".vite", "manifest.json"));
  const initialFiles = collectInitialFiles(manifest);
  const outputFiles = await listFiles(distDir);
  const chunks = [];

  for (const file of outputFiles.filter((name) => name.endsWith(".js")).sort()) {
    const content = await readFile(path.join(distDir, file));
    const limit = chunkLimit(file, budget);
    chunks.push({
      file,
      size: content.byteLength,
      gzip_size: gzipSync(content).byteLength,
      initial: initialFiles.has(file),
      limit: limit.bytes,
      gzip_limit: limit.gzip_bytes,
    });
  }

  const initialBytes = chunks
    .filter((chunk) => chunk.initial)
    .reduce((total, chunk) => total + chunk.size, 0);
  const initialGzipBytes = chunks
    .filter((chunk) => chunk.initial)
    .reduce((total, chunk) => total + chunk.gzip_size, 0);
  const totalJsBytes = chunks.reduce((total, chunk) => total + chunk.size, 0);
  const totalJsGzipBytes = chunks.reduce((total, chunk) => total + chunk.gzip_size, 0);
  const staticAssetFiles = outputFiles.filter((file) =>
    file.startsWith("assets/") && !/\.(js|css|map)$/i.test(file),
  );
  let staticAssetBytes = 0;
  for (const file of staticAssetFiles) {
    staticAssetBytes += (await stat(path.join(distDir, file))).size;
  }
  const backupFiles = outputFiles.filter((file) => file.toLowerCase().endsWith(".bak"));
  const issues = [];

  if (initialBytes > budget.initial_max_bytes) {
    issues.push({
      code: "INITIAL_BUDGET_EXCEEDED",
      actual: initialBytes,
      limit: budget.initial_max_bytes,
    });
  }

  if (initialGzipBytes > budget.initial_max_gzip_bytes) {
    issues.push({
      code: "INITIAL_GZIP_BUDGET_EXCEEDED",
      actual: initialGzipBytes,
      limit: budget.initial_max_gzip_bytes,
    });
  }

  if (totalJsBytes > budget.total_js_max_bytes) {
    issues.push({ code: "TOTAL_JS_BUDGET_EXCEEDED", actual: totalJsBytes, limit: budget.total_js_max_bytes });
  }
  if (totalJsGzipBytes > budget.total_js_max_gzip_bytes) {
    issues.push({
      code: "TOTAL_JS_GZIP_BUDGET_EXCEEDED",
      actual: totalJsGzipBytes,
      limit: budget.total_js_max_gzip_bytes,
    });
  }

  for (const chunk of chunks) {
    if (chunk.size > chunk.limit) {
      issues.push({
        code: "CHUNK_BUDGET_EXCEEDED",
        file: chunk.file,
        actual: chunk.size,
        limit: chunk.limit,
      });
    }
    if (chunk.gzip_size > chunk.gzip_limit) {
      issues.push({
        code: "CHUNK_GZIP_BUDGET_EXCEEDED",
        file: chunk.file,
        actual: chunk.gzip_size,
        limit: chunk.gzip_limit,
      });
    }
  }

  if (staticAssetBytes > budget.static_assets_max_bytes) {
    issues.push({
      code: "STATIC_ASSET_BUDGET_EXCEEDED",
      actual: staticAssetBytes,
      limit: budget.static_assets_max_bytes,
    });
  }
  if (backupFiles.length > budget.backup_files_max) {
    issues.push({
      code: "BACKUP_FILES_EXCEEDED",
      actual: backupFiles.length,
      limit: budget.backup_files_max,
      files: backupFiles,
    });
  }

  return {
    schema_version: "1.0",
    passed: issues.length === 0,
    initial: {
      actual: initialBytes,
      limit: budget.initial_max_bytes,
      gzip_actual: initialGzipBytes,
      gzip_limit: budget.initial_max_gzip_bytes,
    },
    total_js: {
      actual: totalJsBytes,
      limit: budget.total_js_max_bytes,
      gzip_actual: totalJsGzipBytes,
      gzip_limit: budget.total_js_max_gzip_bytes,
    },
    static_assets: { actual: staticAssetBytes, limit: budget.static_assets_max_bytes },
    backup_files: { actual: backupFiles.length, limit: budget.backup_files_max },
    chunks,
    issues,
  };
}

function render(report) {
  const lines = [
    `Bundle budget: ${report.passed ? "PASS" : "FAIL"}`,
    `Initial JavaScript: ${report.initial.actual} / ${report.initial.limit} bytes (${report.initial.gzip_actual} / ${report.initial.gzip_limit} gzip)`,
    `Total JavaScript: ${report.total_js.actual} / ${report.total_js.limit} bytes (${report.total_js.gzip_actual} / ${report.total_js.gzip_limit} gzip)`,
    `Static assets: ${report.static_assets.actual} / ${report.static_assets.limit} bytes; backups: ${report.backup_files.actual}`,
  ];
  for (const chunk of report.chunks) {
    lines.push(
      `${chunk.initial ? "initial" : "async  "} ${chunk.file}: ${chunk.size} / ${chunk.limit} bytes (${chunk.gzip_size} / ${chunk.gzip_limit} gzip)`,
    );
  }
  for (const issue of report.issues) {
    lines.push(`[${issue.code}] ${issue.file ?? "initial"}: ${issue.actual} > ${issue.limit}`);
  }
  return `${lines.join("\n")}\n`;
}

async function main() {
  const args = process.argv.slice(2);
  const jsonOutput = args.includes("--json");
  const distDir = path.resolve("dist");
  const budget = await readJson(path.resolve("bundle-budget.json"));
  const report = await evaluateBundleBudget(distDir, budget);
  process.stdout.write(jsonOutput ? `${JSON.stringify(report, null, 2)}\n` : render(report));
  return report.passed ? 0 : 2;
}

const currentFile = fileURLToPath(import.meta.url);
if (process.argv[1] && path.resolve(process.argv[1]) === currentFile) {
  main()
    .then((exitCode) => {
      process.exitCode = exitCode;
    })
    .catch((error) => {
      process.stderr.write(`Bundle budget error: ${error.message}\n`);
      process.exitCode = 2;
    });
}
