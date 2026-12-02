"""Ponto de entrada da função serverless Python na Vercel.

A Vercel publica todo arquivo em ``/api`` como função. Este arquivo só prepara o ambiente e
reexporta a aplicação FastAPI que vive em ``backend/`` (a mesma usada localmente), para que
não exista um segundo backend para manter.

- ``backend/`` entra no ``sys.path``: os módulos são importados como no desenvolvimento local
  (``core``, ``agent``, ``api.main``...). Ele vai na frente para que ``api`` aponte para o
  pacote ``backend/api`` e não para esta pasta.
- ``MPLCONFIGDIR``: o matplotlib (gráficos do PDF) precisa de uma pasta gravável; na Vercel só
  ``/tmp`` é gravável.
"""
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

from api.main import app  # noqa: E402  (precisa do sys.path ajustado acima)

__all__ = ["app"]
