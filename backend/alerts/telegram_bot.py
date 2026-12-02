"""Bot do Telegram do Radar do Ar (Bot API via HTTP direto, sem dependência extra).

- /start  → assina os alertas      · /parar → cancela
- /agora  → qualidade do ar agora (Python puro, 0 tokens)
- /ajuda  → comandos
- qualquer outro texto → Analista de dados (Gemini com harness)

Os alertas automáticos de anomalia são montados por TEMPLATE (sem LLM) e vão para todos os
assinantes + TELEGRAM_CHAT_ID (se definido).

Uso:
  python -m alerts.telegram_bot --status          diagnóstico (token, rede, bot)
  python -m alerts.telegram_bot --descobrir-chat  lista chats que mandaram mensagem
  python -m alerts.telegram_bot --bot             roda o bot (long polling)
  python -m alerts.telegram_bot "mensagem"        envia um teste
"""
import logging
import threading

import httpx
from sqlalchemy import text

from alerts import telegram_mtproto as mtproto
from core.config import get_settings
from core.db import conexao, consultar

log = logging.getLogger(__name__)
MAX_CHARS = 3500
_ultimo_erro: str | None = None

AJUDA = ("Radar do Ar · comandos\n"
         "/agora: qualidade do ar agora em São Paulo\n"
         "/parar: parar de receber alertas\n"
         "Ou pergunte em português, ex.: \"qual bairro está pior hoje?\"")


# ------------------------------------------------------------------ HTTP
def _cliente() -> httpx.Client:
    s = get_settings()
    return httpx.Client(timeout=40, proxy=s.telegram_proxy or None)


def _api(metodo: str, **params) -> dict:
    global _ultimo_erro
    s = get_settings()
    if not s.telegram_token:
        raise RuntimeError("TELEGRAM_TOKEN não configurado")
    try:
        with _cliente() as cli:
            r = cli.post(f"https://api.telegram.org/bot{s.telegram_token}/{metodo}", json=params)
        dados = r.json()
        if not dados.get("ok"):
            raise RuntimeError(dados.get("description", f"HTTP {r.status_code}"))
        _ultimo_erro = None
        return dados["result"]
    except (httpx.ConnectError, httpx.ReadError, httpx.ConnectTimeout) as e:
        _ultimo_erro = ("A rede bloqueou api.telegram.org (TLS recusado). Configure TELEGRAM_API_ID e "
                        "TELEGRAM_API_HASH para usar a rota MTProto (a mesma do app oficial), "
                        f"ou use outra rede / o Render. Detalhe: {str(e)[:120]}")
        raise RuntimeError(_ultimo_erro) from e
    except Exception as e:
        _ultimo_erro = str(e)[:300]
        raise


# ------------------------------------------------------------ assinantes
def _assinantes() -> list[int]:
    try:
        return [r["chat_id"] for r in consultar("SELECT chat_id FROM assinantes WHERE ativo")]
    except Exception:  # noqa: BLE001 — tabela ainda não criada
        return []


def _assinar(chat_id: int, nome: str | None, ativo: bool) -> None:
    with conexao() as conn:
        conn.execute(text("""
            INSERT INTO assinantes (chat_id, nome, ativo) VALUES (:c, :n, :a)
            ON CONFLICT (chat_id) DO UPDATE SET ativo = :a, nome = COALESCE(:n, assinantes.nome)
        """), {"c": chat_id, "n": nome, "a": ativo})


def destinatarios() -> list[int]:
    s = get_settings()
    ids = set(_assinantes())
    if s.telegram_chat_id:
        ids.add(int(s.telegram_chat_id))
    return sorted(ids)


# ----------------------------------------------------------------- envio
def enviar(mensagem: str, chat_id: int | None = None) -> bool:
    """Envia para um chat ou, sem chat_id, para todos os destinatários."""
    alvos = [chat_id] if chat_id else destinatarios()
    if not alvos:
        log.warning("Telegram sem destinatários; alerta descartado: %s", mensagem[:80])
        return False
    ok = False
    for alvo in alvos:
        try:
            if mtproto.ativo():
                mtproto.bot().enviar(alvo, mensagem[:MAX_CHARS])
            else:
                _api("sendMessage", chat_id=alvo, text=mensagem[:MAX_CHARS])
            ok = True
        except Exception as e:  # noqa: BLE001
            log.warning("falha ao enviar para %s: %s", alvo, e)
    return ok


def _texto(ev: dict) -> str:
    local = ev.get("bairro") or ev["sensor_id"]
    if ev["metodo"] == "limite_oms":
        return (f"Radar do Ar · {local}: média de {ev['metrica'].upper()} nas últimas 24 h "
                f"está em {ev['valor']:.1f} µg/m³, acima do limite da OMS. "
                "Evite exercício intenso ao ar livre.")
    return (f"Radar do Ar · {local}: pico incomum de {ev['metrica'].upper()} "
            f"({ev['valor']:.1f} µg/m³). Vale acompanhar nas próximas horas.")


def enviar_pendentes() -> int:
    if not get_settings().telegram_token:
        return 0
    eventos = consultar("""
        SELECT a.id, a.sensor_id, s.bairro, a.metrica, a.valor, a.metodo
        FROM anomalias a LEFT JOIN sensores s USING (sensor_id)
        WHERE NOT a.alerta_enviado AND a.detectado_em > now() - interval '6 hours'
        ORDER BY a.detectado_em LIMIT 10
    """)
    enviados = [ev["id"] for ev in eventos if enviar(_texto(ev))]
    if enviados:
        with conexao() as conn:
            conn.execute(text("UPDATE anomalias SET alerta_enviado = true WHERE id = ANY(:ids)"),
                         {"ids": enviados})
    return len(enviados)


# ------------------------------------------------------------ respostas
def _agora() -> str:
    from agent.tools import ultima_leitura

    r = ultima_leitura()
    if "erro" in r:
        return f"Sem leituras recentes: {r['erro']}."
    return (f"Radar do Ar · {r['cidade']} agora\n"
            f"PM2.5 (mediana): {r['mediana']:.1f} µg/m³ · ar {r.get('classe', '—')}\n"
            f"Máximo: {r['max']:.1f} µg/m³ · {r['n_sensores']} sensores\n"
            f"Limite OMS (24 h): {r.get('limite_oms_24h', 15):g} µg/m³")


def responder(chat_id: int, texto_msg: str, nome: str | None = None) -> str:
    cmd = (texto_msg or "").strip().split()[0].lower() if texto_msg else ""
    if cmd in ("/start", "/assinar"):
        _assinar(chat_id, nome, True)
        return "Pronto! Você vai receber os alertas do Radar do Ar.\n\n" + AJUDA
    if cmd in ("/parar", "/stop"):
        _assinar(chat_id, nome, False)
        return "Alertas cancelados. Mande /start para voltar."
    if cmd == "/agora":
        return _agora()
    if cmd in ("/ajuda", "/help"):
        return AJUDA
    from agent.gemini_agent import perguntar  # passa por todo o harness (guardrails, orçamento...)

    return perguntar(texto_msg, sessao_id=f"tg-{chat_id}").texto


# ------------------------------------------------------------------ bot
def rodar_bot(parar: threading.Event | None = None) -> None:
    """Long polling do getUpdates. Erros de rede não derrubam o loop (backoff)."""
    parar = parar or threading.Event()
    if mtproto.ativo():  # rota MTProto: o Telethon entrega as mensagens em responder()
        mtproto.bot(ao_receber=responder)
        log.info("bot do Telegram iniciado (MTProto)")
        parar.wait()
        return
    offset, espera = None, 5
    log.info("bot do Telegram iniciado (Bot API HTTP)")
    while not parar.is_set():
        try:
            updates = _api("getUpdates", offset=offset, timeout=30, allowed_updates=["message"])
            espera = 5
            for u in updates:
                offset = u["update_id"] + 1
                msg = u.get("message") or {}
                chat = msg.get("chat", {})
                if not msg.get("text") or not chat.get("id"):
                    continue
                try:
                    resposta = responder(chat["id"], msg["text"], chat.get("first_name") or chat.get("title"))
                except Exception as e:  # noqa: BLE001
                    log.exception("erro respondendo")
                    resposta = f"Não consegui responder agora ({str(e)[:80]})."
                enviar(resposta, chat_id=chat["id"])
        except Exception as e:  # noqa: BLE001
            log.warning("Telegram indisponível (%s); nova tentativa em %ss", str(e)[:120], espera)
            parar.wait(espera)
            espera = min(espera * 2, 300)


def iniciar_em_thread() -> threading.Thread | None:
    if not get_settings().telegram_token:
        log.info("TELEGRAM_TOKEN vazio: bot desligado")
        return None
    t = threading.Thread(target=rodar_bot, name="telegram-bot", daemon=True)
    t.start()
    return t


# --------------------------------------------------------------- status
def status() -> dict:
    s = get_settings()
    info = {"token_configurado": bool(s.telegram_token), "proxy": bool(s.telegram_proxy),
            "chat_id_fixo": bool(s.telegram_chat_id), "assinantes": len(_assinantes()),
            "alcancavel": False, "bot": None, "erro": None}
    if not s.telegram_token:
        info["erro"] = "TELEGRAM_TOKEN não configurado no .env"
        return info
    info["rota"] = "MTProto" if mtproto.ativo() else "Bot API HTTP"
    if mtproto.ativo():
        try:
            info |= {"alcancavel": True, "bot": mtproto.bot().usuario}
        except Exception as e:  # noqa: BLE001
            info["erro"] = str(e)[:300]
        return info
    try:
        me = _api("getMe")
        info |= {"alcancavel": True, "bot": f"@{me.get('username')}"}
    except Exception as e:  # noqa: BLE001
        info["erro"] = str(e)[:300]
    return info


def descobrir_chat() -> None:
    try:
        updates = _api("getUpdates")
    except Exception as e:  # noqa: BLE001
        print(f"Falhou: {e}")
        return
    chats = {u["message"]["chat"]["id"]: u["message"]["chat"].get("first_name")
             or u["message"]["chat"].get("title") for u in updates if "message" in u}
    if not chats:
        print("Nenhum chat ainda. Abra o bot no Telegram, mande /start e rode de novo.")
    for cid, nome in chats.items():
        print(f"TELEGRAM_CHAT_ID={cid}   # {nome}")


if __name__ == "__main__":
    import json
    import sys

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    sys.stdout.reconfigure(encoding="utf-8")
    if "--status" in sys.argv:
        print(json.dumps(status(), ensure_ascii=False, indent=2))
    elif "--descobrir-chat" in sys.argv:
        descobrir_chat()
    elif "--bot" in sys.argv:
        rodar_bot()
    else:
        print("ok" if enviar(" ".join(sys.argv[1:]) or "Teste do Radar do Ar") else f"falhou: {_ultimo_erro}")
