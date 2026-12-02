import { useMemo } from "react";
import * as echarts from "echarts";
import { api } from "../api.js";
import { useContador, useDados } from "../hooks.js";
import { COR, COR_CLASSE, classePM25, fmt, rotuloMetrica } from "../cores.js";
import Filtros from "../components/Filtros.jsx";
import Ranking from "../components/Ranking.jsx";
import Grafico, { EIXO, dataBR } from "../components/Grafico.jsx";
import { Cartao, Chip, Coluna, Erro, Icone, Vazio, localDe } from "./comum.jsx";

const UNI = { pm25: "µg/m³", pm10: "µg/m³", temperatura: "°C", umidade: "%" };
const COR_CONF = { alta: COR.bom, media: COR.moderado, baixa: COR.critico };
const dataBr = (iso) => iso.split("-").reverse().join("/");
const intervalo = (p) => p && p.split("..").map(dataBr).join(" → ");

function Numero({ valor, unidade, cor, rotulo, periodo }) {
  const v = useContador(valor);
  return (
    <div className="flex-1 rounded-xl border border-borda bg-white/[.03] p-4">
      <p className="rotulo">{rotulo}</p>
      <p className="mt-1 font-mono text-4xl font-bold tabular" style={{ color: cor, textShadow: `0 0 20px ${cor}55` }}>
        {fmt(v)}<span className="text-sm text-suave ml-1 font-sans font-normal">{unidade}</span>
      </p>
      <p className="text-[11px] text-suave mt-1 tabular">{periodo}</p>
    </div>
  );
}

export default function Comparar({ filtro, setFiltro }) {
  const chave = JSON.stringify(filtro);
  const an = useDados(() => api.analises(filtro), [chave]);
  const pn = useDados(() => api.painel(filtro), [chave]);
  const c = an.dados?.comparacao ?? {};
  const t = an.dados?.tendencia ?? {};
  const h = an.dados?.perfil_horario ?? {};
  const u = UNI[filtro.metrica];
  const r = c.resultado;
  const melhorou = (c.variacao_pct ?? 0) <= 0;

  const opcaoHoras = useMemo(() => h.por_hora && ({
    xAxis: { type: "category", data: h.por_hora.map((x) => `${x.h}h`), ...EIXO, splitLine: { show: false } },
    yAxis: { type: "value", ...EIXO },
    series: [{ type: "bar", barWidth: "62%", data: h.por_hora.map((x) => ({
      value: +x.v.toFixed(1),
      itemStyle: { borderRadius: [4, 4, 0, 0], color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
        { offset: 0, color: COR_CLASSE[classePM25(x.v)] ?? COR.ciano }, { offset: 1, color: "rgba(255,255,255,.02)" }]),
        shadowColor: COR_CLASSE[classePM25(x.v)], shadowBlur: x.h === h.pior_hora ? 16 : 0 },
    })) }],
  }), [h]);

  const opcaoTend = useMemo(() => {
    if (!t.pontos) return null;
    const slope = t.resultado?.estimativa ?? 0;
    const media = t.media ?? 0, n = t.pontos.length;
    const linha = t.pontos.map((p, i) => [p.d, +(media + slope * (i - (n - 1) / 2)).toFixed(2)]);
    return {
      xAxis: { type: "time", ...EIXO, splitLine: { show: false }, axisLabel: { ...EIXO.axisLabel, formatter: dataBR, hideOverlap: true } },
      yAxis: { type: "value", ...EIXO, min: 0 },
      series: [
        { name: "Média diária", type: "line", smooth: .3, symbol: "none", data: t.pontos.map((p) => [p.d, +p.v.toFixed(1)]),
          lineStyle: { color: COR.ciano, width: 2, shadowColor: COR.ciano, shadowBlur: 10 },
          areaStyle: { color: "rgba(34,184,217,.12)" } },
        { name: "Tendência (Sen)", type: "line", symbol: "none", data: linha,
          lineStyle: { color: t.sentido === "caindo" ? COR.bom : t.sentido === "subindo" ? COR.critico : COR.suave, width: 2, type: "dashed" } },
      ],
    };
  }, [t]);

  return (
    <Coluna>
      <div className="animate-entrar"><Filtros filtro={filtro} onChange={setFiltro} /></div>
      <Erro erro={an.erro} />

      <Cartao titulo="Período atual × período anterior" subtitulo={`${localDe(filtro)} · ${rotuloMetrica(filtro.metrica)}`}
              icone={<Icone d="M8 3 4 7l4 4M4 7h16M16 21l4-4-4-4M20 17H4" />}>
        {an.carregando && !an.dados ? <div className="esqueleto h-28" /> : c.erro ? <Vazio>{c.erro}</Vazio> : (
          <>
            <div className="flex flex-col sm:flex-row gap-3 items-stretch">
              <Numero rotulo="Anterior" valor={c.media_anterior} unidade={u} cor={COR.suave} periodo={intervalo(c.comparado_com)} />
              <div className="grid place-items-center px-2">
                <div className="text-center">
                  <p className="font-mono text-2xl font-bold" style={{ color: melhorou ? COR.bom : COR.critico }}>
                    {melhorou ? "▼" : "▲"} {fmt(Math.abs(c.variacao_pct ?? 0), 0)}%
                  </p>
                  <p className="text-[11px] text-suave">{melhorou ? "melhorou" : "piorou"}</p>
                </div>
              </div>
              <Numero rotulo="Atual" valor={c.media_atual} unidade={u} cor={COR.ciano} periodo={intervalo(c.periodo)} />
            </div>
            <div className="mt-4 flex flex-wrap gap-2 items-center">
              {r?.ic95 && <Chip cor={COR.violeta}>IC 95%: {fmt(r.ic95[0], 2)} a {fmt(r.ic95[1], 2)} {u}</Chip>}
              {r?.confianca && <Chip cor={COR_CONF[r.confianca]}>Confiança {r.confianca} · {r.motivo_confianca}</Chip>}
              {c.dias_acima_oms_atual != null && (
                <Chip cor={COR.ruim}>Dias acima da OMS: {c.dias_acima_oms_anterior} → {c.dias_acima_oms_atual}</Chip>
              )}
            </div>
          </>
        )}
      </Cartao>

      <div className="grid md:grid-cols-2 gap-4">
        <Cartao titulo="Tendência" atraso=".1s" cor="text-bom bg-bom/15" icone={<Icone d="M3 17l6-6 4 4 8-8" />}
                subtitulo={t.resultado ? `Mann-Kendall p = ${fmt(t.resultado.p_valor, 3)} · ${fmt(t.resultado.estimativa, 3)} ${t.resultado.unidade}` : "—"}
                acoes={t.sentido && <Chip cor={t.sentido === "caindo" ? COR.bom : t.sentido === "subindo" ? COR.critico : COR.suave}>{t.sentido}</Chip>}>
          {t.erro ? <Vazio>{t.erro}</Vazio> : <Grafico opcao={opcaoTend} carregando={an.carregando} />}
        </Cartao>
        <Cartao titulo="Perfil por hora do dia" atraso=".15s" cor="text-moderado bg-moderado/15" icone={<Icone d="M12 7v5l3 2M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z" />}
                subtitulo={h.pior_hora != null ? `Pior às ${h.pior_hora}h · melhor às ${h.melhor_hora}h (horário de Brasília)` : "—"}>
          {h.erro ? <Vazio>{h.erro}</Vazio> : <Grafico opcao={opcaoHoras} carregando={an.carregando} />}
        </Cartao>
      </div>

      <Ranking ranking={pn.dados?.ranking} dias={filtro.dias} metrica={filtro.metrica} carregando={pn.carregando} />
    </Coluna>
  );
}
