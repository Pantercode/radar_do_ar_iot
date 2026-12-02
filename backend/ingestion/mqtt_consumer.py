"""Consumidor MQTT: assina radar/+/leituras (ESP32) e repassa ao pipeline."""
import json
import logging
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

from core.config import get_settings
from core.models import UNIDADES, Leitura
from pipeline.storage import gravar

log = logging.getLogger(__name__)
TOPICO = "radar/+/leituras"
CAMPOS = {"pm25": "pm25", "pm10": "pm10", "temperatura": "temperatura", "umidade": "umidade"}


def parse(payload: bytes) -> list[Leitura]:
    dados = json.loads(payload)
    agora = datetime.now(timezone.utc)
    dev = str(dados["device_id"])
    leituras = []
    for campo, metrica in CAMPOS.items():
        if dados.get(campo) is None:
            continue
        leituras.append(
            Leitura(
                sensor_id=dev if dev.startswith("esp32") else f"esp32-{dev}",
                fonte="esp32",
                lat=dados.get("lat"),
                lon=dados.get("lon"),
                bairro=dados.get("bairro"),
                metrica=metrica,
                valor=float(dados[campo]),
                unidade=UNIDADES[metrica],
                medido_em=agora,
            )
        )
    return leituras


def _on_connect(client, _userdata, _flags, rc, _props=None):
    log.info("MQTT conectado (rc=%s), assinando %s", rc, TOPICO)
    client.subscribe(TOPICO, qos=1)


def _on_message(_client, _userdata, msg):
    try:
        gravar(parse(msg.payload))
    except Exception:  # noqa: BLE001 — uma mensagem ruim não derruba o consumidor
        log.exception("payload inválido em %s", msg.topic)


def iniciar(bloquear: bool = True) -> mqtt.Client:
    s = get_settings()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="radar-backend")
    client.on_connect = _on_connect
    client.on_message = _on_message
    if s.mqtt_user:
        client.username_pw_set(s.mqtt_user, s.mqtt_pass)
    if s.mqtt_tls:  # HiveMQ Cloud / brokers gerenciados (porta TCP 1883 aberta só no ambiente local)
        client.tls_set()
    client.reconnect_delay_set(min_delay=1, max_delay=60)
    client.connect(s.mqtt_host, s.mqtt_port, keepalive=60)
    if bloquear:
        client.loop_forever()
    else:
        client.loop_start()
    return client


if __name__ == "__main__":  # python -m ingestion.mqtt_consumer  (só o MQTT, sem os coletores HTTP)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    iniciar(bloquear=True)
