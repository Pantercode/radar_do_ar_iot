import { useEffect, useState } from "react";
import { api } from "../api.js";
import { COR, COR_CLASSE, classePM25, fmt } from "../cores.js";
import { limitesDe } from "./Mapa.jsx";

// Subdivisão "Recorte" do painel grande: local (com o valor de cada bairro), métrica, período,
// horizonte da previsão e área do mapa.
const METRICAS = [
  ["pm25", "PM2.5", "µg/m³", "M4 15c2-6 4 2 6-3s4 3 6-1 3 2 4 0"],
  ["pm10", "PM10", "µg/m³", "M4 17c3-3 5 0 8-4s5 1 8-2"],
  ["temperatura", "Temperatura", "°C", "M14 14.8V4a2 2 0 1 0-4 0v10.8a4 4 0 1 0 4 0z"],
  ["umidade", "Umidade", "%", "M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11z"],
];
const PERIODOS = [[7, "7 d"], [30, "30 d"], [90, "90 d"], [365, "1 ano"]];
const HORIZONTES = [[1, "24 h"], [7, "7 d"], [14, "14 d"], [30, "30 d"]];

function Segmentado({ opcoes, valor, onChange, cor = "bg-ciano text-noite" }) {
  return (
    <div className="grid rounded-lg border border-borda bg-white/[.03] p-0.5" style={{ gridTemplateColumns: `repeat(${opcoes.length}, 1fr)` }}>
      {opcoes.map(([v, r]) => (
        <button key={v} onClick={() => onChange(v)}
                className={`h-7 rounded-md text-xs transition-all duration-300 ${valor === v ? `${cor} font-semibold shadow-brilho` : "text-suave hover:text-texto"}`}>
          {r}
        </button>
      ))}
    </div>
  );
}

const Titulo = ({ children }) => <p className="rotulo !text-[10px] mb-1.5">{children}</p>;

export default function Recorte({ filtro, setFiltro, ranking = [], mapa }) {
  const [bairros, setBairros] = useState([]);
  useEffect(() => { api.bairros().then(setBairros).catch(() => {}); }, []);
  const set = (k, v) => setFiltro({ ...filtro, [k]: v });
  const valor = Object.fromEntries(ranking.map((r) => [r.bairro, r.media]));
  const max = Math.max(...ranking.map((r) => r.media), 1);
  const ehPM = filtro.metrica.startsWith("pm");

  return (
    <div className="grid grid-cols-1 sm:grid-cols-[1.05fr_1fr] gap-4">
      {/* Coluna A: local */}
      <div>
        <Titulo>Local</Titulo>
        <div className="space-y-1">
          {[["", "Todos os bairros"], ...bairros.map((b) => [b, b])].map(([v, r], i) => {
            const ativo = filtro.bairro === v && !filtro.area;
            const m = valor[v];
            const cor = m == null ? COR.ciano : ehPM ? COR_CLASSE[classePM25(m)] : COR.ciano;
            return (
              <button key={r} onClick={() => setFiltro({ ...filtro, bairro: v, area: null })}
                      style={{ animationDelay: `${i * 0.03}s` }}
                      className={`w-full text-left rounded-lg px-2.5 py-1.5 border transition animate-entrar
                        ${ativo ? "border-ciano/60 bg-ciano/10" : "border-transparent hover:bg-white/5"}`}>
                <div className="flex items-center justify-between text-[13px]">
                  <span className={ativo ? "text-white font-medium" : "text-texto/85"}>{r}</span>
                  {m != null && <span className="font-mono text-xs tabular" style={{ color: cor }}>{fmt(m)}</span>}
                </div>
                {m != null && (
                  <div className="mt-1 h-1 rounded-full bg-white/5 overflow-hidden">
                    <div className="h-full rounded-full transition-[width] duration-700" style={{ width: `${(m / max) * 100}%`, background: cor }} />
                  </div>
                )}
              </button>
            );
          })}
        </div>
        <button onClick={() => mapa && setFiltro({ ...filtro, bairro: "", area: filtro.area ? null : limitesDe(mapa) })}
                className={`mt-2 w-full flex items-center gap-2 rounded-lg px-2.5 py-2 border text-xs transition
                  ${filtro.area ? "border-ciano bg-ciano/15 text-ciano shadow-brilho" : "border-dashed border-white/20 text-suave hover:text-texto hover:border-white/40"}`}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeDasharray={filtro.area ? "0" : "3 2"}><rect x="3" y="3" width="18" height="18" rx="2" /></svg>
          {filtro.area ? "Área do mapa ativa (arraste o mapa)" : "Usar área visível no mapa"}
        </button>
      </div>

      {/* Coluna B: métrica, período, previsão */}
      <div className="space-y-3.5">
        <div>
          <Titulo>Métrica</Titulo>
          <div className="grid grid-cols-2 gap-1.5">
            {METRICAS.map(([v, r, u, d]) => {
              const ativo = filtro.metrica === v;
              return (
                <button key={v} onClick={() => set("metrica", v)}
                        className={`flex items-center gap-2 rounded-lg px-2.5 py-2 border text-left transition
                          ${ativo ? "border-ciano/60 bg-ciano/10 shadow-brilho" : "border-borda bg-white/[.03] hover:bg-white/[.07]"}`}>
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke={ativo ? COR.ciano : COR.suave} strokeWidth="2" strokeLinecap="round"><path d={d} /></svg>
                  <span className="leading-tight">
                    <span className={`block text-xs ${ativo ? "text-white font-semibold" : "text-texto/85"}`}>{r}</span>
                    <span className="block text-[10px] text-suave">{u}</span>
                  </span>
                </button>
              );
            })}
          </div>
        </div>
        <div>
          <Titulo>Período</Titulo>
          <Segmentado opcoes={PERIODOS} valor={filtro.dias} onChange={(v) => set("dias", v)} />
        </div>
        <div>
          <Titulo>Previsão</Titulo>
          <Segmentado opcoes={HORIZONTES} valor={filtro.horizonte} onChange={(v) => set("horizonte", v)}
                      cor="bg-violeta text-white" />
        </div>
        <div className="rounded-lg border border-borda bg-white/[.03] p-2.5 text-[11px] text-suave leading-relaxed">
          Comparando com o período anterior de {filtro.dias} dias. Limite OMS de PM2.5: 15 µg/m³ (média de 24 h).
        </div>
      </div>
    </div>
  );
}
