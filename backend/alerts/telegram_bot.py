"""Bot do Telegram do Radar do Ar: alertas automáticos e conversa com o usuário.

Visão geral
    Este módulo é a fachada do canal Telegram. Ele decide a rota de transporte, gerencia
    assinantes, envia mensagens e orquestra a conversa (``responder``).

Rotas de transporte (escolhidas automaticamente)
    - **MTProto** (``alerts.telegram_mtproto``, via Telethon): usada quando
      ``TELEGRAM_API_ID`` e ``TELEGRAM_API_HASH`` estão configurados. É a mesma rota do app
      oficial e passa em redes que bloqueiam ``api.telegram.org`` pelo nome (SNI).
    - **Bot API HTTP** (``httpx``): padrão quando só existe ``TELEGRAM_TOKEN`` (ex.: Vercel, via webhook).

Custo
    Alertas e respostas padronizadas (saudação, ar agora, assinar/parar, ajuda) são montados
    por template e custam 0 tokens. Só perguntas livres chegam ao Analista (Gemini).

Uso pela linha de comando::

    python -m alerts.telegram_bot --status          # diagnóstico: token, rota, bot, assinantes
    python -m alerts.telegram_bot --bot             # roda o bot (bloqueia)
    python -m alerts.telegram_bot --descobrir-chat  # lista chats que falaram com o bot (Bot API)
    python -m alerts.telegram_bot "mensagem"        # envia uma mensagem a todos os assinantes
"""
from __future__ import annotations

import logging
import threading

import httpx
from sqlalchemy import text

from alerts import conversa
from alerts import telegram_mtproto as mtproto
from core.config import get_settings
from core.db import conexao, consultar

log = logging.getLogger(__name__)

#: Limite seguro por mensagem (o Telegram aceita 4096; folga para Markdown).
MAX_CHARS = 3500

#: Último erro da Bot API, exposto em ``status()`` e na rota ``/telegram/teste``.
_ultimo_erro: str | None = None

AJUDA = conversa.AJUDA


# =============================================================== Bot API (HTTP)
def _api(metodo: str, **params) -> dict:
    """Chama um método da Bot API e devolve ``result``.

    Args:
        metodo: nome do método (ex.: ``sendMessage``, ``getUpdates``).
        **params: corpo JSON do método.

    Returns:
        O campo ``result`` da resposta.

    Raises:
        RuntimeError: token ausente, resposta ``ok=false`` ou rede bloqueada. A mensagem
            fica também em ``_ultimo_erro`` para diagnóstico.
    """
    global _ultimo_erro
    s = get_settings()
    if not s.telegram_token:
        raise RuntimeError("TELEGRAM_TOKEN não configurado")
    try:
        with httpx.Client(timeout=40, proxy=s.telegram_proxy or None) as cliente:
            resposta = cliente.post(f"https://api.telegram.org/bot{s.telegram_token}/{metodo}", json=params)
        dados = resposta.json()
        if not dados.get("ok"):
            raise RuntimeError(dados.get("description", f"HTTP {resposta.status_code}"))
        _ultimo_erro = None
        return dados["result"]
    except (httpx.ConnectError, httpx.ReadError, httpx.ConnectTimeout) as erro:
        # Erro de TLS/conexão quase sempre é bloqueio por nome de domínio na rede corporativa.
        _ultimo_erro = ("A rede bloqueou api.telegram.org (TLS recusado). Configure TELEGRAM_API_ID e "
                        "TELEGRAM_API_HASH para usar a rota MTProto, ou use outra rede / a Vercel. "
                        f"Detalhe: {str(erro)[:120]}")
        raise RuntimeError(_ultimo_erro) from erro
    except Exception as erro:
        _ultimo_erro = str(erro)[:300]
        raise


# ================================================================== assinantes
def _assinantes() -> list[int]:
    """IDs dos chats com alertas ativos. Lista vazia se a tabela ainda não existir."""
    try:
        return [r["chat_id"] for r in consultar("SELECT chat_id FROM assinantes WHERE ativo")]
    except Exception:  # noqa: BLE001 — schema ainda não aplicado não deve derrubar o bot
        return []


def _assinar(chat_id: int, nome: str | None, ativo: bool) -> None:
    """Cria ou atualiza o assinante (upsert). ``ativo=False`` desliga os alertas sem apagar."""
    with conexao() as conn:
        conn.execute(text("""
            INSERT INTO assinantes (chat_id, nome, ativo) VALUES (:c, :n, :a)
            ON CONFLICT (chat_id) DO UPDATE SET ativo = :a, nome = COALESCE(:n, assinantes.nome)
        """), {"c": chat_id, "n": nome, "a": ativo})


def _existe(chat_id: int, so_ativos: bool = False) -> bool:
    """Se o chat já falou com o bot (ou, com ``so_ativos``, se recebe alertas)."""
    sql = "SELECT 1 FROM assinantes WHERE chat_id = :c" + (" AND ativo" if so_ativos else "")
    try:
        return bool(consultar(sql, c=chat_id))
    except Exception:  # noqa: BLE001
        return False


def destinatarios() -> list[int]:
    """Todos os chats que devem receber alertas: assinantes ativos + ``TELEGRAM_CHAT_ID`` fixo."""
    s = get_settings()
    ids = set(_assinantes())
    if s.telegram_chat_id:
        ids.add(int(s.telegram_chat_id))
    return sorted(ids)


# ======================================================================= envio
def enviar(mensagem: str, chat_id: int | None = None) -> bool:
    """Envia uma mensagem com o menu de botões, pela rota disponível.

    Args:
        mensagem: texto em Markdown do Telegram (``*negrito*``).
        chat_id: destino único; se omitido, envia a todos os ``destinatarios()``.

    Returns:
        ``True`` se ao menos um envio deu certo. Falhas individuais são registradas em log
        e não interrompem os demais envios.
    """
    alvos = [chat_id] if chat_id else destinatarios()
    if not alvos:
        log.warning("Telegram sem destinatários; mensagem descartada: %s", mensagem[:80])
        return False
    teclado = {"keyboard": [[{"text": rotulo} for rotulo in linha] for linha in conversa.MENU],
               "resize_keyboard": True, "is_persistent": True}
    algum_ok = False
    for alvo in alvos:
        try:
            if mtproto.ativo():
                mtproto.bot().enviar(alvo, mensagem[:MAX_CHARS])
            else:
                _api("sendMessage", chat_id=alvo, text=mensagem[:MAX_CHARS],
                     parse_mode="Markdown", reply_markup=teclado)
            algum_ok = True
        except Exception as erro:  # noqa: BLE001
            log.warning("falha ao enviar para %s: %s", alvo, erro)
    return algum_ok


def _texto_alerta(evento: dict) -> str:
    """Texto do alerta automático para leigos: o que aconteceu, onde e o que fazer.

    Não mostra valores, unidades nem método estatístico de propósito: o público do Telegram
    é leigo (decisão de produto). O detalhe técnico fica no dashboard e no PDF.
    """
    local = evento.get("bairro") or "uma das regiões monitoradas"
    if evento["metodo"] == "limite_oms":
        return (f"*Atenção, {local}.*\n"
                "O ar está mais poluído do que o recomendado para a saúde hoje.\n"
                "Evite correr ou pedalar ao ar livre. Crianças, idosos e quem tem asma: "
                "prefiram ficar em lugares fechados.")
    return (f"*Aviso, {local}.*\n"
            "A poluição subiu de repente nas últimas horas.\n"
            "Se puder, adie atividades ao ar livre e confira de novo mais tarde.")


def enviar_pendentes() -> int:
    """Envia os alertas de anomalias ainda não notificadas (últimas 6 h) e marca como enviados.

    Chamado pelo worker a cada 10 min. Idempotente: cada anomalia é notificada no máximo uma vez.

    Returns:
        Quantidade de anomalias notificadas com sucesso.
    """
    if not get_settings().telegram_token:
        return 0
    eventos = consultar("""
        SELECT a.id, a.sensor_id, s.bairro, a.metrica, a.valor, a.metodo
        FROM anomalias a LEFT JOIN sensores s USING (sensor_id)
        WHERE NOT a.alerta_enviado AND a.detectado_em > now() - interval '6 hours'
        ORDER BY a.detectado_em LIMIT 10
    """)
    enviados = [ev["id"] for ev in eventos if enviar(_texto_alerta(ev))]
    if enviados:
        with conexao() as conn:
            conn.execute(text("UPDATE anomalias SET alerta_enviado = true WHERE id = ANY(:ids)"),
                         {"ids": enviados})
    return len(enviados)


# =================================================================== respostas
#: Como traduzir a faixa para leigos: (como está, comparação com a OMS, o que fazer).
#: As faixas seguem os níveis da OMS 2021 (agent.tools.FAIXAS_PM25): "bom" é dentro do limite
#: recomendado; a partir de "moderado" já está acima dele. O texto precisa ser coerente com isso.
_FAIXAS_LEIGO = {
    "bom": ("o ar está *bom*", "A poluição está dentro do limite recomendado pela Organização Mundial da Saúde.",
            "Ótimo momento para caminhar, correr ou levar as crianças ao parque."),
    "moderado": ("o ar está *razoável*", "A poluição está um pouco acima do recomendado pela Organização Mundial da Saúde.",
                 "Dá para sair normalmente. Quem tem asma ou alergia pode pegar mais leve nos exercícios."),
    "ruim": ("o ar está *ruim*", "A poluição está bem acima do recomendado pela Organização Mundial da Saúde.",
             "Evite exercícios pesados ao ar livre e mantenha as janelas mais fechadas."),
    "muito ruim": ("o ar está *muito ruim*", "A poluição está muito acima do recomendado pela Organização Mundial da Saúde.",
                   "Se puder, fique em lugares fechados hoje."),
}


def _ar_agora() -> str:
    """Resposta padrão para "como está o ar agora?" (0 tokens).

    Usa a mesma ferramenta do Analista (``ultima_leitura``) e traduz o número para uma faixa
    e uma frase sobre o limite da OMS coerente com ela, sem expor valor nem unidade.
    """
    from agent.tools import ultima_leitura  # import tardio: evita carregar o agente no worker à toa

    leitura = ultima_leitura()
    if "erro" in leitura:
        return "Ainda não tenho medições recentes. Tente de novo daqui a pouco."
    como, oms, dica = _FAIXAS_LEIGO.get(leitura.get("classe", ""), ("não consegui classificar o ar agora", "", ""))
    return f"Agora em São Paulo {como}.\n{oms}\n\n{dica}"


def _perguntar_ao_analista(chat_id: int, texto_msg: str) -> str:
    """Encaminha uma pergunta livre ao Analista com o público ``telegram`` (o mais simples).

    A sessão é por chat (``tg-<id>``), então o Analista lembra dos últimos turnos da conversa.
    """
    from agent.gemini_agent import perguntar  # passa por todo o harness (guardrails, orçamento...)

    return perguntar(texto_msg, sessao_id=f"tg-{chat_id}", publico="telegram").texto


def responder(chat_id: int, texto_msg: str, nome: str | None = None) -> str:
    """Ponto de entrada da conversa: decide a resposta para uma mensagem recebida.

    Regras:
        - Primeiro contato: assina os alertas automaticamente e se apresenta. Se a primeira
          mensagem já for uma pergunta, responde a apresentação e a pergunta juntas.
        - Intenções conhecidas (``alerts.conversa.intencao``) têm resposta fixa (0 tokens).
        - O resto vai ao Analista de dados.

    Args:
        chat_id: ID do chat no Telegram.
        texto_msg: mensagem do usuário (texto livre, comando ou rótulo de botão).
        nome: primeiro nome do usuário, para personalizar a saudação.

    Returns:
        Texto da resposta em Markdown do Telegram.
    """
    primeiro_contato = not _existe(chat_id)
    if primeiro_contato:
        _assinar(chat_id, nome, True)
    acao = conversa.intencao(texto_msg)

    if primeiro_contato or acao in ("start", "saudacao"):
        if acao == "start":
            _assinar(chat_id, nome, True)
        resposta = conversa.boas_vindas(nome, assinou=_existe(chat_id, so_ativos=True))
        if primeiro_contato and acao is None:
            resposta += "\n\n" + _perguntar_ao_analista(chat_id, texto_msg)
        return resposta
    if acao == "assinar":
        _assinar(chat_id, nome, True)
        return "Pronto. Você vai receber um aviso sempre que o ar ficar mais poluído do que o recomendado."
    if acao == "parar":
        _assinar(chat_id, nome, False)
        return "Avisos desativados. Quando quiser voltar, toque em \"Receber alertas\"."
    if acao == "agora":
        return _ar_agora()
    if acao == "ajuda":
        return conversa.AJUDA
    if acao == "obrigado":
        return f"Por nada{', ' + nome if nome else ''}. Se precisar de algo, é só chamar."
    return _perguntar_ao_analista(chat_id, texto_msg)


# ========================================================================= bot
def rodar_bot(parar: threading.Event | None = None) -> None:
    """Mantém o bot ouvindo mensagens até ``parar`` ser sinalizado (bloqueante).

    - Rota MTProto: o Telethon entrega cada mensagem a ``responder`` por callback.
    - Rota Bot API: long polling em ``getUpdates`` com backoff exponencial (5 s a 5 min)
      quando a rede falha, para não martelar a API.
    """
    parar = parar or threading.Event()
    if mtproto.ativo():
        mtproto.bot(ao_receber=responder)
        log.info("bot do Telegram iniciado (MTProto)")
        parar.wait()
        return

    offset, espera = None, 5
    log.info("bot do Telegram iniciado (Bot API HTTP)")
    while not parar.is_set():
        try:
            atualizacoes = _api("getUpdates", offset=offset, timeout=30, allowed_updates=["message"])
            espera = 5
            for atualizacao in atualizacoes:
                offset = atualizacao["update_id"] + 1
                mensagem = atualizacao.get("message") or {}
                chat = mensagem.get("chat", {})
                if not mensagem.get("text") or not chat.get("id"):
                    continue
                try:
                    resposta = responder(chat["id"], mensagem["text"], chat.get("first_name") or chat.get("title"))
                except Exception:  # noqa: BLE001 — uma mensagem com erro não derruba o loop
                    log.exception("erro ao responder")
                    resposta = "Não consegui responder agora. Tente de novo em instantes."
                enviar(resposta, chat_id=chat["id"])
        except Exception as erro:  # noqa: BLE001
            log.warning("Telegram indisponível (%s); nova tentativa em %ss", str(erro)[:120], espera)
            parar.wait(espera)
            espera = min(espera * 2, 300)


def iniciar_em_thread() -> threading.Thread | None:
    """Sobe o bot numa thread daemon (usado pelo worker de ingestão). ``None`` se não houver token."""
    if not get_settings().telegram_token:
        log.info("TELEGRAM_TOKEN vazio: bot desligado")
        return None
    thread = threading.Thread(target=rodar_bot, name="telegram-bot", daemon=True)
    thread.start()
    return thread


# ====================================================================== status
def status() -> dict:
    """Diagnóstico para operação (CLI ``--status`` e rota ``/telegram/status``).

    Returns:
        Dict com ``token_configurado``, ``rota``, ``alcancavel``, ``bot`` (@usuario),
        ``assinantes``, ``proxy``, ``chat_id_fixo`` e ``erro`` (texto ou ``None``).
    """
    s = get_settings()
    info = {"token_configurado": bool(s.telegram_token), "proxy": bool(s.telegram_proxy),
            "chat_id_fixo": bool(s.telegram_chat_id), "assinantes": len(_assinantes()),
            "alcancavel": False, "bot": None, "erro": None}
    if not s.telegram_token:
        info["erro"] = "TELEGRAM_TOKEN não configurado no .env"
        return info
    info["rota"] = "MTProto" if mtproto.ativo() else "Bot API HTTP"
    try:
        if mtproto.ativo():
            info |= {"alcancavel": True, "bot": mtproto.bot().usuario}
        else:
            info |= {"alcancavel": True, "bot": f"@{_api('getMe').get('username')}"}
    except Exception as erro:  # noqa: BLE001
        info["erro"] = str(erro)[:300]
    return info


def descobrir_chat() -> None:
    """Imprime os chats que já falaram com o bot (só na rota Bot API).

    Com assinatura automática no primeiro contato, raramente é necessário; fica como
    ferramenta de diagnóstico.
    """
    try:
        atualizacoes = _api("getUpdates")
    except Exception as erro:  # noqa: BLE001
        print(f"Falhou: {erro}")
        return
    chats = {u["message"]["chat"]["id"]: u["message"]["chat"].get("first_name") or u["message"]["chat"].get("title")
             for u in atualizacoes if "message" in u}
    if not chats:
        print("Nenhum chat ainda. Abra o bot no Telegram, mande uma mensagem e rode de novo.")
    for chat_id, nome in chats.items():
        print(f"TELEGRAM_CHAT_ID={chat_id}   # {nome}")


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
