"""Narrador do relatório: uma chamada curta POR SEÇÃO, sem ferramentas.

Passa pelo mesmo orçamento e pelo mesmo verificador de números do chat.
"""
from agent.harness.budget import OrcamentoExcedido, estimar_tokens
from agent.harness.compactor import compactar, para_json
from agent.harness.guardrails import limpar_saida
from agent.harness.verifier import verificar
from agent.prompts import NARRADOR

MAX_SAIDA_SECAO = 250
FRASES = {"leigo": 3, "gestor": 3, "tecnico": 5}


def narrar(secao: str, resultado: dict, publico: str = "leigo") -> str:
    from agent.gemini_agent import llm, orcamento

    if not resultado or "erro" in resultado:
        return "Não há dados suficientes para esta seção no período escolhido."

    dados = compactar(resultado, max_chars=1200)
    sistema = NARRADOR.format(secao=secao, publico=publico, frases=FRASES.get(publico, 3))
    msgs = [{"papel": "user", "texto": para_json(dados)}]
    orc = orcamento()
    try:
        orc.checar_diario()
        orc.checar_entrada(estimar_tokens(sistema + msgs[0]["texto"]))
        r = llm().gerar(sistema=sistema, mensagens=msgs, ferramentas=[],
                        max_saida=MAX_SAIDA_SECAO)
        orc.registrar(r.uso)
    except OrcamentoExcedido:
        return "Texto não gerado: limite de uso do assistente atingido."

    texto = limpar_saida(r.texto or "")
    if not verificar(texto, [dados]).ok:
        return "Veja os números desta seção na tabela abaixo."  # nunca publica número sem fonte
    return texto
