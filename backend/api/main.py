"""API FastAPI do Radar do Ar.  Uso: uvicorn api.main:app --reload"""
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from api.routes import agente, analises, ao_vivo, dados, relatorios
from core.config import RAIZ, get_settings

log = logging.getLogger("api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    from db.init import init

    try:
        log.info("schema: modo %s", init())  # idempotente — no Render roda a cada deploy
    except Exception:  # noqa: BLE001 — a API sobe mesmo sem banco (ex.: /saude, /docs)
        log.exception("não consegui aplicar o schema")
    yield


app = FastAPI(
    title="Radar do Ar",
    version="0.1.0",
    description="Qualidade do ar em tempo real + Analista de dados (Gemini com harness).",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)

ROTAS = [(dados, "dados"), (analises, "análises"), (agente, "agente"),
         (relatorios, "relatórios"), (ao_vivo, "ao vivo")]
for modulo, tag in ROTAS:
    app.include_router(modulo.router, tags=[tag])
    # mesmo conteúdo sob /api: o dashboard servido por esta API usa /api/* (igual ao proxy do Vite)
    app.include_router(modulo.router, prefix="/api", include_in_schema=False)


@app.get("/saude")
def saude() -> dict:
    return {"ok": True}


# Dashboard: se o build do frontend existir, a própria API serve o site (http://localhost:8000)
_DIST = Path(os.getenv("FRONTEND_DIST", RAIZ / "frontend" / "dist"))
if (_DIST / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def site() -> FileResponse:
        return FileResponse(_DIST / "index.html")
