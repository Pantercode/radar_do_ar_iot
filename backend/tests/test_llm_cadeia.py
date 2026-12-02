"""Cadeia de modelos e retry: cota diária troca de modelo sem esperar; 503 tenta de novo."""
import pytest

from agent.harness import llm as llm_mod
from agent.harness import retry
from agent.harness.llm import CotaEsgotada, GeminiLLM, _cota_longa


class ErroAPI(Exception):
    def __init__(self, code: int, msg: str):
        super().__init__(msg)
        self.code = code


COTA_DIA = ErroAPI(429, "429 RESOURCE_EXHAUSTED ... requests per day ... 'retryDelay': '28774s'")
SOBRECARGA = ErroAPI(503, "503 UNAVAILABLE high demand")


def test_cota_longa_detecta_limite_diario():
    assert _cota_longa(COTA_DIA) == 28774
    assert _cota_longa(SOBRECARGA) is None
    assert _cota_longa(ErroAPI(429, "RESOURCE_EXHAUSTED 'retryDelay': '5s'")) is None


def test_retry_nao_espera_cota_diaria(monkeypatch):
    dormiu = []
    monkeypatch.setattr(retry.time, "sleep", dormiu.append)
    with pytest.raises(ErroAPI):
        retry.com_retry(lambda: (_ for _ in ()).throw(COTA_DIA))
    assert dormiu == []


def test_retry_tenta_de_novo_em_503(monkeypatch):
    monkeypatch.setattr(retry.time, "sleep", lambda s: None)
    tentativas = iter([SOBRECARGA, SOBRECARGA, "ok"])

    def fn():
        r = next(tentativas)
        if isinstance(r, Exception):
            raise r
        return r

    assert retry.com_retry(fn) == "ok"


def _llm_falso(monkeypatch, comportamento: dict) -> GeminiLLM:
    g = GeminiLLM.__new__(GeminiLLM)
    g.modelos = list(comportamento)
    g._thinking = {m: "low" for m in g.modelos}
    g._bloqueado_ate = {}
    g._lock = __import__("threading").Lock()

    def chamar(self, modelo, *a, **k):
        r = comportamento[modelo]
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(GeminiLLM, "_chamar", chamar)
    monkeypatch.setattr(GeminiLLM, "_converter", staticmethod(lambda resp, modelo: modelo))
    return g


def test_cadeia_pula_modelo_sem_cota_e_bloqueia(monkeypatch):
    g = _llm_falso(monkeypatch, {"principal": COTA_DIA, "reserva": "resp"})
    assert g.gerar(sistema="", mensagens=[], ferramentas=[], max_saida=10) == "reserva"
    assert g.disponiveis() == ["reserva"]  # principal fica bloqueado até o reset


def test_cadeia_toda_sem_cota_vira_orcamento(monkeypatch):
    g = _llm_falso(monkeypatch, {"a": COTA_DIA, "b": COTA_DIA})
    with pytest.raises(CotaEsgotada):
        g.gerar(sistema="", mensagens=[], ferramentas=[], max_saida=10)
    assert isinstance(CotaEsgotada("x"), llm_mod.OrcamentoExcedido)


def test_erro_comum_nao_troca_de_modelo(monkeypatch):
    g = _llm_falso(monkeypatch, {"a": ValueError("bug"), "b": "resp"})
    with pytest.raises(ValueError):
        g.gerar(sistema="", mensagens=[], ferramentas=[], max_saida=10)


def test_nivel_leve_tenta_lite_primeiro(monkeypatch):
    g = _llm_falso(monkeypatch, {"gemini-3.8-flash": "forte", "gemini-3.5-flash-lite": "leve"})
    assert g.gerar(sistema="", mensagens=[], ferramentas=[], max_saida=10, nivel="leve") == "gemini-3.5-flash-lite"
    assert g.gerar(sistema="", mensagens=[], ferramentas=[], max_saida=10, nivel="forte") == "gemini-3.8-flash"
