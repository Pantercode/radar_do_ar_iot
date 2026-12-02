"""Normalização: fuso UTC, faixas físicas e descarte de leituras impossíveis."""
from datetime import timezone

from core.models import Leitura

# Faixas fisicamente plausíveis — fora disso a leitura é descartada
FAIXAS: dict[str, tuple[float, float]] = {
    "pm25": (0, 1000),
    "pm10": (0, 2000),
    "temperatura": (-20, 55),
    "umidade": (0, 100),
    "chuva": (0, 300),
    "vento": (0, 75),
}


def valida(leitura: Leitura) -> bool:
    lo, hi = FAIXAS.get(leitura.metrica, (float("-inf"), float("inf")))
    return lo <= leitura.valor <= hi


def para_utc(leitura: Leitura) -> Leitura:
    dt = leitura.medido_em
    dt = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    return leitura.model_copy(update={"medido_em": dt})


def normalizar(leituras: list[Leitura]) -> list[Leitura]:
    vistos: set[tuple] = set()
    saida: list[Leitura] = []
    for le in map(para_utc, leituras):
        chave = (le.sensor_id, le.metrica, le.medido_em)
        if chave in vistos or not valida(le):
            continue
        vistos.add(chave)
        saida.append(le)
    return saida
