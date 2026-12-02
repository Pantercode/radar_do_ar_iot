"""Conexão com o PostgreSQL (TimescaleDB local ou Neon na Vercel).

Pool de conexões
    - Processo de longa duração (local): pool padrão do SQLAlchemy com ``pool_pre_ping``.
    - Serverless: ``NullPool``. Cada invocação pode morrer congelada; manter conexões abertas
      entre invocações gera conexões zumbis no Neon. Use a URL *pooled* do Neon (PgBouncer),
      que faz o pooling do lado do banco.
"""
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.pool import NullPool

from core.config import get_settings


@lru_cache
def get_engine() -> Engine:
    """Engine única do processo, configurada para o ambiente atual."""
    s = get_settings()
    if s.serverless:
        return create_engine(s.database_url, poolclass=NullPool, future=True)
    return create_engine(s.database_url, pool_pre_ping=True, future=True)


@contextmanager
def conexao() -> Iterator[Connection]:
    """Conexão transacional: commit ao sair sem erro, rollback em exceção."""
    with get_engine().begin() as conn:
        yield conn


def consultar(sql: str, **params) -> list[dict]:
    """Executa um SELECT parametrizado e devolve uma lista de dicts (coluna -> valor)."""
    with conexao() as conn:
        return [dict(r._mapping) for r in conn.execute(text(sql), params)]
