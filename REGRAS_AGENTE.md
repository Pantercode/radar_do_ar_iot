# Regras do agente: autonomia e bastidores invisíveis

> **Regra de ouro:** o usuário conversa com o *Analista de dados*, não com um sistema.
> O agente decide sozinho **como** responder; o usuário só vê **a resposta**.

Complementa o [REGRAS_TOKENS.md](REGRAS_TOKENS.md). Cada regra é aplicada por código e tem teste.

---

## 1. Autonomia: o agente decide, não um filtro de palavras

| Regra | Como é aplicada |
|---|---|
| Nenhuma pergunta é recusada por **falta de palavra-chave**. O agente lê a pergunta e decide. | `guardrails.validar_pergunta` só barra vazio, texto longo e injeção de prompt |
| Pergunta sobre região ou assunto **sem dados** ("temos dados de Minas?") é respondida dizendo **o que o Radar cobre**. | Ferramenta `cobertura` + regra no prompt |
| Sem local informado, o agente usa **a cidade toda**, sem devolver pergunta. | Prompt de sistema |
| Sem palavra-chave conhecida, o agente recebe as ferramentas de orientação (`ultima_leitura`, `cobertura`) e decide. | `router.PADRAO` |

## 2. Escolha do modelo: automática e silenciosa

O agente escolhe o modelo a cada pergunta, **sem perguntar e sem mostrar**:

| Pergunta | Nível | Ordem tentada |
|---|---|---|
| Simples ("como está o ar agora?") | **leve** | `flash-lite` → `flash-lite` reserva → `3.8-flash` |
| Análise (comparar, tendência, previsão, "por quê", público Técnico, 3+ ferramentas) | **forte** | `3.8-flash` → reservas lite |

- Quando a cota de um modelo acaba, o próximo assume (disjuntor em `harness/llm.py`).
- Isso poupa a cota pequena do modelo forte para as perguntas que precisam dele.
- Código: `router.nivel_modelo` + `GeminiLLM.ordem(nivel)`.

## 3. Bastidores nunca aparecem para o usuário final

**Proibido mostrar na interface, no chat, no Telegram ou no PDF:**

- nome do modelo (Gemini, flash, lite…), cadeia de modelos, cota ou disjuntor
- tokens, consumo, orçamento, cache
- nome de ferramenta (`comparar_periodos`…), JSON, trace, prompt, "harness"

**Como é garantido:**

1. `POST /chat` devolve só `{"resposta", "status"}` (`RespostaAgente.publico()`). Os detalhes ficam em `RespostaAgente.interno()`, usado só por evals e traces.
2. `guardrails.sem_internos` remove da resposta qualquer frase que cite esses termos antes de ela sair.
3. O prompt de sistema proíbe citar ferramentas, modelos ou bastidores.
4. Erros viram mensagens humanas ("Não consegui consultar os dados agora…"), nunca stack trace ou código HTTP.
5. Consumo e estado dos modelos ficam só no trace (`backend/var/traces/`) e em `GET /agente/consumo`, rota de operação que o frontend **não** chama.

## 4. O que o usuário pode ver

- A resposta em linguagem do público escolhido (Leigo, Gestor ou Técnico)
- A confiança da resposta em palavras (alta, média ou baixa) e o motivo
- O que fazer com a informação
- Um aviso simples se algum número não pôde ser confirmado

---

### Checklist para quem altera o agente ou a interface

- [ ] Alguma tela mostra modelo, tokens, ferramenta ou cota? → remover
- [ ] A rota nova devolve campos internos ao navegador? → usar `publico()`
- [ ] Uma pergunta legítima está sendo recusada por regra fixa? → deixar o agente decidir
- [ ] O teste `test_saida_nunca_expoe_bastidores` continua passando?
