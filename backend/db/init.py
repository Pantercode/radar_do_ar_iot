"""Cria o schema de forma idempotente. Usa TimescaleDB se a extensão existir; senão, Postgres puro.

Uso: python -m db.init   (a API também chama isso ao subir)
"""
from functools import lru_cache
from pathlib import Path

from sqlalchemy import text

from core.db import get_engine

PASTA = Path(__file__).parent


@lru_cache
def tem_timescale() -> bool:
    """Se o banco oferece a extensão TimescaleDB *com* agregados contínuos.

    No serverless (Neon) a resposta é sempre ``False``: o Neon lista ``timescaledb`` como
    disponível, mas na edição Apache, sem continuous aggregates, o que quebraria o schema.
    """
    from core.config import get_settings

    if get_settings().serverless:
        return False
    with get_engine().connect() as conn:
        return bool(conn.execute(text(
            "SELECT 1 FROM pg_available_extensions WHERE name = 'timescaledb'")).scalar())


def _executar(arquivo: str) -> None:
    # tira comentários "-- ..." antes de quebrar por ";" (comentários podem conter ";")
    linhas = [ln.split("--", 1)[0] for ln in (PASTA / arquivo).read_text("utf-8").splitlines()]
    # continuous aggregates não rodam dentro de transação → AUTOCOMMIT, comando a comando
    with get_engine().connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        for comando in (c.strip() for c in "\n".join(linhas).split(";")):
            if comando:
                conn.execute(text(comando))


def init() -> str:
    _executar("schema.sql")
    modo = "timescale" if tem_timescale() else "postgres"
    _executar(f"agregados_{modo}.sql")
    return modo


if __name__ == "__main__":
    print(f"schema aplicado (modo {init()})")
