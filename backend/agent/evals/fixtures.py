"""Ferramentas falsas com dados fixos: o eval testa o AGENTE, não o banco.

Mesmos nomes, descrições e parâmetros das ferramentas reais — só a função muda.
"""
from dataclasses import replace

from agent.tools import FERRAMENTAS, classificar_pm25

DADOS = {
    "ultima_leitura": lambda cidade=None, metrica="pm25": {
        "cidade": cidade or "São Paulo", "metrica": metrica, "unidade": "µg/m³",
        "mediana": 12.4, "max": 21.7, "n_sensores": 38, "classe": classificar_pm25(12.4),
        "limite_oms_24h": 15, "atualizado_em": "2026-12-01T19:40",
    },
    "serie_historica": lambda metrica="pm25", dias=7, bairro=None, sensor_id=None: {
        "sentido": "caindo", "media": 17.8, "min": 11.2, "max": 27.0,
        "resultado": {"analise": "tendencia", "estimativa": -0.08, "unidade": "µg/m³/dia",
                      "teste": "Mann-Kendall + Sen", "p_valor": 0.01, "n": 30,
                      "confianca": "alta", "motivo_confianca": "4 sensores e 30 dias de dados"},
    },
    "comparar_periodos": lambda metrica="pm25", dias=30, bairro=None, comparacao="periodo_anterior": {
        "periodo": "2026-11-01..2026-11-30", "comparado_com": "2026-10-02..2026-10-31",
        "media_atual": 17.8, "media_anterior": 20.2, "variacao_pct": -11.9,
        "dias_acima_oms_atual": 9, "dias_acima_oms_anterior": 6, "limite_oms": 15,
        "resultado": {"estimativa": -2.4, "ic95": [-3.9, -0.9], "confianca": "alta",
                      "motivo_confianca": "4 sensores e 30 dias de dados"},
    },
    "comparar_bairros": lambda metrica="pm25", dias=7, cidade="São Paulo": {
        "metrica": metrica, "unidade": "µg/m³",
        "ranking_pior_para_melhor": [
            {"bairro": "Mooca", "media": 21.4, "classe": "moderado"},
            {"bairro": "Brás", "media": 19.9, "classe": "moderado"},
            {"bairro": "Pinheiros", "media": 16.2, "classe": "moderado"},
            {"bairro": "Santana", "media": 13.8, "classe": "bom"},
            {"bairro": "Butantã", "media": 12.1, "classe": "bom"},
        ],
    },
    "comparar_cidades": lambda metrica="pm25", dias=7: {
        "metrica": metrica, "unidade": "µg/m³", "agrupado_por": "cidade",
        "ranking_pior_para_melhor": [{"cidade": "Ribeirão Preto", "media": 64.9, "classe": "ruim"},
                                     {"cidade": "Campinas", "media": 26.4, "classe": "moderado"}],
    },
    "listar_anomalias": lambda horas=24: {
        "horas": horas, "total": 2,
        "eventos": [
            {"bairro": "Mooca", "metrica": "pm25", "valor": 48.3, "metodo": "zscore", "score": 4.1},
            {"bairro": "Brás", "metrica": "pm25", "valor": 39.0, "metodo": "zscore", "score": 3.6},
        ],
    },
    "prever_serie": lambda metrica="pm25", horizonte_dias=1, bairro=None: {
        "horizonte_dias": horizonte_dias, "unidade": "µg/m³",
        "amanha": {"d": "2026-12-02", "v": 18.0, "lo": 12.0, "hi": 25.0, "classe": "moderado"},
        "mae": 3.1, "mape": 17.4, "dias_backtest": 60, "intervalo": "90% conformal",
    },
    "perfil_horario": lambda metrica="pm25", dias=30, bairro=None: {
        "pior_hora": 19, "melhor_hora": 6, "media_pior_hora": 24.8, "media_melhor_hora": 10.3,
    },
    "enviar_alerta": lambda mensagem: {"enviado": True},
    "gerar_relatorio_pdf": lambda **kw: {"id": "demo", "status": "gerando",
                                         "url": "/relatorios/demo/pdf"},
}

FERRAMENTAS_FIXAS = [replace(f, funcao=DADOS[f.nome]) for f in FERRAMENTAS]
