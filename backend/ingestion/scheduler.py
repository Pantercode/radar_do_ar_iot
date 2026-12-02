"""Processo de ingestão: agenda os coletores HTTP e liga o consumidor MQTT.

Uso: python -m ingestion.scheduler
"""
import logging
from datetime import datetime, timezone

from apscheduler.schedulers.blocking import BlockingScheduler

from alerts.telegram_bot import enviar_pendentes, iniciar_em_thread
from db.init import init, tem_timescale
from ingestion import inmet, mqtt_consumer, openaq, sensor_community
from pipeline.aggregate import atualizar
from pipeline.anomalies import detectar_e_gravar
from pipeline.storage import gravar

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
log = logging.getLogger("ingestao")


def _job(nome: str, coletor):
    def executar():
        try:
            n = gravar(coletor())
            log.info("%s: %d leituras gravadas", nome, n)
        except Exception:  # noqa: BLE001
            log.exception("%s falhou", nome)

    return executar


def pos_processar() -> None:
    """Agregados (só no Postgres puro) → anomalias → alertas, nesta ordem."""
    try:
        if not tem_timescale():
            atualizar()
        log.info("anomalias: %d, alertas: %d", detectar_e_gravar(), enviar_pendentes())
    except Exception:  # noqa: BLE001
        log.exception("pós-processamento falhou")


def main() -> None:
    log.info("schema: modo %s", init())
    try:
        mqtt_consumer.iniciar(bloquear=False)
    except Exception:  # noqa: BLE001 — sem broker, as fontes HTTP seguem funcionando
        log.exception("MQTT indisponível; seguindo só com coletores HTTP")
    iniciar_em_thread()  # bot do Telegram (/start, /agora, perguntas)
    sched = BlockingScheduler(timezone="UTC")
    sched.add_job(_job("sensor_community", sensor_community.coletar), "interval", minutes=5)
    sched.add_job(_job("openaq", openaq.coletar), "interval", minutes=30)
    sched.add_job(_job("inmet", inmet.coletar), "interval", hours=1)
    sched.add_job(pos_processar, "interval", minutes=10, max_instances=1)
    agora = datetime.now(timezone.utc)
    for job in sched.get_jobs():  # primeira coleta imediata
        job.modify(next_run_time=agora)
    sched.start()


if __name__ == "__main__":
    main()
