"""Rotas do agente: chat e consumo de tokens."""
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from agent.gemini_agent import harness, orcamento, perguntar

router = APIRouter()

PERGUNTAS_EXEMPLO = [
    "Hoje é um bom dia para correr ao ar livre em São Paulo?",
    "Qual bairro teve o pior PM2.5 na última semana?",
    "O ar piorou depois das queimadas deste mês?",
    "Compare novembro com outubro",
]


class Pergunta(BaseModel):
    pergunta: str = Field(..., max_length=500)
    sessao_id: str = Field("padrao", max_length=64)
    publico: Literal["leigo", "gestor", "tecnico"] = "leigo"


@router.post("/chat")
def chat(p: Pergunta) -> dict:
    # def síncrono: o FastAPI roda em threadpool, sem travar o event loop
    return perguntar(p.pergunta, sessao_id=p.sessao_id, publico=p.publico).publico()


@router.get("/chat/exemplos")
def exemplos() -> list[str]:
    return PERGUNTAS_EXEMPLO


@router.delete("/chat/{sessao_id}")
def limpar(sessao_id: str) -> dict:
    harness().memoria.limpar(sessao_id)
    return {"ok": True}


@router.get("/agente/consumo")
def consumo() -> dict:
    """Consumo de tokens do dia, orçamento restante e estado da cadeia de modelos."""
    from agent.gemini_agent import llm

    try:
        modelos = llm().status()
    except RuntimeError:
        modelos = []
    return {**orcamento().consumo_hoje(), "modelos": modelos}


@router.get("/telegram/status")
def telegram_status() -> dict:
    """Diagnóstico do Telegram: token, rede, bot e número de assinantes."""
    from alerts.telegram_bot import status

    return status()


@router.post("/telegram/teste")
def telegram_teste() -> dict:
    from alerts import telegram_bot

    ok = telegram_bot.enviar("Teste do Radar do Ar: se você recebeu, os alertas estão funcionando.")
    erro = None if ok else (telegram_bot._ultimo_erro or "sem destinatários: mande /start ao bot")
    return {"enviado": ok, "erro": erro}
