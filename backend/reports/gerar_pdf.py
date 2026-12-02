"""Relatório PDF completo com ReportLab (Python puro: roda igual no Windows, Linux e Render).

Python calcula tudo e desenha os gráficos; os textos das seções são montados a partir dos
números (reports/textos.py). O Gemini escreve só o "em uma frase" — 1 chamada por relatório.
"""
import io
import uuid
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from agent.tools import classificar_pm25
from analytics.filtros import FiltroAnalise
from reports import graficos, textos
from reports.dados_relatorio import coletar

# Fonte com acentos, µ, ³, ρ (vem junto com o matplotlib)
_FONTES = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("Sans", str(_FONTES / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("Sans-B", str(_FONTES / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("Mono", str(_FONTES / "DejaVuSansMono.ttf")))
pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-B", italic="Sans", boldItalic="Sans-B")

NOITE = colors.HexColor("#0B0E13")
CIANO = colors.HexColor("#1596B3")
VIOLETA = colors.HexColor("#7C4DEB")
TEXTO = colors.HexColor("#1B1D21")
SUAVE = colors.HexColor("#6E7178")
LINHA = colors.HexColor("#E3DFD6")
FUNDO = colors.HexColor("#F4F7F9")
SEMAFORO = {"bom": "#2FA87A", "moderado": "#E0A21B", "ruim": "#EA6A1F", "muito ruim": "#D63B3B"}

LARGURA, ALTURA = A4
MARGEM = 16 * mm
UTIL = LARGURA - 2 * MARGEM

E = {
    "h1": ParagraphStyle("h1", fontName="Sans-B", fontSize=21, leading=25, textColor=TEXTO),
    "h2": ParagraphStyle("h2", fontName="Sans-B", fontSize=13.5, leading=17, textColor=TEXTO, spaceBefore=6, spaceAfter=4),
    "sub": ParagraphStyle("sub", fontName="Sans", fontSize=9, leading=12, textColor=SUAVE),
    "rot": ParagraphStyle("rot", fontName="Sans-B", fontSize=7, leading=9, textColor=SUAVE),
    "p": ParagraphStyle("p", fontName="Sans", fontSize=9, leading=13.2, textColor=TEXTO, alignment=TA_LEFT, spaceAfter=3),
    "kpi": ParagraphStyle("kpi", fontName="Sans-B", fontSize=17, leading=20, textColor=TEXTO),
    "frase": ParagraphStyle("frase", fontName="Sans", fontSize=11, leading=15.5, textColor=TEXTO),
    "leg": ParagraphStyle("leg", fontName="Sans", fontSize=7.3, leading=9.5, textColor=SUAVE),
    "cel": ParagraphStyle("cel", fontName="Sans", fontSize=8, leading=10, textColor=TEXTO),
}
NOME = {"pm25": "PM2.5", "pm10": "PM10", "temperatura": "Temperatura", "umidade": "Umidade"}
UNI = textos.UNI


# ------------------------------------------------------------------ peças
def _vazio(largura: float, altura: float, texto: str = "Sem dados suficientes para este gráfico neste recorte."):
    """Caixa padrão no lugar de um gráfico sem dados: o layout do modelo nunca muda."""
    t = Table([[Paragraph(f"<font color='#6E7178'>{texto}</font>", ParagraphStyle(
        "vz", parent=E["leg"], alignment=1))]], colWidths=[largura], rowHeights=[altura])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), FUNDO),
                           ("BOX", (0, 0), (-1, -1), .7, LINHA, None, (3, 2)),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    return t


def _img(png: bytes | None, largura: float, legenda: str | None = None, celula: bool = False,
         max_altura: float | None = None):
    # teto de altura por "vaga" do modelo: cada seção cabe sempre em uma página
    max_altura = max_altura or (52 * mm if celula else 68 * mm)
    if png:
        w, h = ImageReader(io.BytesIO(png)).getSize()
        larg, alt = largura, largura * h / w
        if alt > max_altura:
            larg, alt = larg * max_altura / alt, max_altura
        im = Image(io.BytesIO(png), width=larg, height=alt)
        im.hAlign = "LEFT"
    else:
        im = _vazio(largura, min(largura * (0.5 if celula else 0.28), max_altura))
    partes = [im, Paragraph(legenda, E["leg"])] if legenda else [im]
    if celula:  # dentro de tabela: lista simples (KeepTogether em célula quebra o layout)
        return partes
    return KeepTogether(partes + [Spacer(1, 6)])


def _lado_a_lado(a, b):
    celulas = [[a or "", b or ""]]
    t = Table(celulas, colWidths=[UTIL / 2] * 2)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 4)]))
    return t


def _textos(lista: list[str]):
    return [Paragraph(f"• {t}", E["p"]) for t in lista]


SECOES = [  # modelo padrão: sempre estas seções, nesta ordem
    (1, "Visão geral do período", "Série completa e distribuição dos dias entre as faixas de qualidade do ar"),
    (2, "Quando o ar piora", "Hora do dia, dia da semana e semanas mais críticas"),
    (3, "Comparação com o período anterior", "Mesmo número de dias imediatamente antes"),
    (4, "Bairros", "Quem está pior, quem está melhor e como cada um evoluiu"),
    (5, "Tendência e padrão semanal", "Decomposição da série em tendência, ciclo semanal e ruído"),
    (6, "Relação com o clima", "Temperatura, umidade e chuva no mesmo período"),
    (7, "Previsão", "Próximos dias, com faixa de 90% e o erro real do modelo"),
    (8, "Picos e anomalias", "Eventos detectados automaticamente pelo pipeline"),
]
MODELO = "Modelo padrão Radar do Ar v1.0"


def _secao(numero: int, subtitulo_extra: str | None = None):
    _, titulo, subtitulo = SECOES[numero - 1]
    barra = Table([[Paragraph(f"{numero:02d}", ParagraphStyle(
        "n", fontName="Sans-B", fontSize=9.5, textColor=colors.white, alignment=1)),
        Paragraph(titulo, E["h2"])]], colWidths=[11 * mm, UTIL - 11 * mm])
    barra.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), CIANO), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (1, 0), (1, 0), 8), ("LINEBELOW", (1, 0), (1, 0), .6, LINHA),
    ]))
    # cada seção começa em página nova: o relatório tem sempre a mesma estrutura
    return [PageBreak(), barra, Paragraph(subtitulo_extra or subtitulo, E["sub"]), Spacer(1, 8)]


def _kpis(itens: list[tuple[str, str, str, str]]):
    cels = []
    for rot, valor, nota, cor in itens:
        cels.append([Paragraph(rot.upper(), E["rot"]),
                     Paragraph(f"<font color='{cor}'>{valor}</font>", E["kpi"]),
                     Paragraph(nota, E["leg"])])
    t = Table([cels], colWidths=[UTIL / len(itens)] * len(itens))
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), FUNDO), ("BOX", (0, 0), (-1, -1), .5, LINHA),
        ("INNERGRID", (0, 0), (-1, -1), .5, colors.white), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return t


def _tabela(cab: list[str], linhas: list[list], larguras: list[float] | None = None):
    dados_ = [[Paragraph(f"<b>{c}</b>", E["cel"]) for c in cab]] + [
        [Paragraph(str(v), E["cel"]) for v in linha] for linha in linhas]
    t = Table(dados_, colWidths=larguras or [UTIL / len(cab)] * len(cab), repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), FUNDO), ("LINEBELOW", (0, 0), (-1, 0), .8, CIANO),
        ("LINEBELOW", (0, 1), (-1, -1), .3, LINHA), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def _canvas_padrao(codigo: str, titulo_doc: str):
    """Cabeçalho e rodapé padrão em todas as páginas, com 'Página X de Y' (renderiza em 2 passos)."""
    class CanvasPadrao(Canvas):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._estados = []

        def showPage(self):
            self._estados.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._estados)
            for estado in self._estados:
                self.__dict__.update(estado)
                self._moldura(total)
                super().showPage()
            super().save()

        def _moldura(self, total: int):
            self.saveState()
            self.setFillColor(NOITE)
            self.rect(0, ALTURA - 11 * mm, LARGURA, 11 * mm, fill=1, stroke=0)
            self.setFillColor(CIANO)
            self.rect(0, ALTURA - 11 * mm, 3 * mm, 11 * mm, fill=1, stroke=0)
            self.setFont("Sans-B", 8.5)
            self.setFillColor(colors.white)
            self.drawString(MARGEM, ALTURA - 7 * mm, "RADAR DO AR")
            self.setFont("Sans", 7.5)
            self.setFillColor(colors.HexColor("#9AA3B2"))
            self.drawString(MARGEM + 25 * mm, ALTURA - 7 * mm, "Relatório de qualidade do ar")
            self.drawRightString(LARGURA - MARGEM, ALTURA - 7 * mm, titulo_doc)
            self.setStrokeColor(LINHA)
            self.line(MARGEM, 11 * mm, LARGURA - MARGEM, 11 * mm)
            self.setFont("Sans", 7)
            self.setFillColor(SUAVE)
            self.drawString(MARGEM, 7 * mm, f"{codigo} · {MODELO} · números calculados em Python a partir do banco")
            self.setFont("Sans-B", 7.5)
            self.drawRightString(LARGURA - MARGEM, 7 * mm, f"Página {self._pageNumber} de {total}")
            self.restoreState()
    return CanvasPadrao


# ------------------------------------------------------------- relatório
def _frase_resumo(d) -> str:
    from agent.narrador import narrar

    r, c, p = d["resumo"], d["comparacao"], d["previsao"]
    if not r:
        return textos.resumo_padrao(d)
    dados_ = {"metrica": d["filtro"].metrica, "media": r["media"], "max": r["max"], "dias": r["dias"],
              "dias_acima_oms": r.get("dias_acima"), "variacao_pct": c.get("variacao_pct"),
              "previsao_amanha": (p.get("amanha") or {}).get("v"), "pior_hora": d["perfil"].get("pior_hora")}
    try:
        texto = narrar("resumo em até 2 frases", dados_, d["filtro"].publico)
    except Exception:  # noqa: BLE001 — sem Gemini, o relatório sai mesmo assim
        texto = ""
    if not texto or texto.startswith(("Veja os números", "Texto não gerado", "Não há dados")):
        return textos.resumo_padrao(d)
    return texto


def codigo_relatorio(rid: str | None = None) -> str:
    """Código padrão do relatório: RDA-AAAAMMDD-XXXXXX."""
    sufixo = (rid or uuid.uuid4().hex).replace("-", "")[:6].upper()
    return f"RDA-{datetime.now(timezone.utc):%Y%m%d}-{sufixo}"


def _p_valor(p) -> str:
    if p is None:
        return "—"
    return "< 0,001" if p < 0.001 else textos.n(p, 3)


def gerar(f: FiltroAnalise, secoes: list[str] | None = None, codigo: str | None = None) -> bytes:
    """Gera o relatório no modelo padrão. `secoes` é aceito por compatibilidade, mas o modelo
    padrão sempre traz todas as seções na mesma ordem."""
    codigo = codigo or codigo_relatorio()
    d = coletar(f)
    g = graficos.gerar_todos(d)
    r, c, p = d["resumo"], d["comparacao"], d["previsao"]
    m, u = f.metrica, UNI[f.metrica]
    local = (f.bairro and f"{f.bairro}, {f.cidade or 'São Paulo'}") or f.cidade or (
        "Área selecionada no mapa" if f.tem_area else "Estado de São Paulo")
    periodo = f"{d['ini']:%d/%m/%Y} a {d['fim']:%d/%m/%Y}"
    comparado = f"{d['ini_b']:%d/%m/%Y} a {d['fim_b']:%d/%m/%Y}"
    agora = datetime.now(timezone.utc)
    n = textos.n
    meia = UTIL / 2 - 4

    corpo = []
    # ================================================================ CAPA
    corpo += [Spacer(1, 2), Paragraph("RELATÓRIO DE QUALIDADE DO AR", E["rot"]),
              Paragraph(f"{NOME.get(m, m)} · {local}", E["h1"]),
              Paragraph(f"{periodo} · {r.get('dias', 0)} dias de dados", E["sub"]), Spacer(1, 10)]
    frase = Table([[Paragraph("<b>EM UMA FRASE</b>", E["rot"])], [Paragraph(_frase_resumo(d), E["frase"])]],
                  colWidths=[UTIL])
    frase.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#E7F4F8")),
                               ("LINEBEFORE", (0, 0), (0, -1), 3, CIANO), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                               ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, -1), (-1, -1), 9)]))
    corpo += [frase, Spacer(1, 10)]
    var = c.get("variacao_pct")
    amanha = p.get("amanha") or {}
    corpo.append(_kpis([
        ("Média", f"{n(r.get('media'))} <font size=8>{u}</font>",
         "sem período anterior" if var is None else f"{'▼' if var < 0 else '▲'} {n(abs(var), 0)}% vs. anterior", "#1596B3"),
        ("Máxima diária", n(r.get("max")), f"em {textos.data(r['dia_max'])}" if r else "—", "#EA6A1F"),
        ("Dias acima OMS", str(r["dias_acima"]) if r.get("dias_acima") is not None else "—",
         f"de {r.get('dias', 0)} dias", "#D63B3B"),
        ("Previsão amanhã", n(amanha.get("v")), f"{n(amanha.get('lo'), 0)} a {n(amanha.get('hi'), 0)} (90%)", "#7C4DEB"),
        ("Erro do modelo", n(p.get("mae")), f"MAE · {p.get('dias_backtest', 0)} dias", "#E0A21B"),
    ]))
    corpo.append(Spacer(1, 12))

    # Controle do documento + sumário, lado a lado (fixos em todo relatório)
    controle = _tabela(["Controle do documento", ""], [
        ["Código", f"<b>{codigo}</b>"], ["Modelo", MODELO],
        ["Gerado em", f"{agora:%d/%m/%Y %H:%M} UTC"], ["Métrica", f"{NOME.get(m, m)} ({u})"],
        ["Local", local], ["Período", periodo], ["Comparado com", comparado],
        ["Horizonte da previsão", f"{f.horizonte_dias} dias"], ["Público", f.publico.capitalize()],
        ["Sensores no recorte", str(c.get("n_sensores", "—"))],
        ["Fontes", "Sensor.Community, OpenAQ, INMET, ESP32"],
    ], [32 * mm, meia - 32 * mm])
    sumario = _tabela(["Sumário", "Pág."],
                      [[f"{num:02d} · {tit}", str(num + 1)] for num, tit, _ in SECOES] + [["Anexo técnico", "10"]],
                      [meia - 12 * mm, 12 * mm])
    corpo.append(_lado_a_lado([controle], [sumario]))
    corpo.append(Spacer(1, 12))
    achados = _tabela(["Principais achados"], [[t] for t in textos.achados(d)], [meia])
    fazer = _tabela(["O que fazer"], [[t] for t in textos.recomendacoes(d)], [meia])
    corpo.append(_lado_a_lado([achados], [fazer]))

    # ================================================================ 1
    corpo += _secao(1, f"{periodo} · distribuição dos dias entre as faixas de qualidade do ar")
    corpo += _textos(textos.visao_geral(d))
    corpo.append(_img(g["serie_completa"], UTIL, "Média diária, médias móveis de 7 e 30 dias, limite da OMS "
                                                 "(área vermelha = dias acima) e previsão com faixa de 90%."))
    corpo.append(_lado_a_lado(_img(g["faixas_rosca"], meia, "Dias por faixa de qualidade.", celula=True),
                              _img(g["distribuicao"], meia, "Histograma das médias diárias.", celula=True)))
    corpo.append(_img(g["calendario"], UTIL, "Calendário: verde = bom, amarelo = moderado, laranja = ruim, vermelho = muito ruim.", max_altura=42 * mm))

    # ================================================================ 2
    corpo += _secao(2)
    corpo += _textos(textos.quando_piora(d))
    corpo.append(_lado_a_lado(_img(g["perfil_horario"], meia, "Média por hora (horário de Brasília); contorno = pior hora.", celula=True),
                              _img(g["hora_semana"], meia, "Mapa de calor: hora × dia da semana.", celula=True)))
    corpo.append(_lado_a_lado(_img(g["dia_semana"], meia, "Média por dia da semana (violeta = fim de semana).", celula=True),
                              _img(g["acima_por_semana"], meia, "Dias acima da OMS em cada semana.", celula=True)))

    # ================================================================ 3
    corpo += _secao(3, f"{periodo} contra {comparado}")
    corpo += _textos(textos.comparacao(d))
    corpo.append(_img(g["comparacao"], UTIL, "Linhas: cada dia dos dois períodos lado a lado. Caixas: distribuição de cada período."))
    ic = (c.get("resultado") or {}).get("ic95")
    corpo.append(_tabela(["", "Anterior", "Atual", "Diferença"], [
        ["Média", f"{n(c.get('media_anterior'))} {u}", f"{n(c.get('media_atual'))} {u}",
         f"{n(c['media_atual'] - c['media_anterior'])} {u}" if var is not None else "—"],
        ["Dias acima da OMS", c.get("dias_acima_oms_anterior", "—"), c.get("dias_acima_oms_atual", "—"),
         (c.get("dias_acima_oms_atual") or 0) - (c.get("dias_acima_oms_anterior") or 0) if var is not None else "—"],
        ["IC 95% da diferença", "", "", f"{n(ic[0], 2)} a {n(ic[1], 2)}" if ic else "—"],
    ]))

    # ================================================================ 4
    corpo += _secao(4)
    corpo += _textos(textos.bairros(d))
    corpo.append(_lado_a_lado(_img(g["ranking"], meia, "Média do período por bairro.", celula=True),
                              _img(g["caixas_bairros"], meia, "Distribuição diária por bairro.", celula=True)))
    corpo.append(_img(g["linhas_bairros"], UTIL, "Média móvel de 7 dias de cada bairro."))

    # ================================================================ 5
    corpo += _secao(5)
    corpo += _textos(textos.tendencia(d))
    corpo.append(_img(g["stl"], UTIL, "Decomposição STL robusta (período de 7 dias).", max_altura=120 * mm))

    # ================================================================ 6
    corpo += _secao(6)
    corpo += _textos(textos.clima(d))
    corpo.append(_img(g["clima"], UTIL, "Cada ponto é um dia; a linha é a regressão linear. ρ = correlação de Spearman."))
    corpo.append(_lado_a_lado(_img(g["correlacao"], meia, "Matriz de correlação (Spearman).", celula=True),
                              _img(g["chuva"], meia, "Dias com chuva (≥ 1 mm) × sem chuva.", celula=True)))

    # ================================================================ 7
    corpo += _secao(7, f"Próximos {f.horizonte_dias} dias, com faixa de 90% e o erro real do modelo")
    corpo += _textos(textos.previsao(d))
    corpo.append(_img(g["previsao"], UTIL, "Últimos 30 dias observados e a previsão."))
    corpo.append(_img(g["backtest"], UTIL, "Backtest: o que o modelo previu um dia antes × o que aconteceu, e a distribuição dos erros."))
    linhas = []
    for x in (p.get("previsao") or [])[:14]:
        classe = classificar_pm25(x["v"]) if m == "pm25" else "—"
        cor = SEMAFORO.get(classe, "#6E7178")
        linhas.append([textos.data(x["d"]), f"<b>{n(x['v'])}</b> {u}", f"{n(x['lo'])} a {n(x['hi'])}",
                       f"<font color='{cor}'>● {classe}</font>"])
    corpo.append(_tabela(["Dia", "Previsão", "Faixa de 90%", "Classe"], linhas or [["—", "—", "—", "—"]]))

    # ================================================================ 8
    corpo += _secao(8)
    corpo += _textos(textos.anomalias(d))
    corpo.append(_img(g["anomalias"], UTIL, "Série diária com os eventos (tamanho = intensidade)."))
    corpo.append(_tabela(["Quando", "Local", "Valor", "Tipo", "Score"], [
        [textos.data(e["medido_em"] or e["detectado_em"]), e["bairro"] or e["sensor_id"], f"{n(e['valor'])} {u}",
         "acima da OMS" if e["metodo"] == "limite_oms" else "pico incomum", n(e["score"], 1)]
        for e in d["anomalias"][:12]] or [["—", "Nenhum evento no período", "—", "—", "—"]],
        [24 * mm, 46 * mm, 30 * mm, 38 * mm, UTIL - 138 * mm]))

    # ================================================================ ANEXO
    corpo += [PageBreak(), Paragraph("ANEXO TÉCNICO", E["rot"]), Paragraph("Métodos, testes e premissas", E["h1"]),
              Paragraph("Para conferência por especialistas", E["sub"]), Spacer(1, 8)]
    t, res = d["tendencia"].get("resultado") or {}, c.get("resultado") or {}
    corpo.append(_tabela(["Análise", "Estimativa", "Incerteza / teste", "Método"], [
        ["Diferença de médias", f"{n(res.get('estimativa'), 2)} {u}" if res else "—",
         f"IC95% {n(res['ic95'][0], 2)} a {n(res['ic95'][1], 2)}" if res.get("ic95") else "—",
         "Block bootstrap (blocos de 3 dias, 2 000 reamostragens)"],
        ["Tendência", f"{n(t.get('estimativa'), 3)} {t.get('unidade', '')}" if t else "—",
         f"p {_p_valor(t.get('p_valor'))}" if t else "—", "Mann-Kendall com correção de Yue-Wang + Sen's slope"],
        ["Previsão 1 dia", f"MAE {n(p.get('mae'), 2)} {u}" if "mae" in p else "—",
         f"MAPE {n(p.get('mape'), 1)}%" if "mape" in p else "—", f"{p.get('metodo', '—')} · intervalo conformal 90%"],
        ["Sazonalidade", f"força {n((d['stl'] or {}).get('forca_sazonal', 0) * 100, 0)}%" if d["stl"] else "—", "—",
         "STL robusta, período 7 dias"],
        ["Clima", "ρ de Spearman", "—", "Correlação de postos (robusta a outliers)"],
    ], [34 * mm, 34 * mm, 38 * mm, UTIL - 106 * mm]))
    corpo += [Spacer(1, 10), Paragraph("Premissas e cuidados", E["h2"])]
    corpo += _textos([
        "Dias seguidos de poluição não são independentes: os intervalos usam reamostragem em blocos e o Mann-Kendall corrige a autocorrelação.",
        f"Confiança da comparação: {res.get('confianca', '—')} ({res.get('motivo_confianca', '—')}).",
        "Correlação com o clima indica o que coincide, não causa.",
        "O intervalo de 90% da previsão vem dos erros reais do backtest (conformal), não de uma suposição de normalidade.",
        "Leituras fora de faixas físicas são descartadas no pipeline; anomalias usam z-score robusto (mediana e MAD).",
        "Gráficos sem dados suficientes aparecem como caixa tracejada para manter o modelo padrão.",
    ])
    corpo += [Spacer(1, 6), Paragraph("Glossário", E["h2"])]
    corpo += _textos([
        "<b>PM2.5 / PM10</b>: partículas com até 2,5 e 10 micrômetros, que entram no pulmão.",
        "<b>Limite da OMS</b>: diretriz de 2021 para a média de 24 h (PM2.5 = 15 µg/m³, PM10 = 45 µg/m³).",
        "<b>IC 95%</b>: faixa onde o valor verdadeiro deve estar, com 95% de confiança.",
        "<b>MAE</b>: erro médio absoluto da previsão, na mesma unidade da medida.",
        "<b>ρ (rô)</b>: correlação de -1 a +1; perto de 0 = pouca relação.",
    ])
    corpo += [Spacer(1, 6), Paragraph("Fontes e responsabilidade", E["h2"]), Paragraph(
        "Sensor.Community (sensores comunitários), OpenAQ (estações oficiais), INMET (clima) e ESP32 próprio. "
        "Todos os números, tabelas e gráficos são calculados em Python a partir do banco; o Gemini escreve apenas "
        f"o texto \"em uma frase\" da capa, com os números verificados automaticamente. Documento {codigo}.", E["p"])]

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=MARGEM, rightMargin=MARGEM, topMargin=17 * mm,
                            bottomMargin=16 * mm, title=f"{codigo} · Radar do Ar · {NOME.get(m, m)} · {local}",
                            author="Radar do Ar", subject=MODELO)
    doc.build([x for x in corpo if x is not None],
              canvasmaker=_canvas_padrao(codigo, f"{NOME.get(m, m)} · {local} · {periodo}"))
    return buf.getvalue()


if __name__ == "__main__":  # python -m reports.gerar_pdf  → gera um exemplo local
    destino = Path("var") / "exemplo.pdf"
    destino.parent.mkdir(exist_ok=True)
    destino.write_bytes(gerar(FiltroAnalise(dias=90, horizonte_dias=7)))
    print(f"ok: {destino}")
