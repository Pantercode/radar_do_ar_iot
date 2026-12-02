"""Catálogo geográfico do Radar do Ar: municípios do estado de São Paulo monitorados.

Por que um catálogo fixo
    As fontes de sensores comunitários têm pouquíssima cobertura no interior (em dez/2026,
    um único sensor ativo do Sensor.Community no estado). Para cobrir o estado inteiro, o
    coletor ``ingestion.open_meteo`` consulta um modelo regional de qualidade do ar em pontos
    fixos: o centro de cada município desta lista.

Critério da lista
    As maiores cidades por população, os polos regionais de cada mesorregião e municípios
    com histórico industrial relevante para poluição (Cubatão, Paulínia). Coordenadas do
    centro urbano, com precisão de ~1 km (suficiente: a grade do modelo é bem mais grossa).
"""
from __future__ import annotations

import math
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Cidade:
    """Município monitorado. ``regiao`` agrupa no painel e no relatório."""

    nome: str
    lat: float
    lon: float
    regiao: str

    @property
    def slug(self) -> str:
        """Identificador ASCII estável, usado no ``sensor_id`` (ex.: ``sao-jose-dos-campos``)."""
        sem_acento = "".join(c for c in unicodedata.normalize("NFKD", self.nome.lower())
                             if not unicodedata.combining(c))
        return "-".join(sem_acento.replace("'", "").split())


CIDADES_SP: tuple[Cidade, ...] = (
    # Região Metropolitana de São Paulo
    Cidade("São Paulo", -23.550, -46.633, "Grande São Paulo"),
    Cidade("Guarulhos", -23.454, -46.534, "Grande São Paulo"),
    Cidade("São Bernardo do Campo", -23.694, -46.565, "Grande São Paulo"),
    Cidade("Santo André", -23.664, -46.538, "Grande São Paulo"),
    Cidade("Osasco", -23.532, -46.792, "Grande São Paulo"),
    Cidade("Mauá", -23.668, -46.461, "Grande São Paulo"),
    Cidade("Mogi das Cruzes", -23.523, -46.188, "Grande São Paulo"),
    Cidade("Diadema", -23.686, -46.623, "Grande São Paulo"),
    Cidade("Carapicuíba", -23.522, -46.836, "Grande São Paulo"),
    Cidade("Itaquaquecetuba", -23.486, -46.348, "Grande São Paulo"),
    Cidade("Suzano", -23.542, -46.311, "Grande São Paulo"),
    Cidade("Taboão da Serra", -23.626, -46.791, "Grande São Paulo"),
    Cidade("Barueri", -23.511, -46.876, "Grande São Paulo"),
    Cidade("Embu das Artes", -23.649, -46.852, "Grande São Paulo"),
    Cidade("Cotia", -23.604, -46.919, "Grande São Paulo"),
    Cidade("São Caetano do Sul", -23.623, -46.551, "Grande São Paulo"),
    # Campinas e entorno
    Cidade("Campinas", -22.907, -47.063, "Campinas"),
    Cidade("Sumaré", -22.822, -47.267, "Campinas"),
    Cidade("Hortolândia", -22.858, -47.220, "Campinas"),
    Cidade("Indaiatuba", -23.088, -47.218, "Campinas"),
    Cidade("Americana", -22.739, -47.331, "Campinas"),
    Cidade("Paulínia", -22.761, -47.154, "Campinas"),
    Cidade("Jundiaí", -23.186, -46.884, "Campinas"),
    Cidade("Bragança Paulista", -22.952, -46.542, "Campinas"),
    Cidade("Atibaia", -23.117, -46.550, "Campinas"),
    Cidade("Piracicaba", -22.725, -47.649, "Campinas"),
    Cidade("Limeira", -22.564, -47.401, "Campinas"),
    Cidade("Rio Claro", -22.411, -47.561, "Campinas"),
    # Baixada Santista e litoral
    Cidade("Santos", -23.961, -46.333, "Litoral"),
    Cidade("São Vicente", -23.963, -46.392, "Litoral"),
    Cidade("Guarujá", -23.993, -46.256, "Litoral"),
    Cidade("Praia Grande", -24.006, -46.403, "Litoral"),
    Cidade("Cubatão", -23.895, -46.425, "Litoral"),
    Cidade("Caraguatatuba", -23.620, -45.413, "Litoral"),
    Cidade("Registro", -24.488, -47.844, "Litoral"),
    # Vale do Paraíba
    Cidade("São José dos Campos", -23.180, -45.887, "Vale do Paraíba"),
    Cidade("Jacareí", -23.305, -45.966, "Vale do Paraíba"),
    Cidade("Taubaté", -23.026, -45.556, "Vale do Paraíba"),
    # Sorocaba e sudoeste
    Cidade("Sorocaba", -23.501, -47.458, "Sorocaba"),
    Cidade("Botucatu", -22.886, -48.445, "Sorocaba"),
    # Interior norte e oeste
    Cidade("Ribeirão Preto", -21.178, -47.810, "Interior"),
    Cidade("Franca", -20.539, -47.401, "Interior"),
    Cidade("São Carlos", -22.017, -47.890, "Interior"),
    Cidade("Araraquara", -21.794, -48.176, "Interior"),
    Cidade("Bauru", -22.315, -49.061, "Interior"),
    Cidade("Marília", -22.214, -49.946, "Interior"),
    Cidade("São José do Rio Preto", -20.820, -49.379, "Interior"),
    Cidade("Araçatuba", -21.209, -50.433, "Interior"),
    Cidade("Presidente Prudente", -22.125, -51.389, "Interior"),
    Cidade("Ourinhos", -22.979, -49.871, "Interior"),
)


def distancia_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distância de grande círculo (Haversine) em km."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def cidade_mais_proxima(lat: float, lon: float, raio_km: float = 25.0) -> Cidade | None:
    """Município do catálogo mais próximo de um ponto, se estiver dentro de ``raio_km``.

    Usado para atribuir cidade a sensores de fontes que só informam coordenadas
    (Sensor.Community, OpenAQ, ESP32 sem campo ``cidade``).
    """
    melhor = min(CIDADES_SP, key=lambda c: distancia_km(lat, lon, c.lat, c.lon))
    return melhor if distancia_km(lat, lon, melhor.lat, melhor.lon) <= raio_km else None
