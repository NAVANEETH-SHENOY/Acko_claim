import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Ops app: port 3001 — a SEPARATE frontend application from the customer app.
// /api is proxied to the same shared backend on :8000.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 3001,
    proxy: {
      "/api": "http://localhost:8000",
    },
  },
});
