"""Conexão com o PostgreSQL/TimescaleDB."""
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine

from core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    return create_engine(get_settings().database_url, pool_pre_ping=True, future=True)


@contextmanager
def conexao() -> Iterator[Connection]:
    with get_engine().begin() as conn:
        yield conn


def consultar(sql: str, **params) -> list[dict]:
    """Executa um SELECT e devolve lista de dicts."""
    with conexao() as conn:
        return [dict(r._mapping) for r in conn.execute(text(sql), params)]
