import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import fsp from "node:fs/promises";
import path from "node:path";
import { squadWatcherPlugin } from "./src/plugin/squadWatcher";

function filteredPublicAssetsPlugin(): Plugin {
  return {
    name: "filtered-public-assets",
    apply: "build",
    async buildStart() {
      const publicDir = path.resolve(__dirname, "public");

      const emitDirectory = async (directory: string): Promise<void> => {
        const entries = await fsp.readdir(directory, { withFileTypes: true });
        for (const entry of entries) {
          const sourcePath = path.join(directory, entry.name);
          if (entry.isDirectory()) {
            await emitDirectory(sourcePath);
          } else if (entry.isFile() && !entry.name.endsWith(".bak")) {
            const fileName = path.relative(publicDir, sourcePath).replace(/\\/g, "/");
            this.emitFile({ type: "asset", fileName, source: await fsp.readFile(sourcePath) });
          }
        }
      };

      await emitDirectory(publicDir);
    },
  };
}

export default defineConfig({
  plugins: [react(), squadWatcherPlugin(), filteredPublicAssetsPlugin()],
  build: {
    copyPublicDir: false,
    manifest: true,
    chunkSizeWarningLimit: 1600,
    rollupOptions: {
      output: {
        manualChunks(id) {
          const normalized = id.replace(/\\/g, "/");
          if (normalized.includes("/node_modules/phaser/")) return "phaser";
          if (
            normalized.includes("/node_modules/react/") ||
            normalized.includes("/node_modules/react-dom/") ||
            normalized.includes("/node_modules/scheduler/") ||
            normalized.includes("/node_modules/zustand/")
          ) {
            return "react-vendor";
          }
        },
      },
    },
  },
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
});
