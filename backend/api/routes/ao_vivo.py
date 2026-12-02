"""WS /ao-vivo — empurra leituras novas para o dashboard (polling leve no banco)."""
import asyncio
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool

from core.db import consultar

router = APIRouter()
INTERVALO_S = 15


def _novas(desde: datetime) -> list[dict]:
    return consultar(
        """
        SELECT l.sensor_id, s.bairro, s.lat, s.lon, l.metrica, l.valor, l.medido_em
        FROM leituras l JOIN sensores s USING (sensor_id)
        WHERE l.medido_em > :desde AND l.metrica = 'pm25'
        ORDER BY l.medido_em LIMIT 500
        """,
        desde=desde,
    )


@router.websocket("/ao-vivo")
async def ao_vivo(ws: WebSocket) -> None:
    await ws.accept()
    desde = datetime.now(timezone.utc) - timedelta(minutes=5)
    try:
        while True:
            linhas = await run_in_threadpool(_novas, desde)
            if linhas:
                desde = max(r["medido_em"] for r in linhas)
                await ws.send_json({"leituras": [
                    {**r, "medido_em": r["medido_em"].isoformat()} for r in linhas]})
            await asyncio.sleep(INTERVALO_S)
    except WebSocketDisconnect:
        return
