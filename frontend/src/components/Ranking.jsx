import { COR, COR_CLASSE, fmt, rotuloMetrica } from "../cores.js";

// Ranking com barras de gradiente que "enchem" ao entrar.
/**
 * Ranking do pior para o melhor no período: cidades (estado inteiro) ou bairros (dentro de uma cidade).
 * @param {{ranking?: object[], nivel?: "cidade"|"bairro", dias: number, metrica: string, carregando?: boolean}} props
 */
export default function Ranking({ ranking = [], nivel = "bairro", dias, metrica, carregando }) {
  const max = Math.max(...ranking.map((r) => r.media), 1);
  return (
    <div className="vidro vidro-hover p-4 animate-entrar" style={{ animationDelay: ".15s" }}>
      <div className="flex items-center justify-between">
        <p className="font-semibold flex items-center gap-2">
          <span className="w-6 h-6 rounded-md grid place-items-center bg-moderado/15 text-moderado">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2" /></svg>
          </span>
          {nivel === "cidade" ? "Ranking de cidades" : "Ranking de bairros"}
        </p>
        <span className="text-[11px] text-suave">{rotuloMetrica(metrica)} · {dias} dias</span>
      </div>
      <ul className="mt-3 space-y-2.5">
        {carregando && !ranking.length && [0, 1, 2, 3].map((i) => <li key={i} className="esqueleto h-7" />)}
        {ranking.slice(0, nivel === "cidade" ? 8 : 6).map((r, i) => {
          const cor = COR_CLASSE[r.classe] ?? COR.ciano;
          return (
            <li key={r.bairro} className="group animate-entrar" style={{ animationDelay: `${0.2 + i * 0.07}s` }}>
              <div className="flex items-center justify-between text-sm">
                <span className="flex items-center gap-2">
                  <span className="w-5 text-[11px] text-suave tabular">{String(i + 1).padStart(2, "0")}</span>
                  <span className="group-hover:text-white transition">{r.bairro}</span>
                </span>
                <span className="font-mono font-bold tabular" style={{ color: cor }}>{fmt(r.media)}</span>
              </div>
              <div className="mt-1 ml-7 h-1.5 rounded-full bg-white/5 overflow-hidden">
                <div className="h-full rounded-full transition-[width] duration-1000 ease-out"
                     style={{ width: `${(r.media / max) * 100}%`, background: `linear-gradient(90deg, ${cor}55, ${cor})`,
                              boxShadow: `0 0 10px ${cor}` }} />
              </div>
            </li>
          );
        })}
        {!carregando && !ranking.length && <li className="text-sm text-suave">Sem dados no período.</li>}
      </ul>
    </div>
  );
}
