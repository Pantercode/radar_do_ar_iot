"""Ferramentas que o Gemini pode chamar. Todo número vem daqui, nunca do modelo.

Regras (REGRAS_TOKENS.md): descrição de 1 linha, parâmetros curtos, retorno já resumido
em Python (média, máx., classe) — o modelo só interpreta.
"""
from agent.harness.tipos import Ferramenta
from analytics import comparacoes, previsao
from analytics.filtros import FiltroAnalise
from core.config import get_settings
from core.db import consultar
from core.models import UNIDADES
from pipeline.anomalies import LIMITE_OMS_PM25_24H

METRICAS = ["pm25", "pm10", "temperatura", "umidade", "chuva"]

# Faixas de PM2.5 (µg/m³) pelos níveis da OMS 2021: diretriz e metas intermediárias
FAIXAS_PM25 = [(15.0, "bom"), (37.5, "moderado"), (75.0, "ruim"), (float("inf"), "muito ruim")]


def classificar_pm25(valor: float) -> str:
    return next(nome for teto, nome in FAIXAS_PM25 if valor <= teto)


def _filtro(metrica: str = "pm25", bairro: str | None = None, dias: int = 30, **kw) -> FiltroAnalise:
    return FiltroAnalise(metrica=metrica, bairro=bairro or None, dias=dias, **kw)


# --------------------------------------------------------------------- funções
def ultima_leitura(cidade: str | None = None, metrica: str = "pm25") -> dict:
    cidade = cidade or get_settings().cidade_padrao
    linhas = consultar(
        """
        SELECT DISTINCT ON (l.sensor_id) l.sensor_id, s.bairro, l.valor, l.medido_em
        FROM leituras l JOIN sensores s USING (sensor_id)
        WHERE l.metrica = :m AND l.medido_em > now() - interval '2 hours'
          AND s.cidade ILIKE :c
        ORDER BY l.sensor_id, l.medido_em DESC
        """,
        m=metrica, c=cidade,
    )
    if not linhas:
        return {"erro": f"sem leituras de {metrica} em {cidade} nas últimas 2 h"}
    valores = sorted(r["valor"] for r in linhas)
    mediana = valores[len(valores) // 2]
    saida = {
        "cidade": cidade, "metrica": metrica, "unidade": UNIDADES[metrica],
        "mediana": mediana, "max": valores[-1], "n_sensores": len(valores),
        "atualizado_em": max(r["medido_em"] for r in linhas),
    }
    if metrica == "pm25":
        saida |= {"classe": classificar_pm25(mediana), "limite_oms_24h": LIMITE_OMS_PM25_24H}
    return saida


def serie_historica(metrica: str = "pm25", dias: int = 7, bairro: str | None = None,
                    sensor_id: str | None = None) -> dict:
    return comparacoes.tendencia(_filtro(metrica, bairro, dias, sensor_id=sensor_id or None))


def comparar_periodos(metrica: str = "pm25", dias: int = 30, bairro: str | None = None,
                      comparacao: str = "periodo_anterior") -> dict:
    return comparacoes.comparar_periodos(_filtro(metrica, bairro, dias, comparacao=comparacao))


def listar_anomalias(horas: int = 24) -> dict:
    linhas = consultar(
        """
        SELECT a.medido_em, a.sensor_id, s.bairro, a.metrica, a.valor, a.score, a.metodo
        FROM anomalias a LEFT JOIN sensores s USING (sensor_id)
        WHERE a.detectado_em > now() - make_interval(hours => :h)
        ORDER BY a.score DESC LIMIT 8
        """,
        h=horas,
    )
    return {"horas": horas, "total": len(linhas), "eventos": linhas}


def _ranking(metrica: str, dias: int, cidade: str | None, nivel: str) -> dict:
    """Ranking do pior para o melhor, com a chave do rótulo explícita (``bairro`` ou ``cidade``).

    A chave explícita evita que o modelo chame uma cidade de bairro (bug real observado no bot).
    """
    from analytics.dados import media_por_bairro

    f = _filtro(metrica, None, dias, cidade=cidade)
    ini, fim = f.periodo()
    ranking = []
    for r in media_por_bairro(f, ini, fim, nivel=nivel)[:10]:
        item = {nivel: r["bairro"], "media": r["media"], "sensores": r["sensores"]}
        if metrica == "pm25":
            item["classe"] = classificar_pm25(r["media"])
        ranking.append(item)
    return {"metrica": metrica, "unidade": UNIDADES[metrica], "periodo": f"{ini}..{fim}",
            "agrupado_por": nivel, "local": cidade or "estado de São Paulo",
            "ranking_pior_para_melhor": ranking}


def comparar_bairros(metrica: str = "pm25", dias: int = 7, cidade: str = "São Paulo") -> dict:
    """Ranking dos bairros (e pontos) de uma cidade; padrão: capital."""
    return _ranking(metrica, dias, cidade, "bairro")


def comparar_cidades(metrica: str = "pm25", dias: int = 7) -> dict:
    """Ranking das cidades do estado de São Paulo."""
    return _ranking(metrica, dias, None, "cidade")


def prever_serie(metrica: str = "pm25", horizonte_dias: int = 1, bairro: str | None = None) -> dict:
    r = previsao.prever(_filtro(metrica, bairro, 60, horizonte_dias=horizonte_dias))
    if "previsao" in r and metrica == "pm25":
        for p in r["previsao"]:
            p["classe"] = classificar_pm25(p["v"])
    return r


def perfil_horario(metrica: str = "pm25", dias: int = 30, bairro: str | None = None) -> dict:
    r = comparacoes.perfil_horario(_filtro(metrica, bairro, dias))
    r.pop("por_hora", None)  # o modelo só precisa do pior/melhor horário
    return r


def cobertura() -> dict:
    """O que o Radar do Ar tem de dados: cidades, bairros, métricas, período e sensores."""
    cidades = consultar("""
        SELECT s.cidade, count(DISTINCT s.sensor_id) AS sensores,
               array_remove(array_agg(DISTINCT s.bairro), NULL) AS bairros,
               array_agg(DISTINCT s.fonte) AS fontes
        FROM sensores s WHERE s.ativo GROUP BY 1 ORDER BY 2 DESC""")
    metricas = consultar("""
        SELECT metrica, min(dia)::date AS desde, max(dia)::date AS ate
        FROM leituras_dia GROUP BY 1 ORDER BY 1""")
    return {"cidades": cidades, "metricas": metricas,
            "observacao": "só há dados das cidades listadas; outras regiões não são monitoradas"}


def enviar_alerta(mensagem: str) -> dict:
    from alerts.telegram_bot import enviar

    return {"enviado": enviar(mensagem)}


def gerar_relatorio_pdf(metrica: str = "pm25", dias: int = 30, bairro: str | None = None,
                        publico: str = "leigo") -> dict:
    from reports.fila import criar_relatorio

    rid = criar_relatorio(_filtro(metrica, bairro, dias, publico=publico))
    return {"id": rid, "status": "gerando", "url": f"/relatorios/{rid}/pdf"}


# ------------------------------------------------------------------- registro
_M = {"type": "STRING", "enum": METRICAS, "default": "pm25"}
_B = {"type": "STRING", "description": "opcional; vazio = cidade toda"}

FERRAMENTAS: list[Ferramenta] = [
    Ferramenta("ultima_leitura", "Qualidade do ar agora (mediana dos sensores, últimas 2 h).",
               {"cidade": {"type": "STRING"}, "metrica": _M}, ultima_leitura),
    Ferramenta("serie_historica", "Série diária e tendência (Mann-Kendall) de N dias.",
               {"metrica": _M, "dias": {"type": "INTEGER", "minimum": 3, "maximum": 365,
                                        "default": 7}, "bairro": _B}, serie_historica),
    Ferramenta("comparar_periodos", "Compara período atual com anterior ou ano anterior.",
               {"metrica": _M, "dias": {"type": "INTEGER", "minimum": 3, "maximum": 365,
                                        "default": 30}, "bairro": _B,
                "comparacao": {"type": "STRING", "enum": ["periodo_anterior", "ano_anterior"],
                               "default": "periodo_anterior"}}, comparar_periodos),
    Ferramenta("comparar_bairros", "Ranking de bairros de uma cidade (padrão: capital) em N dias.",
               {"metrica": _M, "dias": {"type": "INTEGER", "minimum": 1, "maximum": 365, "default": 7},
                "cidade": {"type": "STRING", "default": "São Paulo"}}, comparar_bairros),
    Ferramenta("comparar_cidades", "Ranking das cidades do estado de SP em N dias.",
               {"metrica": _M, "dias": {"type": "INTEGER", "minimum": 1, "maximum": 365, "default": 7}},
               comparar_cidades),
    Ferramenta("listar_anomalias", "Picos e eventos acima do limite nas últimas N horas.",
               {"horas": {"type": "INTEGER", "minimum": 1, "maximum": 168, "default": 24}},
               listar_anomalias),
    Ferramenta("prever_serie", "Previsão diária com intervalo de 90% e erro do backtest.",
               {"metrica": _M, "horizonte_dias": {"type": "INTEGER", "minimum": 1,
                                                  "maximum": 30, "default": 1}, "bairro": _B},
               prever_serie),
    Ferramenta("perfil_horario", "Pior e melhor horário do dia em N dias.",
               {"metrica": _M, "dias": {"type": "INTEGER", "minimum": 3, "maximum": 365,
                                        "default": 30}, "bairro": _B}, perfil_horario),
    Ferramenta("cobertura", "Quais cidades, bairros, métricas e período o Radar tem dados.", {}, cobertura),
    Ferramenta("enviar_alerta", "Envia alerta curto no Telegram.",
               {"mensagem": {"type": "STRING"}}, enviar_alerta, obrigatorios=("mensagem",),
               efeito_colateral=True),
    Ferramenta("gerar_relatorio_pdf", "Gera relatório PDF e devolve o link.",
               {"metrica": _M, "dias": {"type": "INTEGER", "minimum": 7, "maximum": 365,
                                        "default": 30}, "bairro": _B,
                "publico": {"type": "STRING", "enum": ["leigo", "gestor", "tecnico"],
                            "default": "leigo"}},
               gerar_relatorio_pdf, efeito_colateral=True),
]
