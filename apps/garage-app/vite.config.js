import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Garage Desk: port 3002 — the third surface (decision 22). Garages see the
// claims assigned to them and submit repair estimates to ops.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 3002,
    proxy: {
      "/api": "http://localhost:8000",
    },
  },
});
