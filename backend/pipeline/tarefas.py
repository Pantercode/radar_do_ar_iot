"""Tarefas periódicas do pipeline, independentes de quem as dispara.

Quem chama
    - ``ingestion.scheduler`` (worker de longa duração: Docker local).
    - ``api.routes.tarefas`` (endpoint HTTP acionado por agendador externo: Vercel, que não
      roda processos permanentes).

Manter a lógica aqui garante que os dois ambientes coletam e pós-processam exatamente igual.
"""
from __future__ import annotations

import logging
import time
from collections.abc import Callable

from core.models import Leitura
from pipeline.storage import gravar

log = logging.getLogger(__name__)


def pos_processar() -> dict:
    """Agregados (só no Postgres puro) -> anomalias -> alertas, nesta ordem.

    A ordem importa: a detecção de anomalias lê os agregados por hora, e os alertas leem as
    anomalias recém-gravadas. No TimescaleDB os agregados se atualizam sozinhos (políticas).

    Returns:
        ``{"anomalias": n, "alertas": n}``; falhas viram ``{"erro": ...}`` sem propagar.
    """
    from alerts.telegram_bot import enviar_pendentes
    from db.init import tem_timescale
    from pipeline.aggregate import atualizar
    from pipeline.anomalies import detectar_e_gravar

    try:
        removidas = aplicar_retencao()       # antes do refresh: o agregado já nasce sem o antigo
        if not tem_timescale():
            atualizar()
        resultado = {"anomalias": detectar_e_gravar(), "alertas": enviar_pendentes(),
                     "retencao": removidas}
        log.info("pós-processamento: %s", resultado)
        return resultado
    except Exception as erro:  # noqa: BLE001 — tarefa periódica nunca derruba quem a chamou
        log.exception("pós-processamento falhou")
        return {"erro": str(erro)[:300]}


def aplicar_retencao() -> dict:
    """Apaga dados mais antigos que a retenção configurada (0 dias = não apaga nada).

    Existe para o banco gratuito (Neon Free, 0,5 GB) nunca encher. O ``DELETE`` de leituras
    filtra por métrica para usar o índice ``(metrica, medido_em)`` em vez de varrer a tabela.

    Returns:
        Linhas removidas por tabela (só as tabelas com retenção ativa).
    """
    from sqlalchemy import text

    from core.config import get_settings
    from core.db import conexao
    from core.models import UNIDADES

    s = get_settings()
    regras = [
        ("leituras", s.retencao_leituras_dias,
         "DELETE FROM leituras WHERE metrica = ANY(:metricas) "
         "AND medido_em < now() - make_interval(days => :d)"),
        ("anomalias", s.retencao_anomalias_dias,
         "DELETE FROM anomalias WHERE detectado_em < now() - make_interval(days => :d)"),
        ("relatorios", s.retencao_relatorios_dias,
         "DELETE FROM relatorios WHERE criado_em < now() - make_interval(days => :d)"),
    ]
    removidas: dict[str, int] = {}
    with conexao() as conn:
        for tabela, dias, sql in regras:
            if dias > 0:
                removidas[tabela] = conn.execute(text(sql), {"d": dias, "metricas": list(UNIDADES)}).rowcount
    return removidas


def coletar_tudo(dias_modelo: int = 1) -> dict:
    """Roda todos os coletores HTTP uma vez e grava o resultado (sem MQTT).

    Args:
        dias_modelo: dias de histórico pedidos ao Open-Meteo (1 na rotina; até 92 na carga inicial).

    Returns:
        Por coletor: leituras gravadas e duração em segundos, ou o erro (texto curto).
    """
    from ingestion import inmet, open_meteo, openaq, sensor_community

    coletores: dict[str, Callable[[], list[Leitura]]] = {
        "sensor_community": sensor_community.coletar,
        "openaq": openaq.coletar,
        "inmet": inmet.coletar,
        "open_meteo": lambda: open_meteo.coletar(dias_modelo),
    }
    resumo: dict[str, dict] = {}
    for nome, coletor in coletores.items():
        inicio = time.perf_counter()
        try:
            resumo[nome] = {"gravadas": gravar(coletor()), "s": round(time.perf_counter() - inicio, 1)}
        except Exception as erro:  # noqa: BLE001 — uma fonte fora do ar não impede as outras
            log.exception("%s falhou", nome)
            resumo[nome] = {"erro": str(erro)[:200], "s": round(time.perf_counter() - inicio, 1)}
    return resumo
