"""Cache de respostas com TTL: pergunta repetida na mesma janela custa zero tokens."""
import hashlib
import threading
import time
from collections import OrderedDict
from typing import Any

from agent.harness.guardrails import sem_acento


class CacheRespostas:
    def __init__(self, ttl_s: int = 600, max_itens: int = 256):
        self.ttl_s = ttl_s
        self.max_itens = max_itens
        self._dados: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def chave(pergunta: str, publico: str) -> str:
        normal = " ".join(sem_acento(pergunta).replace("?", "").split())
        return hashlib.sha1(f"{publico}|{normal}".encode()).hexdigest()

    def obter(self, chave: str) -> Any | None:
        with self._lock:
            item = self._dados.get(chave)
            if not item:
                return None
            expira, valor = item
            if expira < time.monotonic():
                del self._dados[chave]
                return None
            self._dados.move_to_end(chave)
            return valor

    def guardar(self, chave: str, valor: Any) -> None:
        with self._lock:
            self._dados[chave] = (time.monotonic() + self.ttl_s, valor)
            self._dados.move_to_end(chave)
            while len(self._dados) > self.max_itens:
                self._dados.popitem(last=False)
