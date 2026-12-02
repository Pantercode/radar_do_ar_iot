import { useEffect, useState } from "react";
import { api } from "../api.js";

// Barra lateral escura com brilho magenta/violeta no topo e item ativo azul luminoso.
export const ITENS = [
  { id: "painel", rotulo: "Painel", icone: <><rect x="4" y="4" width="7" height="7" rx="1.5" /><rect x="13" y="4" width="7" height="7" rx="1.5" /><rect x="4" y="13" width="7" height="7" rx="1.5" /><rect x="13" y="13" width="7" height="7" rx="1.5" /></> },
  { id: "comparar", rotulo: "Comparar", icone: <polyline points="3 17 9 11 13 15 21 7" /> },
  { id: "previsao", rotulo: "Previsão", icone: <path d="M3 12h4l3-8 4 16 3-8h4" /> },
  { id: "sensores", rotulo: "Sensores", icone: <><circle cx="12" cy="12" r="2" /><path d="M16.2 7.8a6 6 0 0 1 0 8.4M7.8 16.2a6 6 0 0 1 0-8.4M19 5a10 10 0 0 1 0 14M5 19A10 10 0 0 1 5 5" /></> },
  { id: "alertas", rotulo: "Alertas", icone: <><path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9" /><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" /></> },
  { id: "relatorios", rotulo: "Relatórios", icone: <><path d="M6 3h9l4 4v14H6z" /><path d="M15 3v4h4" /></> },
  { id: "analista", rotulo: "Analista", icone: <path d="M4 5h16v11H8l-4 4z" /> },
];

export const Svg = ({ children }) => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"
       strokeLinecap="round" strokeLinejoin="round">{children}</svg>
);

export default function Sidebar({ ativo, onChange }) {
  const [aberta, setAberta] = useState(true);
  const [nAlertas, setNAlertas] = useState(0);

  useEffect(() => {
    const carregar = () => api.anomalias(24).then((a) => setNAlertas(a.length)).catch(() => {});
    carregar();
    const id = setInterval(carregar, 60000);
    return () => clearInterval(id);
  }, []);

  return (
    <aside className={`relative shrink-0 h-full flex flex-col border-r border-borda backdrop-blur-xl transition-all duration-500
                       ${aberta ? "w-56" : "w-[68px]"}`}
           style={{ background: "linear-gradient(180deg, rgba(162,28,175,.35) 0%, rgba(91,33,182,.18) 22%, rgba(10,12,16,.92) 48%)" }}>
      <div className="flex items-center gap-3 px-4 h-16">
        <button onClick={() => onChange("painel")}
                className="relative w-9 h-9 shrink-0 grid place-items-center rounded-xl bg-gradient-to-br from-ciano to-azul shadow-brilho">
          <span className="absolute inset-0 rounded-xl border border-white/30 animate-pulso" />
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2"><circle cx="12" cy="12" r="3" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3" /></svg>
        </button>
        {aberta && <div className="leading-tight animate-entrar">
          <p className="font-bold tracking-wide text-sm">RADAR DO AR</p>
          <p className="text-[11px] text-white/60">São Paulo · IoT</p>
        </div>}
        <button onClick={() => setAberta(!aberta)} className="ml-auto text-white/50 hover:text-white transition"
                title={aberta ? "Recolher" : "Expandir"}>
          <Svg><path d={aberta ? "M15 6l-6 6 6 6" : "M9 6l6 6-6 6"} /></Svg>
        </button>
      </div>

      <nav className="flex-1 px-3 py-2 space-y-1">
        {ITENS.map((it, i) => {
          const sel = ativo === it.id;
          const badge = it.id === "alertas" && nAlertas > 0 ? nAlertas : null;
          return (
            <button key={it.id} onClick={() => onChange(it.id)} title={it.rotulo}
                    style={{ animationDelay: `${0.05 * i}s` }}
                    className={`group relative w-full flex items-center gap-3 h-10 px-3 rounded-xl text-sm transition-all duration-300 animate-entrar
                      ${sel ? "bg-azul text-white shadow-brilho-azul" : "text-white/65 hover:text-white hover:bg-white/5"}`}>
              <span className={`transition-transform duration-300 ${sel ? "" : "group-hover:scale-110"}`}><Svg>{it.icone}</Svg></span>
              {aberta && <span className="truncate">{it.rotulo}</span>}
              {badge && (
                <span className={`${aberta ? "ml-auto" : "absolute top-1 right-1"} min-w-5 h-5 px-1 grid place-items-center rounded-md bg-critico text-[10px] font-bold text-white`}>
                  {badge}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {aberta && (
        <button onClick={() => onChange("analista")}
                className="m-3 p-3 rounded-xl border border-borda bg-white/5 flex items-center gap-3 animate-entrar hover:bg-white/10 transition text-left">
          <div className="w-8 h-8 rounded-full bg-gradient-to-br from-violeta to-magenta grid place-items-center text-xs font-bold">AN</div>
          <div className="leading-tight">
            <p className="text-xs font-medium">Analista de dados</p>
            <p className="text-[10px] text-white/50">Pergunte sobre os dados</p>
          </div>
        </button>
      )}
    </aside>
  );
}
