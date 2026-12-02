"""Transporte MTProto para o bot (mesma rota do app oficial / Unigram).

Algumas redes corporativas bloqueiam o HTTPS de api.telegram.org pelo nome (SNI), mas deixam
passar o MTProto direto para os data centers do Telegram (149.154.x.x). Com TELEGRAM_API_ID e
TELEGRAM_API_HASH (grátis em https://my.telegram.org/apps) o bot loga com o próprio token por
MTProto, via Telethon. Sem essas variáveis, o bot usa a Bot API HTTP normal.
"""
import asyncio
import logging
import threading
from pathlib import Path

from core.config import get_settings

log = logging.getLogger(__name__)


class BotMTProto:
    """Cliente Telethon rodando num event loop próprio, numa thread; métodos síncronos para o resto do app."""

    def __init__(self):
        self._loop: asyncio.AbstractEventLoop | None = None
        self._cliente = None
        self._pronto = threading.Event()
        self._erro: str | None = None
        self.usuario: str | None = None

    # ---------------------------------------------------------- ciclo de vida
    def iniciar(self, ao_receber=None, timeout: float = 40) -> None:
        if self._loop:
            return
        threading.Thread(target=self._rodar, args=(ao_receber,), name="telegram-mtproto", daemon=True).start()
        if not self._pronto.wait(timeout):
            raise RuntimeError(self._erro or "MTProto não conectou a tempo")
        if self._erro:
            raise RuntimeError(self._erro)

    def _rodar(self, ao_receber) -> None:
        from telethon import TelegramClient, events

        s = get_settings()
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        # sessões separadas: o worker recebe mensagens, a API só envia (não disputam o arquivo)
        sessao = Path(s.var_dir) / ("telegram_bot" if ao_receber else "telegram_bot_envio")
        sessao.parent.mkdir(parents=True, exist_ok=True)
        self._cliente = TelegramClient(str(sessao), s.telegram_api_id, s.telegram_api_hash,
                                       loop=self._loop, catch_up=True)

        async def principal():
            try:
                await self._cliente.start(bot_token=s.telegram_token)
                eu = await self._cliente.get_me()
                self.usuario = f"@{eu.username}"
                log.info("bot conectado por MTProto como %s", self.usuario)
            except Exception as e:  # noqa: BLE001
                self._erro = f"falha no login MTProto: {str(e)[:200]}"
                self._pronto.set()
                return
            if ao_receber:
                @self._cliente.on(events.NewMessage(incoming=True))
                async def _nova(ev):
                    remetente = await ev.get_sender()
                    nome = getattr(remetente, "first_name", None)
                    # responder() é síncrono (banco + agente): roda fora do event loop
                    resposta = await self._loop.run_in_executor(
                        None, ao_receber, ev.chat_id, ev.raw_text, nome)
                    if resposta:
                        await ev.respond(_md(resposta[:3500]), buttons=_menu(), parse_mode="md")
            self._pronto.set()
            await self._cliente.run_until_disconnected()

        self._loop.run_until_complete(principal())

    # ------------------------------------------------------------------ uso
    def enviar(self, chat_id: int, texto: str) -> None:
        if not self._loop or not self._cliente:
            raise RuntimeError("MTProto não iniciado")
        envio = self._cliente.send_message(chat_id, _md(texto[:3500]), buttons=_menu(), parse_mode="md")
        futuro = asyncio.run_coroutine_threadsafe(envio, self._loop)
        futuro.result(timeout=30)


def _md(texto: str) -> str:
    """O texto usa *negrito* (estilo Bot API); o Telethon usa **negrito**."""
    return texto.replace("*", "**")


def _menu():
    """Botões fixos embaixo da caixa de texto (alerts/conversa.py)."""
    from telethon import Button

    from alerts.conversa import MENU

    return [[Button.text(rotulo, resize=True) for rotulo in linha] for linha in MENU]


_bot: BotMTProto | None = None
_lock = threading.Lock()


def ativo() -> bool:
    """Rota MTProto só fora do serverless (precisa de processo permanente) e com api_id/hash."""
    s = get_settings()
    return bool(not s.serverless and s.telegram_token and s.telegram_api_id and s.telegram_api_hash)


def bot(ao_receber=None) -> BotMTProto:
    """Singleton por processo. O worker passa `ao_receber` (responde mensagens); a API só envia."""
    global _bot
    with _lock:
        if _bot is None:
            _bot = BotMTProto()
            _bot.iniciar(ao_receber)
    return _bot
