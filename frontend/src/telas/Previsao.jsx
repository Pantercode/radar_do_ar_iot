import { api } from "../api.js";
import { useDados } from "../hooks.js";
import { COR, COR_CLASSE, classePM25, fmt } from "../cores.js";
import Graficos from "../components/Graficos.jsx";
import { Cartao, Chip, Coluna, Erro, Icone, Vazio, localDe } from "./comum.jsx";

const UNI = { pm25: "µg/m³", pm10: "µg/m³", temperatura: "°C", umidade: "%" };
const diaSemana = (d) => new Date(`${d}T12:00:00`).toLocaleDateString("pt-BR", { weekday: "short", day: "2-digit", month: "2-digit" });

export default function Previsao({ filtro, setFiltro }) {
  const { dados, carregando, erro } = useDados(() => api.painel(filtro), [JSON.stringify(filtro)]);
  const p = dados?.previsao ?? {};
  const u = UNI[filtro.metrica];
  const max = Math.max(...(p.previsao ?? []).map((x) => x.hi), 1);

  return (
    <Coluna>
      <div className="flex flex-wrap items-center gap-2 animate-entrar">
        <span className="rotulo mr-1">Horizonte</span>
        {[[1, "24 h"], [7, "7 dias"], [14, "14 dias"], [30, "30 dias"]].map(([v, r]) => (
          <button key={v} onClick={() => setFiltro({ ...filtro, horizonte: v })}
                  className={`h-8 px-3.5 rounded-lg text-xs border transition
                    ${filtro.horizonte === v ? "bg-violeta border-violeta text-white shadow-[0_0_20px_-4px_#8B5CF6]" : "border-borda bg-white/5 text-suave hover:text-texto"}`}>
            {r}
          </button>
        ))}
      </div>
      <Erro erro={erro} />

      <Graficos painel={dados} metrica={filtro.metrica} local={localDe(filtro)} carregando={carregando} altura="h-80" />

      <div className="grid grid-cols-3 gap-2 sm:gap-4">
        {[["Erro médio (MAE)", p.mae, u, COR.moderado], ["Erro percentual (MAPE)", p.mape, "%", COR.ruim],
          ["Dias no backtest", p.dias_backtest, "dias", COR.ciano]].map(([rot, v, un, cor], i) => (
          <Cartao key={rot} atraso={`${0.1 + i * 0.06}s`}>
            <p className="rotulo">{rot}</p>
            <p className="font-mono text-xl sm:text-3xl font-bold mt-1 tabular" style={{ color: cor, textShadow: `0 0 18px ${cor}55` }}>
              {fmt(v, rot.includes("Dias") ? 0 : 1)}<span className="text-xs text-suave font-sans ml-1">{un}</span>
            </p>
          </Cartao>
        ))}
      </div>

      <Cartao titulo="Dia a dia" subtitulo={p.metodo ? `${p.metodo} · ${p.intervalo}` : ""}
              icone={<Icone d="M8 2v4M16 2v4M3 10h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z" />}
              cor="text-violeta bg-violeta/15" atraso=".25s">
        {p.erro ? <Vazio>{p.erro}</Vazio> : (
          <ul className="space-y-2">
            {(p.previsao ?? []).map((d, i) => {
              const classe = classePM25(d.v);
              const cor = filtro.metrica === "pm25" ? COR_CLASSE[classe] : COR.violeta;
              return (
                <li key={d.d} className="grid grid-cols-[78px_1fr_auto] sm:grid-cols-[110px_1fr_120px_90px] items-center gap-2 sm:gap-3 text-xs sm:text-sm animate-entrar"
                    style={{ animationDelay: `${0.3 + i * 0.03}s` }}>
                  <span className="capitalize text-suave">{diaSemana(d.d)}</span>
                  <div className="relative h-2 rounded-full bg-white/5">
                    <div className="absolute h-2 rounded-full opacity-30" style={{ left: `${(d.lo / max) * 100}%`, width: `${((d.hi - d.lo) / max) * 100}%`, background: cor }} />
                    <div className="absolute top-1/2 -translate-y-1/2 w-3 h-3 rounded-full border-2 border-white"
                         style={{ left: `calc(${(d.v / max) * 100}% - 6px)`, background: cor, boxShadow: `0 0 10px ${cor}` }} />
                  </div>
                  <span className="font-mono tabular text-right"><b style={{ color: cor }}>{fmt(d.v)}</b> <span className="text-suave text-xs">({fmt(d.lo, 0)}–{fmt(d.hi, 0)})</span></span>
                  <span className="hidden sm:block">{filtro.metrica === "pm25" ? <Chip cor={cor}>{classe}</Chip> : null}</span>
                </li>
              );
            })}
          </ul>
        )}
      </Cartao>
    </Coluna>
  );
}
