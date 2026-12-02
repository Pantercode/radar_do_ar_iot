"""Detecção de anomalias: z-score robusto por sensor + limite da OMS para PM2.5."""
import numpy as np
from sqlalchemy import text

from core.db import conexao, consultar

LIMITE_OMS_PM25_24H = 15.0  # µg/m³ — diretriz OMS 2021 (média 24 h)
LIMITE_OMS_PM10_24H = 45.0
Z_LIMIAR = 3.5


def zscore_robusto(valores: np.ndarray) -> np.ndarray:
    """Z-score com mediana e MAD: menos sensível aos próprios picos que queremos achar."""
    mediana = np.median(valores)
    mad = np.median(np.abs(valores - mediana)) or 1e-9
    return 0.6745 * (valores - mediana) / mad


def detectar(janela_horas: int = 24) -> list[dict]:
    linhas = consultar(
        """
        SELECT sensor_id, metrica, hora AS medido_em, media AS valor
        FROM leituras_hora
        WHERE hora > now() - make_interval(hours => :h) AND metrica IN ('pm25','pm10')
        ORDER BY sensor_id, metrica, hora
        """,
        h=janela_horas,
    )
    eventos: list[dict] = []
    grupos: dict[tuple, list[dict]] = {}
    for ln in linhas:
        grupos.setdefault((ln["sensor_id"], ln["metrica"]), []).append(ln)

    for (_sensor_id, metrica), pts in grupos.items():
        if len(pts) < 6:
            continue
        vals = np.array([p["valor"] for p in pts])
        z = zscore_robusto(vals)
        ultimo, z_ult = pts[-1], float(z[-1])
        if abs(z_ult) >= Z_LIMIAR:
            eventos.append({**ultimo, "score": round(z_ult, 2), "metodo": "zscore"})
        limite = LIMITE_OMS_PM25_24H if metrica == "pm25" else LIMITE_OMS_PM10_24H
        if vals.mean() > limite:
            eventos.append({**ultimo, "valor": float(vals.mean()),
                            "score": round(vals.mean() / limite, 2), "metodo": "limite_oms"})
    return eventos


def detectar_e_gravar() -> int:
    eventos = detectar()
    if not eventos:
        return 0
    with conexao() as conn:
        conn.execute(
            text("""
                INSERT INTO anomalias (medido_em, sensor_id, metrica, valor, score, metodo)
                SELECT :medido_em, :sensor_id, :metrica, :valor, :score, :metodo
                WHERE NOT EXISTS (
                  SELECT 1 FROM anomalias
                  WHERE sensor_id = :sensor_id AND metrica = :metrica
                    AND medido_em = :medido_em AND metodo = :metodo)
            """),
            eventos,
        )
    return len(eventos)
