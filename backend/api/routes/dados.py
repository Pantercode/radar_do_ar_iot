"""Rotas de dados do dashboard: sensores (mapa), séries, anomalias, cidades e o resumo do painel.

Convenções
    - Todas as rotas são somente leitura e síncronas (o FastAPI as executa num threadpool).
    - Filtros inválidos viram HTTP 422 com a mensagem de validação do ``FiltroAnalise``.
    - Valores de PM2.5 recebem ``classe`` (bom, moderado, ruim, muito ruim) já calculada no
      backend, para o frontend e o agente usarem a mesma régua.
"""
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query

from agent.tools import classificar_pm25
from analytics import comparacoes, previsao
from analytics import dados as series
from analytics.filtros import FiltroAnalise
from core.db import consultar

router = APIRouter()


@router.get("/sensores")
def sensores(metrica: str = "pm25") -> list[dict]:
    """Todos os pontos ativos com coordenada e a última leitura da métrica (alimenta o mapa)."""
    linhas = consultar(
        """
        SELECT s.sensor_id, s.fonte, s.nome, s.cidade, s.bairro, s.lat, s.lon, u.valor, u.medido_em
        FROM sensores s
        LEFT JOIN LATERAL (
          SELECT valor, medido_em FROM leituras l
          WHERE l.sensor_id = s.sensor_id AND l.metrica = :m
          ORDER BY medido_em DESC LIMIT 1
        ) u ON true
        WHERE s.ativo AND s.lat IS NOT NULL
        """,
        m=metrica,
    )
    for linha in linhas:
        tem_valor = metrica == "pm25" and linha["valor"] is not None
        linha["classe"] = classificar_pm25(linha["valor"]) if tem_valor else None
    return linhas


@router.get("/series")
def serie(sensor_id: str, metrica: str = "pm25", de: datetime | None = None,
          ate: datetime | None = None) -> list[dict]:
    """Série horária de um sensor (padrão: últimos 7 dias)."""
    return consultar(
        """
        SELECT hora AS t, media AS v, maximo FROM leituras_hora
        WHERE sensor_id = :s AND metrica = :m
          AND hora >= COALESCE(:de, now() - interval '7 days') AND hora <= COALESCE(:ate, now())
        ORDER BY hora
        """,
        s=sensor_id, m=metrica, de=de, ate=ate,
    )


@router.get("/anomalias")
def anomalias(horas: int = Query(24, ge=1, le=720)) -> list[dict]:
    """Eventos detectados nas últimas ``horas`` (máximo 100, mais recentes primeiro)."""
    return consultar(
        """
        SELECT a.*, COALESCE(s.bairro, s.cidade) AS bairro, s.cidade
        FROM anomalias a LEFT JOIN sensores s USING (sensor_id)
        WHERE a.detectado_em > now() - make_interval(hours => :h)
        ORDER BY a.detectado_em DESC LIMIT 100
        """,
        h=horas,
    )


@router.get("/cobertura")
def cobertura() -> dict:
    """O que o Radar tem de dados (tela do Analista; a mesma função é ferramenta do agente)."""
    from agent.tools import cobertura as cob

    return cob()


@router.get("/cidades")
def cidades(metrica: str = "pm25") -> list[dict]:
    """Cidades com dados, ordenadas por nome: média das últimas 24 h, nº de pontos e centro (lat/lon).

    Alimenta o seletor de cidade do painel; o centro é usado para o mapa voar até a cidade.
    """
    linhas = consultar(
        """
        SELECT s.cidade, count(DISTINCT s.sensor_id) AS pontos, avg(h.media) AS media_24h,
               avg(s.lat) AS lat, avg(s.lon) AS lon
        FROM sensores s
        LEFT JOIN leituras_hora h ON h.sensor_id = s.sensor_id AND h.metrica = :m
             AND h.hora > now() - interval '24 hours'
        WHERE s.ativo AND s.cidade IS NOT NULL
        GROUP BY s.cidade ORDER BY s.cidade
        """,
        m=metrica,
    )
    for linha in linhas:
        tem_valor = metrica == "pm25" and linha["media_24h"] is not None
        linha["classe"] = classificar_pm25(linha["media_24h"]) if tem_valor else None
    return linhas


@router.get("/bairros")
def bairros(cidade: str | None = None) -> list[str]:
    """Bairros com sensor, opcionalmente de uma cidade."""
    return [r["bairro"] for r in consultar(
        "SELECT DISTINCT bairro FROM sensores WHERE bairro IS NOT NULL "
        "AND (CAST(:c AS TEXT) IS NULL OR cidade ILIKE :c) ORDER BY 1", c=cidade)]


@router.get("/painel")
def painel(metrica: str = "pm25", dias: int = Query(30, ge=7, le=365),
           cidade: str | None = None, bairro: str | None = None,
           horizonte_dias: int = Query(7, ge=1, le=30),
           lat_min: float | None = None, lat_max: float | None = None,
           lon_min: float | None = None, lon_max: float | None = None) -> dict:
    """Tudo que a tela Painel precisa numa chamada: série, KPIs, previsão e ranking.

    Recorte:
        - sem ``cidade``: estado inteiro, ranking por **cidade**;
        - com ``cidade``: só aquela cidade, ranking por **bairro**;
        - com ``lat/lon_min/max``: só os pontos da área visível no mapa.
    """
    try:
        f = FiltroAnalise(metrica=metrica, dias=dias, cidade=cidade or None, bairro=bairro or None,
                          horizonte_dias=horizonte_dias, lat_min=lat_min, lat_max=lat_max,
                          lon_min=lon_min, lon_max=lon_max)
    except ValueError as erro:
        raise HTTPException(422, str(erro)) from erro
    ini, fim = f.periodo()
    serie_d = series.serie_diaria(f, ini, fim)
    ranking = series.media_por_bairro(f, ini, fim)[:12]
    for item in ranking:
        item["classe"] = classificar_pm25(item["media"]) if metrica == "pm25" else None
    return {
        "filtro": f.model_dump(),
        "n_sensores": serie_d.attrs.get("n_sensores", 0),
        "nivel_ranking": series.nivel_ranking(f),
        "serie": [{"d": d, "v": v} for d, v in serie_d.items()],
        "comparacao": comparacoes.comparar_periodos(f),
        "previsao": previsao.prever(f),
        "ranking": ranking,
    }
