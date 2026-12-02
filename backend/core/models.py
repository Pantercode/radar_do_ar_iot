"""Formato único de leitura: toda fonte é convertida para `Leitura` antes de gravar."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Fonte = Literal["sensor_community", "openaq", "inmet", "esp32", "demo"]
Metrica = Literal["pm25", "pm10", "temperatura", "umidade", "chuva", "vento"]

UNIDADES: dict[str, str] = {
    "pm25": "µg/m³",
    "pm10": "µg/m³",
    "temperatura": "°C",
    "umidade": "%",
    "chuva": "mm",
    "vento": "m/s",
}


class Leitura(BaseModel):
    sensor_id: str
    fonte: Fonte
    lat: float | None = None
    lon: float | None = None
    bairro: str | None = None
    metrica: Metrica
    valor: float
    unidade: str
    medido_em: datetime = Field(description="Sempre em UTC")
