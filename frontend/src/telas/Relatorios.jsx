import { useState } from "react";
import { API, api, paraFiltroApi } from "../api.js";
import { useDados } from "../hooks.js";
import { COR, rotuloMetrica } from "../cores.js";
import Filtros from "../components/Filtros.jsx";
import { gerarEBaixar } from "../components/BotaoRelatorio.jsx";
import { Cartao, Chip, Coluna, Icone, Vazio, localDe } from "./comum.jsx";

// Modelo padrão Radar do Ar v1.0: sempre as mesmas seções, na mesma ordem (igual ao backend)
const MODELO = [
  ["Capa", "Em uma frase, 5 indicadores, controle do documento, sumário, achados e o que fazer"],
  ["01 · Visão geral", "Série completa, faixas de qualidade, histograma e calendário"],
  ["02 · Quando o ar piora", "Hora do dia, hora × dia da semana, dia da semana, semanas críticas"],
  ["03 · Comparação", "Período atual × anterior, caixas e IC 95%"],
  ["04 · Bairros", "Ranking, distribuição e evolução de cada bairro"],
  ["05 · Tendência", "Mann-Kendall, Sen e decomposição STL"],
  ["06 · Clima", "Temperatura, umidade, chuva e matriz de correlação"],
  ["07 · Previsão", "Horizonte com faixa de 90%, backtest e erros"],
  ["08 · Anomalias", "Linha do tempo e tabela de eventos"],
  ["Anexo técnico", "Métodos, premissas, glossário e fontes"],
];
const codigo = (r) => `RDA-${new Date(r.criado_em).toISOString().slice(0, 10).replaceAll("-", "")}-${String(r.id).replaceAll("-", "").slice(0, 6).toUpperCase()}`;
const PUBLICOS = [["leigo", "Leigo", "linguagem do dia a dia"], ["gestor", "Gestor", "impacto e decisão"],
                  ["tecnico", "Técnico", "testes, IC e erros"]];
const STATUS = { pronto: COR.bom, pendente: COR.moderado, erro: COR.critico };

export default function Relatorios({ filtro, setFiltro }) {
  const [publico, setPublico] = useState("leigo");
  const [estado, setEstado] = useState({ fase: "parado" });
  const [recarregar, setRecarregar] = useState(0);
  const lista = useDados(() => api.relatorios(), [recarregar]);

  async function gerar() {
    setEstado({ fase: "gerando" });
    try {
      await gerarEBaixar(paraFiltroApi(filtro, { publico }), null, () => setRecarregar((n) => n + 1));
      setEstado({ fase: "pronto" });
    } catch (e) {
      setEstado({ fase: "erro", msg: e.message });
    }
    setRecarregar((n) => n + 1);
  }

  return (
    <Coluna>
      <div className="animate-entrar"><Filtros filtro={filtro} onChange={setFiltro} /></div>

      <Cartao titulo="Montar relatório PDF" subtitulo={`${localDe(filtro)} · ${rotuloMetrica(filtro.metrica)} · ${filtro.dias} dias`}
              icone={<Icone><path d="M6 3h9l4 4v14H6z" /><path d="M15 3v4h4M9 13h6M9 17h4" /></Icone>}>
        <div className="flex items-center gap-2 mb-2">
          <p className="rotulo">Modelo padrão Radar do Ar v1.0</p>
          <Chip cor={COR.ciano}>10 páginas</Chip><Chip cor={COR.violeta}>19 gráficos</Chip>
        </div>
        <ol className="grid sm:grid-cols-2 gap-1.5">
          {MODELO.map(([tit, desc], i) => (
            <li key={tit} style={{ animationDelay: `${i * 0.03}s` }}
                className="flex items-start gap-2.5 p-2.5 rounded-xl border border-borda bg-white/[.03] animate-entrar">
              <span className="w-6 h-6 shrink-0 rounded-md grid place-items-center text-[10px] font-bold font-mono bg-ciano/15 text-ciano">
                {i === 0 ? "C" : i === 9 ? "A" : String(i).padStart(2, "0")}
              </span>
              <span><span className="text-sm font-medium block">{tit}</span><span className="text-[11px] text-suave">{desc}</span></span>
            </li>
          ))}
        </ol>
        <p className="text-[11px] text-suave mt-2">Todo relatório segue o mesmo modelo; gráfico sem dados aparece como caixa tracejada.</p>

        <p className="rotulo mt-4 mb-2">Público</p>
        <div className="flex flex-wrap gap-2">
          {PUBLICOS.map(([id, rot, desc]) => (
            <button key={id} onClick={() => setPublico(id)}
                    className={`px-3 py-2 rounded-xl border text-left transition
                      ${publico === id ? "bg-violeta/20 border-violeta text-white" : "border-borda text-suave hover:text-texto"}`}>
              <span className="text-sm font-medium block">{rot}</span><span className="text-[11px]">{desc}</span>
            </button>
          ))}
        </div>

        <div className="mt-5 flex items-center gap-3">
          <button onClick={gerar} disabled={estado.fase === "gerando"}
                  className="relative overflow-hidden h-10 px-5 rounded-xl bg-azul text-white font-semibold text-sm shadow-brilho-azul
                             hover:brightness-110 active:scale-95 transition disabled:opacity-50">
            {estado.fase === "gerando" && <span className="absolute inset-0 animate-brilhar"
              style={{ background: "linear-gradient(90deg, transparent, rgba(255,255,255,.35), transparent)", backgroundSize: "200% 100%" }} />}
            {estado.fase === "gerando" ? "Gerando PDF…" : "Gerar e baixar PDF"}
          </button>
          {estado.fase === "pronto" && <Chip cor={COR.bom}>Pronto! O download abriu numa nova aba.</Chip>}
          {estado.fase === "erro" && <Chip cor={COR.critico}>Falhou: {estado.msg}</Chip>}
        </div>
        <p className="text-[11px] text-suave mt-3">
          Números, tabelas e os 19 gráficos vêm direto dos dados medidos; o texto-resumo da capa é escrito pelo Analista.
        </p>
      </Cartao>

      <Cartao titulo="Relatórios gerados" atraso=".1s" cor="text-moderado bg-moderado/15"
              icone={<Icone d="M4 4h16v16H4zM4 9h16M9 4v16" />}
              acoes={<button onClick={() => setRecarregar((n) => n + 1)} className="text-xs text-suave hover:text-white">Atualizar</button>}>
        {lista.carregando && !lista.dados ? <div className="esqueleto h-24" /> : !lista.dados?.length ? <Vazio>Nenhum relatório ainda.</Vazio> : (
          <ul className="divide-y divide-white/5">
            {lista.dados.map((r) => {
              const f = typeof r.filtro === "string" ? JSON.parse(r.filtro) : r.filtro;
              return (
                <li key={r.id} className="flex items-center gap-3 py-2.5">
                  <span className="w-9 h-9 rounded-lg grid place-items-center bg-white/5 text-suave"><Icone d="M6 3h9l4 4v14H6z" /></span>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm"><span className="font-mono text-ciano text-xs mr-2">{codigo(r)}</span>{rotuloMetrica(f.metrica)} · {f.bairro || (f.lat_min != null ? "área do mapa" : "cidade toda")} · {f.dias} dias</p>
                    <p className="text-[11px] text-suave">{new Date(r.criado_em).toLocaleString("pt-BR")} · público {f.publico}</p>
                  </div>
                  <Chip cor={STATUS[r.status] ?? COR.suave}>{r.status}</Chip>
                  {r.status === "pronto" && (
                    <a href={`${API}/relatorios/${r.id}/pdf`} target="_blank" rel="noreferrer"
                       className="h-8 px-3 grid place-items-center rounded-lg bg-ciano text-noite text-xs font-semibold hover:brightness-110 transition">
                      Baixar
                    </a>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </Cartao>
    </Coluna>
  );
}
