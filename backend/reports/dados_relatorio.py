"""Reúne todos os dados e análises do relatório. Só Python e SQL: nenhum número vem do LLM."""
from datetime import timedelta

import numpy as np
import pandas as pd

from analytics import comparacoes, dados, previsao
from analytics.filtros import FiltroAnalise
from core.db import consultar
from pipeline.anomalies import LIMITE_OMS_PM10_24H, LIMITE_OMS_PM25_24H

LIMITES = {"pm25": LIMITE_OMS_PM25_24H, "pm10": LIMITE_OMS_PM10_24H}


def _serie(f: FiltroAnalise, metrica: str, ini, fim) -> pd.Series:
    s = dados.serie_diaria(f.model_copy(update={"metrica": metrica}), ini, fim)
    s.index = pd.to_datetime(s.index)
    return s


def _por_bairro(f: FiltroAnalise, ini, fim) -> pd.DataFrame:
    where, params = dados._where(f.model_copy(update={"bairro": None}))
    linhas = consultar(
        f"""SELECT COALESCE(s.bairro, s.sensor_id) AS bairro, l.dia::date AS dia, avg(l.media) AS v
            FROM leituras_dia l JOIN sensores s USING (sensor_id)
            WHERE {where} AND l.dia >= :ini AND l.dia < :fim
            GROUP BY 1, 2 ORDER BY 1, 2""",
        ini=ini, fim=fim + timedelta(days=1), **params)
    return pd.DataFrame(linhas)


def _chuva(f: FiltroAnalise, ini, fim) -> pd.Series:
    where, params = dados._where(f.model_copy(update={"metrica": "chuva", "bairro": None}))
    linhas = consultar(
        f"""SELECT l.dia::date AS dia, avg(l.media * l.n) AS v
            FROM leituras_dia l JOIN sensores s USING (sensor_id)
            WHERE {where} AND l.dia >= :ini AND l.dia < :fim GROUP BY 1 ORDER BY 1""",
        ini=ini, fim=fim + timedelta(days=1), **params)
    if not linhas:
        return pd.Series(dtype=float)
    s = pd.DataFrame(linhas).set_index("dia")["v"].astype(float)
    s.index = pd.to_datetime(s.index)
    return s


def _anomalias(f: FiltroAnalise, ini, fim) -> list[dict]:
    return consultar(
        """SELECT a.medido_em, a.detectado_em, a.sensor_id, s.bairro, a.metrica, a.valor, a.score, a.metodo
           FROM anomalias a LEFT JOIN sensores s USING (sensor_id)
           WHERE a.metrica = :m AND COALESCE(a.medido_em, a.detectado_em) >= :ini
             AND COALESCE(a.medido_em, a.detectado_em) < :fim
           ORDER BY a.score DESC LIMIT 15""",
        m=f.metrica, ini=ini, fim=fim + timedelta(days=1))


def _stl(serie: pd.Series) -> dict | None:
    if len(serie) < 21:
        return None
    try:
        from statsmodels.tsa.seasonal import STL
    except ImportError:
        return None
    s = serie.asfreq("D").interpolate()
    r = STL(s, period=7, robust=True).fit()
    var_res = np.var(r.resid)
    forca_saz = max(0.0, 1 - var_res / np.var(r.seasonal + r.resid))
    forca_tend = max(0.0, 1 - var_res / np.var(r.trend + r.resid))
    return {"tendencia": r.trend, "sazonal": r.seasonal, "residuo": r.resid,
            "forca_sazonal": forca_saz, "forca_tendencia": forca_tend}


def _correlacoes(df: pd.DataFrame) -> pd.DataFrame:
    return df.dropna(axis=1, how="all").corr(method="spearman")


def coletar(f: FiltroAnalise) -> dict:
    ini, fim = f.periodo()
    ini_b, fim_b = f.periodo_comparacao()
    serie = _serie(f, f.metrica, ini, fim)
    anterior = _serie(f, f.metrica, ini_b, fim_b)
    horaria = dados.serie_horaria(f, ini, fim)
    if not horaria.empty:
        idx = pd.DatetimeIndex(horaria.index)
        idx = idx.tz_localize("UTC") if idx.tz is None else idx
        horaria.index = idx.tz_convert("America/Sao_Paulo")

    f_clima = f.model_copy(update={"bairro": None})
    clima = pd.DataFrame({
        f.metrica: serie,
        "temperatura": _serie(f_clima, "temperatura", ini, fim),
        "umidade": _serie(f_clima, "umidade", ini, fim),
        "chuva": _chuva(f, ini, fim),
    })

    limite = LIMITES.get(f.metrica)
    resumo = {}
    if len(serie):
        dia_semana = serie.groupby(serie.index.dayofweek).mean()
        util = serie[serie.index.dayofweek < 5]
        fds = serie[serie.index.dayofweek >= 5]
        resumo = {
            "media": serie.mean(), "mediana": serie.median(), "p95": serie.quantile(.95),
            "max": serie.max(), "dia_max": serie.idxmax(), "min": serie.min(), "dia_min": serie.idxmin(),
            "desvio": serie.std(), "dias": len(serie),
            "dias_acima": int((serie > limite).sum()) if limite else None,
            "maior_sequencia_acima": _maior_sequencia(serie > limite) if limite else None,
            "media_dia_util": util.mean() if len(util) else None,
            "media_fim_semana": fds.mean() if len(fds) else None,
            "pior_dia_semana": int(dia_semana.idxmax()) if len(dia_semana) else None,
        }

    return {
        "filtro": f, "ini": ini, "fim": fim, "ini_b": ini_b, "fim_b": fim_b, "limite": limite,
        "serie": serie, "anterior": anterior, "horaria": horaria, "clima": clima,
        "por_bairro": _por_bairro(f, ini, fim), "anomalias": _anomalias(f, ini, fim),
        "comparacao": comparacoes.comparar_periodos(f), "tendencia": comparacoes.tendencia(f),
        "perfil": comparacoes.perfil_horario(f), "previsao": previsao.prever(f),
        "stl": _stl(serie), "correlacoes": _correlacoes(clima) if len(serie) > 5 else None,
        "resumo": resumo,
    }


def _maior_sequencia(mascara: pd.Series) -> int:
    maior = atual = 0
    for v in mascara:
        atual = atual + 1 if v else 0
        maior = max(maior, atual)
    return maior
