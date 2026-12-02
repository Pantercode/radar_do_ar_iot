import { useEffect, useRef } from "react";
import * as echarts from "echarts";
import { COR } from "../cores.js";

// ECharts genérico com o tema escuro do projeto. Recebe só as séries/eixos que mudam.
export const EIXO = {
  axisLine: { show: false }, axisTick: { show: false },
  axisLabel: { color: COR.suave, fontSize: 10 },
  splitLine: { lineStyle: { color: "rgba(255,255,255,.06)" } },
};

export const TOOLTIP = {
  backgroundColor: "rgba(17,20,26,.95)", borderColor: "rgba(255,255,255,.1)",
  textStyle: { color: COR.texto, fontSize: 12 },
};

export const dataBR = (v) => new Date(v).toLocaleDateString("pt-BR", { day: "2-digit", month: "short" });

export default function Grafico({ opcao, altura = "h-56", carregando }) {
  const ref = useRef(null);
  const chart = useRef(null);

  useEffect(() => {
    chart.current = echarts.init(ref.current);
    const ro = new ResizeObserver(() => chart.current?.resize());
    ro.observe(ref.current);
    return () => { ro.disconnect(); chart.current?.dispose(); };
  }, []);

  useEffect(() => {
    if (!opcao || !chart.current) return;
    chart.current.setOption({
      animationDuration: 1200, animationEasing: "cubicOut", textStyle: { fontFamily: "Inter" },
      grid: { left: 34, right: 10, top: 16, bottom: 24 }, tooltip: { trigger: "axis", ...TOOLTIP },
      ...opcao,
    }, true);
  }, [opcao]);

  return (
    <div className="relative">
      {carregando && <div className="absolute inset-0 esqueleto" />}
      <div ref={ref} className={altura} />
    </div>
  );
}
