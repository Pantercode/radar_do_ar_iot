"""Agregações por hora e por dia.

- TimescaleDB: continuous aggregates se atualizam sozinhos (políticas no schema).
- Postgres puro (Neon, na Vercel): `pipeline.tarefas.pos_processar` chama `atualizar()`
  após cada coleta.
"""
from sqlalchemy import text

from core.db import get_engine
from db.init import tem_timescale

VIEWS = ("leituras_hora", "leituras_dia")


def atualizar() -> None:
    with get_engine().connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        for view in VIEWS:
            if tem_timescale():
                conn.execute(text(f"CALL refresh_continuous_aggregate('{view}', NULL, NULL)"))
            else:
                conn.execute(text(f"REFRESH MATERIALIZED VIEW CONCURRENTLY {view}"))
