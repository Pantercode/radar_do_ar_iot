import { useEffect, useState } from "react";
import { api } from "../api.js";
import { useAgora } from "../hooks.js";
import { rotuloMetrica } from "../cores.js";
import BotaoRelatorio from "./BotaoRelatorio.jsx";
import { localDe } from "../telas/comum.jsx";

const TITULOS = { painel: "Painel", comparar: "Comparar períodos", previsao: "Previsão", sensores: "Sensores",
                  alertas: "Alertas", relatorios: "Relatórios", analista: "Analista de dados" };

// Barra superior: título da tela, pílulas de status (ao vivo, sensores, anomalias) e data.
export default function TopBar({ filtro, totalSensores, tela, onIrPara }) {
  const agora = useAgora();
  const [anomalias, setAnomalias] = useState(0);

  useEffect(() => {
    const carregar = () => {
      api.anomalias(24).then((a) => setAnomalias(a.length)).catch(() => {});
    };
    carregar();
    const id = setInterval(carregar, 60000);
    return () => clearInterval(id);
  }, []);

  const local = localDe(filtro);

  return (
    <header className="vidro h-14 px-3 sm:px-4 flex items-center gap-2 sm:gap-3 animate-entrar">
      <span className="lg:hidden w-8 h-8 shrink-0 grid place-items-center rounded-lg bg-gradient-to-br from-ciano to-azul shadow-brilho">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2"><circle cx="12" cy="12" r="3" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3" /></svg>
      </span>
      <div className="min-w-0">
        <p className="text-sm font-semibold truncate">{TITULOS[tela]}</p>
        <p className="text-[11px] text-suave truncate">{local} · {rotuloMetrica(filtro.metrica)} · {filtro.dias} dias</p>
      </div>

      <div className="ml-auto flex items-center gap-1.5 sm:gap-2 shrink-0">
        <span className="pilula-verde hidden md:inline-flex">
          <span className="relative flex w-2 h-2">
            <span className="absolute inline-flex h-full w-full rounded-full bg-bom opacity-75 animate-ping" />
            <span className="relative inline-flex w-2 h-2 rounded-full bg-bom" />
          </span>
          Ao vivo
        </span>
        <button onClick={() => onIrPara("sensores")} className="pilula-ciano hidden sm:inline-flex">{totalSensores} sensores</button>
        {anomalias > 0 && (
          <button onClick={() => onIrPara("alertas")} className="pilula-vermelha">
            <span className="hidden sm:inline">Anomalias</span> <span className="grid place-items-center min-w-5 h-5 px-1 rounded-md bg-critico text-white text-[10px] font-bold">{anomalias}</span>
          </button>
        )}
        <BotaoRelatorio filtro={filtro} />
        <div className="hidden xl:block text-right leading-tight pl-2 border-l border-borda">
          <p className="text-sm font-semibold tabular">{agora.toLocaleDateString("pt-BR", { day: "2-digit", month: "short", year: "numeric" })}</p>
          <p className="text-[11px] text-suave tabular">{agora.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}</p>
        </div>
      </div>
    </header>
  );
}
