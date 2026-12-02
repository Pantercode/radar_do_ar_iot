"""Rotas de operação da Vercel: todas exigem segredo e nunca rodam sem ele configurado."""
import pytest
from fastapi.testclient import TestClient

from api.main import app
from core.config import get_settings


@pytest.fixture
def cliente(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "cron_secret", "segredo-cron")
    monkeypatch.setattr(s, "telegram_webhook_secret", "segredo-hook")
    monkeypatch.setattr(s, "device_token", "segredo-dev")
    return TestClient(app)


@pytest.mark.parametrize("rota", ["/api/tarefas/coletar", "/api/tarefas/instalar", "/api/tarefas/telegram/configurar"])
def test_tarefas_exigem_cron_secret(cliente, rota):
    assert cliente.post(rota).status_code == 401
    assert cliente.post(rota, headers={"Authorization": "Bearer errado"}).status_code == 401


def test_segredo_nao_configurado_desliga_a_rota(monkeypatch):
    monkeypatch.setattr(get_settings(), "cron_secret", "")
    resposta = TestClient(app).post("/api/tarefas/coletar", headers={"Authorization": "Bearer qualquer"})
    assert resposta.status_code == 503


def test_webhook_valida_segredo_e_ignora_atualizacao_sem_texto(cliente):
    assert cliente.post("/api/telegram/webhook", json={"update_id": 1}).status_code == 401
    ok = cliente.post("/api/telegram/webhook", json={"update_id": 1},
                      headers={"X-Telegram-Bot-Api-Secret-Token": "segredo-hook"})
    assert ok.status_code == 200 and ok.json()["ignorado"]


def test_dispositivo_exige_token(cliente):
    corpo = b'{"device_id": "teste", "pm25": 10}'
    assert cliente.post("/api/dispositivos/leituras", content=corpo).status_code == 401


def test_dispositivo_rejeita_json_invalido(cliente):
    resposta = cliente.post("/api/dispositivos/leituras", content=b"{nao e json",
                            headers={"X-Device-Token": "segredo-dev"})
    assert resposta.status_code == 422


def test_saude_informa_ambiente():
    assert TestClient(app).get("/api/saude").json()["ok"] is True
