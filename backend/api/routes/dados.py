"""Rotas de dados: sensores (mapa), séries, anomalias e o resumo do painel."""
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
    linhas = consultar(
        """
        SELECT s.sensor_id, s.fonte, s.nome, s.bairro, s.lat, s.lon, u.valor, u.medido_em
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
    for ln in linhas:
        tem_valor = metrica == "pm25" and ln["valor"] is not None
        ln["classe"] = classificar_pm25(ln["valor"]) if tem_valor else None
    return linhas


@router.get("/series")
def serie(sensor_id: str, metrica: str = "pm25", de: datetime | None = None,
          ate: datetime | None = None) -> list[dict]:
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
    return consultar(
        """
        SELECT a.*, s.bairro FROM anomalias a LEFT JOIN sensores s USING (sensor_id)
        WHERE a.detectado_em > now() - make_interval(hours => :h)
        ORDER BY a.detectado_em DESC LIMIT 100
        """,
        h=horas,
    )


@router.get("/cobertura")
def cobertura() -> dict:
    """O que o Radar tem de dados (para a tela do Analista e para o agente)."""
    from agent.tools import cobertura as cob

    return cob()


@router.get("/bairros")
def bairros() -> list[str]:
    return [r["bairro"] for r in consultar(
        "SELECT DISTINCT bairro FROM sensores WHERE bairro IS NOT NULL ORDER BY 1")]


@router.get("/painel")
def painel(metrica: str = "pm25", dias: int = Query(30, ge=7, le=365),
           bairro: str | None = None, horizonte_dias: int = Query(7, ge=1, le=30),
           lat_min: float | None = None, lat_max: float | None = None,
           lon_min: float | None = None, lon_max: float | None = None) -> dict:
    """Tudo que a tela Painel precisa numa chamada: KPIs, série, previsão e ranking.

    Com lat/lon_min/max, tudo é recalculado só para os sensores da área visível no mapa.
    """
    try:
        f = FiltroAnalise(metrica=metrica, dias=dias, bairro=bairro or None,
                          horizonte_dias=horizonte_dias, lat_min=lat_min, lat_max=lat_max,
                          lon_min=lon_min, lon_max=lon_max)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    ini, fim = f.periodo()
    serie_d = series.serie_diaria(f, ini, fim)
    ranking = series.media_por_bairro(f, ini, fim)[:10]
    for r in ranking:
        r["classe"] = classificar_pm25(r["media"]) if metrica == "pm25" else None
    return {
        "filtro": f.model_dump(),
        "n_sensores": serie_d.attrs.get("n_sensores", 0),
        "serie": [{"d": d, "v": v} for d, v in serie_d.items()],
        "comparacao": comparacoes.comparar_periodos(f),
        "previsao": previsao.prever(f),
        "ranking": ranking,
    }
