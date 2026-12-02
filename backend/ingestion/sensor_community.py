"""Coletor Sensor.Community — API aberta, sem chave. Roda a cada 5 min."""
from datetime import datetime, timezone

import httpx

from core.config import get_settings
from core.models import UNIDADES, Leitura

URL = "https://data.sensor.community/airrohr/v1/filter/area={lat},{lon},{raio_km}"

# P1 = PM10, P2 = PM2.5 na nomenclatura do projeto airrohr
MAPA = {"P1": "pm10", "P2": "pm25", "temperature": "temperatura", "humidity": "umidade"}


def _centro() -> tuple[float, float]:
    s = get_settings()
    return (s.bbox_lat_min + s.bbox_lat_max) / 2, (s.bbox_lon_min + s.bbox_lon_max) / 2


def parse(itens: list[dict]) -> list[Leitura]:
    leituras: list[Leitura] = []
    for item in itens:
        loc = item.get("location", {})
        sensor_id = f"sc-{item['sensor']['id']}"
        medido_em = datetime.strptime(item["timestamp"], "%Y-%m-%d %H:%M:%S").replace(
            tzinfo=timezone.utc
        )
        for v in item.get("sensordatavalues", []):
            metrica = MAPA.get(v.get("value_type"))
            if not metrica:
                continue
            try:
                valor = float(v["value"])
            except (TypeError, ValueError):
                continue
            leituras.append(
                Leitura(
                    sensor_id=sensor_id,
                    fonte="sensor_community",
                    lat=float(loc["latitude"]) if loc.get("latitude") else None,
                    lon=float(loc["longitude"]) if loc.get("longitude") else None,
                    metrica=metrica,
                    valor=valor,
                    unidade=UNIDADES[metrica],
                    medido_em=medido_em,
                )
            )
    return leituras


def coletar(raio_km: int = 30) -> list[Leitura]:
    lat, lon = _centro()
    resp = httpx.get(URL.format(lat=lat, lon=lon, raio_km=raio_km), timeout=30)
    resp.raise_for_status()
    return parse(resp.json())
