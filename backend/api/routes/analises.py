"""POST /analises — roda as análises com o filtro e devolve JSON para o dashboard."""
from fastapi import APIRouter

from analytics import comparacoes, previsao
from analytics.filtros import FiltroAnalise

router = APIRouter()


@router.post("/analises")
def analises(filtro: FiltroAnalise) -> dict:
    return {
        "comparacao": comparacoes.comparar_periodos(filtro),
        "tendencia": comparacoes.tendencia(filtro),
        "perfil_horario": comparacoes.perfil_horario(filtro),
        "previsao": previsao.prever(filtro),
    }
