import { useEffect, useState } from "react";
import { api } from "../api.js";
import { COR, COR_CLASSE, classePM25, fmt } from "../cores.js";
import { VISTA_INICIAL, deslocamento, limitesDe } from "./Mapa.jsx";

/**
 * Subdivisão "Recorte" do painel grande: onde (estado, cidade, bairro ou área do mapa),
 * o quê (métrica), quando (período) e o horizonte da previsão.
 *
 * Hierarquia do local:
 *   - Estado de São Paulo: a lista abaixo do seletor mostra as cidades (do ranking do período).
 *   - Uma cidade: a lista mostra os bairros/pontos dessa cidade.
 * Clicar num item da lista aprofunda o recorte (cidade -> bairro). Escolher uma cidade também
 * leva o mapa até ela.
 *
 * @param {{filtro: object, setFiltro: Function, ranking?: object[], nivel?: "cidade"|"bairro", mapa?: object}} props
 */

const METRICAS = [
  ["pm25", "PM2.5", "µg/m³", "M4 15c2-6 4 2 6-3s4 3 6-1 3 2 4 0"],
  ["pm10", "PM10", "µg/m³", "M4 17c3-3 5 0 8-4s5 1 8-2"],
  ["temperatura", "Temperatura", "°C", "M14 14.8V4a2 2 0 1 0-4 0v10.8a4 4 0 1 0 4 0z"],
  ["umidade", "Umidade", "%", "M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11z"],
];
const PERIODOS = [[7, "7 d"], [30, "30 d"], [90, "90 d"], [365, "1 ano"]];
const HORIZONTES = [[1, "24 h"], [7, "7 d"], [14, "14 d"], [30, "30 d"]];

/** Grupo de botões de escolha única (estilo "segmented control"). */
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

export default function Recorte({ filtro, setFiltro, ranking = [], nivel = "cidade", mapa }) {
  const [cidades, setCidades] = useState([]);
  useEffect(() => { api.cidades().then(setCidades).catch(() => {}); }, []);

  const set = (k, v) => setFiltro({ ...filtro, [k]: v });
  const max = Math.max(...ranking.map((r) => r.media), 1);
  const ehPM = filtro.metrica.startsWith("pm");

  /** Troca a cidade, limpa bairro/área e move o mapa para a cidade (ou de volta ao estado). */
  function escolherCidade(nome) {
    setFiltro({ ...filtro, cidade: nome, bairro: "", area: null });
    const c = cidades.find((x) => x.cidade === nome);
    if (!mapa) return;
    if (c?.lat) mapa.flyTo({ center: [c.lon, c.lat], zoom: nome === "São Paulo" ? 10.6 : 11, pitch: 30, offset: deslocamento(), duration: 1600 });
    else if (!nome) mapa.flyTo({ ...VISTA_INICIAL, offset: deslocamento(), duration: 1600 });
  }

  /** Clique na lista: no estado aprofunda para a cidade; na cidade, alterna o bairro. */
  function escolherItem(rotulo) {
    if (nivel === "cidade") escolherCidade(rotulo);
    else setFiltro({ ...filtro, bairro: filtro.bairro === rotulo ? "" : rotulo, area: null });
  }

  return (
    <div className="grid grid-cols-1 sm:grid-cols-[1.05fr_1fr] gap-4">
      {/* Coluna A: local */}
      <div>
        <Titulo>Local</Titulo>
        <select className="seletor w-full !h-9 !text-[13px] mb-2" value={filtro.cidade}
                onChange={(e) => escolherCidade(e.target.value)}>
          <option value="">Estado de São Paulo ({cidades.length} cidades)</option>
          {cidades.map((c) => <option key={c.cidade} value={c.cidade}>{c.cidade}</option>)}
        </select>

        <p className="text-[10px] text-suave mb-1">
          {nivel === "cidade" ? "Cidades do pior para o melhor (toque para abrir)" : "Bairros e pontos da cidade"}
        </p>
        <div className="space-y-1 max-h-[300px] overflow-y-auto pr-1">
          {ranking.map((r, i) => {
            const ativo = nivel === "bairro" ? filtro.bairro === r.bairro : filtro.cidade === r.bairro;
            const cor = ehPM ? COR_CLASSE[classePM25(r.media)] : COR.ciano;
            return (
              <button key={r.bairro} onClick={() => escolherItem(r.bairro)} style={{ animationDelay: `${i * 0.02}s` }}
                      className={`w-full text-left rounded-lg px-2.5 py-1.5 border transition animate-entrar
                        ${ativo ? "border-ciano/60 bg-ciano/10" : "border-transparent hover:bg-white/5"}`}>
                <div className="flex items-center justify-between text-[13px] gap-2">
                  <span className={`truncate ${ativo ? "text-white font-medium" : "text-texto/85"}`}>{r.bairro}</span>
                  <span className="font-mono text-xs tabular shrink-0" style={{ color: cor }}>{fmt(r.media)}</span>
                </div>
                <div className="mt-1 h-1 rounded-full bg-white/5 overflow-hidden">
                  <div className="h-full rounded-full transition-[width] duration-700" style={{ width: `${(r.media / max) * 100}%`, background: cor }} />
                </div>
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
          Comparando com o período anterior de {filtro.dias} dias. Limite de PM2.5 da OMS: 15 µg/m³ (média de 24 h).
          Fora da capital, os valores vêm de um modelo regional (CAMS) e não de sensores.
        </div>
      </div>
    </div>
  );
}
