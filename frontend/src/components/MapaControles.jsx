import { VISTA_INICIAL, deslocamento, limitesDe } from "./Mapa.jsx";

// Controles flutuantes do mapa: zoom, voltar à vista inicial e "filtrar por esta área".
const Botao = ({ onClick, titulo, children, ativo }) => (
  <button onClick={onClick} title={titulo}
          className={`h-9 min-w-9 px-2.5 grid place-items-center rounded-lg border text-sm transition backdrop-blur-xl
            ${ativo ? "bg-ciano text-noite border-ciano shadow-brilho font-semibold"
                    : "bg-painel/80 border-borda text-texto/80 hover:text-white hover:border-white/20"}`}>
    {children}
  </button>
);

export default function MapaControles({ mapa, area, onArea, className = "" }) {
  const ligada = !!area;
  const alternar = () => {
    if (!mapa) return;
    onArea(ligada ? null : limitesDe(mapa));
  };

  // posição no wrapper externo: a animação de entrada termina em transform:none e anularia o translate
  return (
    <div className={className}>
    <div className="pointer-events-auto flex flex-col items-center gap-2 animate-entrar">
      <div className="flex items-center gap-1.5 p-1.5 rounded-xl vidro !rounded-xl">
        <Botao titulo="Aproximar" onClick={() => mapa?.zoomIn()}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4"><path d="M12 5v14M5 12h14" /></svg>
        </Botao>
        <Botao titulo="Afastar" onClick={() => mapa?.zoomOut()}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4"><path d="M5 12h14" /></svg>
        </Botao>
        <Botao titulo="Voltar para São Paulo" onClick={() => mapa?.flyTo({ ...VISTA_INICIAL, offset: deslocamento(), duration: 1500 })}>
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="3" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3" /></svg>
        </Botao>
        <span className="w-px h-6 bg-borda mx-0.5" />
        <Botao ativo={ligada} onClick={alternar}
               titulo={ligada ? "Voltar a analisar a cidade toda" : "Analisar só os sensores visíveis no mapa"}>
          <span className="flex items-center gap-1.5 text-xs whitespace-nowrap">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeDasharray={ligada ? "0" : "3 2"}><rect x="3" y="3" width="18" height="18" rx="2" /></svg>
            {ligada ? "Área ativa" : "Filtrar área"}
          </span>
        </Botao>
      </div>
      <p className="text-[11px] text-white/60 text-center px-2 py-0.5 rounded-md bg-black/40 backdrop-blur">
        {ligada ? "Arraste ou dê zoom: os números acompanham a área" : "Arraste · roda = zoom · botão direito = girar"}
      </p>
    </div>
    </div>
  );
}
