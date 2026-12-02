"""Verificador de números: cada número citado pelo agente precisa existir nos dados.

Roda localmente (zero tokens). Aceita arredondamento: "17,8" bate com 17.84,
"18" bate com 17.84, "12%" bate com -12.3 (variação).
"""
import re
from dataclasses import dataclass, field
from typing import Any

# Números que podem aparecer sem vir de ferramenta
PERMITIDOS = {
    15.0, 45.0,          # limites OMS 24 h (PM2.5, PM10)
    90.0, 95.0,          # níveis de confiança
    1.0, 2.0, 3.0,       # "1 dia", "2 bairros" — contagens triviais
}

_RUIDO = re.compile(
    r"PM\s?2[.,]5|PM\s?10|µg/m³|ug/m3|IC\s?9[05]%?|"
    r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b|"           # datas 27/11 ou 27/11/2026
    r"\b(?:19|20)\d{2}\b",                          # anos
    re.IGNORECASE,
)
_NUM = re.compile(r"(?<![\w])[-−]?\d+(?:[.,]\d+)?")


def _para_float(token: str) -> tuple[float, int]:
    token = token.replace("−", "-").replace(",", ".")
    casas = len(token.split(".")[1]) if "." in token else 0
    return float(token), casas


def numeros_do_texto(texto: str) -> list[tuple[str, float, int]]:
    limpo = _RUIDO.sub(" ", texto)
    return [(m.group(), *_para_float(m.group())) for m in _NUM.finditer(limpo)]


def numeros_da_evidencia(obj: Any, saida: set[float] | None = None) -> set[float]:
    saida = set() if saida is None else saida
    if isinstance(obj, bool):
        return saida
    if isinstance(obj, (int, float)):
        saida.add(abs(float(obj)))
    elif isinstance(obj, str):
        for _, v, _c in numeros_do_texto(obj):
            saida.add(abs(v))
    elif isinstance(obj, dict):
        for v in obj.values():
            numeros_da_evidencia(v, saida)
    elif isinstance(obj, (list, tuple, set)):
        for v in obj:
            numeros_da_evidencia(v, saida)
    return saida


@dataclass
class Verificacao:
    ok: bool
    sem_fonte: list[str] = field(default_factory=list)


def verificar(texto: str, evidencias: list[Any], pergunta: str = "") -> Verificacao:
    conhecidos = numeros_da_evidencia(evidencias) | numeros_da_evidencia(pergunta) | PERMITIDOS
    sem_fonte: list[str] = []
    for bruto, valor, casas in numeros_do_texto(texto):
        alvo = abs(valor)
        tol = 0.5 * 10 ** (-casas) + 1e-9
        if not any(abs(alvo - c) <= tol for c in conhecidos):
            sem_fonte.append(bruto)
    return Verificacao(ok=not sem_fonte, sem_fonte=sem_fonte)
