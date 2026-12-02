"""Coletor OpenAQ v3 — estações oficiais. Roda a cada 30 min.

Docs: https://docs.openaq.org/using-the-api/api-key
- Chave gratuita no header `X-API-Key`.
- bbox = minLon,minLat,maxLon,maxLat.
- /locations/{id}/latest não traz o parâmetro: cruza `sensorsId` com `sensors[].parameter.name`.
- Plano grátis: 60 req/min e 2 000 req/h → o coletor respeita `x-ratelimit-*` e 429.
"""
import logging
import time
from datetime import datetime

import httpx

from core.config import get_settings
from core.models import UNIDADES, Leitura

log = logging.getLogger(__name__)
BASE = "https://api.openaq.org/v3"
PARAMETROS = {"pm25": "pm25", "pm10": "pm10", "temperature": "temperatura",
              "relativehumidity": "umidade"}
MAX_LOCAIS = 40          # 41 requisições por ciclo (bem abaixo de 2 000/h com ciclos de 30 min)
INTERVALO_MIN_S = 1.1    # ~55 req/min, abaixo do limite de 60


class _Cliente:
    def __init__(self, chave: str):
        self.http = httpx.Client(base_url=BASE, timeout=30, headers={"X-API-Key": chave})
        self._ultima = 0.0

    def get(self, caminho: str, **params) -> dict:
        for _ in range(3):
            espera = INTERVALO_MIN_S - (time.monotonic() - self._ultima)
            if espera > 0:
                time.sleep(espera)
            self._ultima = time.monotonic()
            resp = self.http.get(caminho, params=params or None)
            if resp.status_code == 429:
                reset = int(resp.headers.get("x-ratelimit-reset", "60"))
                log.warning("OpenAQ 429: aguardando %ss", reset)
                time.sleep(min(reset, 120))
                continue
            resp.raise_for_status()
            if resp.headers.get("x-ratelimit-remaining") == "0":
                time.sleep(min(int(resp.headers.get("x-ratelimit-reset", "60")), 120))
            return resp.json()
        raise RuntimeError(f"OpenAQ: limite de requisições persistente em {caminho}")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.http.close()


def parse(local: dict, ultimas: list[dict]) -> list[Leitura]:
    sensores = {sen["id"]: PARAMETROS.get(sen["parameter"]["name"])
                for sen in local.get("sensors", [])}
    leituras = []
    for u in ultimas:
        metrica = sensores.get(u.get("sensorsId"))
        if not metrica or u.get("value") is None:
            continue
        coord = u.get("coordinates") or {}
        base = local.get("coordinates") or {}
        leituras.append(Leitura(
            sensor_id=f"oaq-{local['id']}",
            fonte="openaq",
            lat=coord.get("latitude") or base.get("latitude"),
            lon=coord.get("longitude") or base.get("longitude"),
            metrica=metrica,
            valor=float(u["value"]),
            unidade=UNIDADES[metrica],
            medido_em=datetime.fromisoformat(u["datetime"]["utc"].replace("Z", "+00:00")),
        ))
    return leituras


def coletar() -> list[Leitura]:
    s = get_settings()
    if not s.openaq_api_key:
        log.info("OPENAQ_API_KEY vazia: coletor OpenAQ desligado")
        return []
    bbox = f"{s.bbox_lon_min},{s.bbox_lat_min},{s.bbox_lon_max},{s.bbox_lat_max}"
    leituras: list[Leitura] = []
    with _Cliente(s.openaq_api_key) as cli:
        locais = cli.get("/locations", bbox=bbox, limit=MAX_LOCAIS)["results"]
        for local in locais:
            if not any(PARAMETROS.get(x["parameter"]["name"]) for x in local.get("sensors", [])):
                continue  # estação sem métricas que usamos: economiza requisição
            ultimas = cli.get(f"/locations/{local['id']}/latest").get("results", [])
            leituras.extend(parse(local, ultimas))
    return leituras
