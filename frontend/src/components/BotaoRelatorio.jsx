import { useState } from "react";
import { API, api, paraFiltroApi } from "../api.js";

// Gera o PDF com os filtros atuais (inclusive a área do mapa) e baixa quando ficar pronto.
export async function gerarEBaixar(filtroApi, secoes, aoMudar) {
  const { id } = await api.criarRelatorio(filtroApi, secoes);
  aoMudar?.({ id, status: "pendente" });
  for (let i = 0; i < 90; i++) {
    await new Promise((r) => setTimeout(r, 2000));
    const s = await api.relatorio(id);
    if (s.status === "pronto") { window.open(`${API}${s.pdf}`, "_blank"); aoMudar?.({ id, status: "pronto" }); return id; }
    if (s.status === "erro") throw new Error(s.erro || "falha ao gerar");
  }
  throw new Error("tempo esgotado");
}

export default function BotaoRelatorio({ filtro }) {
  const [estado, setEstado] = useState("parado");

  async function gerar() {
    setEstado("gerando");
    try {
      await gerarEBaixar(paraFiltroApi(filtro));
      setEstado("parado");
    } catch {
      setEstado("erro");
      setTimeout(() => setEstado("parado"), 3000);
    }
  }

  return (
    <button onClick={gerar} disabled={estado === "gerando"}
            className="relative overflow-hidden h-8 px-3.5 rounded-lg bg-azul text-white text-xs font-semibold flex items-center gap-2
                       shadow-brilho-azul hover:brightness-110 active:scale-95 transition disabled:cursor-wait">
      {estado === "gerando" && (
        <span className="absolute inset-0 animate-brilhar"
              style={{ background: "linear-gradient(90deg, transparent, rgba(255,255,255,.35), transparent)", backgroundSize: "200% 100%" }} />
      )}
      <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4"><path d="M12 4v12m0 0l-5-5m5 5l5-5M5 20h14" /></svg>
      <span className="hidden sm:inline">{estado === "gerando" ? "Gerando…" : estado === "erro" ? "Falhou" : "Relatório PDF"}</span>
    </button>
  );
}
