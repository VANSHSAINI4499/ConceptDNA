import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // Relative base so `npm run build` output can be opened from the
  // filesystem or any sub-path — the deck must run with no network at all.
  base: "./",
  server: { port: 5180, open: true },
  build: { assetsInlineLimit: 0 },
});
