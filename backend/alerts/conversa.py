"""Camada de conversa do bot do Telegram: saudação, apresentação, menu e intenções.

Responsabilidade
    Transformar uma mensagem livre ("boa tarde", "quero receber alertas", um toque num botão)
    em uma *intenção* conhecida, e produzir os textos padronizados do bot.

Por que existe separada de ``telegram_bot``
    - É pura (sem rede, sem banco, sem LLM): fácil de testar e de revisar o tom das mensagens.
    - Tudo que é reconhecido aqui custa **0 tokens**. Só o que sobra (``intencao() is None``)
      vai para o Analista de dados, que passa pelo harness (REGRAS_TOKENS.md, REGRAS_AGENTE.md).

Diretrizes de texto (definidas com o dono do produto)
    - Público leigo: sem siglas (PM2.5, OMS sem explicação), sem unidades, sem estatística.
    - Sem emoji. Ênfase só com *negrito* (Markdown do Telegram).
    - Toda mensagem termina orientando o próximo passo.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

#: Fuso usado para a saudação. O público do Radar é de São Paulo, independente de onde o
#: servidor roda (a Vercel usa UTC).
FUSO = ZoneInfo("America/Sao_Paulo")

# --------------------------------------------------------------------------- menu
# O texto de cada botão é enviado pelo Telegram como mensagem comum; por isso os rótulos
# também aparecem em ``BOTOES`` (botão -> intenção) ou caem no Analista como pergunta livre.
BOTAO_AGORA = "Como está o ar agora?"
BOTAO_BAIRRO = "Qual bairro está pior?"
BOTAO_PREVISAO = "Previsão para amanhã"
BOTAO_ALERTAS = "Receber alertas"
BOTAO_PARAR = "Parar alertas"
BOTAO_AJUDA = "Ajuda"

#: Teclado fixo exibido abaixo da caixa de texto (linhas x colunas).
MENU: list[list[str]] = [
    [BOTAO_AGORA],
    [BOTAO_BAIRRO, BOTAO_PREVISAO],
    [BOTAO_ALERTAS, BOTAO_PARAR, BOTAO_AJUDA],
]


# ------------------------------------------------------------------------- textos
def saudacao(agora: datetime | None = None) -> str:
    """Retorna a saudação adequada ao horário de Brasília.

    Faixas: Bom dia (05h00-11h59), Boa tarde (12h00-17h59), Boa noite (18h00-04h59).
    A saudação do usuário é ignorada de propósito: se ele diz "boa tarde" às 21h, o bot
    responde "Boa noite", que é o comportamento esperado de um atendente.

    Args:
        agora: instante de referência (útil em testes). Padrão: agora, no fuso ``FUSO``.

    Returns:
        "Bom dia", "Boa tarde" ou "Boa noite".
    """
    hora = (agora or datetime.now(FUSO)).astimezone(FUSO).hour
    if 5 <= hora < 12:
        return "Bom dia"
    if 12 <= hora < 18:
        return "Boa tarde"
    return "Boa noite"


def boas_vindas(nome: str | None = None, assinou: bool = False, agora: datetime | None = None) -> str:
    """Mensagem padrão de apresentação do bot.

    Usada no primeiro contato, em ``/start`` e sempre que o usuário só cumprimenta.

    Args:
        nome: primeiro nome do usuário no Telegram; omitido se desconhecido.
        assinou: se o usuário já recebe alertas (acrescenta a instrução de como parar).
        agora: instante de referência para a saudação (testes).

    Returns:
        Texto em Markdown do Telegram.
    """
    quem = f", {nome}" if nome else ""
    texto = (
        f"{saudacao(agora)}{quem}!\n"
        "Eu sou o *Radar do Ar*, seu assistente de qualidade do ar em São Paulo. "
        "Estou aqui para te ajudar.\n\n"
        "O que você precisa? Toque num botão abaixo ou me pergunte do seu jeito, por exemplo:\n"
        "- \"Hoje dá para correr no parque?\"\n"
        "- \"Como está o ar na Mooca?\"\n"
        "- \"Vai melhorar amanhã?\""
    )
    if assinou:
        texto += ("\n\nVocê já está recebendo os avisos de poluição. "
                  "Para parar, é só dizer \"parar alertas\".")
    return texto


#: Resposta de ajuda: o que o bot sabe fazer, em linguagem de usuário (sem comandos).
AJUDA = (
    "Posso te ajudar com:\n"
    "- *Ar agora*: \"como está o ar?\"\n"
    "- *Bairros*: \"qual bairro está pior hoje?\"\n"
    "- *Previsão*: \"vai melhorar amanhã?\"\n"
    "- *Comparação*: \"o ar melhorou este mês?\"\n"
    "- *Avisos*: \"receber alertas\" ou \"parar alertas\"\n\n"
    "Pode escrever do seu jeito, eu entendo."
)


# --------------------------------------------------------------------- intenções
def _normalizar(texto: str) -> str:
    """Minúsculas, sem acento, só letras/números e um espaço entre palavras.

    Ex.: "Bom dia, tudo bem?" -> "bom dia tudo bem". Isso deixa as regex de intenção
    simples e tolerantes a pontuação, acentos e espaços duplicados.
    """
    sem_acento = "".join(c for c in unicodedata.normalize("NFKD", texto.lower())
                         if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", sem_acento)).strip()


_SAUDACOES = (r"(oi+|ola|opa|eai|e ai|hey|hello|hi|bom dia|boa tarde|boa noite|boa madrugada|"
              r"salve|tudo bem|tudo bom|start)")

#: Intenções reconhecidas, avaliadas em ordem (a primeira que casar vence).
#: As regex rodam sobre o texto já normalizado por ``_normalizar``.
INTENCOES: list[tuple[str, re.Pattern[str]]] = [
    # só cumprimento (pode repetir: "oi, bom dia"); com pergunta junto não casa e vai ao Analista
    ("saudacao", re.compile(rf"^{_SAUDACOES}( {_SAUDACOES})*( radar| bot| radar do ar)?$")),
    ("parar", re.compile(r"(parar|cancelar|desativar|nao quero( mais)?|sair).{0,20}"
                         r"(alerta|aviso|notifica)|^parar$|^stop$|^sair$")),
    ("assinar", re.compile(r"(receber|quero|ativar|assinar|ligar).{0,20}(alerta|aviso|notifica)|^assinar$")),
    ("agora", re.compile(r"(como (esta|ta) o ar|qualidade do ar (agora|hoje)|ar agora|^agora$)")),
    ("ajuda", re.compile(r"^(ajuda|help|menu|opcoes|comandos)$|o que voce (faz|sabe)|como (funciona|usar)")),
    # agradecimento ou confirmação curta ("pronto", "ok"): não é pergunta, não vai à IA
    ("obrigado", re.compile(r"^(obrigad[oa]|valeu|vlw|obg|brigad[oa]|show|perfeito|otimo|massa)( .*)?$"
                            r"|^(ok|okay|pronto|certo|beleza|blz|entendi|combinado|ta bom|tudo certo|joia)$")),
]

#: Comandos de barra continuam aceitos por compatibilidade (o menu de botões os substitui).
COMANDOS = {"/start": "start", "/assinar": "assinar", "/parar": "parar", "/stop": "parar",
            "/agora": "agora", "/ajuda": "ajuda", "/help": "ajuda", "/menu": "ajuda"}

#: Botões com ação fixa. Os demais (bairro, previsão) são perguntas para o Analista.
BOTOES = {BOTAO_AGORA: "agora", BOTAO_ALERTAS: "assinar", BOTAO_PARAR: "parar", BOTAO_AJUDA: "ajuda"}


def intencao(texto: str | None) -> str | None:
    """Classifica a mensagem sem usar IA.

    Ordem de decisão: botão do menu -> comando de barra -> regex de ``INTENCOES``.

    Args:
        texto: mensagem crua do usuário.

    Returns:
        Uma de ``start``, ``saudacao``, ``assinar``, ``parar``, ``agora``, ``ajuda``,
        ``obrigado``; ou ``None`` quando é uma pergunta livre (deve ir ao Analista).
    """
    bruto = (texto or "").strip()
    if not bruto:
        return "saudacao"
    if bruto in BOTOES:
        return BOTOES[bruto]
    comando = bruto.split()[0].lower().split("@")[0]   # "/start@Radariotbot" -> "/start"
    if comando in COMANDOS:
        return COMANDOS[comando]
    normalizado = _normalizar(bruto)
    for nome, padrao in INTENCOES:
        if padrao.search(normalizado):
            return nome
    return None
