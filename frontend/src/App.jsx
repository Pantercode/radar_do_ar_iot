import { useCallback, useEffect, useState } from "react";
import Sidebar from "./components/Sidebar.jsx";
import NavInferior from "./components/NavInferior.jsx";
import TopBar from "./components/TopBar.jsx";
import Mapa, { deslocamento } from "./components/Mapa.jsx";
import MapaControles from "./components/MapaControles.jsx";
import Alertas from "./components/Alertas.jsx";
import Painel from "./telas/Painel.jsx";
import Comparar from "./telas/Comparar.jsx";
import Previsao from "./telas/Previsao.jsx";
import Sensores from "./telas/Sensores.jsx";
import TelaAlertas from "./telas/TelaAlertas.jsx";
import Relatorios from "./telas/Relatorios.jsx";
import Analista from "./telas/Analista.jsx";

const TELAS = { painel: Painel, comparar: Comparar, previsao: Previsao, sensores: Sensores,
                alertas: TelaAlertas, relatorios: Relatorios, analista: Analista };
const telaDoHash = () => (location.hash.slice(1) in TELAS ? location.hash.slice(1) : "painel");

// O mapa ocupa a tela inteira ao fundo e é arrastável. Toda camada por cima usa
// pointer-events-none; só os painéis de vidro capturam o mouse.
export default function App() {
  const [tela, setTela] = useState(telaDoHash);
  const [mapa, setMapa] = useState(null);
  const [totalSensores, setTotalSensores] = useState(0);
  const [sensorSelecionado, setSensorSelecionado] = useState(null);
  const [filtro, setFiltro] = useState({ metrica: "pm25", dias: 30, cidade: "", bairro: "", horizonte: 7, area: null });

  useEffect(() => {
    const onHash = () => setTela(telaDoHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  const irPara = (t) => { location.hash = t; setTela(t); };

  // área do mapa: quando ligada, acompanha cada arrastar/zoom
  const onMover = useCallback((limites) => {
    setFiltro((f) => (f.area ? { ...f, area: limites } : f));
  }, []);
  const voarPara = useCallback((lon, lat, zoom = 14) => {
    mapa?.flyTo({ center: [lon, lat], zoom, pitch: 45, offset: deslocamento(), duration: 1600 });
  }, [mapa]);

  const Tela = TELAS[tela];
  const telaCheia = tela === "painel";

  return (
    // Celular/tablet: a página rola e o mapa fica fixo ao fundo. Desktop (lg+): tela cheia, sem rolagem.
    <div className="relative min-h-full lg:h-full w-full lg:overflow-hidden bg-noite">
      <Mapa onTotal={setTotalSensores} onPronto={setMapa} onMover={onMover}
            onClicarSensor={(id) => { setSensorSelecionado(id); }} />
      <div className="pointer-events-none fixed inset-0"
           style={{ background: "radial-gradient(ellipse at 50% 50%, transparent 45%, rgba(7,9,13,.7) 100%)" }} />

      <div className="pointer-events-none relative z-10 flex min-h-full lg:h-full">
        <div className="pointer-events-auto h-full hidden lg:block">
          <Sidebar ativo={tela} onChange={irPara} />
        </div>

        <div className="flex-1 flex flex-col min-w-0 p-2.5 sm:p-4 gap-3 sm:gap-4 pb-24 lg:pb-4">
          <div className="pointer-events-auto sticky top-2 z-20 lg:static">
            <TopBar filtro={filtro} totalSensores={totalSensores} tela={tela} onIrPara={irPara} />
          </div>

          <div className="relative flex-1 lg:min-h-0">
            <Tela key={tela} filtro={filtro} setFiltro={setFiltro} mapa={mapa} voarPara={voarPara}
                  sensorSelecionado={sensorSelecionado} setSensorSelecionado={setSensorSelecionado}
                  irPara={irPara} />

            {/* Controles do mapa: sempre no canto inferior direito, sobre a área livre do mapa */}
            <MapaControles mapa={mapa} area={filtro.area}
                           onArea={(area) => setFiltro((f) => ({ ...f, area }))}
                           className={telaCheia
                             ? "absolute bottom-2 right-2 hidden xl:flex"
                             : "absolute bottom-2 right-2 hidden lg:flex"} />
          </div>
        </div>
      </div>

      <Alertas onVer={() => irPara("alertas")} tela={tela} />
      <NavInferior ativo={tela} onChange={irPara} />
    </div>
  );
}
