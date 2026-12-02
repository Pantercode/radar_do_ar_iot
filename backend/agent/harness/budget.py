"""Orçamento de tokens: por chamada (estimado antes) e por dia (medido depois).

REGRAS_TOKENS.md §1 — estourou, para. Sem "só mais uma tentativa".
"""
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

from agent.harness.tipos import Uso


class OrcamentoExcedido(Exception):
    pass


def estimar_tokens(texto: str) -> int:
    """Estimativa local e grátis (~4 caracteres por token em português)."""
    return max(1, len(texto) // 4)


class Orcamento:
    def __init__(self, max_entrada: int, max_saida: int, diario: int, pasta: Path | None):
        self.max_entrada = max_entrada
        self.max_saida = max_saida
        self.diario = diario
        self.pasta = pasta
        self._lock = threading.Lock()
        self._memoria: dict[str, dict] = {}

    # ----- por chamada -----
    def checar_entrada(self, estimativa: int) -> None:
        if estimativa > self.max_entrada:
            raise OrcamentoExcedido(
                f"entrada estimada {estimativa} > limite {self.max_entrada} tokens"
            )

    # ----- por dia -----
    def _arquivo(self, dia: str) -> Path | None:
        if not self.pasta:
            return None
        self.pasta.mkdir(parents=True, exist_ok=True)
        return self.pasta / f"{dia}.json"

    def _ler(self, dia: str) -> dict:
        if dia in self._memoria:
            return self._memoria[dia]
        arq = self._arquivo(dia)
        dados = {"entrada": 0, "saida": 0, "raciocinio": 0, "chamadas": 0, "cache_hits": 0}
        if arq and arq.exists():
            dados.update(json.loads(arq.read_text("utf-8")))
        self._memoria[dia] = dados
        return dados

    @staticmethod
    def _hoje() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def consumo_hoje(self) -> dict:
        with self._lock:
            d = dict(self._ler(self._hoje()))
        d["total"] = d["entrada"] + d["saida"] + d["raciocinio"]
        d["limite"] = self.diario
        d["restante"] = max(0, self.diario - d["total"])
        return d

    def checar_diario(self) -> None:
        if self.consumo_hoje()["restante"] <= 0:
            raise OrcamentoExcedido("orçamento diário de tokens esgotado")

    def registrar(self, uso: Uso | None = None, cache_hit: bool = False) -> None:
        with self._lock:
            dia = self._hoje()
            d = self._ler(dia)
            if uso:
                d["entrada"] += uso.entrada
                d["saida"] += uso.saida
                d["raciocinio"] += uso.raciocinio
                d["chamadas"] += uso.chamadas
            if cache_hit:
                d["cache_hits"] += 1
            arq = self._arquivo(dia)
            if arq:
                arq.write_text(json.dumps(d), "utf-8")
