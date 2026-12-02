import { useState } from "react";
import { api } from "../api.js";
import { useDados } from "../hooks.js";
import { COR, rotuloMetrica } from "../cores.js";
import ChatAgente, { limparConversa } from "../components/ChatAgente.jsx";
import { Cartao, Chip, Icone } from "./comum.jsx";

const dataBR = (d) => new Date(`${d}T12:00:00`).toLocaleDateString("pt-BR", { month: "short", year: "numeric" });
const FONTES = { sensor_community: "comunitários", openaq: "oficiais", inmet: "INMET", esp32: "ESP32", demo: "demonstração" };

const COMO = [
  ["Usa só dados medidos", "nada de número inventado: tudo sai dos sensores"],
  ["Confere cada número", "antes de responder, confirma os valores nos dados"],
  ["Diz a confiança", "alta, média ou baixa, e por quê"],
  ["Fala a sua língua", "escolha Leigo, Gestor ou Técnico no topo do chat"],
  ["Diz quando não sabe", "sem dados suficientes, ele avisa em vez de chutar"],
];

// Tela do Analista: chat grande + o que interessa ao usuário (o que existe de dados e como ele responde).
// Nada de bastidores aqui (REGRAS_AGENTE.md §3).
export default function Analista() {
  const [chave, setChave] = useState(0);
  const { dados: cob } = useDados(() => api.cobertura(), []);

  return (
    <div className="pointer-events-auto lg:h-full grid grid-cols-12 gap-3 sm:gap-4">
      <div className="col-span-12 lg:col-span-7 xl:col-span-6 h-[72vh] lg:h-full flex flex-col min-h-0">
        <ChatAgente key={chave} altura="min-h-0 h-full" />
      </div>

      <div className="col-span-12 lg:col-span-5 xl:col-span-3 space-y-3 sm:space-y-4 lg:overflow-y-auto lg:pb-16">
        <Cartao titulo="Sobre os dados" cor="text-ciano bg-ciano/15" atraso=".1s"
                icone={<Icone d="M12 21s-7-6.2-7-11a7 7 0 1 1 14 0c0 4.8-7 11-7 11z" />}
                subtitulo="O que o Analista consegue responder hoje">
          {(cob?.cidades ?? []).map((c) => (
            <div key={c.cidade} className="mb-3">
              <p className="text-sm font-semibold">{c.cidade} <span className="text-suave font-normal">· {c.sensores} sensores</span></p>
              <div className="flex flex-wrap gap-1.5 mt-1.5">
                {(c.bairros ?? []).sort().map((b) => <Chip key={b} cor={COR.ciano}>{b}</Chip>)}
              </div>
              <p className="text-[11px] text-suave mt-1.5">
                Fontes: {(c.fontes ?? []).map((f) => FONTES[f] ?? f).join(", ")}
              </p>
            </div>
          ))}
          <ul className="space-y-1 text-xs">
            {(cob?.metricas ?? []).map((m) => (
              <li key={m.metrica} className="flex justify-between gap-2">
                <span>{rotuloMetrica(m.metrica)}</span>
                <span className="text-suave tabular">{dataBR(m.desde)} até {dataBR(m.ate)}</span>
              </li>
            ))}
          </ul>
          {!cob && <div className="esqueleto h-20" />}
        </Cartao>

        <Cartao titulo="Como o Analista responde" cor="text-violeta bg-violeta/15" atraso=".16s"
                icone={<Icone d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />}
                acoes={<button onClick={async () => { await limparConversa(); setChave((k) => k + 1); }}
                               className="text-xs text-suave hover:text-white">Nova conversa</button>}>
          <ul className="space-y-2">
            {COMO.map(([t, d], i) => (
              <li key={t} className="flex items-start gap-2 text-xs animate-entrar" style={{ animationDelay: `${0.2 + i * 0.05}s` }}>
                <span className="mt-1 w-1.5 h-1.5 rounded-full bg-violeta shrink-0 shadow-[0_0_8px_#8B5CF6]" />
                <span><span className="font-medium text-texto">{t}</span> <span className="text-suave">· {d}</span></span>
              </li>
            ))}
          </ul>
        </Cartao>
      </div>
    </div>
  );
}
