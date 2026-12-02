"""Modelo canônico de leitura: toda fonte é convertida para ``Leitura`` antes de gravar.

Contrato
    - ``medido_em`` sempre em UTC (``pipeline.normalize`` garante).
    - ``valor`` na unidade padrão da métrica (``UNIDADES``); quem converte é o coletor.
    - ``cidade``/``bairro``/``nome`` são opcionais: quando ausentes, ``pipeline.storage``
      infere a cidade pela coordenada (``core.geo``).
"""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

#: Origem da leitura. ``modelo`` = estimativa do CAMS via Open-Meteo (não é medição);
#: ``demo`` = dados sintéticos de demonstração (scripts/seed_demo.py).
Fonte = Literal["sensor_community", "openaq", "inmet", "esp32", "modelo", "demo"]
Metrica = Literal["pm25", "pm10", "temperatura", "umidade", "chuva", "vento"]

#: Unidade padrão de cada métrica no banco.
UNIDADES: dict[str, str] = {
    "pm25": "µg/m³",
    "pm10": "µg/m³",
    "temperatura": "°C",
    "umidade": "%",
    "chuva": "mm",
    "vento": "m/s",
}


class Leitura(BaseModel):
    """Uma medição (ou estimativa) de uma métrica, em um ponto e instante."""

    sensor_id: str = Field(description="ID estável e prefixado pela fonte (ex.: sc-123, om-campinas)")
    fonte: Fonte
    lat: float | None = None
    lon: float | None = None
    cidade: str | None = None
    bairro: str | None = None
    nome: str | None = Field(None, description="Rótulo legível do ponto para mapa e rankings")
    metrica: Metrica
    valor: float
    unidade: str
    medido_em: datetime = Field(description="Sempre em UTC")
