import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Interfața ascultă doar pe loopback și trimite /api către FastAPI (aceeași origine pentru browser).
// changeOrigin rămâne false: backendul acceptă Host 127.0.0.1:5173 / localhost:5173.
export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", changeOrigin: false },
    },
  },
  preview: { host: "127.0.0.1", port: 5173, strictPort: true },
});
