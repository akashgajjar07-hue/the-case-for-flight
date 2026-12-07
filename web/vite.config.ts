import { resolve } from "node:path";
import { defineConfig } from "vite";

export default defineConfig({
  base: "/the-case-for-flight/",
  build: {
    rollupOptions: { input: { main: resolve(import.meta.dirname, "index.html"), method: resolve(import.meta.dirname, "method/index.html") } },
    assetsInlineLimit: 0,
  },
});
