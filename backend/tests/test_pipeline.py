from datetime import datetime, timedelta, timezone

import numpy as np

from analytics.estatistica import mann_kendall, sen_slope
from core.models import Leitura
from ingestion import inmet, mqtt_consumer, sensor_community
from pipeline.anomalies import zscore_robusto
from pipeline.normalize import normalizar


def _le(valor, metrica="pm25", dt=None):
    return Leitura(sensor_id="x", fonte="esp32", metrica=metrica, valor=valor, unidade="µg/m³",
                   medido_em=dt or datetime(2026, 12, 1, 12, tzinfo=timezone.utc))


def test_normalizar_descarta_impossivel_e_duplicado():
    dt = datetime(2026, 12, 1, 9, tzinfo=timezone(timedelta(hours=-3)))
    saida = normalizar([_le(-1), _le(10, dt=dt), _le(10, dt=dt), _le(150, "umidade")])
    assert len(saida) == 1
    assert saida[0].medido_em.tzinfo == timezone.utc and saida[0].medido_em.hour == 12


def test_parse_sensor_community():
    item = [{"timestamp": "2026-12-01 22:10:03", "location": {"latitude": "-23.5", "longitude": "-46.6"},
             "sensor": {"id": 42}, "sensordatavalues": [
                 {"value_type": "P2", "value": "13.2"}, {"value_type": "P1", "value": "20"},
                 {"value_type": "noise", "value": "1"}]}]
    out = sensor_community.parse(item)
    assert {o.metrica for o in out} == {"pm25", "pm10"} and out[0].sensor_id == "sc-42"


def test_parse_inmet():
    reg = [{"DT_MEDICAO": "2026-12-01", "HR_MEDICAO": "1200", "CD_ESTACAO": "A701",
            "VL_LATITUDE": "-23.49", "VL_LONGITUDE": "-46.62", "TEM_INS": "24.1",
            "UMD_INS": "60", "CHUVA": "", "VEN_VEL": "2.1"}]
    out = inmet.parse(reg)
    assert {o.metrica for o in out} == {"temperatura", "umidade", "vento"}


def test_parse_mqtt_esp32():
    out = mqtt_consumer.parse(b'{"device_id":"sala","pm25":11.5,"temperatura":23,"umidade":55}')
    assert len(out) == 3 and out[0].sensor_id == "esp32-sala"


def test_zscore_robusto_detecta_pico():
    x = np.array([10, 11, 9, 10, 12, 10, 11, 60.0])
    assert zscore_robusto(x)[-1] > 3.5


def test_mann_kendall_e_sen():
    x = np.arange(30) * 0.5 + np.random.default_rng(0).normal(0, 0.3, 30)
    tau, p = mann_kendall(x)
    assert tau > 0.5 and p < 0.01
    assert abs(sen_slope(x) - 0.5) < 0.1
