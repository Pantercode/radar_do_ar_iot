// Cliente da API. A chave do Gemini NUNCA chega aqui: o navegador só fala com o FastAPI.
const host = import.meta.env.VITE_API_HOST;
export const API = host ? `https://${host}` : "/api";

export const WS_URL = host
  ? `wss://${host}/ao-vivo`
  : `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/ao-vivo`;

async function req(caminho, opcoes = {}) {
  const r = await fetch(`${API}${caminho}`, {
    headers: { "Content-Type": "application/json" },
    ...opcoes,
  });
  if (!r.ok) throw new Error(`${r.status} em ${caminho}`);
  return r.json();
}

// Filtro da tela → FiltroAnalise do backend (inclui a área do mapa, se ligada)
export function paraFiltroApi(f, extra = {}) {
  return {
    metrica: f.metrica, dias: f.dias, cidade: f.cidade || null, bairro: f.bairro || null,
    horizonte_dias: f.horizonte,
    ...(f.area ? { lat_min: f.area.latMin, lat_max: f.area.latMax, lon_min: f.area.lonMin, lon_max: f.area.lonMax } : {}),
    ...extra,
  };
}

const qs = (obj) => new URLSearchParams(
  Object.entries(obj).filter(([, v]) => v != null && v !== "").map(([k, v]) => [k, String(v)])
).toString();

export const api = {
  painel: (f) => req(`/painel?${qs(paraFiltroApi(f))}`),
  analises: (f) => req("/analises", { method: "POST", body: JSON.stringify(paraFiltroApi(f)) }),
  sensores: (metrica = "pm25") => req(`/sensores?metrica=${metrica}`),
  serieSensor: (sensor_id, metrica = "pm25") => req(`/series?${qs({ sensor_id, metrica })}`),
  anomalias: (horas = 24) => req(`/anomalias?horas=${horas}`),
  bairros: (cidade) => req(`/bairros${cidade ? `?cidade=${encodeURIComponent(cidade)}` : ""}`),
  cidades: (metrica = "pm25") => req(`/cidades?metrica=${metrica}`),
  exemplos: () => req("/chat/exemplos"),
  chat: (pergunta, sessao_id, publico) =>
    req("/chat", { method: "POST", body: JSON.stringify({ pergunta, sessao_id, publico }) }),
  limparChat: (sessao_id) => req(`/chat/${sessao_id}`, { method: "DELETE" }),
  cobertura: () => req("/cobertura"),
  telegram: () => req("/telegram/status"),
  telegramTeste: () => req("/telegram/teste", { method: "POST" }),
  criarRelatorio: (filtro, secoes) =>
    req("/relatorios", { method: "POST", body: JSON.stringify(secoes ? { filtro, secoes } : { filtro }) }),
  relatorio: (id) => req(`/relatorios/${id}`),
  relatorios: () => req("/relatorios"),
};
