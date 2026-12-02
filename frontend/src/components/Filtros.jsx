import { useEffect, useState } from "react";
import { api } from "../api.js";

/**
 * Filtros compactos em uma linha (telas Comparar, Previsão e Relatórios).
 * Cidade -> bairro: o seletor de bairro só aparece quando há uma cidade com bairros.
 */
export default function Filtros({ filtro, onChange }) {
  const [cidades, setCidades] = useState([]);
  const [bairros, setBairros] = useState([]);
  useEffect(() => { api.cidades().then(setCidades).catch(() => {}); }, []);
  // bairros só fazem sentido dentro de uma cidade
  useEffect(() => {
    if (!filtro.cidade) { setBairros([]); return; }
    api.bairros(filtro.cidade).then(setBairros).catch(() => setBairros([]));
  }, [filtro.cidade]);
  const set = (k) => (e) =>
    onChange({ ...filtro, [k]: k === "dias" || k === "horizonte" ? Number(e.target.value) : e.target.value });

  return (
    <div className="flex flex-wrap items-center gap-2">
      <select className="seletor" value={filtro.cidade}
              onChange={(e) => onChange({ ...filtro, cidade: e.target.value, bairro: "", area: null })}>
        <option value="">Estado de São Paulo</option>
        {cidades.map((c) => <option key={c.cidade}>{c.cidade}</option>)}
      </select>
      {bairros.length > 0 && (
        <select className="seletor" value={filtro.bairro} onChange={set("bairro")}>
          <option value="">Todos os bairros</option>
          {bairros.map((b) => <option key={b}>{b}</option>)}
        </select>
      )}
      <div className="flex rounded-lg border border-borda bg-white/5 p-0.5 backdrop-blur-md">
        {[["pm25", "PM2.5"], ["pm10", "PM10"], ["temperatura", "Temp."], ["umidade", "Umid."]].map(([v, r]) => (
          <button key={v} onClick={() => onChange({ ...filtro, metrica: v })}
                  className={`h-7 px-3 rounded-md text-xs transition-all duration-300
                    ${filtro.metrica === v ? "bg-ciano text-noite font-semibold shadow-brilho" : "text-suave hover:text-texto"}`}>
            {r}
          </button>
        ))}
      </div>
      <select className="seletor" value={filtro.dias} onChange={set("dias")}>
        <option value={7}>Últimos 7 dias</option>
        <option value={30}>Últimos 30 dias</option>
        <option value={90}>Últimos 90 dias</option>
        <option value={365}>Último ano</option>
      </select>
      <select className="seletor" value={filtro.horizonte} onChange={set("horizonte")}>
        <option value={1}>Previsão 24 h</option>
        <option value={7}>Previsão 7 dias</option>
        <option value={14}>Previsão 14 dias</option>
        <option value={30}>Previsão 30 dias</option>
      </select>
    </div>
  );
}
