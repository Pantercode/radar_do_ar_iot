import { useEffect, useRef } from "react";
import * as echarts from "echarts";
import { COR, LIMITE_OMS, rotuloMetrica } from "../cores.js";

// Série observada (ciano com brilho) + previsão (violeta) com faixa de 90% + limite OMS.
export default function Graficos({ painel, metrica, bairro, local, carregando, altura = "h-60", embutido = false }) {
  const ref = useRef(null);
  const chart = useRef(null);

  useEffect(() => {
    chart.current = echarts.init(ref.current, null, { renderer: "canvas" });
    const ro = new ResizeObserver(() => chart.current?.resize());
    ro.observe(ref.current);
    return () => { ro.disconnect(); chart.current?.dispose(); };
  }, []);

  useEffect(() => {
    if (!painel || !chart.current) return;
    const obs = painel.serie.map((p) => [p.d, +p.v.toFixed(1)]);
    const prev = painel.previsao?.previsao ?? [];
    const ultimo = obs.at(-1);
    const linhaPrev = ultimo ? [ultimo, ...prev.map((p) => [p.d, +p.v.toFixed(1)])] : [];
    const lo = prev.map((p) => [p.d, +p.lo.toFixed(1)]);
    const faixa = prev.map((p) => [p.d, +(p.hi - p.lo).toFixed(1)]);
    const eixo = { axisLine: { show: false }, axisTick: { show: false },
                   axisLabel: { color: COR.suave, fontSize: 10 },
                   splitLine: { lineStyle: { color: "rgba(255,255,255,.06)" } } };

    chart.current.setOption({
      animationDuration: 1400, animationEasing: "cubicOut",
      textStyle: { fontFamily: "Inter" },
      grid: { left: 30, right: 8, top: 14, bottom: 22 },
      tooltip: { trigger: "axis", backgroundColor: "rgba(17,20,26,.95)", borderColor: "rgba(255,255,255,.1)",
                 textStyle: { color: COR.texto, fontSize: 12 },
                 axisPointer: { type: "line", lineStyle: { color: "rgba(34,184,217,.5)", type: "dashed" } } },
      xAxis: { type: "time", ...eixo, splitLine: { show: false },
               axisLabel: { ...eixo.axisLabel, hideOverlap: true,
                            formatter: (v) => new Date(v).toLocaleDateString("pt-BR", { day: "2-digit", month: "short" }) } },
      yAxis: { type: "value", ...eixo, min: 0 },
      series: [
        { name: "Observado", type: "line", data: obs, smooth: 0.35, symbol: "none",
          lineStyle: { color: COR.ciano, width: 2.4, shadowColor: COR.ciano, shadowBlur: 14 },
          areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: "rgba(34,184,217,.35)" }, { offset: 1, color: "rgba(34,184,217,0)" }]) },
          markLine: metrica === "pm25" ? { symbol: "none", silent: true,
            label: { formatter: "OMS", color: COR.critico, position: "insideStartTop", fontSize: 10 },
            lineStyle: { color: COR.critico, type: "dashed", width: 1, opacity: .8 }, data: [{ yAxis: LIMITE_OMS }] } : undefined },
        { name: "lo", type: "line", data: lo, stack: "faixa", symbol: "none", lineStyle: { opacity: 0 }, tooltip: { show: false } },
        { name: "Faixa 90%", type: "line", data: faixa, stack: "faixa", symbol: "none", lineStyle: { opacity: 0 },
          areaStyle: { color: "rgba(139,92,246,.22)" }, tooltip: { show: false } },
        { name: "Previsão", type: "line", data: linhaPrev, smooth: 0.35, symbol: "circle", symbolSize: 5,
          itemStyle: { color: COR.violeta },
          lineStyle: { color: COR.violeta, width: 2.2, type: "dashed", shadowColor: COR.violeta, shadowBlur: 12 } },
      ],
    }, true);
  }, [painel, metrica]);

  return (
    <div className={`${embutido ? "" : "vidro vidro-hover p-4"} animate-entrar`} style={{ animationDelay: ".4s" }}>
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="font-semibold flex items-center gap-2">
            <span className="w-6 h-6 rounded-md grid place-items-center bg-ciano/15 text-ciano">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="3 17 9 11 13 15 21 7" /></svg>
            </span>
            {rotuloMetrica(metrica)} diário
          </p>
          <p className="text-xs text-suave mt-0.5">{local || bairro || "Todos os bairros"} · observado e previsão (90%)</p>
        </div>
        <div className="flex flex-col items-end gap-1 text-[11px] text-suave">
          <span className="flex items-center gap-1.5"><span className="w-4 h-0.5 bg-ciano shadow-brilho" />Observado</span>
          <span className="flex items-center gap-1.5"><span className="w-4 border-t-2 border-dashed border-violeta" />Previsão</span>
        </div>
      </div>
      <div className="relative">
        {carregando && <div className="absolute inset-0 esqueleto mt-2" />}
        <div ref={ref} className={`${altura} mt-2`} />
      </div>
    </div>
  );
}
