import { COR, fmt, rotuloMetrica } from "../cores.js";
import { useContador } from "../hooks.js";

const UNI = { pm25: "µg/m³", pm10: "µg/m³", temperatura: "°C", umidade: "%" };

// Mini-gráfico em SVG com brilho
function Spark({ pontos = [], cor }) {
  if (pontos.length < 2) return <div className="h-8" />;
  const min = Math.min(...pontos), max = Math.max(...pontos), w = 120, h = 32;
  const xy = pontos.map((v, i) => [(i / (pontos.length - 1)) * w, h - ((v - min) / (max - min || 1)) * (h - 4) - 2]);
  const d = xy.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
  const id = `g${cor.slice(1)}`;
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-8 overflow-visible">
      <defs>
        <linearGradient id={id} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stopColor={cor} stopOpacity=".35" /><stop offset="1" stopColor={cor} stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={`${d} L${w},${h} L0,${h} Z`} fill={`url(#${id})`} />
      <path d={d} fill="none" stroke={cor} strokeWidth="1.8" style={{ filter: `drop-shadow(0 0 4px ${cor})` }} />
    </svg>
  );
}

function Kpi({ rotulo, valor, casas = 1, unidade, nota, cor, spark, atraso, carregando, embutido }) {
  const animado = useContador(valor);
  return (
    <div className={`${embutido ? "rounded-xl border border-borda bg-white/[.03] p-3 hover:bg-white/[.06] transition"
                                : "vidro vidro-hover p-4"} animate-entrar relative overflow-hidden`}
         style={{ animationDelay: atraso }}>
      <span className="absolute -top-10 -right-10 w-28 h-28 rounded-full blur-2xl opacity-25" style={{ background: cor }} />
      <p className="rotulo !text-[10px]">{rotulo}</p>
      {carregando ? <div className="esqueleto h-8 w-24 mt-2" /> : (
        <p className="mt-1.5 tabular whitespace-nowrap">
          <span className={`font-mono ${embutido ? "text-[24px]" : "text-[28px]"} leading-none font-bold`}
                style={{ textShadow: `0 0 18px ${cor}66` }}>
            {fmt(animado, casas)}
          </span>
          {unidade && <span className="ml-1 text-xs text-suave">{unidade}</span>}
        </p>
      )}
      <p className="mt-1 text-xs tabular" style={{ color: nota?.cor ?? COR.suave }}>{nota?.texto ?? "—"}</p>
      <div className="mt-2"><Spark pontos={spark} cor={cor} /></div>
    </div>
  );
}

export default function KPIs({ painel, metrica, carregando, embutido = false }) {
  const c = painel?.comparacao ?? {};
  const p = painel?.previsao ?? {};
  const serie = (painel?.serie ?? []).map((s) => s.v);
  const u = UNI[metrica];
  const v = c.variacao_pct;
  const ehPM = metrica === "pm25" || metrica === "pm10";
  const limite = c.limite_oms ?? 15;
  const delta = (c.dias_acima_oms_atual ?? 0) - (c.dias_acima_oms_anterior ?? 0);
  const comum = { carregando, embutido };

  return (
    <section className={`grid gap-3 ${embutido ? "grid-cols-2 2xl:grid-cols-4" : "grid-cols-2"}`}>
      <Kpi {...comum} rotulo={`${rotuloMetrica(metrica)} médio`} valor={c.media_atual} unidade={u} cor={COR.ciano}
           spark={serie.slice(-30)} atraso=".1s"
           nota={v == null ? { texto: c.aviso ? "sem período anterior" : "—" }
                           : { texto: `${v > 0 ? "▲ +" : "▼ "}${fmt(v, 0)}% vs. anterior`, cor: ehPM ? (v <= 0 ? COR.bom : COR.critico) : COR.suave }} />
      {ehPM ? (
        <Kpi {...comum} rotulo="Dias acima da OMS" valor={c.dias_acima_oms_atual} casas={0}
             unidade={c.dias_atual ? `de ${c.dias_atual}` : ""} cor={COR.ruim} atraso=".18s"
             spark={serie.slice(-30).map((x) => (x > limite ? 1 : 0))}
             nota={c.dias_acima_oms_anterior == null ? null : { texto: `${delta > 0 ? "▲ +" : "▼ "}${delta} vs. anterior`, cor: delta > 0 ? COR.critico : COR.bom }} />
      ) : (
        <Kpi {...comum} rotulo="Máxima do período" valor={c.max_atual} unidade={u} cor={COR.ruim} atraso=".18s"
             spark={serie.slice(-30)} nota={{ texto: `mínima de ${fmt(c.min_atual)} ${u}` }} />
      )}
      <Kpi {...comum} rotulo="Previsão amanhã" valor={p.amanha?.v} casas={ehPM ? 0 : 1} unidade={u} cor={COR.violeta}
           spark={(p.previsao ?? []).map((x) => x.v)} atraso=".26s"
           nota={p.amanha ? { texto: `faixa de ${fmt(p.amanha.lo, 0)} a ${fmt(p.amanha.hi, 0)}` } : { texto: p.erro ?? "—" }} />
      <Kpi {...comum} rotulo="Erro médio (MAE)" valor={p.mae} unidade={u} cor={COR.moderado} atraso=".34s"
           spark={(p.backtest ?? []).map((b) => Math.abs(b.previsto - b.real))}
           nota={p.dias_backtest ? { texto: `backtest de ${p.dias_backtest} dias` } : null} />
    </section>
  );
}
