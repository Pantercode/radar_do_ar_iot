"""Harness do agente: tudo que envolve o Gemini para torná-lo barato, previsível e auditável.

Camadas (na ordem em que uma pergunta passa por elas):

    guardrails  → recusa entrada inválida/fora do tema sem gastar token
    cache       → resposta repetida sai de graça
    budget      → orçamento por chamada e por dia (REGRAS_TOKENS.md)
    router      → só as declarações de ferramenta necessárias
    memory      → histórico curto (3 turnos)
    llm         → adaptador do Gemini (trocável por um falso nos testes)
    compactor   → resultado de ferramenta enxuto antes de voltar ao modelo
    verifier    → todo número da resposta precisa existir nos dados
    tracer      → JSONL com tokens, ferramentas e latência de cada passo
    runner      → orquestra o loop de function calling com limite de passos
"""
from agent.harness.runner import Harness
from agent.harness.tipos import RespostaAgente, Uso

__all__ = ["Harness", "RespostaAgente", "Uso"]
