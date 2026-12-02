"""Comparações temporais: período x período, tendência e perfil horário."""
import pandas as pd

from analytics import dados
from analytics.estatistica import (
    ResultadoEstatistico,
    bootstrap_bloco_diferenca,
    confianca,
    mann_kendall,
    sen_slope,
)
from analytics.filtros import FiltroAnalise
from core.models import UNIDADES
from pipeline.anomalies import LIMITE_OMS_PM10_24H, LIMITE_OMS_PM25_24H

LIMITES = {"pm25": LIMITE_OMS_PM25_24H, "pm10": LIMITE_OMS_PM10_24H}


def comparar_periodos(f: FiltroAnalise) -> dict:
    ini, fim = f.periodo()
    ini_b, fim_b = f.periodo_comparacao()
    atual = dados.serie_diaria(f, ini, fim)
    anterior = dados.serie_diaria(f, ini_b, fim_b)
    unidade = UNIDADES[f.metrica]
    limite = LIMITES.get(f.metrica)
    if len(atual) < 1:
        return {"erro": f"sem dados de {f.metrica} neste recorte", "dias_atual": 0}
    a = atual.to_numpy()
    base = {
        "periodo": f"{ini}..{fim}", "comparado_com": f"{ini_b}..{fim_b}",
        "media_atual": a.mean(), "max_atual": a.max(), "min_atual": a.min(),
        "dias_acima_oms_atual": int((a > limite).sum()) if limite else None,
        "dias_atual": len(a), "dias_anterior": len(anterior), "limite_oms": limite,
        "n_sensores": atual.attrs.get("n_sensores", 0),
    }
    if len(atual) < 3 or len(anterior) < 3:
        # sem período anterior suficiente: devolve o período atual mesmo assim
        return base | {"aviso": "sem dados suficientes no período anterior para comparar"}

    b = anterior.to_numpy()
    delta = a.mean() - b.mean()
    ic = bootstrap_bloco_diferenca(a, b)
    nivel, motivo = confianca(len(a), atual.attrs.get("n_sensores", 1), ic)
    res = ResultadoEstatistico(
        analise="comparacao_periodos", estimativa=delta, unidade=unidade, ic95=ic,
        teste="diferença de médias, block bootstrap (bloco 3 dias)", n=len(a),
        premissas=["autocorrelação tratada por blocos",
                   f"comparação: {f.comparacao.replace('_', ' ')}"],
        confianca=nivel, motivo_confianca=motivo,
    )
    return base | {
        "media_anterior": b.mean(),
        "variacao_pct": 100 * delta / b.mean() if b.mean() else None,
        "dias_acima_oms_anterior": int((b > limite).sum()) if limite else None,
        "resultado": res.model_dump(),
    }


def tendencia(f: FiltroAnalise) -> dict:
    ini, fim = f.periodo()
    serie = dados.serie_diaria(f, ini, fim)
    if len(serie) < 7:
        return {"erro": "menos de 7 dias de dados", "dias": len(serie)}
    x = serie.to_numpy()
    tau, p = mann_kendall(x)
    slope = sen_slope(x)
    nivel, motivo = confianca(len(x), serie.attrs.get("n_sensores", 1), None)
    if p >= 0.05:
        nivel, motivo = "baixa", "sem tendência clara (p ≥ 0,05)"
    sentido = "subindo" if slope > 0 and p < 0.05 else "caindo" if slope < 0 and p < 0.05 else "estável"
    res = ResultadoEstatistico(
        analise="tendencia", estimativa=slope, unidade=f"{UNIDADES[f.metrica]}/dia",
        teste="Mann-Kendall (corrigido p/ autocorrelação) + Sen's slope", p_valor=p,
        n=len(x), confianca=nivel, motivo_confianca=motivo,
        premissas=[f"tau de Kendall = {tau:.2f}"],
    )
    return {"sentido": sentido, "media": x.mean(), "min": x.min(), "max": x.max(),
            "pontos": [{"d": d, "v": v} for d, v in serie.items()],
            "resultado": res.model_dump()}


def perfil_horario(f: FiltroAnalise) -> dict:
    ini, fim = f.periodo()
    serie = dados.serie_horaria(f, ini, fim)
    if serie.empty:
        return {"erro": "sem dados horários no período"}
    idx = pd.DatetimeIndex(serie.index)
    idx = idx.tz_localize("UTC") if idx.tz is None else idx
    por_hora = serie.groupby(idx.tz_convert("America/Sao_Paulo").hour).mean()
    pior = int(por_hora.idxmax())
    melhor = int(por_hora.idxmin())
    return {"pior_hora": pior, "melhor_hora": melhor,
            "media_pior_hora": por_hora.max(), "media_melhor_hora": por_hora.min(),
            "fuso": "America/Sao_Paulo",
            "por_hora": [{"h": int(h), "v": v} for h, v in por_hora.items()]}
