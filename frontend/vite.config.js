import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Em dev, /api/* é repassado ao FastAPI (sem CORS, sem chave no navegador).
// Em produção (Vercel), site e API ficam no mesmo domínio: /api/* vai para a função Python.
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
