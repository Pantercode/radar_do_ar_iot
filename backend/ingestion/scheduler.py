"""Worker de ingestão: agenda os coletores, consome o MQTT, pós-processa e roda o bot.

É o processo de longa duração do backend (no Render, o *Background Worker*). Concentra tudo
que é periódico para que a API fique só respondendo requisições.

Agenda (UTC)
    ===========================  ===========  ==============================================
    Tarefa                       Frequência   Observação
    ===========================  ===========  ==============================================
    Sensor.Community             5 min        sensores comunitários reais (cobertura baixa)
    OpenAQ                       30 min       estações oficiais; exige OPENAQ_API_KEY
    INMET                        1 h          clima das estações automáticas
    Open-Meteo (modelo)          1 h          50 cidades do estado; histórico na 1a execução
    Pós-processamento            10 min       agregados -> anomalias -> alertas, nesta ordem
    ===========================  ===========  ==============================================

Tolerância a falhas
    Cada tarefa captura as próprias exceções: uma fonte fora do ar não derruba as outras, e
    o broker MQTT indisponível não impede as fontes HTTP.

Uso::

    python -m ingestion.scheduler
"""
import logging
from collections.abc import Callable
from datetime import datetime, timezone

from apscheduler.schedulers.blocking import BlockingScheduler

from alerts.telegram_bot import enviar_pendentes, iniciar_em_thread
from core.models import Leitura
from db.init import init, tem_timescale
from ingestion import inmet, mqtt_consumer, open_meteo, openaq, sensor_community
from pipeline.aggregate import atualizar
from pipeline.anomalies import detectar_e_gravar
from pipeline.storage import gravar

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
log = logging.getLogger("ingestao")


def _tarefa(nome: str, coletor: Callable[[], list[Leitura]]) -> Callable[[], None]:
    """Embrulha um coletor numa tarefa agendável que grava o resultado e nunca propaga erro."""
    def executar() -> None:
        try:
            log.info("%s: %d leituras gravadas", nome, gravar(coletor()))
        except Exception:  # noqa: BLE001
            log.exception("%s falhou", nome)

    return executar


def _coletar_open_meteo() -> list[Leitura]:
    """Coleta horária do modelo; na primeira execução traz os 92 dias de histórico."""
    dias = open_meteo.MAX_DIAS_HISTORICO if open_meteo.precisa_historico() else 1
    return open_meteo.coletar(dias)


def pos_processar() -> None:
    """Agregados (só no Postgres puro) -> anomalias -> alertas, nesta ordem.

    A ordem importa: a detecção de anomalias lê os agregados por hora, e os alertas leem as
    anomalias recém-gravadas. No TimescaleDB os agregados se atualizam sozinhos (políticas).
    """
    try:
        if not tem_timescale():
            atualizar()
        log.info("anomalias: %d, alertas: %d", detectar_e_gravar(), enviar_pendentes())
    except Exception:  # noqa: BLE001
        log.exception("pós-processamento falhou")


def main() -> None:
    """Aplica o schema, liga MQTT e bot, agenda as tarefas e bloqueia no agendador."""
    log.info("schema: modo %s", init())
    try:
        mqtt_consumer.iniciar(bloquear=False)
    except Exception:  # noqa: BLE001 — sem broker, as fontes HTTP seguem funcionando
        log.exception("MQTT indisponível; seguindo só com coletores HTTP")
    iniciar_em_thread()

    agendador = BlockingScheduler(timezone="UTC")
    agendador.add_job(_tarefa("sensor_community", sensor_community.coletar), "interval", minutes=5)
    agendador.add_job(_tarefa("openaq", openaq.coletar), "interval", minutes=30)
    agendador.add_job(_tarefa("inmet", inmet.coletar), "interval", hours=1)
    agendador.add_job(_tarefa("open_meteo", _coletar_open_meteo), "interval", hours=1, max_instances=1)
    agendador.add_job(pos_processar, "interval", minutes=10, max_instances=1)
    agora = datetime.now(timezone.utc)
    for tarefa in agendador.get_jobs():  # primeira execução imediata, sem esperar o intervalo
        tarefa.modify(next_run_time=agora)
    agendador.start()


if __name__ == "__main__":
    main()
