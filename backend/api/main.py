"""Aplicação FastAPI do Radar do Ar.

Execução
    - Local:   ``uvicorn api.main:app --reload`` (também serve o site buildado em :8000).
    - Vercel:  importada por ``/api/index.py`` como função serverless Python.

Rotas
    Cada roteador é registrado duas vezes: na raiz (``/painel``) e sob ``/api`` (``/api/painel``).
    O dashboard sempre chama ``/api/*``: localmente via proxy do Vite ou pela própria API em
    :8000, e na Vercel pela mesma origem do site. A documentação (``/docs``) lista só a raiz.
"""
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from api.routes import agente, analises, ao_vivo, dados, relatorios, tarefas
from core.config import RAIZ, get_settings

log = logging.getLogger("api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Aplica o schema ao subir, só em processo de longa duração.

    No serverless cada *cold start* pagaria essa ida ao banco; lá o schema é aplicado uma
    única vez por ``POST /api/tarefas/instalar``.
    """
    if not get_settings().serverless:
        from db.init import init

        try:
            log.info("schema: modo %s", init())
        except Exception:  # noqa: BLE001 — a API sobe mesmo sem banco (/saude, /docs)
            log.exception("não consegui aplicar o schema")
    yield


app = FastAPI(
    title="Radar do Ar",
    version="0.2.0",
    description="Qualidade do ar do estado de São Paulo + Analista de dados (Gemini com harness).",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)

ROTAS = [(dados, "dados"), (analises, "análises"), (agente, "agente"),
         (relatorios, "relatórios"), (ao_vivo, "ao vivo"), (tarefas, "operação")]
for modulo, tag in ROTAS:
    app.include_router(modulo.router, tags=[tag])
    app.include_router(modulo.router, prefix="/api", include_in_schema=False)


@app.get("/saude")
@app.get("/api/saude", include_in_schema=False)
def saude() -> dict:
    """Verificação de vida (sem banco): usada pelo monitoramento e após o deploy."""
    return {"ok": True, "serverless": get_settings().serverless}


# Dashboard: se o build do frontend existir, a própria API serve o site (só local, em :8000).
# Na Vercel o site é servido como arquivos estáticos pela plataforma, fora desta função.
_DIST = Path(os.getenv("FRONTEND_DIST", RAIZ / "frontend" / "dist"))
if (_DIST / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def site() -> FileResponse:
        return FileResponse(_DIST / "index.html")
