"""FiltroAnalise: o recorte escolhido no dashboard ou extraído da pergunta pelo agente."""
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Metrica = Literal["pm25", "pm10", "temperatura", "umidade", "chuva"]
Publico = Literal["leigo", "gestor", "tecnico"]


class FiltroAnalise(BaseModel):
    cidade: str | None = None
    bairro: str | None = None
    sensor_id: str | None = None
    metrica: Metrica = "pm25"
    inicio: date | None = None
    fim: date | None = None
    dias: int = Field(30, ge=1, le=730)
    granularidade: Literal["hora", "dia", "semana", "mes"] = "dia"
    comparacao: Literal["periodo_anterior", "ano_anterior", "bairros"] = "periodo_anterior"
    horizonte_dias: int = Field(7, ge=1, le=30)
    fonte: Literal["todas", "oficiais", "comunitarios", "esp32"] = "todas"
    publico: Publico = "leigo"
    # Área desenhada no mapa (arrastar/zoom no dashboard). Todos ou nenhum.
    lat_min: float | None = Field(None, ge=-90, le=90)
    lat_max: float | None = Field(None, ge=-90, le=90)
    lon_min: float | None = Field(None, ge=-180, le=180)
    lon_max: float | None = Field(None, ge=-180, le=180)

    @model_validator(mode="after")
    def _periodo(self):
        if self.inicio and self.fim and self.inicio > self.fim:
            raise ValueError("inicio deve ser anterior a fim")
        caixa = [self.lat_min, self.lat_max, self.lon_min, self.lon_max]
        if any(v is not None for v in caixa) and any(v is None for v in caixa):
            raise ValueError("área do mapa precisa de lat_min, lat_max, lon_min e lon_max")
        return self

    @property
    def tem_area(self) -> bool:
        return self.lat_min is not None

    def periodo(self) -> tuple[date, date]:
        fim = self.fim or datetime.now(timezone.utc).date()
        inicio = self.inicio or fim - timedelta(days=self.dias - 1)
        return inicio, fim

    def periodo_comparacao(self) -> tuple[date, date]:
        ini, fim = self.periodo()
        if self.comparacao == "ano_anterior":
            return ini.replace(year=ini.year - 1), fim.replace(year=fim.year - 1)
        duracao = (fim - ini).days + 1
        return ini - timedelta(days=duracao), ini - timedelta(days=1)

    def fontes_sql(self) -> list[str] | None:
        return {
            "todas": None,
            "oficiais": ["openaq", "inmet"],
            "comunitarios": ["sensor_community"],
            "esp32": ["esp32"],
        }[self.fonte]
