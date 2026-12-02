// Peças comuns das telas.

/** Rótulo legível do recorte atual (área do mapa > bairro > cidade > estado). */
export const localDe = (f) =>
  f.area ? "Área do mapa" : f.bairro ? `${f.bairro}, ${f.cidade || "São Paulo"}` : f.cidade || "Estado de São Paulo";

export function Cartao({ titulo, subtitulo, icone, cor = "text-ciano bg-ciano/15", acoes, children, className = "", atraso = "0s" }) {
  return (
    <section className={`vidro p-4 animate-entrar ${className}`} style={{ animationDelay: atraso }}>
      {(titulo || acoes) && (
        <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-2 mb-3">
          <div className="min-w-0">
            <p className="font-semibold flex items-center gap-2">
              {icone && <span className={`w-6 h-6 rounded-md grid place-items-center ${cor}`}>{icone}</span>}
              {titulo}
            </p>
            {subtitulo && <p className="text-xs text-suave mt-0.5">{subtitulo}</p>}
          </div>
          {acoes}
        </div>
      )}
      {children}
    </section>
  );
}

export const Icone = ({ d, children }) => (
  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
       strokeLinecap="round" strokeLinejoin="round">{d ? <path d={d} /> : children}</svg>
);

// Coluna de conteúdo das telas (o mapa continua visível e arrastável à direita)
export function Coluna({ children, largura = "lg:w-[64%] xl:w-[58%]" }) {
  return (
    <div className={`pointer-events-auto w-full ${largura} lg:h-full lg:overflow-y-auto lg:pr-1 space-y-3 sm:space-y-4 lg:pb-16`}>
      {children}
    </div>
  );
}

export function Erro({ erro }) {
  if (!erro) return null;
  return (
    <div className="vidro px-4 py-3 text-sm text-critico animate-entrar">
      Não consegui carregar os dados ({erro}). A API está no ar?
    </div>
  );
}

export function Vazio({ children }) {
  return <p className="text-sm text-suave py-6 text-center">{children}</p>;
}

export function Chip({ cor, children }) {
  return (
    <span className="inline-flex items-center gap-1.5 h-6 px-2 rounded-md text-[11px] font-medium border"
          style={{ color: cor, borderColor: `${cor}55`, background: `${cor}18` }}>
      {children}
    </span>
  );
}
