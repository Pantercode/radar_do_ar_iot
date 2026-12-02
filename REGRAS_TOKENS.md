# Regras de consumo mínimo de tokens — Agente "Analista de dados"

> **Regra de ouro:** cada token enviado ao Gemini precisa ter um motivo.
> Se o Python consegue fazer, o Gemini não faz.

Estas regras valem para **todo** código que chama o Gemini (`backend/agent/`, `backend/reports/`).
Cada regra é **aplicada por código** no harness (`backend/agent/harness/`), e não só por boa vontade
do prompt. Uma PR que quebre qualquer regra deve falhar no CI (`tests/test_harness.py`).

---

## 1. Orçamento fixo por requisição

| Limite | Valor padrão | Variável de ambiente | Onde é aplicado |
|---|---|---|---|
| Tokens de entrada por chamada | **6 000** | `AGENTE_MAX_TOKENS_ENTRADA` | `harness/budget.py` |
| Tokens de saída por chamada | **400** | `AGENTE_MAX_TOKENS_SAIDA` | `max_output_tokens` no `GenerateContentConfig` |
| Passos de ferramenta por pergunta | **4** | `AGENTE_MAX_PASSOS_FERRAMENTA` | `harness/runner.py` |
| Orçamento diário total | **300 000** | `AGENTE_ORCAMENTO_DIARIO_TOKENS` | `harness/budget.py` (corta e responde com fallback) |
| Raciocínio (thinking) | **low** (menor aceito pelo gemini-3.8-flash) | `GEMINI_THINKING_LEVEL` | `ThinkingConfig` |

Estourou o orçamento → o harness **para**, não tenta "só mais uma vez".

## 2. Não chamar o Gemini quando não precisa

1. **Cache primeiro.** Pergunta normalizada + janela de 10 min → resposta em cache (`harness/cache.py`). Zero tokens.
2. **Guardrail de entrada.** Pergunta vazia, maior que 500 caracteres ou fora do tema (sem nenhuma palavra do domínio) é recusada **sem** chamar o modelo (`harness/guardrails.py`).
3. **Gráficos, tabelas, KPIs e números do PDF nunca passam pelo Gemini.** Só o texto narrativo.

## 3. Enviar o mínimo

4. **Prompt de sistema curto** (≤ 150 tokens). Instruções longas ficam neste arquivo, não no prompt.
5. **Só as ferramentas necessárias.** O roteador (`harness/router.py`) escolhe por palavra-chave quais declarações de função mandar. Cada declaração custa tokens em **toda** chamada.
6. **Descrições de ferramenta com no máximo 1 linha.** Nomes de parâmetros curtos.
7. **Resultado de ferramenta compactado** (`harness/compactor.py`):
   - floats arredondados para 1 casa;
   - no máximo 24 pontos por série (reamostragem);
   - chaves nulas e campos que o modelo não usa são removidos;
   - JSON sem espaços (`separators=(",", ":")`).
8. **Histórico curto.** Só os últimos **3 turnos** vão para o modelo; o resto é descartado.
9. **Nada de dados crus.** O modelo recebe `ResultadoEstatistico` (estimativa, intervalo, confiança), nunca a tabela de leituras.

## 4. Receber o mínimo

10. **Resposta curta por contrato:** no máximo 4 frases no chat (público Leigo/Gestor), 6 no Técnico.
11. **Sem repetir a pergunta**, sem saudação, sem "Como Analista de dados...".
12. **Temperatura baixa** (`0.2`) — menos divagação, menos tokens.

## 5. Não gastar duas vezes

13. **Verificador de números é local** (`harness/verifier.py`): confere em Python se cada número da resposta existe no JSON das ferramentas. Só se falhar faz **uma** nova chamada de correção, curta.
14. **Retry só para erro transitório** (429/5xx), com backoff exponencial e no máximo 2 tentativas.
15. **Relatório PDF:** uma chamada por seção, com o JSON da seção — nunca o relatório inteiro de uma vez.

## 6. Medir sempre

16. Toda chamada grava em `backend/var/traces/AAAA-MM-DD.jsonl`: tokens de entrada, saída, raciocínio, ferramentas usadas, latência e se veio do cache.
17. `GET /agente/consumo` mostra o consumo do dia e o restante do orçamento.
18. O eval (`python -m agent.evals.run_evals`) reprova se a média de tokens por pergunta passar de **2 500**.

---

### Checklist para quem altera o agente

- [ ] O prompt de sistema continua ≤ 150 tokens?
- [ ] A ferramenta nova tem descrição de 1 linha e está no roteador?
- [ ] O retorno da ferramenta passa pelo `compactar()`?
- [ ] O eval de tokens continua abaixo de 2 500 por pergunta?
