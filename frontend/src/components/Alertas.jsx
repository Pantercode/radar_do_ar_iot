import { useEffect, useState } from "react";
import { api } from "../api.js";
import { fmt, rotuloMetrica } from "../cores.js";

// Toast de anomalia que desliza da direita; some sozinho em 12 s.
export default function Alertas({ onVer, tela = "painel" }) {
  const [fila, setFila] = useState([]);
  const [vistos] = useState(() => new Set());

  useEffect(() => {
    const checar = () => api.anomalias(6).then((lista) => {
      const novos = lista.filter((a) => !vistos.has(a.id)).slice(0, 2);
      novos.forEach((a) => {
        vistos.add(a.id);
        setTimeout(() => setFila((f) => f.filter((x) => x.id !== a.id)), 12000);
      });
      if (novos.length) setFila((f) => [...novos, ...f].slice(0, 3));
    }).catch(() => {});
    checar();
    const id = setInterval(checar, 60000);
    return () => clearInterval(id);
  }, [vistos]);

  const fechar = (id) => setFila((f) => f.filter((a) => a.id !== id));

  return (
    // sempre à direita: em todas as telas é a área livre do mapa
    <div className="fixed top-[72px] left-3 right-3 sm:left-auto sm:right-4 lg:absolute lg:top-24 z-30 flex flex-col gap-2.5 sm:w-72">
      {fila.map((a, i) => (
        <div key={a.id} onClick={onVer} role="button"
             className="relative cursor-pointer overflow-hidden rounded-2xl p-4 pr-9 text-white animate-deslizar shadow-vidro hover:brightness-110 transition"
             style={{ animationDelay: `${i * 0.12}s`,
                      background: a.metodo === "limite_oms"
                        ? "linear-gradient(135deg, #b91c1c 0%, #7c2d12 100%)"
                        : "linear-gradient(135deg, #2F7BF6 0%, #1e3a8a 100%)" }}>
          <span className="absolute -right-6 -top-6 w-24 h-24 rounded-full bg-white/10 blur-xl" />
          <button onClick={(e) => { e.stopPropagation(); fechar(a.id); }}
                  className="absolute top-2.5 right-2.5 w-5 h-5 grid place-items-center rounded-full bg-black/30 text-xs hover:bg-black/50"><svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round"><path d="M6 6l12 12M18 6L6 18" /></svg></button>
          <p className="font-semibold text-sm">{a.metodo === "limite_oms" ? "Acima do limite da OMS" : "Pico incomum detectado"}</p>
          <p className="text-xs text-white/85 mt-1">
            {a.bairro || a.sensor_id}: {rotuloMetrica(a.metrica)} em <b className="font-mono">{fmt(a.valor)}</b> µg/m³.
            <span className="underline ml-1">Ver alertas</span>
          </p>
        </div>
      ))}
    </div>
  );
}
