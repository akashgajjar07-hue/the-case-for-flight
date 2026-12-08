import { resolve } from "node:path";
import { defineConfig } from "vite";
import { sitePlugin } from "./build/site-plugin.ts";

const page = (p: string) => resolve(import.meta.dirname, p, "index.html");

export default defineConfig({
  base: "/the-case-for-flight/",
  plugins: [sitePlugin()],
  build: {
    rollupOptions: {
      input: {
        home: resolve(import.meta.dirname, "index.html"),
        summary: page("summary"), drone: page("drone"), decision: page("decision"), weather: page("weather"),
        network: page("network"), evidence: page("evidence"), method: page("method"),
      },
    },
    assetsInlineLimit: 0,
    chunkSizeWarningLimit: 700,
  },
});
