"""Roteador de ferramentas: escolhe por palavra-chave quais declarações mandar ao modelo.

Cada declaração de função entra no prompt de TODA chamada. Mandar 3 em vez de 9
economiza centenas de tokens por pergunta (REGRAS_TOKENS.md §3.5).
"""
import re

from agent.harness.guardrails import sem_acento

GRUPOS: list[tuple[set[str], list[str]]] = [
    ({"agora", "hoje", "atual", "momento", "correr", "corrida", "caminhar", "exercicio",
      "respirar", "esta"}, ["ultima_leitura"]),
    ({"semana", "mes", "tendencia", "historico", "ultimos", "ultimas", "dias", "piorou",
      "melhorou", "compare", "comparar", "comparacao", "outubro", "novembro", "dezembro",
      "janeiro", "ano"}, ["serie_historica", "comparar_periodos"]),
    ({"bairro", "bairros", "ranking", "pior", "melhor", "onde"}, ["comparar_bairros"]),
    ({"cidade", "cidades", "estado", "interior", "municipio", "municipios", "regiao"}, ["comparar_cidades"]),
    ({"pico", "picos", "anomalia", "anomalias", "anormal", "queimada", "queimadas",
      "fumaca"}, ["listar_anomalias"]),
    ({"amanha", "previsao", "prever", "proximos", "proximas", "vai", "futuro"},
     ["prever_serie"]),
    ({"horario", "hora", "horas", "manha", "tarde", "noite"}, ["perfil_horario"]),
    ({"avise", "avisar", "alerta", "telegram", "notifique", "notificar"}, ["enviar_alerta"]),
    ({"pdf", "relatorio"}, ["gerar_relatorio_pdf"]),
    # perguntas sobre o que existe de dados ("temos dados de Minas?", "quais bairros?")
    ({"dados", "temos", "cobre", "cobertura", "cidade", "cidades", "estado", "estados", "regiao",
      "regioes", "quais", "sensores", "fontes", "brasil", "minas", "rio", "parana", "bahia",
      "monitora", "monitoram", "disponivel", "disponiveis"}, ["cobertura"]),
]
# Sem palavra-chave: o agente ainda decide — leva "agora" e "cobertura" para se orientar
PADRAO = ["ultima_leitura", "cobertura"]
MAX_FERRAMENTAS = 4

# Pistas de pergunta que exige raciocínio (vai para o modelo forte)
COMPLEXO = {"compare", "comparar", "comparacao", "tendencia", "previsao", "prever", "por", "porque",
            "explique", "explica", "relacao", "correlacao", "causa", "queimada", "queimadas",
            "piorou", "melhorou", "significativo", "estatistica", "intervalo"}


def selecionar(pergunta: str, disponiveis: list[str]) -> list[str]:
    palavras = set(re.findall(r"[a-z0-9]+", sem_acento(pergunta)))
    escolhidas: list[str] = []
    for chaves, nomes in GRUPOS:
        if palavras & chaves:
            escolhidas.extend(n for n in nomes if n not in escolhidas)
    if not escolhidas:
        escolhidas = list(PADRAO)
    # prioridade = ordem em que os grupos casaram; depois mantém a ordem do registro
    escolhidas = escolhidas[:MAX_FERRAMENTAS]
    return [n for n in disponiveis if n in escolhidas]


def nivel_modelo(pergunta: str, ferramentas: list[str], publico: str) -> str:
    """O agente escolhe sozinho o modelo: 'forte' para análise, 'leve' para o resto.

    Economiza a cota pequena do modelo forte (REGRAS_AGENTE.md §2) sem o usuário perceber.
    """
    palavras = set(re.findall(r"[a-z0-9]+", sem_acento(pergunta)))
    if publico == "tecnico" or palavras & COMPLEXO or len(ferramentas) >= 3:
        return "forte"
    return "leve"
