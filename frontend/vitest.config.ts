import { fileURLToPath, URL } from "node:url";

import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: {
    alias: {
      "@": fileURLToPath(new URL(".", import.meta.url)),
    },
  },
  test: {
    // Node 25+ ships a global Web Storage that shadows jsdom's window.localStorage
    // (it is undefined without --localstorage-file); turn it off so jsdom's applies.
    execArgv: ["--no-experimental-webstorage"],
  },
});
