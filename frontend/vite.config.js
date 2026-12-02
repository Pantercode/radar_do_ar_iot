import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Em dev, /api/* é repassado ao FastAPI (sem CORS, sem chave no navegador).
// Em produção (Render), o build usa VITE_API_HOST e chama a API direto.
const alvo = process.env.API_PROXY || "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  build: {
    chunkSizeWarningLimit: 1100,
    rollupOptions: {
      output: { manualChunks: { echarts: ["echarts"], mapa: ["maplibre-gl"], react: ["react", "react-dom"] } },
    },
  },
  server: {
    port: 5173,
    proxy: {
      "/api": { target: alvo, changeOrigin: true, ws: true, rewrite: (p) => p.replace(/^\/api/, "") },
    },
  },
});
