"""Acesso às séries agregadas do banco, já recortadas por um ``FiltroAnalise``.

Todas as funções leem dos agregados (``leituras_hora``/``leituras_dia``), nunca da tabela
bruta ``leituras``: as análises ficam rápidas mesmo com milhões de linhas.

Agregação espacial
    Quando o recorte tem vários sensores (cidade, estado, área do mapa), o valor de cada
    instante é a **média entre sensores**. É uma escolha simples e transparente; o número de
    sensores que entrou na conta vai em ``serie.attrs["n_sensores"]`` para a confiança.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Literal

import pandas as pd

from analytics.filtros import FiltroAnalise
from core.db import consultar


def _where(f: FiltroAnalise) -> tuple[str, dict]:
    """Monta o ``WHERE`` parametrizado do recorte (métrica, local, área e fonte).

    Returns:
        Tupla (cláusula SQL sem a palavra WHERE, parâmetros nomeados).
        Nunca interpola valores do usuário na string: tudo vai por parâmetro.
    """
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
        params |= {"lat_min": f.lat_min, "lat_max": f.lat_max, "lon_min": f.lon_min, "lon_max": f.lon_max}
    if fontes := f.fontes_sql():
        cond.append("s.fonte = ANY(:fontes)")
        params["fontes"] = fontes
    return " AND ".join(cond), params


def serie_diaria(f: FiltroAnalise, inicio: date, fim: date) -> pd.Series:
    """Média diária do recorte entre ``inicio`` e ``fim`` (inclusive).

    Returns:
        Série indexada por data (``datetime.date``). Vazia se não houver dados.
        ``attrs["n_sensores"]``: maior número de sensores que contribuiu num mesmo dia.
    """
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
    """Média horária do recorte (índice em UTC). Base do perfil por hora do dia."""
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


def nivel_ranking(f: FiltroAnalise) -> Literal["cidade", "bairro"]:
    """Como agrupar o ranking: por bairro dentro de uma cidade, por cidade no estado todo."""
    return "bairro" if f.cidade else "cidade"


def media_por_bairro(f: FiltroAnalise, inicio: date, fim: date,
                     nivel: Literal["cidade", "bairro"] | None = None) -> list[dict]:
    """Ranking do pior para o melhor no período.

    O nome é histórico (o ranking nasceu por bairro); hoje o agrupamento depende do recorte:
    sem cidade escolhida, agrupa por **cidade**; com cidade, por **bairro** dessa cidade.
    Pontos sem bairro (ex.: modelo regional) aparecem pelo nome legível do ponto.

    Args:
        f: recorte. O filtro de ``bairro`` é ignorado (o ranking compara os bairros entre si).
        inicio, fim: período inclusive.
        nivel: força o agrupamento; ``None`` usa ``nivel_ranking(f)``.

    Returns:
        Lista de dicts ``{bairro, media, sensores, dias, nivel}``. A chave ``bairro`` é o rótulo
        do grupo (bairro ou cidade), mantida por compatibilidade com o frontend e o agente.
    """
    nivel = nivel or nivel_ranking(f)
    rotulo = "s.cidade" if nivel == "cidade" else "COALESCE(s.bairro, s.nome, s.sensor_id)"
    where, params = _where(f.model_copy(update={"bairro": None}))
    linhas = consultar(
        f"""
        SELECT {rotulo} AS bairro,
               avg(l.media) AS media, count(DISTINCT l.sensor_id) AS sensores,
               count(DISTINCT l.dia) AS dias
        FROM leituras_dia l JOIN sensores s USING (sensor_id)
        WHERE {where} AND l.dia >= :ini AND l.dia < :fim
        GROUP BY 1 ORDER BY media DESC
        """,
        ini=inicio, fim=fim + timedelta(days=1), **params,
    )
    for linha in linhas:
        linha["nivel"] = nivel
    return linhas
