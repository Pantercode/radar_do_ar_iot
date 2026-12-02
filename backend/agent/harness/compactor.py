"""Compactador de resultados de ferramenta (REGRAS_TOKENS.md §3.7).

- floats com 1 casa
- listas longas reamostradas (mantém primeiro, último e pontos espaçados)
- nulos e vazios removidos
- datas encurtadas
- reduz até caber em `max_chars`
"""
import json
from datetime import date, datetime
from typing import Any

try:  # numpy é opcional aqui
    import numpy as _np
except ImportError:  # pragma: no cover
    _np = None


def _reamostrar(lista: list, n: int) -> list:
    if len(lista) <= n:
        return lista
    passo = (len(lista) - 1) / (n - 1)
    return [lista[round(i * passo)] for i in range(n)]


def _compactar(obj: Any, casas: int, max_itens: int) -> Any:
    if _np is not None and isinstance(obj, _np.generic):
        obj = obj.item()
    if isinstance(obj, bool) or obj is None:
        return obj
    if isinstance(obj, float):
        if obj != obj:  # NaN
            return None
        r = round(obj, casas)
        return int(r) if r == int(r) else r
    if isinstance(obj, datetime):
        return obj.strftime("%Y-%m-%dT%H:%M") if (obj.hour or obj.minute) else obj.strftime(
            "%Y-%m-%d")
    if isinstance(obj, date):
        return obj.isoformat()
    if isinstance(obj, dict):
        saida = {}
        for k, v in obj.items():
            v = _compactar(v, casas, max_itens)
            if v is None or v == "" or v == [] or v == {}:
                continue
            saida[k] = v
        return saida
    if isinstance(obj, (list, tuple)):
        return [_compactar(v, casas, max_itens) for v in _reamostrar(list(obj), max_itens)]
    if hasattr(obj, "model_dump"):
        return _compactar(obj.model_dump(), casas, max_itens)
    return obj


def para_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), default=str)


def compactar(obj: Any, casas: int = 1, max_itens: int = 24, max_chars: int = 1500) -> Any:
    resultado = _compactar(obj, casas, max_itens)
    while len(para_json(resultado)) > max_chars and max_itens > 4:
        max_itens //= 2
        resultado = _compactar(obj, casas, max_itens)
    if len(para_json(resultado)) > max_chars:
        resultado = {"aviso": "resultado truncado", "parcial": para_json(resultado)[:max_chars]}
    return resultado
