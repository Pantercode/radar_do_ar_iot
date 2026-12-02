import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api.js";
import { useDados } from "../hooks.js";
import { COR, COR_CLASSE, classePM25, fmt } from "../cores.js";
import Grafico, { EIXO, dataBR } from "../components/Grafico.jsx";
import { Cartao, Chip, Coluna, Erro, Icone, Vazio } from "./comum.jsx";

const FONTES = { todas: "Todas", sensor_community: "Comunitários", openaq: "Oficiais", inmet: "INMET", esp32: "ESP32", demo: "Demo" };
const haQuanto = (iso) => {
  if (!iso) return "—";
  const min = Math.round((Date.now() - new Date(iso)) / 60000);
  return min < 60 ? `${min} min` : min < 1440 ? `${Math.round(min / 60)} h` : `${Math.round(min / 1440)} d`;
};
const naArea = (s, a) => !a || (s.lat >= a.latMin && s.lat <= a.latMax && s.lon >= a.lonMin && s.lon <= a.lonMax);

export default function Sensores({ filtro, voarPara, sensorSelecionado, setSensorSelecionado }) {
  const { dados, carregando, erro } = useDados(() => api.sensores("pm25"), []);
  const [busca, setBusca] = useState("");
  const [fonte, setFonte] = useState("todas");
  const [ordem, setOrdem] = useState({ campo: "valor", desc: true });
  const linhaSel = useRef(null);

  const lista = useMemo(() => {
    const q = busca.trim().toLowerCase();
    return (dados ?? [])
      .filter((s) => fonte === "todas" || s.fonte === fonte)
      .filter((s) => naArea(s, filtro.area))
      .filter((s) => !q || `${s.sensor_id} ${s.bairro ?? ""} ${s.nome ?? ""}`.toLowerCase().includes(q))
      .sort((a, b) => {
        const va = a[ordem.campo] ?? -Infinity, vb = b[ordem.campo] ?? -Infinity;
        return (va > vb ? 1 : va < vb ? -1 : 0) * (ordem.desc ? -1 : 1);
      });
  }, [dados, busca, fonte, ordem, filtro.area]);

  const sel = (dados ?? []).find((s) => s.sensor_id === sensorSelecionado);
  const serie = useDados(() => (sel ? api.serieSensor(sel.sensor_id) : Promise.resolve(null)), [sel?.sensor_id]);
  useEffect(() => { if (window.matchMedia("(min-width: 1024px)").matches) linhaSel.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }); }, [sensorSelecionado]);

  const escolher = (s) => { setSensorSelecionado(s.sensor_id); if (s.lat != null) voarPara(s.lon, s.lat); };
  const ordenar = (campo) => setOrdem((o) => ({ campo, desc: o.campo === campo ? !o.desc : true }));
  const fontesPresentes = ["todas", ...new Set((dados ?? []).map((s) => s.fonte))];

  const opcaoSerie = useMemo(() => serie.dados?.length && ({
    xAxis: { type: "time", ...EIXO, splitLine: { show: false }, axisLabel: { ...EIXO.axisLabel, formatter: dataBR, hideOverlap: true } },
    yAxis: { type: "value", ...EIXO, min: 0 },
    series: [{ type: "line", smooth: .3, symbol: "none", data: serie.dados.map((p) => [p.t, +p.v.toFixed(1)]),
               lineStyle: { color: COR.ciano, width: 1.8, shadowColor: COR.ciano, shadowBlur: 10 },
               areaStyle: { color: "rgba(34,184,217,.15)" } }],
  }), [serie.dados]);

  const Th = ({ campo, children, className = "" }) => (
    <th onClick={() => ordenar(campo)} className={`py-2 px-2 font-medium cursor-pointer select-none hover:text-texto ${className}`}>
      {children} {ordem.campo === campo ? (ordem.desc ? "↓" : "↑") : ""}
    </th>
  );

  return (
    <Coluna>
      <Erro erro={erro} />
      {sel && (
        <Cartao titulo={sel.bairro || sel.nome || sel.sensor_id} subtitulo={`${sel.sensor_id} · ${FONTES[sel.fonte] ?? sel.fonte} · últimos 7 dias, média por hora`}
                icone={<Icone d="M12 21s-7-6.2-7-11a7 7 0 1 1 14 0c0 4.8-7 11-7 11z" />}
                acoes={<button onClick={() => setSensorSelecionado(null)} className="text-suave hover:text-white text-sm"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round"><path d="M6 6l12 12M18 6L6 18" /></svg></button>}>
          {serie.dados?.length ? <Grafico opcao={opcaoSerie} altura="h-44" carregando={serie.carregando} />
                               : <Vazio>{serie.carregando ? "Carregando…" : "Sem leituras agregadas neste período."}</Vazio>}
        </Cartao>
      )}

      <Cartao titulo={`Sensores (${lista.length})`} atraso=".05s"
              subtitulo={filtro.area ? "Só os sensores da área visível no mapa" : "Clique numa linha para voar até o sensor no mapa"}
              icone={<Icone><circle cx="12" cy="12" r="2" /><path d="M16.2 7.8a6 6 0 0 1 0 8.4M7.8 16.2a6 6 0 0 1 0-8.4" /></Icone>}
              acoes={<input value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Buscar sensor ou bairro…"
                            className="seletor w-52" />}>
        <div className="flex flex-wrap gap-1.5 mb-3">
          {fontesPresentes.map((f) => (
            <button key={f} onClick={() => setFonte(f)}
                    className={`h-7 px-3 rounded-full text-xs border transition ${fonte === f ? "bg-ciano text-noite border-ciano font-semibold" : "border-borda text-suave hover:text-texto"}`}>
              {FONTES[f] ?? f}
            </button>
          ))}
        </div>

        {carregando ? <div className="esqueleto h-40" /> : !lista.length ? <Vazio>Nenhum sensor com esse filtro.</Vazio> : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm tabular">
              <thead className="text-left text-[11px] uppercase tracking-wide text-suave border-b border-borda">
                <tr>
                  <Th campo="bairro">Local</Th><Th campo="fonte">Fonte</Th>
                  <Th campo="valor" className="text-right">PM2.5</Th><Th campo="medido_em" className="text-right">Atualizado</Th>
                  <th className="py-2 px-2 font-medium">Status</th>
                </tr>
              </thead>
              <tbody>
                {lista.map((s, i) => {
                  const classe = classePM25(s.valor);
                  const cor = COR_CLASSE[classe] ?? COR.suave;
                  const ativo = s.sensor_id === sensorSelecionado;
                  const velho = s.medido_em && Date.now() - new Date(s.medido_em) > 3 * 3600e3;
                  return (
                    <tr key={s.sensor_id} ref={ativo ? linhaSel : null} onClick={() => escolher(s)}
                        className={`border-b border-white/5 cursor-pointer transition animate-entrar ${ativo ? "bg-azul/20" : "hover:bg-white/5"}`}
                        style={{ animationDelay: `${Math.min(i, 20) * 0.02}s` }}>
                      <td className="py-2 px-2">
                        <div className="flex items-center gap-2">
                          <span className="w-2 h-2 rounded-full" style={{ background: cor, boxShadow: `0 0 8px ${cor}` }} />
                          <div className="leading-tight">
                            <p>{s.bairro || s.nome || "—"}</p>
                            <p className="text-[11px] text-suave font-mono">{s.sensor_id}</p>
                          </div>
                        </div>
                      </td>
                      <td className="py-2 px-2 text-suave">{FONTES[s.fonte] ?? s.fonte}</td>
                      <td className="py-2 px-2 text-right font-mono font-bold" style={{ color: cor }}>{fmt(s.valor)}</td>
                      <td className="py-2 px-2 text-right text-suave">{haQuanto(s.medido_em)}</td>
                      <td className="py-2 px-2">{velho ? <Chip cor={COR.moderado}>sem dados recentes</Chip> : <Chip cor={COR.bom}>ativo</Chip>}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Cartao>
    </Coluna>
  );
}
