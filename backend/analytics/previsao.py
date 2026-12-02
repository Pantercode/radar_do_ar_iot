"""Previsão com erro medido e mostrado (nunca escondido).

- Modelo: statsforecast AutoETS se instalado; senão Holt amortecido (numpy puro).
- Backtest em janela deslizante (1 passo à frente) → MAE e MAPE.
- Intervalo de 90% por conformal prediction (quantil dos erros absolutos do backtest).
"""
from datetime import timedelta

import numpy as np

from analytics import dados
from analytics.filtros import FiltroAnalise
from core.models import UNIDADES


def _holt_amortecido(y: np.ndarray, h: int, alpha: float, beta: float, phi: float = 0.9):
    nivel, tend = y[0], (y[1] - y[0]) if len(y) > 1 else 0.0
    for v in y[1:]:
        ant = nivel
        nivel = alpha * v + (1 - alpha) * (nivel + phi * tend)
        tend = beta * (nivel - ant) + (1 - beta) * phi * tend
    return np.array([nivel + sum(phi ** k for k in range(1, i + 1)) * tend for i in range(1, h + 1)])


def _ajustar(y: np.ndarray):
    """Escolhe alpha/beta por erro 1 passo à frente no próprio histórico."""
    melhor, params = np.inf, (0.5, 0.1)
    for a in (0.2, 0.4, 0.6, 0.8):
        for b in (0.05, 0.1, 0.3):
            erros = [abs(_holt_amortecido(y[:t], 1, a, b)[0] - y[t]) for t in range(5, len(y))]
            if erros and np.mean(erros) < melhor:
                melhor, params = float(np.mean(erros)), (a, b)
    return params


def _prever(y: np.ndarray, h: int) -> np.ndarray:
    try:
        from statsforecast.models import AutoETS

        return AutoETS(season_length=7 if len(y) >= 21 else 1).forecast(y=y, h=h)["mean"]
    except Exception:  # noqa: BLE001 — sem statsforecast ou série curta
        a, b = _ajustar(y)
        return _holt_amortecido(y, h, a, b)


def prever(f: FiltroAnalise, janela_backtest: int = 30) -> dict:
    ini, fim = f.periodo()
    historico = max(f.dias, 60)
    serie = dados.serie_diaria(f, fim - timedelta(days=historico - 1), fim)
    y = serie.to_numpy(dtype=float)
    if len(y) < 14:
        return {"erro": "menos de 14 dias de histórico para prever", "dias": len(y)}

    # backtest 1 passo à frente
    inicio_bt = max(10, len(y) - janela_backtest)
    previstos = np.array([_prever(y[:t], 1)[0] for t in range(inicio_bt, len(y))])
    erros = np.abs(previstos - y[inicio_bt:])
    mae = float(erros.mean())
    mape = float(np.mean(erros / np.maximum(y[inicio_bt:], 1e-6)) * 100)
    q90 = float(np.quantile(erros, 0.9))

    h = f.horizonte_dias
    prev = _prever(y, h)
    ultimo_dia = serie.index[-1]
    pontos = [
        {"d": ultimo_dia + timedelta(days=i + 1), "v": float(p),
         "lo": max(0.0, float(p) - q90), "hi": float(p) + q90}
        for i, p in enumerate(prev)
    ]
    return {
        "horizonte_dias": h, "unidade": UNIDADES[f.metrica],
        "previsao": pontos,
        "amanha": pontos[0],
        "mae": mae, "mape": mape, "dias_backtest": len(erros),
        "backtest": [{"d": serie.index[inicio_bt + i], "real": float(y[inicio_bt + i]),
                      "previsto": float(p)} for i, p in enumerate(previstos)],
        "intervalo": "90% conformal (quantil dos erros do backtest)",
        "metodo": "AutoETS" if _tem_statsforecast() else "Holt amortecido",
    }


def _tem_statsforecast() -> bool:
    try:
        import statsforecast  # noqa: F401
        return True
    except ImportError:
        return False
