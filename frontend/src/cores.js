// Mesma paleta do tailwind.config.js, para ECharts e MapLibre.
export const COR = {
  noite: "#07090D", painel: "#11141A", borda: "rgba(255,255,255,0.08)", texto: "#E8ECF1",
  suave: "#8A93A3", ciano: "#22B8D9", azul: "#2F7BF6", violeta: "#8B5CF6", magenta: "#A21CAF",
  bom: "#34D399", moderado: "#FBBF24", ruim: "#F97316", critico: "#EF4444",
};

export const COR_CLASSE = {
  bom: COR.bom, moderado: COR.moderado, ruim: COR.ruim, "muito ruim": COR.critico,
};

export const LIMITE_OMS = 15; // PM2.5, média 24 h (OMS 2021)

export const classePM25 = (v) =>
  v == null ? null : v <= 15 ? "bom" : v <= 37.5 ? "moderado" : v <= 75 ? "ruim" : "muito ruim";

export const fmt = (v, casas = 1) =>
  v == null || Number.isNaN(v) ? "—"
    : Number(v).toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });

export const rotuloMetrica = (m) =>
  ({ pm25: "PM2.5", pm10: "PM10", temperatura: "Temperatura", umidade: "Umidade", chuva: "Chuva" })[m] ?? m;
