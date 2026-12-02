"""Runner: o loop do agente com todas as camadas do harness.

    pergunta
      │ guardrails.validar_pergunta ──► Recusa (0 tokens)
      │ cache.obter ──────────────────► hit (0 tokens)
      │ budget.checar_diario ─────────► orçamento esgotado (0 tokens)
      │ router.selecionar → ferramentas mínimas
      ▼
    ┌─ loop (≤ max_passos) ──────────────────────────────────────┐
    │ budget.checar_entrada(estimativa)                          │
    │ llm.gerar ──► chamadas de função?                          │
    │      sim: guardrails.validar_args → executar → compactar   │
    │      não: texto final                                      │
    │ último passo: ferramentas desligadas (força resposta)      │
    └────────────────────────────────────────────────────────────┘
      │ verifier.verificar ──► falhou? 1 chamada curta de correção
      │ guardrails.limpar_saida
      │ memory.adicionar · cache.guardar · tracer.salvar
      ▼
    RespostaAgente
"""
import time
from pathlib import Path

from agent.harness import guardrails, router
from agent.harness.budget import Orcamento, OrcamentoExcedido, estimar_tokens
from agent.harness.cache import CacheRespostas
from agent.harness.compactor import compactar, para_json
from agent.harness.llm import LLM
from agent.harness.memory import Memoria
from agent.harness.tipos import Ferramenta, RespostaAgente, Uso
from agent.harness.tracer import Trace
from agent.harness.verifier import verificar

MSG_ORCAMENTO = ("O limite de uso do assistente foi atingido agora. Os dados continuam "
                 "no painel; tente de novo mais tarde.")
MSG_ERRO = "Não consegui consultar os dados agora. Tente de novo em instantes."
MSG_SEM_TEXTO = "Não encontrei dados suficientes para responder com segurança."
AVISO_NAO_VERIFICADO = "\n\n(Atenção: alguns números desta resposta não foram confirmados no banco.)"
PROMPT_CORRECAO = ("Corrija: os números {nums} não aparecem nos resultados das ferramentas. "
                   "Reescreva usando só números dos resultados. Mesmo formato, mesmo tamanho.")


class Harness:
    def __init__(
        self,
        llm: LLM,
        ferramentas: list[Ferramenta],
        sistema: str | dict[str, str],
        orcamento: Orcamento,
        max_passos: int = 4,
        cache: CacheRespostas | None = None,
        memoria: Memoria | None = None,
        pasta_traces: Path | None = None,
    ):
        self.llm = llm
        self.registro = {f.nome: f for f in ferramentas}
        self.sistema = sistema
        self.orcamento = orcamento
        self.max_passos = max_passos
        self.cache = cache or CacheRespostas()
        self.memoria = memoria or Memoria()
        self.pasta_traces = pasta_traces

    # ------------------------------------------------------------------ util
    def _sistema(self, publico: str) -> str:
        if isinstance(self.sistema, dict):
            return self.sistema.get(publico) or next(iter(self.sistema.values()))
        return self.sistema

    @staticmethod
    def _texto_msg(m: dict) -> str:
        if m.get("texto"):
            return m["texto"]
        if m.get("respostas"):
            return para_json(m["respostas"])
        return "x" * 200  # chamada de função do modelo: estimativa conservadora

    def _estimar(self, sistema: str, msgs: list[dict], ferramentas: list[Ferramenta]) -> int:
        texto = sistema + "".join(self._texto_msg(m) for m in msgs) + "".join(
            para_json(f.schema()) + f.nome + f.descricao for f in ferramentas)
        return estimar_tokens(texto)

    def _executar_ferramenta(self, nome: str, args: dict, trace: Trace) -> object:
        ferramenta = self.registro.get(nome)
        inicio = time.perf_counter()
        if not ferramenta:
            trace.evento("ferramenta_desconhecida", nome=nome)
            return {"erro": f"ferramenta '{nome}' não existe"}
        try:
            args_ok = guardrails.validar_args(ferramenta, args)
            resultado = compactar(ferramenta.funcao(**args_ok))
            trace.evento("ferramenta", nome=nome, args=args_ok,
                         ms=round((time.perf_counter() - inicio) * 1000),
                         chars=len(para_json(resultado)))
            return resultado
        except Exception as erro:  # noqa: BLE001 — erro vira dado para o modelo
            trace.evento("ferramenta_erro", nome=nome, erro=str(erro)[:200])
            return {"erro": str(erro)[:200]}

    # ------------------------------------------------------------- principal
    def perguntar(self, pergunta: str, sessao_id: str = "padrao",
                  publico: str = "leigo") -> RespostaAgente:
        trace = Trace(self.pasta_traces, sessao=sessao_id, publico=publico)
        uso = Uso()
        usadas: list[str] = []

        def finalizar(resp: RespostaAgente, guardar: bool = False) -> RespostaAgente:
            resp.trace_id, resp.uso, resp.ferramentas = trace.id, uso, usadas
            if uso.chamadas:
                self.orcamento.registrar(uso)
            if guardar:
                self.memoria.adicionar(sessao_id, pergunta, resp.texto)
                tem_efeito = any(self.registro[n].efeito_colateral
                                 for n in usadas if n in self.registro)
                if resp.verificado and not tem_efeito:
                    self.cache.guardar(self.cache.chave(pergunta, publico), resp)
            trace.salvar(pergunta=pergunta, motivo=resp.motivo, cache=resp.cache,
                         verificado=resp.verificado, ferramentas=usadas,
                         tokens={"entrada": uso.entrada, "saida": uso.saida,
                                 "raciocinio": uso.raciocinio, "total": uso.total,
                                 "chamadas": uso.chamadas})
            return resp

        # 1. guardrail de entrada
        try:
            pergunta = guardrails.validar_pergunta(pergunta)
        except guardrails.Recusa as r:
            trace.evento("recusa", motivo=str(r))
            return finalizar(RespostaAgente(texto=str(r), motivo="recusa"))

        # 2. cache
        hit = self.cache.obter(self.cache.chave(pergunta, publico))
        if hit:
            self.orcamento.registrar(cache_hit=True)
            trace.evento("cache_hit")
            usadas.extend(hit.ferramentas)
            return finalizar(RespostaAgente(texto=hit.texto, verificado=hit.verificado,
                                            motivo=hit.motivo, cache=True))

        # 3. orçamento diário
        try:
            self.orcamento.checar_diario()
        except OrcamentoExcedido as e:
            trace.evento("orcamento", detalhe=str(e))
            return finalizar(RespostaAgente(texto=MSG_ORCAMENTO, motivo="orcamento"))

        # 4. roteamento + contexto mínimo
        sistema = self._sistema(publico)
        nomes = router.selecionar(pergunta, list(self.registro))
        ferramentas = [self.registro[n] for n in nomes]
        nivel = router.nivel_modelo(pergunta, nomes, publico)  # escolha autônoma e silenciosa
        trace.evento("roteador", ferramentas=nomes, nivel=nivel,
                     no_dominio=guardrails.no_dominio(pergunta))
        msgs = self.memoria.historico(sessao_id) + [{"papel": "user", "texto": pergunta}]
        if self._estimar(sistema, msgs, ferramentas) > self.orcamento.max_entrada:
            msgs = msgs[-1:]  # histórico sai primeiro
            trace.evento("historico_podado")

        # 5. loop de function calling
        evidencias: list = []
        texto: str | None = None
        motivo: str | None = None
        try:
            for passo in range(self.max_passos + 1):
                ultimo = passo == self.max_passos
                ativas = [] if ultimo else ferramentas
                self.orcamento.checar_entrada(self._estimar(sistema, msgs, ativas))
                r = self.llm.gerar(sistema=sistema, mensagens=msgs, ferramentas=ativas,
                                   max_saida=self.orcamento.max_saida, nivel=nivel)
                uso.somar(r.uso)
                trace.evento("llm", passo=passo, entrada=r.uso.entrada, saida=r.uso.saida,
                             raciocinio=r.uso.raciocinio, chamadas=[c.nome for c in r.chamadas],
                             fim=r.motivo_fim)
                if r.chamadas and not ultimo:
                    msgs.append({"papel": "modelo", "bruto": r.bruto, "texto": ""})
                    respostas = []
                    for c in r.chamadas:
                        resultado = self._executar_ferramenta(c.nome, c.args, trace)
                        usadas.append(c.nome)
                        evidencias.append({"args": c.args, "r": resultado})
                        respostas.append((c.nome, resultado))
                    msgs.append({"papel": "ferramenta", "respostas": respostas})
                    continue
                texto = r.texto
                if ultimo and r.chamadas:
                    motivo = "limite_passos"
                break
        except OrcamentoExcedido as e:
            trace.evento("orcamento", detalhe=str(e))
            return finalizar(RespostaAgente(texto=MSG_ORCAMENTO, motivo="orcamento"))
        except Exception as e:  # noqa: BLE001
            trace.evento("erro", detalhe=str(e)[:300])
            return finalizar(RespostaAgente(texto=MSG_ERRO, motivo="erro"))

        if not texto:
            return finalizar(RespostaAgente(texto=MSG_SEM_TEXTO, motivo=motivo or "sem_texto"))

        # 6. verificador de números (local) + 1 correção no máximo
        v = verificar(texto, evidencias, pergunta)
        trace.evento("verificacao", ok=v.ok, sem_fonte=v.sem_fonte)
        if not v.ok:
            try:
                msgs_corr = msgs + [{"papel": "modelo", "texto": texto},
                                    {"papel": "user",
                                     "texto": PROMPT_CORRECAO.format(nums=", ".join(v.sem_fonte))}]
                r = self.llm.gerar(sistema=sistema, mensagens=msgs_corr, ferramentas=[],
                                   max_saida=self.orcamento.max_saida, nivel=nivel)
                uso.somar(r.uso)
                if r.texto:
                    texto = r.texto
                    v = verificar(texto, evidencias, pergunta)
                trace.evento("correcao", ok=v.ok, sem_fonte=v.sem_fonte)
            except Exception as e:  # noqa: BLE001
                trace.evento("correcao_erro", detalhe=str(e)[:200])

        texto = guardrails.limpar_saida(texto)
        if not v.ok:
            texto += AVISO_NAO_VERIFICADO
        return finalizar(
            RespostaAgente(texto=texto, verificado=v.ok, motivo=motivo, evidencias=evidencias),
            guardar=True,
        )
