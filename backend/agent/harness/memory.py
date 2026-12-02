"""Memória curta por sessão: só pergunta + resposta final, nunca resultados de ferramenta.

REGRAS_TOKENS.md §3.8 — últimos N turnos, resposta truncada.
"""
import threading
from collections import deque

MAX_CHARS_RESPOSTA_HIST = 300
MAX_SESSOES = 1000


class Memoria:
    def __init__(self, turnos: int = 3):
        self.turnos = turnos
        self._sessoes: dict[str, deque] = {}
        self._lock = threading.Lock()

    def historico(self, sessao_id: str) -> list[dict]:
        with self._lock:
            turnos = list(self._sessoes.get(sessao_id, []))
        msgs: list[dict] = []
        for pergunta, resposta in turnos:
            msgs.append({"papel": "user", "texto": pergunta})
            msgs.append({"papel": "modelo", "texto": resposta})
        return msgs

    def adicionar(self, sessao_id: str, pergunta: str, resposta: str) -> None:
        with self._lock:
            if sessao_id not in self._sessoes and len(self._sessoes) >= MAX_SESSOES:
                self._sessoes.pop(next(iter(self._sessoes)))
            fila = self._sessoes.setdefault(sessao_id, deque(maxlen=self.turnos))
            fila.append((pergunta, resposta[:MAX_CHARS_RESPOSTA_HIST]))

    def limpar(self, sessao_id: str) -> None:
        with self._lock:
            self._sessoes.pop(sessao_id, None)
