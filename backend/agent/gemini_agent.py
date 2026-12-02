"""Ponto de entrada do agente: monta o Harness com o Gemini e as ferramentas reais."""
from functools import lru_cache

from agent.harness import Harness, RespostaAgente
from agent.harness.budget import Orcamento
from agent.harness.cache import CacheRespostas
from agent.harness.llm import GeminiLLM
from agent.harness.memory import Memoria
from agent.prompts import SISTEMA
from agent.tools import FERRAMENTAS
from core.config import get_settings


@lru_cache
def orcamento() -> Orcamento:
    s = get_settings()
    return Orcamento(
        max_entrada=s.agente_max_tokens_entrada,
        max_saida=s.agente_max_tokens_saida,
        diario=s.agente_orcamento_diario_tokens,
        pasta=s.var_dir / "consumo",
    )


@lru_cache
def llm() -> GeminiLLM:
    s = get_settings()
    return GeminiLLM(s.gemini_api_key, s.gemini_modelos, s.gemini_thinking_level)


@lru_cache
def harness() -> Harness:
    s = get_settings()
    return Harness(
        llm=llm(),
        ferramentas=FERRAMENTAS,
        sistema=SISTEMA,
        orcamento=orcamento(),
        max_passos=s.agente_max_passos_ferramenta,
        cache=CacheRespostas(ttl_s=s.agente_cache_ttl_s),
        memoria=Memoria(turnos=s.agente_turnos_historico),
        pasta_traces=s.var_dir / "traces",
    )


def perguntar(pergunta: str, sessao_id: str = "padrao", publico: str = "leigo") -> RespostaAgente:
    return harness().perguntar(pergunta, sessao_id=sessao_id, publico=publico)


if __name__ == "__main__":  # python -m agent.gemini_agent "Hoje dá para correr?"
    import sys

    r = perguntar(" ".join(sys.argv[1:]) or "Como está o ar agora em São Paulo?")
    print(r.texto)
    print(r.interno()["tokens"], r.ferramentas, "cache" if r.cache else "")
