"""Estatística com rigor (camada 1): o Gemini só recebe o ResultadoEstatistico.

Implementações próprias e leves (numpy/scipy-free) para não depender de pacotes pesados
no caminho do chat. Versões completas (STL, GAM) ficam no extra `analise`.
"""
import math
from typing import Literal

import numpy as np
from pydantic import BaseModel

Confianca = Literal["alta", "media", "baixa"]


class ResultadoEstatistico(BaseModel):
    analise: str
    estimativa: float | None
    unidade: str
    ic95: tuple[float, float] | None = None
    teste: str | None = None
    p_valor: float | None = None
    n: int = 0
    premissas: list[str] = []
    confianca: Confianca = "baixa"
    motivo_confianca: str = ""


def _phi(z: float) -> float:
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def mann_kendall(x: np.ndarray) -> tuple[float, float]:
    """Mann-Kendall com correção de variância para autocorrelação lag-1 (Yue & Wang 2004)."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n < 4:
        return 0.0, 1.0
    s = sum(np.sign(x[j] - x[i]) for i in range(n - 1) for j in range(i + 1, n))
    var_s = n * (n - 1) * (2 * n + 5) / 18
    # autocorrelação dos RESÍDUOS sem tendência (senão a própria tendência infla r1)
    residuo = x - sen_slope(x) * np.arange(n)
    r1 = np.corrcoef(residuo[:-1], residuo[1:])[0, 1]
    if np.isfinite(r1) and r1 > 0:
        n_ef = n * (1 - r1) / (1 + r1)  # tamanho efetivo
        var_s *= n / max(n_ef, 1)
    z = (s - np.sign(s)) / math.sqrt(var_s) if s != 0 else 0.0
    p = 2 * (1 - _phi(abs(z)))
    tau = s / (0.5 * n * (n - 1))
    return float(tau), float(p)


def sen_slope(x: np.ndarray) -> float:
    x = np.asarray(x, dtype=float)
    n = len(x)
    inclin = [(x[j] - x[i]) / (j - i) for i in range(n - 1) for j in range(i + 1, n)]
    return float(np.median(inclin)) if inclin else 0.0


def bootstrap_bloco_diferenca(a: np.ndarray, b: np.ndarray, bloco: int = 3,
                              reps: int = 2000, seed: int = 42) -> tuple[float, float]:
    """IC 95% da diferença de médias (a − b) com block bootstrap (respeita autocorrelação)."""
    rng = np.random.default_rng(seed)

    def reamostra(x: np.ndarray) -> np.ndarray:
        n = len(x)
        k = math.ceil(n / bloco)
        inicios = rng.integers(0, max(n - bloco + 1, 1), size=k)
        return np.concatenate([x[i:i + bloco] for i in inicios])[:n]

    difs = [reamostra(a).mean() - reamostra(b).mean() for _ in range(reps)]
    return float(np.percentile(difs, 2.5)), float(np.percentile(difs, 97.5))


def confianca(n_dias: int, n_sensores: int, ic: tuple[float, float] | None) -> tuple[Confianca, str]:
    cruza_zero = ic is not None and ic[0] < 0 < ic[1]
    if n_dias >= 21 and n_sensores >= 3 and not cruza_zero:
        return "alta", f"{n_sensores} sensores e {n_dias} dias de dados"
    if n_dias >= 7 and n_sensores >= 1 and not cruza_zero:
        return "media", f"{n_sensores} sensor(es) e {n_dias} dias de dados"
    motivo = "a diferença pode ser zero" if cruza_zero else f"só {n_dias} dias de dados"
    return "baixa", motivo
