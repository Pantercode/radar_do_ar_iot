"""Relatórios PDF: criar (em segundo plano), consultar status e baixar."""
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from analytics.filtros import FiltroAnalise
from reports import fila

router = APIRouter()


class PedidoRelatorio(BaseModel):
    filtro: FiltroAnalise
    secoes: list[str] = fila.SECOES_PADRAO


@router.post("/relatorios", status_code=202)
def criar(p: PedidoRelatorio) -> dict:
    rid = fila.criar_relatorio(p.filtro, p.secoes)
    return {"id": rid, "status": "pendente", "url": f"/relatorios/{rid}"}


@router.get("/relatorios")
def listar() -> list[dict]:
    return fila.listar()


@router.get("/relatorios/{rid}")
def status(rid: str) -> dict:
    r = fila.obter(rid)
    if not r:
        raise HTTPException(404, "relatório não encontrado")
    return {"id": rid, "status": r["status"], "erro": r["erro"], "filtro": r["filtro"],
            "pdf": f"/relatorios/{rid}/pdf" if r["status"] == "pronto" else None}


@router.get("/relatorios/{rid}/pdf")
def baixar(rid: str) -> Response:
    conteudo = fila.pdf(rid)
    if not conteudo:
        raise HTTPException(404, "PDF ainda não está pronto")
    return Response(conteudo, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="radar-do-ar-{rid[:8]}.pdf"'})
