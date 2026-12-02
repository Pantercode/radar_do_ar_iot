"""Leitura das séries do banco já agregadas (média entre sensores do recorte)."""
from datetime import date, timedelta

import pandas as pd

from analytics.filtros import FiltroAnalise
from core.db import consultar


def _where(f: FiltroAnalise) -> tuple[str, dict]:
    cond = ["l.metrica = :metrica"]
    params: dict = {"metrica": f.metrica}
    if f.sensor_id:
        cond.append("l.sensor_id = :sensor_id")
        params["sensor_id"] = f.sensor_id
    if f.bairro:
        cond.append("s.bairro ILIKE :bairro")
        params["bairro"] = f.bairro
    if f.cidade:
        cond.append("s.cidade ILIKE :cidade")
        params["cidade"] = f.cidade
    if f.tem_area:
        cond.append("s.lat BETWEEN :lat_min AND :lat_max AND s.lon BETWEEN :lon_min AND :lon_max")
        params |= {"lat_min": f.lat_min, "lat_max": f.lat_max,
                   "lon_min": f.lon_min, "lon_max": f.lon_max}
    if fontes := f.fontes_sql():
        cond.append("s.fonte = ANY(:fontes)")
        params["fontes"] = fontes
    return " AND ".join(cond), params


def serie_diaria(f: FiltroAnalise, inicio: date, fim: date) -> pd.Series:
    where, params = _where(f)
    linhas = consultar(
        f"""
        SELECT l.dia::date AS dia, avg(l.media) AS valor, count(DISTINCT l.sensor_id) AS n
        FROM leituras_dia l JOIN sensores s USING (sensor_id)
        WHERE {where} AND l.dia >= :ini AND l.dia < :fim
        GROUP BY 1 ORDER BY 1
        """,
        ini=inicio, fim=fim + timedelta(days=1), **params,
    )
    if not linhas:
        return pd.Series(dtype=float)
    df = pd.DataFrame(linhas).set_index("dia")
    serie = df["valor"].astype(float)
    serie.attrs["n_sensores"] = int(df["n"].max())
    return serie


def serie_horaria(f: FiltroAnalise, inicio: date, fim: date) -> pd.Series:
    where, params = _where(f)
    linhas = consultar(
        f"""
        SELECT l.hora, avg(l.media) AS valor
        FROM leituras_hora l JOIN sensores s USING (sensor_id)
        WHERE {where} AND l.hora >= :ini AND l.hora < :fim
        GROUP BY 1 ORDER BY 1
        """,
        ini=inicio, fim=fim + timedelta(days=1), **params,
    )
    if not linhas:
        return pd.Series(dtype=float)
    return pd.DataFrame(linhas).set_index("hora")["valor"].astype(float)


def media_por_bairro(f: FiltroAnalise, inicio: date, fim: date) -> list[dict]:
    where, params = _where(f.model_copy(update={"bairro": None}))
    return consultar(
        f"""
        SELECT COALESCE(s.bairro, s.sensor_id) AS bairro,
               avg(l.media) AS media, count(DISTINCT l.sensor_id) AS sensores,
               count(DISTINCT l.dia) AS dias
        FROM leituras_dia l JOIN sensores s USING (sensor_id)
        WHERE {where} AND l.dia >= :ini AND l.dia < :fim
        GROUP BY 1 ORDER BY media DESC
        """,
        ini=inicio, fim=fim + timedelta(days=1), **params,
    )
