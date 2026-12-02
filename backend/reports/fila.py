"""Fila simples de relatórios: grava o pedido e gera o PDF (thread local; síncrono na Vercel).

O PDF fica no próprio Postgres (BYTEA) porque o disco da Vercel é efêmero.
"""
import json
import logging
import threading
import uuid

from sqlalchemy import text

from analytics.filtros import FiltroAnalise
from core.db import conexao, consultar

log = logging.getLogger(__name__)
SECOES_PADRAO = ["resumo", "comparacao", "previsao", "anomalias", "ranking"]


def criar_relatorio(filtro: FiltroAnalise, secoes: list[str] | None = None) -> str:
    """Registra o pedido e gera o PDF.

    - Processo de longa duração (local): gera numa thread e responde na hora; o frontend
      acompanha por ``GET /relatorios/{id}``.
    - Serverless (Vercel): gera **dentro da requisição**. Uma thread morreria junto com a
      função assim que a resposta saísse. Leva de 15 a 40 s (limite da função: 60 s).

    Returns:
        ID do relatório (UUID).
    """
    from core.config import get_settings

    rid = str(uuid.uuid4())
    with conexao() as conn:
        conn.execute(text("INSERT INTO relatorios (id, filtro) VALUES (:id, CAST(:f AS JSONB))"),
                     {"id": rid, "f": filtro.model_dump_json()})
    if get_settings().serverless:
        _processar(rid, filtro, secoes or SECOES_PADRAO)
    else:
        threading.Thread(target=_processar, args=(rid, filtro, secoes or SECOES_PADRAO),
                         daemon=True).start()
    return rid


def _processar(rid: str, filtro: FiltroAnalise, secoes: list[str]) -> None:
    from reports.gerar_pdf import codigo_relatorio, gerar

    try:
        pdf, status, erro = gerar(filtro, secoes, codigo=codigo_relatorio(rid)), "pronto", None
    except Exception as e:  # noqa: BLE001
        log.exception("relatório %s falhou", rid)
        pdf, status, erro = None, "erro", str(e)[:500]
    with conexao() as conn:
        conn.execute(text("UPDATE relatorios SET status=:s, pdf=:p, erro=:e WHERE id=:id"),
                     {"s": status, "p": pdf, "e": erro, "id": rid})


def obter(rid: str) -> dict | None:
    linhas = consultar("SELECT id, criado_em, status, filtro, erro FROM relatorios "
                       "WHERE id = CAST(:id AS UUID)", id=rid)
    if not linhas:
        return None
    r = linhas[0]
    r["filtro"] = r["filtro"] if isinstance(r["filtro"], dict) else json.loads(r["filtro"])
    return r


def pdf(rid: str) -> bytes | None:
    linhas = consultar("SELECT pdf FROM relatorios WHERE id = CAST(:id AS UUID) "
                       "AND status = 'pronto'", id=rid)
    return bytes(linhas[0]["pdf"]) if linhas and linhas[0]["pdf"] else None


def listar(limite: int = 20) -> list[dict]:
    return consultar(
        "SELECT id, criado_em, status, filtro FROM relatorios ORDER BY criado_em DESC LIMIT :n",
        n=limite,
    )
