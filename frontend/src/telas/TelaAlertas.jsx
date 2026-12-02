import { useMemo, useState } from "react";
import { api } from "../api.js";
import { useDados } from "../hooks.js";
import { COR, fmt, rotuloMetrica } from "../cores.js";
import { Cartao, Chip, Coluna, Erro, Icone, Vazio } from "./comum.jsx";

const METODO = {
  limite_oms: { rotulo: "Acima do limite da OMS", cor: COR.critico, desc: "média de 24 h acima da diretriz" },
  zscore: { rotulo: "Pico incomum", cor: COR.azul, desc: "z-score robusto ≥ 3,5 no sensor" },
};
const quando = (iso) => new Date(iso).toLocaleString("pt-BR", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });

export default function TelaAlertas({ voarPara, setSensorSelecionado, irPara }) {
  const [horas, setHoras] = useState(24);
  const [metodo, setMetodo] = useState("todos");
  const an = useDados(() => api.anomalias(horas), [horas]);
  const sens = useDados(() => api.sensores("pm25"), []);
  const tg = useDados(() => api.telegram(), []);
  const [teste, setTeste] = useState(null);
  const testar = async () => {
    setTeste("enviando");
    try { setTeste((await api.telegramTeste()).enviado ? "ok" : "falhou"); } catch { setTeste("falhou"); }
  };
  const posicao = useMemo(() => new Map((sens.dados ?? []).map((s) => [s.sensor_id, s])), [sens.dados]);
  const lista = (an.dados ?? []).filter((a) => metodo === "todos" || a.metodo === metodo);
  const contagem = (m) => (an.dados ?? []).filter((a) => a.metodo === m).length;

  const ver = (a) => {
    const s = posicao.get(a.sensor_id);
    if (s?.lat != null) voarPara(s.lon, s.lat);
    setSensorSelecionado(a.sensor_id);
  };

  return (
    <Coluna>
      <div className="grid grid-cols-3 gap-2 sm:gap-4">
        {[["Total", an.dados?.length ?? 0, COR.ciano], ["Acima da OMS", contagem("limite_oms"), COR.critico],
          ["Picos incomuns", contagem("zscore"), COR.azul]].map(([r, v, cor], i) => (
          <Cartao key={r} atraso={`${i * 0.06}s`}>
            <p className="rotulo">{r}</p>
            <p className="font-mono text-2xl sm:text-3xl font-bold mt-1" style={{ color: cor, textShadow: `0 0 18px ${cor}66` }}>{v}</p>
          </Cartao>
        ))}
      </div>
      <Erro erro={an.erro} />

      <Cartao titulo="Eventos" subtitulo="Detectados automaticamente a cada 10 min; os alertas saem pelo Telegram"
              icone={<Icone><path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9" /><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" /></Icone>}
              cor="text-critico bg-critico/15" atraso=".15s"
              acoes={
                <div className="flex gap-2">
                  <select className="seletor" value={metodo} onChange={(e) => setMetodo(e.target.value)}>
                    <option value="todos">Todos os tipos</option>
                    <option value="limite_oms">Acima da OMS</option>
                    <option value="zscore">Picos incomuns</option>
                  </select>
                  <select className="seletor" value={horas} onChange={(e) => setHoras(Number(e.target.value))}>
                    <option value={6}>6 horas</option><option value={24}>24 horas</option>
                    <option value={72}>3 dias</option><option value={168}>7 dias</option><option value={720}>30 dias</option>
                  </select>
                </div>
              }>
        {an.carregando ? <div className="esqueleto h-40" /> : !lista.length ? <Vazio>Nenhum evento nesse período. Bom sinal.</Vazio> : (
          <ul className="space-y-2">
            {lista.map((a, i) => {
              const m = METODO[a.metodo] ?? { rotulo: a.metodo, cor: COR.suave, desc: "" };
              return (
                <li key={a.id} onClick={() => ver(a)} style={{ animationDelay: `${Math.min(i, 15) * 0.04}s` }}
                    className="group relative flex items-center gap-4 p-3 rounded-xl border border-borda bg-white/[.03] cursor-pointer
                               hover:bg-white/[.07] hover:border-white/15 transition animate-entrar overflow-hidden">
                  <span className="absolute left-0 top-0 bottom-0 w-1" style={{ background: m.cor, boxShadow: `0 0 12px ${m.cor}` }} />
                  <div className="w-12 h-12 shrink-0 rounded-xl grid place-items-center font-mono font-bold text-sm"
                       style={{ background: `${m.cor}22`, color: m.cor }}>
                    {fmt(a.valor, 0)}
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="font-medium">{a.bairro || a.sensor_id} <span className="text-suave font-normal">· {rotuloMetrica(a.metrica)}</span></p>
                    <p className="text-xs text-suave">{m.rotulo}: {fmt(a.valor)} µg/m³ ({m.desc}) · score {fmt(a.score, 1)}</p>
                  </div>
                  <div className="text-right shrink-0 space-y-1">
                    <p className="text-xs text-suave tabular">{quando(a.detectado_em)}</p>
                    {a.alerta_enviado ? <Chip cor={COR.bom}>Telegram enviado</Chip> : <Chip cor={COR.moderado}>na fila</Chip>}
                  </div>
                  <span className="text-suave group-hover:text-white group-hover:translate-x-0.5 transition">→</span>
                </li>
              );
            })}
          </ul>
        )}
      </Cartao>

      <Cartao titulo="Receber alertas no Telegram" atraso=".2s" cor="text-azul bg-azul/15"
              icone={<Icone d="M22 2 11 13M22 2l-7 20-4-9-9-4z" />}
              acoes={tg.dados && (tg.dados.alcancavel
                ? <Chip cor={COR.bom}>Bot ativo · {tg.dados.assinantes} assinante(s)</Chip>
                : <Chip cor={COR.moderado}>Temporariamente indisponível</Chip>)}>
        <ol className="text-sm text-suave space-y-1.5 list-decimal list-inside">
          <li>Abra <a href="https://t.me/Radariotbot" target="_blank" rel="noreferrer" className="text-ciano hover:underline">t.me/Radariotbot</a> no Telegram.</li>
          <li>Mande <code className="font-mono text-texto">/start</code> para assinar os alertas.</li>
          <li>Use <code className="font-mono text-texto">/agora</code> para ver o ar agora, ou pergunte em português.</li>
        </ol>
        <div className="mt-3 flex items-center gap-3">
          <button onClick={testar} disabled={teste === "enviando"}
                  className="h-8 px-3 rounded-lg bg-azul text-white text-xs font-semibold shadow-brilho-azul hover:brightness-110 disabled:opacity-50">
            {teste === "enviando" ? "Enviando…" : "Enviar alerta de teste"}
          </button>
          {teste === "ok" && <Chip cor={COR.bom}>Enviado aos assinantes</Chip>}
          {teste === "falhou" && <Chip cor={COR.moderado}>Não foi possível enviar agora</Chip>}
        </div>
        <p className="text-[11px] text-suave mt-3">
          Também dá para pedir ao <button onClick={() => irPara("analista")} className="text-violeta hover:underline">Analista</button>:
          "avise no Telegram se o ar da Mooca piorar".
        </p>
      </Cartao>
    </Coluna>
  );
}
