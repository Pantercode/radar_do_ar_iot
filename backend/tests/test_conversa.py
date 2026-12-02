"""Conversa do bot: saudação pelo horário de Brasília e intenções em texto livre (0 tokens)."""
from datetime import datetime

import pytest

from alerts import conversa
from alerts.conversa import FUSO, intencao, saudacao


@pytest.mark.parametrize("hora,esperado", [(5, "Bom dia"), (11, "Bom dia"), (12, "Boa tarde"),
                                          (17, "Boa tarde"), (18, "Boa noite"), (2, "Boa noite")])
def test_saudacao_pelo_horario(hora, esperado):
    assert saudacao(datetime(2026, 12, 2, hora, 30, tzinfo=FUSO)) == esperado


def test_boas_vindas_se_apresenta_e_pergunta():
    t = conversa.boas_vindas("Marcell", agora=datetime(2026, 12, 2, 15, tzinfo=FUSO))
    assert t.startswith("Boa tarde, Marcell!") and "Radar do Ar" in t and "O que você precisa?" in t


@pytest.mark.parametrize("texto,esperado", [
    ("oi", "saudacao"), ("Boa tarde!", "saudacao"), ("bom dia, tudo bem?", "saudacao"), ("/start", "start"),
    ("Como está o ar?", "agora"), (conversa.BOTAO_AGORA, "agora"),
    ("quero receber alertas", "assinar"), (conversa.BOTAO_ALERTAS, "assinar"),
    ("parar alertas", "parar"), ("não quero mais avisos", "parar"), ("/parar", "parar"),
    ("ajuda", "ajuda"), ("o que você faz?", "ajuda"), ("valeu!", "obrigado"),
    ("pronto", "obrigado"), ("ok", "obrigado"), ("beleza!", "obrigado"),
    ("qual bairro está pior hoje?", None), ("vai melhorar amanhã?", None),
])
def test_intencoes(texto, esperado):
    assert intencao(texto) == esperado
