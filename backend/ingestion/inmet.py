"""Coletor INMET — estações automáticas (temperatura, chuva, vento). Roda a cada 1 h.

A API do INMET passou a exigir token em parte das rotas. Sem `INMET_TOKEN`, tenta a rota
pública; com token, usa a rota autenticada.
"""
from datetime import date, datetime, timedelta, timezone

import httpx

from core.config import get_settings
from core.models import UNIDADES, Leitura

BASE = "https://apitempo.inmet.gov.br"
ESTACOES_SP = ["A701", "A771"]  # São Paulo - Mirante, São Paulo - Interlagos
CAMPOS = {"TEM_INS": "temperatura", "UMD_INS": "umidade", "CHUVA": "chuva", "VEN_VEL": "vento"}


def _url(ini: date, fim: date, estacao: str) -> str:
    token = get_settings().inmet_token
    if token:
        return f"{BASE}/token/estacao/{ini}/{fim}/{estacao}/{token}"
    return f"{BASE}/estacao/{ini}/{fim}/{estacao}"


def parse(registros: list[dict]) -> list[Leitura]:
    leituras: list[Leitura] = []
    for r in registros:
        hora = (r.get("HR_MEDICAO") or "0000").zfill(4)
        medido_em = datetime.strptime(f"{r['DT_MEDICAO']} {hora}", "%Y-%m-%d %H%M").replace(
            tzinfo=timezone.utc  # INMET publica em UTC
        )
        for campo, metrica in CAMPOS.items():
            bruto = r.get(campo)
            if bruto in (None, ""):
                continue
            leituras.append(
                Leitura(
                    sensor_id=f"inmet-{r['CD_ESTACAO']}",
                    fonte="inmet",
                    lat=float(r["VL_LATITUDE"]) if r.get("VL_LATITUDE") else None,
                    lon=float(r["VL_LONGITUDE"]) if r.get("VL_LONGITUDE") else None,
                    metrica=metrica,
                    valor=float(bruto),
                    unidade=UNIDADES[metrica],
                    medido_em=medido_em,
                )
            )
    return leituras


def coletar() -> list[Leitura]:
    hoje = datetime.now(timezone.utc).date()
    leituras: list[Leitura] = []
    with httpx.Client(timeout=30) as cli:
        for est in ESTACOES_SP:
            resp = cli.get(_url(hoje - timedelta(days=1), hoje, est))
            if resp.status_code != 200 or not resp.content:
                continue
            leituras.extend(parse(resp.json()))
    return leituras
