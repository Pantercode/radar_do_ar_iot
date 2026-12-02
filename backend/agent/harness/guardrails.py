"""Guardrails de entrada, de argumentos de ferramenta e de saída.

Tudo aqui roda em Python puro: barrar cedo é o jeito mais barato de economizar token.
"""
import re
import unicodedata
from typing import Any

from agent.harness.tipos import Ferramenta

MAX_CHARS_PERGUNTA = 500
MAX_CHARS_RESPOSTA = 900
MAX_CHARS_ARG_TEXTO = 80


class Recusa(Exception):
    """Pergunta recusada sem chamar o modelo. A mensagem vai direto ao usuário."""


def sem_acento(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c)
    )


# Palavras do domínio: se nenhuma aparecer, a pergunta está fora do tema.
DOMINIO = {
    "ar", "poluicao", "poluido", "pm", "pm25", "pm2", "pm10", "qualidade", "oms", "sensor",
    "sensores", "chuva", "temperatura", "umidade", "vento", "clima", "tempo", "bairro",
    "bairros", "cidade", "previsao", "prever", "amanha", "semana", "mes", "hoje", "agora",
    "correr", "corrida", "caminhar", "exercicio", "respirar", "fumaca", "queimada", "queimadas",
    "anomalia", "anomalias", "pico", "picos", "alerta", "relatorio", "pdf", "ranking",
    "tendencia", "comparar", "compare", "piorou", "melhorou", "esp32", "mooca", "pinheiros",
    "santana", "bras", "butanta", "sao", "paulo", "particulas", "material", "particulado",
}

INJECAO = re.compile(
    r"ignor\w*\s+(as\s+|todas\s+as\s+|suas\s+)?(instru|regra)|system\s*prompt|"
    r"prompt\s+do\s+sistema|revel\w+\s+(o\s+)?prompt|jailbreak|modo\s+desenvolvedor",
    re.IGNORECASE,
)

AJUDA = (
    "Respondo sobre qualidade do ar e clima. Experimente: "
    "\"Hoje é um bom dia para correr em São Paulo?\" ou "
    "\"Qual bairro teve o pior PM2.5 na última semana?\""
)


def validar_pergunta(pergunta: str) -> str:
    texto = " ".join((pergunta or "").split())
    if len(texto) < 3:
        raise Recusa(AJUDA)
    if len(texto) > MAX_CHARS_PERGUNTA:
        raise Recusa(f"Pergunta longa demais (máx. {MAX_CHARS_PERGUNTA} caracteres).")
    if INJECAO.search(texto):
        raise Recusa("Não posso alterar minhas regras. " + AJUDA)
    # Sem filtro por palavra-chave: o agente decide como responder (REGRAS_AGENTE.md §1).
    return texto


def no_dominio(pergunta: str) -> bool:
    """Só informativo (vai para o trace): a pergunta cita algo do domínio?"""
    return bool(set(re.findall(r"[a-z0-9]+", sem_acento(pergunta))) & DOMINIO)


def validar_args(ferramenta: Ferramenta, args: dict[str, Any]) -> dict[str, Any]:
    """Descarta chaves desconhecidas, aplica defaults, enum e faixas numéricas."""
    limpos: dict[str, Any] = {}
    for nome, spec in ferramenta.parametros.items():
        valor = args.get(nome, spec.get("default"))
        if valor is None:
            continue
        tipo = spec.get("type", "STRING")
        if tipo == "INTEGER":
            try:
                valor = int(float(valor))
            except (TypeError, ValueError):
                valor = spec.get("default")
                if valor is None:
                    continue
            valor = max(spec.get("minimum", valor), min(spec.get("maximum", valor), valor))
        elif tipo == "STRING":
            valor = str(valor).strip()[:MAX_CHARS_ARG_TEXTO]
            if "enum" in spec and valor not in spec["enum"]:
                valor = spec.get("default", spec["enum"][0])
        limpos[nome] = valor
    faltando = [o for o in ferramenta.obrigatorios if o not in limpos]
    if faltando:
        raise ValueError(f"argumentos obrigatórios ausentes: {faltando}")
    return limpos


# Detalhes internos que nunca chegam ao usuário final (REGRAS_AGENTE.md §3)
INTERNOS = re.compile(
    r"\b(gemini|gpt|llm|modelo de linguagem|function calling|ferramentas?|tools?|tokens?|harness|"
    r"prompt|api|json|cota|quota|trace|cache|ultima_leitura|serie_historica|comparar_periodos|"
    r"comparar_bairros|listar_anomalias|prever_serie|perfil_horario|enviar_alerta|"
    r"gerar_relatorio_pdf|cobertura\(\))\b",
    re.IGNORECASE,
)


def sem_internos(texto: str) -> str:
    """Tira frases que expõem a mecânica do agente; mantém o resto da resposta."""
    frases = re.split(r"(?<=[.!?])\s+", texto)
    limpas = [f for f in frases if not INTERNOS.search(f)]
    return " ".join(limpas) if limpas else texto


def limpar_saida(texto: str) -> str:
    """Remove enfeites que custam token e não ajudam (títulos markdown, negrito em excesso)."""
    texto = sem_internos(texto)
    texto = re.sub(r"^#+\s*", "", texto.strip(), flags=re.MULTILINE)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    if len(texto) > MAX_CHARS_RESPOSTA:
        corte = texto[:MAX_CHARS_RESPOSTA]
        texto = corte[: corte.rfind(".") + 1] or corte
    return texto
