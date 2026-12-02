import { api } from "../api.js";
import { useDados } from "../hooks.js";
import { COR, rotuloMetrica } from "../cores.js";
import Recorte from "../components/Recorte.jsx";
import KPIs from "../components/KPIs.jsx";
import Graficos from "../components/Graficos.jsx";
import Ranking from "../components/Ranking.jsx";
import ChatAgente from "../components/ChatAgente.jsx";
import { Erro, localDe } from "./comum.jsx";

// Cabeçalho de cada subdivisão do painel grande
function Divisao({ numero, titulo, extra, children, atraso }) {
  return (
    <div className="animate-entrar" style={{ animationDelay: atraso }}>
      <div className="flex items-center gap-2.5 mb-3">
        <span className="w-6 h-6 rounded-md grid place-items-center text-[11px] font-bold font-mono bg-gradient-to-br from-ciano to-azul text-white shadow-brilho">
          {numero}
        </span>
        <p className="text-sm font-semibold tracking-wide">{titulo}</p>
        <span className="flex-1 h-px bg-gradient-to-r from-white/15 to-transparent" />
        {extra}
      </div>
      {children}
    </div>
  );
}

/**
 * Tela Painel.
 *
 * Desktop (xl): painel grande (recorte, indicadores, série) + coluna com ranking e Analista, ambos à
 * esquerda; o lado direito fica livre para o mapa. Celular: painel, janela do mapa, ranking e chat
 * empilhados nessa ordem (via classes ``order-*``).
 */
export default function Painel({ filtro, setFiltro, mapa }) {
  const { dados: painel, carregando, erro } = useDados(() => api.painel(filtro), [JSON.stringify(filtro)]);
  const nSens = painel?.n_sensores;

  return (
    <div className="lg:h-full grid grid-cols-12 gap-3 sm:gap-4">
      <section className="pointer-events-auto order-1 col-span-12 lg:col-span-7 xl:col-span-5 vidro lg:min-h-0 flex flex-col lg:overflow-hidden animate-entrar">
        {/* topo do painel */}
        <div className="px-4 sm:px-5 pt-4 pb-3 border-b border-borda flex flex-wrap items-center gap-2 sm:gap-3"
             style={{ background: "linear-gradient(90deg, rgba(34,184,217,.10), transparent 60%)" }}>
          <div className="min-w-0">
            <p className="rotulo !text-[10px]">Análise ativa</p>
            <p className="text-lg font-bold truncate">{localDe(filtro)} · <span className="text-ciano">{rotuloMetrica(filtro.metrica)}</span></p>
          </div>
          <div className="ml-auto flex items-center gap-2 text-[11px]">
            <span className="pilula-ciano !h-7">{filtro.dias} dias</span>
            {nSens != null && <span className="pilula-neutra !h-7">{nSens} sensores</span>}
            {carregando && <span className="w-4 h-4 rounded-full border-2 border-ciano border-t-transparent animate-spin" />}
          </div>
        </div>

        <div className="flex-1 lg:min-h-0 lg:overflow-y-auto px-4 sm:px-5 py-4 space-y-6">
          <Divisao numero="1" titulo="Recorte" atraso=".05s">
            <Recorte filtro={filtro} setFiltro={setFiltro} ranking={painel?.ranking} nivel={painel?.nivel_ranking} mapa={mapa} />
          </Divisao>

          <Divisao numero="2" titulo="Indicadores" atraso=".12s"
                   extra={painel?.comparacao?.aviso && <span className="text-[10px] text-moderado">{painel.comparacao.aviso}</span>}>
            <Erro erro={erro} />
            <KPIs painel={painel} metrica={filtro.metrica} carregando={carregando} embutido />
          </Divisao>

          <Divisao numero="3" titulo="Série diária e previsão" atraso=".2s"
                   extra={<span className="text-[10px] text-suave flex items-center gap-1.5">
                     <span className="w-3 h-0.5" style={{ background: COR.ciano }} />obs.
                     <span className="w-3 border-t-2 border-dashed" style={{ borderColor: COR.violeta }} />prev.</span>}>
            <Graficos painel={painel} metrica={filtro.metrica} local={localDe(filtro)} carregando={carregando}
                      altura="h-56" embutido />
          </Divisao>
        </div>
      </section>

      {/* janela para o mapa: no celular entre os painéis, no desktop no centro */}
      <div className="order-2 lg:order-3 col-span-12 h-[42vh] lg:hidden xl:block xl:col-span-4 xl:h-auto relative">
        <p className="lg:hidden absolute bottom-2 left-1/2 -translate-x-1/2 text-[11px] text-white/70 px-2 py-0.5 rounded-md bg-black/50 backdrop-blur whitespace-nowrap">
          Use dois dedos para mover o mapa
        </p>
      </div>

      <div className="order-3 lg:order-2 col-span-12 lg:col-span-5 xl:col-span-3 flex flex-col gap-3 sm:gap-4 lg:min-h-0 pointer-events-auto">
        <Ranking ranking={painel?.ranking} nivel={painel?.nivel_ranking} dias={filtro.dias} metrica={filtro.metrica} carregando={carregando} />
        <ChatAgente altura="min-h-[420px] lg:min-h-[280px]" />
      </div>
    </div>
  );
}
