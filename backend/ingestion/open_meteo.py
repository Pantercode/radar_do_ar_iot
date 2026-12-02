"""Coletor Open-Meteo: qualidade do ar e clima modelados para todos os municípios do catálogo.

Fonte e honestidade dos dados
    - Qualidade do ar: Open-Meteo Air Quality API, que redistribui o modelo europeu CAMS
      (Copernicus Atmosphere Monitoring Service). São **estimativas de modelo**, não medições;
      por isso os pontos entram com ``fonte="modelo"`` e nome "<cidade> (modelo regional)".
    - Clima: Open-Meteo Forecast API (temperatura, umidade e chuva horárias).
    - Ambas são gratuitas e sem chave (limite de uso não comercial: 10 mil chamadas/dia).

Eficiência
    A API aceita listas de coordenadas: uma única chamada traz todas as cidades
    (``LOTE`` por requisição). Coleta horária = 2 chamadas/hora, longe do limite.

Uso::

    python -m ingestion.open_meteo              # coleta as últimas 24 h e grava
    python -m ingestion.open_meteo --historico  # carga inicial: últimos 92 dias
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import httpx

from core.geo import CIDADES_SP, Cidade
from core.models import UNIDADES, Leitura

log = logging.getLogger(__name__)

URL_AR = "https://air-quality-api.open-meteo.com/v1/air-quality"
URL_CLIMA = "https://api.open-meteo.com/v1/forecast"
LOTE = 25                     # cidades por requisição (URL curta e respostas rápidas)
MAX_DIAS_HISTORICO = 92       # limite do endpoint de qualidade do ar

#: variável da API -> métrica do projeto
VARIAVEIS_AR = {"pm2_5": "pm25", "pm10": "pm10"}
VARIAVEIS_CLIMA = {
    "temperature_2m": "temperatura",
    "relative_humidity_2m": "umidade",
    "precipitation": "chuva",
}


def sensor_id(cidade: Cidade) -> str:
    """ID estável do ponto de modelo de uma cidade (ex.: ``om-campinas``)."""
    return f"om-{cidade.slug}"


def _lotes(itens: tuple[Cidade, ...], tamanho: int):
    for i in range(0, len(itens), tamanho):
        yield itens[i:i + tamanho]


def _consultar(url: str, cidades: tuple[Cidade, ...], variaveis: list[str], dias: int) -> list[dict]:
    """Faz uma chamada para um lote de cidades e devolve um bloco ``hourly`` por cidade, na mesma ordem."""
    params = {
        "latitude": ",".join(f"{c.lat:.3f}" for c in cidades),
        "longitude": ",".join(f"{c.lon:.3f}" for c in cidades),
        "hourly": ",".join(variaveis),
        "past_days": dias,
        "forecast_days": 1,          # o dia de hoje; horas futuras são descartadas em _converter
        "timezone": "UTC",
    }
    resposta = httpx.get(url, params=params, timeout=90)
    resposta.raise_for_status()
    dados = resposta.json()
    return dados if isinstance(dados, list) else [dados]   # 1 cidade -> objeto; várias -> lista


def _converter(cidade: Cidade, bloco: dict, mapa: dict[str, str], agora: datetime) -> list[Leitura]:
    """Transforma o bloco ``hourly`` de uma cidade em ``Leitura``s, ignorando nulos e horas futuras."""
    horas = [datetime.fromisoformat(t).replace(tzinfo=timezone.utc) for t in bloco["hourly"]["time"]]
    leituras: list[Leitura] = []
    for variavel, metrica in mapa.items():
        for instante, valor in zip(horas, bloco["hourly"].get(variavel, []), strict=False):
            if valor is None or instante > agora:
                continue
            leituras.append(Leitura(
                sensor_id=sensor_id(cidade), fonte="modelo", lat=cidade.lat, lon=cidade.lon,
                cidade=cidade.nome, nome=f"{cidade.nome} (modelo regional)",
                metrica=metrica, valor=float(valor), unidade=UNIDADES[metrica], medido_em=instante,
            ))
    return leituras


def coletar(dias: int = 1, cidades: tuple[Cidade, ...] = CIDADES_SP) -> list[Leitura]:
    """Coleta ar e clima de todas as cidades nos últimos ``dias`` (1 a 92).

    Falha de um lote é registrada e não impede os outros (coleta parcial é melhor que nenhuma).

    Returns:
        Leituras horárias prontas para ``pipeline.storage.gravar``.
    """
    dias = max(1, min(dias, MAX_DIAS_HISTORICO))
    agora = datetime.now(timezone.utc)
    leituras: list[Leitura] = []
    for lote in _lotes(cidades, LOTE):
        for url, mapa in ((URL_AR, VARIAVEIS_AR), (URL_CLIMA, VARIAVEIS_CLIMA)):
            try:
                blocos = _consultar(url, lote, list(mapa), dias)
            except Exception:  # noqa: BLE001
                log.exception("Open-Meteo falhou para %d cidades (%s)", len(lote), url)
                continue
            for cidade, bloco in zip(lote, blocos, strict=False):
                leituras.extend(_converter(cidade, bloco, mapa, agora))
    log.info("Open-Meteo: %d leituras de %d cidades (%d dia(s))", len(leituras), len(cidades), dias)
    return leituras


def precisa_historico(janela: timedelta = timedelta(days=30)) -> bool:
    """``True`` quando ainda não há histórico de modelo no banco (primeira execução)."""
    from core.db import consultar

    linhas = consultar("SELECT min(medido_em) AS inicio FROM leituras l JOIN sensores s USING (sensor_id) "
                       "WHERE s.fonte = 'modelo'")
    inicio = linhas[0]["inicio"] if linhas else None
    return inicio is None or inicio > datetime.now(timezone.utc) - janela


if __name__ == "__main__":
    import sys

    from pipeline.storage import gravar

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    total = gravar(coletar(MAX_DIAS_HISTORICO if "--historico" in sys.argv else 1))
    print(f"{total} leituras gravadas")
