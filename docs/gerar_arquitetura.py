"""Gera docs/img/arquitetura.svg: o organograma da arquitetura do Radar do Ar, do sensor ao Telegram.

Python puro (sem dependências). Uso:  python docs/gerar_arquitetura.py
Depois, para PNG:  abra o SVG no navegador ou use o Edge headless (ver README).
"""
from pathlib import Path
from xml.sax.saxutils import escape

W, H = 1760, 2140
X0, CW = 130, 1590          # início e largura da área de conteúdo (à esquerda ficam as faixas)
FONTE = "Inter, 'Segoe UI', Arial, sans-serif"

COR = {
    "cpp": "#F97316", "py": "#2F7BF6", "sql": "#22C55E", "js": "#22B8D9",
    "ia": "#8B5CF6", "ext": "#8A93A3", "infra": "#64748B", "tg": "#2AABEE",
}
ROTULO = {"cpp": "C++", "py": "Python", "sql": "SQL", "js": "JavaScript", "ia": "IA",
          "ext": "Serviço externo", "infra": "Infra", "tg": "Telegram"}

svg: list[str] = []


def t(x, y, texto, tam=13, cor="#E8ECF1", peso=400, ancora="start", extra=""):
    svg.append(f'<text x="{x}" y="{y}" font-family="{FONTE}" font-size="{tam}" fill="{cor}" '
               f'font-weight="{peso}" text-anchor="{ancora}" {extra}>{escape(texto)}</text>')


def largura_texto(texto, tam):
    return len(texto) * tam * 0.56


def chips(x, y, w, itens, cor, tam=11.5, alt=22):
    """Pílulas em fluxo; devolve o y final."""
    cx, cy = x, y
    for item in itens:
        lw = largura_texto(item, tam) + 18
        if cx + lw > x + w:
            cx, cy = x, cy + alt + 6
        svg.append(f'<rect x="{cx}" y="{cy}" width="{lw}" height="{alt}" rx="11" fill="{cor}" fill-opacity=".14" '
                   f'stroke="{cor}" stroke-opacity=".45"/>')
        t(cx + lw / 2, cy + alt / 2 + 4, item, tam, "#E8ECF1", 500, "middle")
        cx += lw + 6
    return cy + alt


def caixa(x, y, w, h, titulo, sub, tipo, itens=(), icone=""):
    c = COR[tipo]
    svg.append(f'<rect x="{x + 4}" y="{y + 6}" width="{w}" height="{h}" rx="16" fill="#000" fill-opacity=".35"/>')
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="url(#vidro)" stroke="{c}" '
               f'stroke-opacity=".55" stroke-width="1.4"/>')
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="5" rx="2.5" fill="{c}"/>')
    t(x + 18, y + 32, f"{icone}  {titulo}" if icone else titulo, 16.5, "#FFFFFF", 700)
    rot = ROTULO[tipo]
    lw = largura_texto(rot, 10.5) + 16
    svg.append(f'<rect x="{x + w - lw - 14}" y="{y + 16}" width="{lw}" height="20" rx="10" fill="{c}" fill-opacity=".9"/>')
    t(x + w - lw / 2 - 14, y + 30, rot, 10.5, "#07090D", 700, "middle")
    if sub:
        t(x + 18, y + 52, sub, 12, "#9AA3B2")
    if itens:
        chips(x + 18, y + 66, w - 36, itens, c)


def seta(x1, y1, x2, y2, rotulo="", cor="#5B6575", meio=None, duplo=False):
    """Seta ortogonal: desce, anda na horizontal e desce de novo."""
    ym = meio if meio is not None else (y1 + y2) / 2
    if x1 == x2:
        d = f"M{x1},{y1} V{y2}"
    elif y1 == y2:
        d = f"M{x1},{y1} H{x2}"
    else:
        d = f"M{x1},{y1} V{ym} H{x2} V{y2}"
    inicio = 'marker-start="url(#ponta-ini)"' if duplo else ""
    svg.append(f'<path d="{d}" fill="none" stroke="{cor}" stroke-width="2" marker-end="url(#ponta)" {inicio}/>')
    if rotulo:
        lx = (x1 + x2) / 2 if y1 == y2 else x2
        ly = y1 - 0 if y1 == y2 else ym
        lw = largura_texto(rotulo, 10.5) + 16
        svg.append(f'<rect x="{lx - lw / 2}" y="{ly - 11}" width="{lw}" height="21" rx="10.5" fill="#0D1117" '
                   f'stroke="{cor}" stroke-opacity=".9"/>')
        t(lx, ly + 4, rotulo, 10.5, "#C9D1DB", 600, "middle")


def faixa(y, h, numero, nome, cor):
    svg.append(f'<rect x="34" y="{y}" width="72" height="{h}" rx="14" fill="{cor}" fill-opacity=".10" '
               f'stroke="{cor}" stroke-opacity=".35"/>')
    t(70, y + 30, numero, 18, cor, 800, "middle")
    cx, cy = 70, y + h / 2 + 18
    t(cx, cy, nome, 11.5, "#C9D1DB", 700, "middle", f'transform="rotate(-90 {cx} {cy})" letter-spacing="1.2"')


def col(ini, larg):
    """Coluna proporcional da área de conteúdo (0..1)."""
    return X0 + CW * ini, CW * larg


# ======================================================================= base
svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
svg.append("""<defs>
  <linearGradient id="fundo" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0B0E14"/><stop offset="1" stop-color="#07090D"/></linearGradient>
  <linearGradient id="vidro" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1A1F29"/><stop offset="1" stop-color="#11151C"/></linearGradient>
  <radialGradient id="brilho" cx=".5" cy="0" r=".8"><stop offset="0" stop-color="#22B8D9" stop-opacity=".16"/><stop offset="1" stop-color="#22B8D9" stop-opacity="0"/></radialGradient>
  <marker id="ponta" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#7A8596"/></marker>
  <marker id="ponta-ini" viewBox="0 0 10 10" refX="1" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M10,0 L0,5 L10,10 z" fill="#7A8596"/></marker>
  <pattern id="grade" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0 L0 0 0 40" fill="none" stroke="#FFFFFF" stroke-opacity=".025"/></pattern>
</defs>""")
svg.append(f'<rect width="{W}" height="{H}" fill="url(#fundo)"/><rect width="{W}" height="{H}" fill="url(#grade)"/>')
svg.append(f'<rect width="{W}" height="420" fill="url(#brilho)"/>')

# título + legenda
t(X0, 62, "Radar do Ar · Arquitetura completa", 34, "#FFFFFF", 800)
t(X0, 92, "Do sensor ao Telegram: fontes, ingestão, pipeline, banco, inteligência, serviços, canais e infraestrutura",
  15, "#9AA3B2")
lx = X0
for tipo in ("cpp", "py", "sql", "js", "ia", "tg", "ext", "infra"):
    c, rot = COR[tipo], ROTULO[tipo]
    svg.append(f'<rect x="{lx}" y="114" width="14" height="14" rx="4" fill="{c}"/>')
    t(lx + 20, 126, rot, 12.5, "#C9D1DB", 600)
    lx += largura_texto(rot, 12.5) + 44

# ============================================================ 01 · FONTES
Y1, H1 = 170, 150
faixa(Y1, H1, "01", "FONTES", COR["cpp"])
g, n = 16, 6
bw = (CW - g * (n - 1)) / n
fx = [X0 + i * (bw + g) for i in range(n)]
caixa(fx[0], Y1, bw, H1, "ESP32 físico", "Firmware · PlatformIO / Wokwi", "cpp",
      ["C++", "Arduino", "PubSubClient", "ArduinoJson", "DHT22", "PMS5003"])
caixa(fx[1], Y1, bw, H1, "Simulador ESP32", "C++17 · MQTT 3.1.1 escrito à mão", "cpp",
      ["C++17", "g++ Alpine", "Docker", "sockets TCP", "4 dispositivos"])
caixa(fx[2], Y1, bw, H1, "Sensor.Community", "Sensores comunitários · 5 min", "ext",
      ["HTTP/JSON", "sem chave", "PM2.5", "PM10"])
caixa(fx[3], Y1, bw, H1, "OpenAQ v3", "Estações oficiais · 30 min", "ext",
      ["X-API-Key", "bbox", "60 req/min", "429"])
caixa(fx[4], Y1, bw, H1, "INMET", "Estações automáticas · 1 h", "ext",
      ["temperatura", "umidade", "chuva", "vento"])
caixa(fx[5], Y1, bw, H1, "Open-Meteo (CAMS)", "Modelo regional · 50 cidades · 1 h", "ext",
      ["PM2.5", "PM10", "clima", "92 dias"])

# ============================================================ 02 · INGESTÃO
Y2, H2 = 400, 150
faixa(Y2, H2, "02", "INGESTÃO", COR["py"])
bx, bw2 = X0, bw * 2 + g
caixa(bx, Y2, bw2, H2, "Broker MQTT", "Mosquitto (local) · HiveMQ Cloud TLS 8883 (Render)", "infra",
      ["MQTT 3.1.1", "radar/+/leituras", "QoS 0", "TLS", "Docker"])
wx, ww = fx[2], X0 + CW - fx[2]
caixa(wx, Y2, ww, H2, "Worker de ingestão", "ingestion/ · um coletor por fonte + consumidor MQTT", "py",
      ["httpx", "paho-mqtt", "APScheduler", "Pydantic Leitura", "cidade por coordenada", "retry 429/5xx"])
for i in (0, 1):
    seta(fx[i] + bw / 2, Y1 + H1, fx[i] + bw / 2 if i == 0 else bx + bw2 * .75, Y2, "MQTT · JSON" if i == 0 else "")
for i in (2, 3, 4, 5):
    seta(fx[i] + bw / 2, Y1 + H1, fx[i] + bw / 2, Y2, "HTTPS · JSON" if i == 3 else "")
seta(bx + bw2, Y2 + 75, wx, Y2 + 75, "assina")

# ============================================================ 03 · PIPELINE
Y3, H3 = 620, 150
faixa(Y3, H3, "03", "PIPELINE", COR["py"])
caixa(X0, Y3, CW, H3, "Pipeline de dados", "pipeline/ · cada leitura passa pelas 4 etapas", "py")
passos = [("normalize.py", "UTC · faixas físicas · dedupe"), ("storage.py", "upsert idempotente"),
          ("aggregate.py", "médias por hora e dia"), ("anomalies.py", "z-score robusto + limite OMS")]
pw, pg = (CW - 36 - 3 * 44) / 4, 44
for i, (nome, desc) in enumerate(passos):
    px = X0 + 18 + i * (pw + pg)
    svg.append(f'<rect x="{px}" y="{Y3 + 68}" width="{pw}" height="62" rx="12" fill="#2F7BF6" fill-opacity=".12" '
               f'stroke="#2F7BF6" stroke-opacity=".5"/>')
    t(px + 14, Y3 + 92, nome, 14, "#FFFFFF", 700)
    t(px + 14, Y3 + 114, desc, 12, "#9AA3B2")
    if i < 3:
        seta(px + pw + 4, Y3 + 99, px + pw + pg - 4, Y3 + 99)
seta(wx + ww / 2, Y2 + H2, wx + ww / 2, Y3, "Leitura (Pydantic)")

# ============================================================ 04 · BANCO
Y4, H4 = 840, 150
faixa(Y4, H4, "04", "DADOS", COR["sql"])
caixa(X0, Y4, CW, H4, "PostgreSQL 16 + TimescaleDB",
      "SQLAlchemy + psycopg · no Render: Postgres puro + materialized views (db/init.py escolhe sozinho)", "sql",
      ["sensores (50 cidades)", "leituras (hypertable)", "leituras_hora", "leituras_dia (continuous aggregates)",
       "anomalias", "relatorios (PDF em BYTEA)", "assinantes (Telegram)"])
seta(X0 + CW / 2, Y3 + H3, X0 + CW / 2, Y4, "INSERT · SQL")

# ============================================================ 05 · INTELIGÊNCIA
Y5, H5 = 1060, 330
faixa(Y5, H5, "05", "INTELIGÊNCIA", COR["ia"])
ax, aw = col(0, .25)
caixa(ax, Y5, aw, H5, "Análises estatísticas", "analytics/ · Python calcula, a IA não", "py",
      ["pandas", "numpy", "statsmodels STL", "statsforecast AutoETS", "Mann-Kendall + Sen",
       "block bootstrap", "conformal 90%", "backtest MAE/MAPE", "FiltroAnalise"])
gx, gw = col(.265, .47)
caixa(gx, Y5, gw, H5, "Analista de dados · Agente com Harness",
      "agent/ · google-genai · function calling manual · REGRAS_TOKENS.md + REGRAS_AGENTE.md", "ia")
t(gx + 18, Y5 + 82, "HARNESS", 10.5, "#B9A4FF", 800, extra='letter-spacing="1.5"')
yh = chips(gx + 18, Y5 + 92, gw - 36,
           ["guardrails", "cache", "orçamento", "roteador", "memória", "cadeia de modelos + disjuntor",
            "compactador", "verificador de números", "retry", "tracer", "evals"], COR["ia"])
t(gx + 18, yh + 26, "FERRAMENTAS", 10.5, "#B9A4FF", 800, extra='letter-spacing="1.5"')
chips(gx + 18, yh + 36, gw - 36,
      ["ultima_leitura", "serie_historica", "comparar_periodos", "comparar_bairros", "listar_anomalias",
       "prever_serie", "perfil_horario", "cobertura", "enviar_alerta", "gerar_relatorio_pdf"], "#A78BFA")
ex, ew = col(.75, .25)
caixa(ex, Y5, ew, 150, "Google Gemini API", "escolha automática e invisível", "ext",
      ["3.8-flash (forte)", "3.5-flash-lite (leve)", "3.1-flash-lite (reserva)"])
caixa(ex, Y5 + 180, ew, 150, "Relatório PDF", "reports/ · Modelo padrão v1.0", "py",
      ["ReportLab", "matplotlib", "19 gráficos", "10 páginas", "código RDA"])
seta(ax + aw / 2, Y4 + H4, ax + aw / 2, Y5, "SQL")
seta(gx + gw / 2, Y4 + H4, gx + gw / 2, Y5, "consultas das ferramentas")
seta(ax + aw, Y5 + 300, gx, Y5 + 300, "resultados")
seta(gx + gw, Y5 + 138, ex, Y5 + 138, "function calling", duplo=True)
seta(gx + gw, Y5 + 318, ex, Y5 + 318, "resumo")

# ============================================================ 06 · SERVIÇOS
Y6, H6 = 1480, 150
faixa(Y6, H6, "06", "SERVIÇOS", COR["py"])
sx1, sw1 = col(0, .37)
sx2, sw2 = col(.385, .35)
sx3, sw3 = col(.75, .25)
caixa(sx1, Y6, sw1, H6, "API FastAPI", "api/ · uvicorn · também serve o site em :8000", "py",
      ["REST", "WebSocket /ao-vivo", "/chat", "/painel", "/relatorios", "/telegram/status"])
caixa(sx2, Y6, sw2, H6, "Bot do Telegram", "alerts/ · @Radariotbot · conversa padronizada", "tg",
      ["Telethon (MTProto)", "Bot API (httpx)", "saudação pelo horário", "menu de botões", "linguagem simples", "0 tokens no padrão"])
caixa(sx3, Y6, sw3, H6, "Alertas automáticos", "template · 0 tokens · a cada 10 min", "py",
      ["anomalias", "limite OMS", "todos os assinantes"])
seta(gx + gw * .3, Y5 + H5, sx1 + sw1 / 2, Y6, "respostas do chat")
seta(gx + gw * .8, Y5 + H5, sx2 + sw2 / 2, Y6, "perguntas do bot", duplo=True)
seta(ex + ew / 2, Y5 + H5, sx3 + sw3 / 2 + 40, Y6, "")
seta(sx3, Y6 + 75, sx2 + sw2, Y6 + 75, "envia")

# ============================================================ 07 · CANAIS
Y7, H7 = 1720, 150
faixa(Y7, H7, "07", "USUÁRIOS", COR["js"])
caixa(sx1, Y7, sw1, H7, "Dashboard web", "frontend/ · responsivo (celular, tablet, desktop) · 7 telas", "js",
      ["React 18", "Vite", "Tailwind", "MapLibre GL", "ECharts", "WebSocket"])
caixa(sx2, Y7, sw2, H7, "Telegram", "app oficial / Unigram · celular e computador", "tg",
      ["MTProto 149.154.x.x", "assinantes", "alertas", "perguntas em português"])
caixa(sx3, Y7, sw3, H7, "Download do PDF", "baixado pelo dashboard", "ext",
      ["10 páginas", "19 gráficos", "código RDA"])
seta(sx1 + sw1 / 2, Y6 + H6, sx1 + sw1 / 2, Y7, "REST + WebSocket", duplo=True)
seta(sx2 + sw2 / 2, Y6 + H6, sx2 + sw2 / 2, Y7, "MTProto", duplo=True)
seta(sx1 + sw1 * .85, Y6 + H6, sx3 + sw3 / 2, Y7, "GET /relatorios/{id}/pdf", meio=Y6 + H6 + 22)

# ============================================================ 08 · INFRA
Y8, H8 = 1960, 120
faixa(Y8, H8, "08", "INFRA", COR["infra"])
caixa(X0, Y8, CW, H8, "Infraestrutura, qualidade e segurança",
      "um docker compose up sobe tudo localmente · Blueprint para o Render · segredos só no .env", "infra",
      ["Docker Compose", "GitHub Actions: ruff · pytest · build · evals", "Render: web · worker · static · postgres",
       "64 testes", "evals 100%", ".env fora do Git", "Wokwi", "PlatformIO"])

svg.append("</svg>")
destino = Path(__file__).parent / "img" / "arquitetura.svg"
destino.parent.mkdir(parents=True, exist_ok=True)
destino.write_text("\n".join(svg), encoding="utf-8")
print(f"ok: {destino}")
