"""Gravação idempotente de sensores e leituras no TimescaleDB."""
from sqlalchemy import text

from core.config import get_settings
from core.db import conexao
from core.models import Leitura
from pipeline.normalize import normalizar

SQL_SENSOR = text("""
INSERT INTO sensores (sensor_id, fonte, cidade, bairro, lat, lon)
VALUES (:sensor_id, :fonte, :cidade, :bairro, :lat, :lon)
ON CONFLICT (sensor_id) DO UPDATE
  SET lat = COALESCE(EXCLUDED.lat, sensores.lat),
      bairro = COALESCE(EXCLUDED.bairro, sensores.bairro),
      lon = COALESCE(EXCLUDED.lon, sensores.lon)
""")

SQL_LEITURA = text("""
INSERT INTO leituras (medido_em, sensor_id, metrica, valor, unidade)
VALUES (:medido_em, :sensor_id, :metrica, :valor, :unidade)
ON CONFLICT DO NOTHING
""")


def gravar(leituras: list[Leitura]) -> int:
    leituras = normalizar(leituras)
    if not leituras:
        return 0
    cidade = get_settings().cidade_padrao
    sensores = {
        le.sensor_id: {"sensor_id": le.sensor_id, "fonte": le.fonte, "cidade": cidade,
                       "bairro": le.bairro, "lat": le.lat, "lon": le.lon}
        for le in leituras
    }
    with conexao() as conn:
        conn.execute(SQL_SENSOR, list(sensores.values()))
        conn.execute(
            SQL_LEITURA,
            [le.model_dump(include={"medido_em", "sensor_id", "metrica", "valor", "unidade"})
             for le in leituras],
        )
    return len(leituras)
