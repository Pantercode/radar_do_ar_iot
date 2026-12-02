"""Retry só para erro transitório (429/5xx/timeout), com backoff exponencial.

REGRAS_TOKENS.md §5.14 — no máximo 2 novas tentativas. Em 429 respeita o `retryDelay`
que a API do Gemini devolve (cota por minuto do plano grátis), com teto de 30 s.
"""
import random
import re
import time
from typing import Callable, TypeVar

T = TypeVar("T")
TRANSITORIOS = {429, 500, 502, 503, 504}
MAX_ESPERA_S = 30.0
_RETRY_DELAY = re.compile(r"retryDelay['\"]?\s*[:=]\s*['\"]?(\d+(?:\.\d+)?)s")


def _transitorio(erro: Exception) -> bool:
    codigo = getattr(erro, "code", None) or getattr(erro, "status_code", None)
    if isinstance(codigo, int):
        return codigo in TRANSITORIOS
    nome = type(erro).__name__.lower()
    return "timeout" in nome or "connect" in nome


def _espera(erro: Exception, tentativa: int, base_s: float) -> float:
    pedido = _RETRY_DELAY.search(str(erro))
    if pedido:
        return min(float(pedido.group(1)) + 0.5, MAX_ESPERA_S)
    return min(base_s * 2**tentativa + random.uniform(0, 0.5), MAX_ESPERA_S)


def com_retry(fn: Callable[[], T], tentativas_extras: int = 2, base_s: float = 2.0) -> T:
    for tentativa in range(tentativas_extras + 1):
        try:
            return fn()
        except Exception as erro:  # noqa: BLE001
            if tentativa == tentativas_extras or not _transitorio(erro):
                raise
            pedido = _RETRY_DELAY.search(str(erro))
            if pedido and float(pedido.group(1)) > MAX_ESPERA_S:
                raise  # cota diária: esperar não resolve — o llm.py troca de modelo
            time.sleep(_espera(erro, tentativa, base_s))
    raise RuntimeError("inalcançável")
