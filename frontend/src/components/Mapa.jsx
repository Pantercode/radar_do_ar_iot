import { useEffect, useRef } from "react";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { api, WS_URL } from "../api.js";
import { COR, COR_CLASSE, classePM25 } from "../cores.js";

// Mapa escuro em tela cheia, ao fundo, totalmente interativo (arrastar, zoom, girar com botão direito).
// Sensores com halo pulsante; quando a "área do mapa" está ativa, a caixa visível vira filtro.
const ESTILO = "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json";
/** Vista inicial: o estado de São Paulo inteiro (50 cidades monitoradas). */
export const VISTA_INICIAL = { center: [-48.2, -22.7], zoom: 6.4, pitch: 0, bearing: 0 };

function geojson(sensores) {
  return {
    type: "FeatureCollection",
    features: sensores.filter((s) => s.lat != null).map((s) => ({
      type: "Feature",
      geometry: { type: "Point", coordinates: [s.lon, s.lat] },
      properties: { id: s.sensor_id, bairro: s.bairro ?? "", fonte: s.fonte ?? "", valor: s.valor,
                    cor: COR_CLASSE[s.classe ?? classePM25(s.valor)] ?? COR.ciano },
    })),
  };
}

/**
 * Deslocamento (px) do centro do mapa para a área livre. No desktop (>= 1280 px) os painéis
 * cobrem a esquerda, então toda movimentação de câmera (vista inicial, voar até cidade/sensor)
 * usa ``offset`` para centralizar o alvo na metade direita. No celular não há deslocamento.
 * (``setPadding`` foi descartado: com margem grande ele quebrava o cálculo de tiles.)
 */
export const deslocamento = () => (window.innerWidth >= 1280 ? [Math.round(window.innerWidth * 0.3), 0] : [0, 0]);

export const limitesDe = (m) => {
  const b = m.getBounds();
  return { latMin: +b.getSouth().toFixed(4), latMax: +b.getNorth().toFixed(4),
           lonMin: +b.getWest().toFixed(4), lonMax: +b.getEast().toFixed(4) };
};

export default function Mapa({ onTotal, onPronto, onMover, onClicarSensor }) {
  const ref = useRef(null);
  const sensores = useRef(new Map());
  const mapa = useRef(null);
  // callbacks sempre atuais sem recriar o mapa
  const cb = useRef({});
  cb.current = { onTotal, onPronto, onMover, onClicarSensor };

  useEffect(() => {
    const m = new maplibregl.Map({
      container: ref.current, style: ESTILO, ...VISTA_INICIAL,
      attributionControl: { compact: true }, dragRotate: true, touchPitch: true,
      // celular: 1 dedo rola a página, 2 dedos movem o mapa
      cooperativeGestures: window.matchMedia("(pointer: coarse)").matches,
    });
    mapa.current = m;
    let raf;

    const desenhar = () => {
      const lista = [...sensores.current.values()];
      cb.current.onTotal?.(lista.length);
      m.getSource("sensores")?.setData(geojson(lista));
    };
    const carregar = () => api.sensores("pm25").then((lista) => {
      sensores.current = new Map(lista.map((s) => [s.sensor_id, s]));
      desenhar();
    }).catch(() => {});
    carregar();
    // Na Vercel não há WebSocket: além do WS (local), recarrega os sensores a cada 60 s.
    const intervalo = setInterval(carregar, 60000);

    m.on("load", () => {
      for (const l of m.getStyle().layers) {
        if (l.id.includes("water") && l.type === "fill") m.setPaintProperty(l.id, "fill-color", "#0E3A47");
        if (l.id.includes("park") && l.type === "fill") m.setPaintProperty(l.id, "fill-color", "#10302A");
        if (l.type === "line" && /road|highway|street/.test(l.id)) m.setPaintProperty(l.id, "line-color", "#1E3A44");
      }
      m.addSource("sensores", { type: "geojson", data: geojson([]) });
      m.addLayer({ id: "halo", type: "circle", source: "sensores", paint: {
        "circle-radius": 14, "circle-color": ["get", "cor"], "circle-opacity": 0.25, "circle-blur": 0.8 } });
      m.addLayer({ id: "ponto", type: "circle", source: "sensores", paint: {
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 9, 4, 14, 8], "circle-color": ["get", "cor"],
        "circle-stroke-color": "rgba(255,255,255,.85)", "circle-stroke-width": 1.2 } });

      const pulsar = (t) => {
        const f = (Math.sin(t / 450) + 1) / 2;
        if (m.getLayer("halo")) {
          m.setPaintProperty("halo", "circle-radius", 10 + f * 12);
          m.setPaintProperty("halo", "circle-opacity", 0.35 - f * 0.25);
        }
        raf = requestAnimationFrame(pulsar);
      };
      raf = requestAnimationFrame(pulsar);

      m.on("mouseenter", "ponto", () => (m.getCanvas().style.cursor = "pointer"));
      m.on("mouseleave", "ponto", () => (m.getCanvas().style.cursor = ""));
      m.on("click", "ponto", (e) => {
        const p = e.features[0].properties;
        const v = p.valor === "null" || p.valor == null ? "—" : Number(p.valor).toFixed(1);
        new maplibregl.Popup({ closeButton: false, offset: 10 }).setLngLat(e.lngLat)
          .setHTML(`<div style="font-weight:600">${p.bairro || p.id}</div>
                    <div style="font-family:JetBrains Mono;font-size:18px;color:${p.cor}">${v} <span style="font-size:11px;color:#8A93A3">µg/m³</span></div>
                    <div style="color:#8A93A3;font-size:11px">${p.fonte} · ${p.id}</div>`)
          .addTo(m);
        cb.current.onClicarSensor?.(p.id);
      });

      desenhar();
      m.easeTo({ ...VISTA_INICIAL, offset: deslocamento(), duration: 2500 });
      cb.current.onPronto?.(m);
    });

    m.on("moveend", () => cb.current.onMover?.(limitesDe(m)));

    let ws;
    try {
      ws = new WebSocket(WS_URL);
      ws.onmessage = (ev) => {
        for (const l of JSON.parse(ev.data).leituras ?? []) {
          const s = sensores.current.get(l.sensor_id) ?? { ...l };
          sensores.current.set(l.sensor_id, { ...s, valor: l.valor, classe: null });
        }
        desenhar();
      };
    } catch { /* sem WS: segue com a última carga */ }

    return () => { cancelAnimationFrame(raf); clearInterval(intervalo); ws?.close(); m.remove(); };
  }, []);

  // brilho/saturação extra: o dark-matter é muito escuro sob os painéis de vidro
  return <div ref={ref} className="fixed inset-0" style={{ filter: "brightness(1.6) contrast(1.05) saturate(1.3)" }} />;
}
