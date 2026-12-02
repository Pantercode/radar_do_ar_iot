"""Rotas de operação para ambientes sem processo permanente (Vercel).

Na Vercel não existe worker 24 h. O que o ``ingestion.scheduler`` faz localmente vira
endpoints acionados de fora:

    =====================================  ==========================================  ======================
    Rota                                   O que faz                                   Quem chama
    =====================================  ==========================================  ======================
    POST /tarefas/instalar                 aplica o schema no banco (idempotente)      você, 1x após o deploy
    GET|POST /tarefas/coletar              coleta + agregados + anomalias + alertas   GitHub Actions (1 h) e
                                                                                       Vercel Cron (diário)
    POST /tarefas/telegram/configurar      registra o webhook do bot no Telegram      você, 1x
    POST /telegram/webhook                 recebe cada mensagem do bot e responde     Telegram
    POST /dispositivos/leituras            ESP32 grava leituras por HTTP (sem MQTT)   dispositivo
    =====================================  ==========================================  ======================

Segurança
    - ``/tarefas/*``: ``Authorization: Bearer <CRON_SECRET>`` (a Vercel envia esse header
      automaticamente nos crons; o GitHub Actions envia o mesmo).
    - Webhook: o Telegram devolve o ``secret_token`` registrado no header
      ``X-Telegram-Bot-Api-Secret-Token``; sem ele, a requisição é recusada.
    - Dispositivos: header ``X-Device-Token`` igual a ``DEVICE_TOKEN``.
    Todas as comparações usam ``hmac.compare_digest`` (tempo constante).
"""
from __future__ import annotations

import hmac
import json
import logging
import time

from fastapi import APIRouter, Header, HTTPException, Request

from core.config import get_settings

router = APIRouter()
log = logging.getLogger(__name__)


def _confere(recebido: str | None, esperado: str, nome: str) -> None:
    """Valida um segredo em tempo constante. Segredo não configurado = rota desligada (503)."""
    if not esperado:
        raise HTTPException(503, f"{nome} não configurado no servidor")
    if not recebido or not hmac.compare_digest(recebido.encode(), esperado.encode()):
        raise HTTPException(401, "não autorizado")


def _autorizar_cron(authorization: str | None) -> None:
    token = (authorization or "").removeprefix("Bearer ").strip()
    _confere(token, get_settings().cron_secret, "CRON_SECRET")


# ===================================================================== tarefas
@router.post("/tarefas/instalar")
def instalar(authorization: str | None = Header(None)) -> dict:
    """Aplica o schema (tabelas + agregados). Seguro de rodar quantas vezes quiser."""
    _autorizar_cron(authorization)
    from db.init import init

    return {"ok": True, "modo": init()}


@router.api_route("/tarefas/coletar", methods=["GET", "POST"])
def coletar(authorization: str | None = Header(None), dias: int = 1) -> dict:
    """Uma rodada completa do pipeline: todos os coletores e depois o pós-processamento.

    Args:
        dias: dias de histórico do modelo (1 na rotina). Para a carga inicial de 92 dias,
            prefira rodar localmente ``python -m ingestion.open_meteo --historico`` apontando
            ``DATABASE_URL`` para o banco de produção: são ~550 mil linhas, além do limite
            de tempo de uma função serverless.
    """
    _autorizar_cron(authorization)
    from pipeline.tarefas import coletar_tudo, pos_processar

    inicio = time.perf_counter()
    coleta = coletar_tudo(dias_modelo=max(1, min(dias, 7)))
    pos = pos_processar()
    return {"coleta": coleta, "pos_processamento": pos, "s": round(time.perf_counter() - inicio, 1)}


@router.post("/tarefas/telegram/configurar")
def configurar_webhook(request: Request, authorization: str | None = Header(None)) -> dict:
    """Registra no Telegram a URL deste deploy como webhook do bot.

    A URL é montada a partir do host da própria requisição, então basta chamar esta rota
    no domínio final (ex.: ``https://radar-do-ar.vercel.app``).
    """
    _autorizar_cron(authorization)
    s = get_settings()
    if not s.telegram_token or not s.telegram_webhook_secret:
        raise HTTPException(503, "TELEGRAM_TOKEN e TELEGRAM_WEBHOOK_SECRET são obrigatórios")
    from alerts.telegram_bot import _api

    host = request.headers.get("x-forwarded-host") or request.url.netloc
    url = f"https://{host}/api/telegram/webhook"
    _api("setWebhook", url=url, secret_token=s.telegram_webhook_secret,
         allowed_updates=["message"], drop_pending_updates=False)
    return {"ok": True, "webhook": url, "info": _api("getWebhookInfo")}


# ==================================================================== Telegram
@router.post("/telegram/webhook")
async def telegram_webhook(request: Request,
                           x_telegram_bot_api_secret_token: str | None = Header(None)) -> dict:
    """Recebe uma atualização do Telegram e responde na hora (mesma lógica do bot local).

    Sempre devolve 200 depois de validar o segredo: se devolvesse erro, o Telegram reenviaria
    a mesma mensagem várias vezes. Falhas ficam no log.
    """
    _confere(x_telegram_bot_api_secret_token, get_settings().telegram_webhook_secret,
             "TELEGRAM_WEBHOOK_SECRET")
    atualizacao = await request.json()
    mensagem = atualizacao.get("message") or {}
    chat = mensagem.get("chat") or {}
    if not mensagem.get("text") or not chat.get("id"):
        return {"ok": True, "ignorado": True}

    from fastapi.concurrency import run_in_threadpool

    from alerts.telegram_bot import enviar, responder

    def processar() -> None:
        try:
            resposta = responder(chat["id"], mensagem["text"], chat.get("first_name") or chat.get("title"))
        except Exception:  # noqa: BLE001
            log.exception("erro ao responder no webhook")
            resposta = "Não consegui responder agora. Tente de novo em instantes."
        enviar(resposta, chat_id=chat["id"])

    await run_in_threadpool(processar)   # responder() é síncrono (banco + Gemini)
    return {"ok": True}


# ================================================================ dispositivos
@router.post("/dispositivos/leituras")
async def leitura_dispositivo(request: Request, x_device_token: str | None = Header(None)) -> dict:
    """Grava uma leitura enviada por HTTP por um ESP32 (alternativa ao MQTT no serverless).

    O corpo é o mesmo JSON publicado no MQTT pelo firmware::

        {"device_id": "sala", "pm25": 12.3, "temperatura": 24.1, "umidade": 61,
         "lat": -23.55, "lon": -46.63, "bairro": "Mooca"}
    """
    _confere(x_device_token, get_settings().device_token, "DEVICE_TOKEN")
    from fastapi.concurrency import run_in_threadpool

    from ingestion.mqtt_consumer import parse
    from pipeline.storage import gravar

    corpo = await request.body()
    try:
        leituras = parse(corpo)
    except (json.JSONDecodeError, KeyError, ValueError) as erro:
        raise HTTPException(422, f"JSON inválido: {erro}") from erro
    return {"gravadas": await run_in_threadpool(gravar, leituras)}
