/** Tema escuro "radar": preto profundo, vidro escuro, ciano como cor principal. */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        noite: "#07090D",          // fundo
        painel: "#11141A",         // base dos cards
        borda: "rgba(255,255,255,0.08)",
        texto: "#E8ECF1",
        suave: "#8A93A3",
        ciano: "#22B8D9",          // cor principal (mapa, série observada)
        azul: "#2F7BF6",           // item ativo, botões
        violeta: "#8B5CF6",        // previsão
        magenta: "#A21CAF",        // brilho da barra lateral
        bom: "#34D399",
        moderado: "#FBBF24",
        ruim: "#F97316",
        critico: "#EF4444",
      },
      fontFamily: {
        sans: ['"Inter"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
      },
      boxShadow: {
        vidro: "0 10px 40px -10px rgba(0,0,0,0.8), inset 0 1px 0 rgba(255,255,255,0.06)",
        brilho: "0 0 24px -4px rgba(34,184,217,0.55)",
        "brilho-azul": "0 0 24px -2px rgba(47,123,246,0.7)",
      },
      keyframes: {
        entrar: { "0%": { opacity: 0, transform: "translateY(14px) scale(.98)" },
                  "100%": { opacity: 1, transform: "none" } },
        deslizar: { "0%": { opacity: 0, transform: "translateX(120%)" },
                    "100%": { opacity: 1, transform: "none" } },
        pulso: { "0%,100%": { opacity: 1 }, "50%": { opacity: 0.35 } },
        brilhar: { "0%": { backgroundPosition: "-200% 0" }, "100%": { backgroundPosition: "200% 0" } },
        digitando: { "0%,80%,100%": { transform: "scale(0)" }, "40%": { transform: "scale(1)" } },
      },
      animation: {
        entrar: "entrar .6s cubic-bezier(.2,.8,.2,1) both",
        deslizar: "deslizar .55s cubic-bezier(.2,.8,.2,1) both",
        pulso: "pulso 2s ease-in-out infinite",
        brilhar: "brilhar 2.2s linear infinite",
        digitando: "digitando 1.2s infinite ease-in-out both",
      },
    },
  },
  plugins: [],
};
