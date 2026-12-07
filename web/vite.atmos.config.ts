// Production build of the two exhibit previews only, for measurement. The live site's build is vite.config.ts.
import { resolve } from "node:path";
import { defineConfig } from "vite";

export default defineConfig({
  base: "/the-case-for-flight/",
  build: {
    outDir: "dist-atmos",
    rollupOptions: { input: { drone: resolve(import.meta.dirname, "atmos/drone/index.html"), bay: resolve(import.meta.dirname, "atmos/bay/index.html") } },
    assetsInlineLimit: 0,
  },
});
