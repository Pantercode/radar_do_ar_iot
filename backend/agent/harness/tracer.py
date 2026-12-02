"""Tracer: uma linha JSONL por pergunta, com cada passo, tokens e latência.

Arquivo: backend/var/traces/AAAA-MM-DD.jsonl (REGRAS_TOKENS.md §6).
"""
import json
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_lock = threading.Lock()


class Trace:
    def __init__(self, pasta: Path | None, **contexto: Any):
        self.id = uuid.uuid4().hex[:12]
        self.pasta = pasta
        self.inicio = time.perf_counter()
        self.contexto = contexto
        self.eventos: list[dict] = []

    def evento(self, tipo: str, **dados: Any) -> None:
        dados["t_ms"] = round((time.perf_counter() - self.inicio) * 1000)
        self.eventos.append({"tipo": tipo, **dados})

    def salvar(self, **resumo: Any) -> None:
        registro = {
            "trace_id": self.id,
            "em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "ms": round((time.perf_counter() - self.inicio) * 1000),
            **self.contexto,
            **resumo,
            "eventos": self.eventos,
        }
        if not self.pasta:
            return
        self.pasta.mkdir(parents=True, exist_ok=True)
        arq = self.pasta / f"{datetime.now(timezone.utc):%Y-%m-%d}.jsonl"
        with _lock, arq.open("a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False, default=str) + "\n")
