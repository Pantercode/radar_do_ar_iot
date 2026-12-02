import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";

// Chat com o Analista de dados. O usuário vê só a resposta (REGRAS_AGENTE.md §3).
const sessao = crypto.randomUUID?.() ?? String(Date.now());

function Digitando() {
  return (
    <div className="flex gap-1 px-3 py-3 rounded-2xl rounded-tl-sm bg-white/5 w-fit">
      {[0, 1, 2].map((i) => (
        <span key={i} className="w-1.5 h-1.5 rounded-full bg-ciano animate-digitando" style={{ animationDelay: `${i * 0.16}s` }} />
      ))}
    </div>
  );
}

// A conversa sobrevive à troca de tela (Painel ↔ Analista): fica fora do componente.
const memoria = { msgs: [], publico: "leigo" };

export function limparConversa() {
  memoria.msgs = [];
  return api.limparChat(sessao).catch(() => {});
}

export default function ChatAgente({ className = "", altura = "min-h-[280px]", onMensagem }) {
  const [msgs, setMsgsLocal] = useState(memoria.msgs);
  const [exemplos, setExemplos] = useState([]);
  const [texto, setTexto] = useState("");
  const [publico, setPublicoLocal] = useState(memoria.publico);
  const [carregando, setCarregando] = useState(false);
  const fim = useRef(null);

  const setMsgs = (fn) => setMsgsLocal((m) => { memoria.msgs = fn(m); return memoria.msgs; });
  const setPublico = (p) => { memoria.publico = p; setPublicoLocal(p); };

  useEffect(() => { api.exemplos().then(setExemplos).catch(() => {}); }, []);
  useEffect(() => { onMensagem?.(); }, [msgs.length]); // eslint-disable-line react-hooks/exhaustive-deps
  // rola só a caixa do chat (scrollIntoView arrastava a página inteira no celular)
  useEffect(() => {
    const caixa = fim.current?.parentElement;
    if (caixa && msgs.length) caixa.scrollTo({ top: caixa.scrollHeight, behavior: "smooth" });
  }, [msgs, carregando]);

  async function enviar(pergunta) {
    if (!pergunta.trim() || carregando) return;
    setMsgs((m) => [...m, { papel: "user", texto: pergunta }]);
    setTexto("");
    setCarregando(true);
    try {
      const r = await api.chat(pergunta, sessao, publico);
      setMsgs((m) => [...m, { papel: "agente", ...r }]);
    } catch {
      setMsgs((m) => [...m, { papel: "agente", resposta: "Não consegui responder agora. Tente de novo em instantes.", status: "indisponivel" }]);
    } finally {
      setCarregando(false);
    }
  }

  return (
    <div className={`vidro p-4 flex-1 ${altura} flex flex-col animate-entrar ${className}`} style={{ animationDelay: ".25s" }}>
      <div className="flex items-center justify-between">
        <p className="font-semibold flex items-center gap-2">
          <span className="relative w-6 h-6 rounded-md grid place-items-center bg-violeta/20 text-violeta">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M4 5h16v11H8l-4 4z" /></svg>
            <span className="absolute -top-0.5 -right-0.5 w-2 h-2 rounded-full bg-bom animate-pulso" />
          </span>
          Analista de dados
        </p>
        <div className="flex rounded-lg border border-borda bg-white/5 p-0.5">
          {[["leigo", "Leigo"], ["gestor", "Gestor"], ["tecnico", "Técnico"]].map(([v, r]) => (
            <button key={v} onClick={() => setPublico(v)}
                    className={`h-6 px-2.5 rounded-md text-[11px] transition ${publico === v ? "bg-violeta text-white" : "text-suave hover:text-texto"}`}>
              {r}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 min-h-0 overflow-y-auto mt-3 space-y-3 pr-1">
        {!msgs.length && (
          <div className="space-y-2">
            <p className="text-xs text-suave">Pergunte em português. As respostas usam os dados medidos pelos sensores.</p>
            <div className="flex flex-wrap gap-2">
              {exemplos.map((e, i) => (
                <button key={e} onClick={() => enviar(e)} style={{ animationDelay: `${0.3 + i * 0.06}s` }}
                        className="animate-entrar text-xs text-left border border-borda bg-white/5 rounded-xl px-3 py-2
                                   hover:border-ciano/50 hover:text-ciano hover:shadow-brilho transition">
                  {e}
                </button>
              ))}
            </div>
          </div>
        )}
        {msgs.map((m, i) => m.papel === "user" ? (
          <div key={i} className="flex justify-end animate-entrar">
            <p className="bg-gradient-to-br from-azul to-[#1d5bd6] text-white text-sm rounded-2xl rounded-tr-sm px-3.5 py-2 max-w-[85%] shadow-brilho-azul">
              {m.texto}
            </p>
          </div>
        ) : (
          <div key={i} className="max-w-[92%] animate-entrar">
            <p className={`text-sm rounded-2xl rounded-tl-sm px-3.5 py-2.5 whitespace-pre-line border
                           ${m.status === "indisponivel" ? "bg-critico/10 border-critico/30" : "bg-white/5 border-borda"}`}>
              {m.resposta}
            </p>
          </div>
        ))}
        {carregando && <Digitando />}
        <div ref={fim} />
      </div>

      <form className="flex gap-2 mt-3" onSubmit={(e) => { e.preventDefault(); enviar(texto); }}>
        <input value={texto} onChange={(e) => setTexto(e.target.value)} maxLength={500}
               placeholder="Pergunte sobre os dados…"
               className="flex-1 h-10 rounded-xl border border-borda bg-white/5 px-3.5 text-sm placeholder:text-suave
                          focus:outline-none focus:ring-2 focus:ring-ciano/40 focus:bg-white/10 transition" />
        <button disabled={carregando || !texto.trim()}
                className="h-10 w-10 grid place-items-center rounded-xl bg-ciano text-noite shadow-brilho
                           hover:scale-105 active:scale-95 transition disabled:opacity-40 disabled:hover:scale-100">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
        </button>
      </form>
    </div>
  );
}
