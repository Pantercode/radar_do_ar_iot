<div align="center">

# Radar do Ar

### Plataforma IoT de qualidade do ar com um Analista de dados em IA que **não inventa números**

Sensores públicos + ESP32 próprio → pipeline em Python → API em tempo real → dashboard escuro com mapa ao vivo
→ agente **Gemini** envolto em um **harness** que controla custo, verifica cada número e se recupera sozinho.

<br>

![C++](https://img.shields.io/badge/C++-ESP32-00599C?style=for-the-badge&logo=cplusplus&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-Vite-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![Postgres](https://img.shields.io/badge/Postgres-TimescaleDB-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-3.8_Flash-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)
![MQTT](https://img.shields.io/badge/MQTT-Mosquitto-660066?style=for-the-badge&logo=eclipsemosquitto&logoColor=white)
![Vercel](https://img.shields.io/badge/Deploy-Vercel-000000?style=for-the-badge&logo=vercel&logoColor=white)
![Custo](https://img.shields.io/badge/Custo-R%24%200-22C55E?style=for-the-badge)

<br>

<img src="docs/img/painel-desktop.png" alt="Painel do Radar do Ar: mapa ao vivo, indicadores, série com previsão, ranking e Analista de dados" width="100%">

<br><br>

| Acurácia do agente | Tokens por pergunta | Testes do harness | Números sem fonte |
|:---:|:---:|:---:|:---:|
| **100%** (10/10 evals) | **1 114** (meta ≤ 2 500) | **72 passando** | **0** publicados |

<sub>Resultado de <code>python -m agent.evals.run_evals</code> em 01/12/2026, com Gemini real e dados fixos.</sub>

<br>

**[Telas](#dashboard)** · **[Celular](#responsivo)** · **[Telegram](#bot-do-telegram)** · **[Relatório PDF](#relatório-pdf-padronizado)** · **[Harness](#o-harness-do-agente-o-coração-do-projeto)** · **[Deploy](#deploy-na-vercel-custo-zero)**

</div>

---

## Sumário

- [O problema](#o-problema)
- [Arquitetura](#arquitetura)
- [O harness do agente](#o-harness-do-agente-o-coração-do-projeto)
- [Regras de tokens](#regras-de-consumo-mínimo-de-tokens) · [Regras do agente](REGRAS_AGENTE.md)
- [Dashboard](#dashboard) · [Responsivo](#responsivo)
- [Bot do Telegram](#bot-do-telegram)
- [Relatório PDF padronizado](#relatório-pdf-padronizado)
- [Rodando localmente](#rodando-localmente)
- [Deploy na Vercel (custo zero)](#deploy-na-vercel-custo-zero)
- [Estrutura do repositório](#estrutura-do-repositório)
- [API](#api)
- [Roadmap](#roadmap)
- [Decisões técnicas](#decisões-técnicas)

---

## O problema

Dados de qualidade do ar **existem**, mas estão espalhados em APIs diferentes, sem contexto e difíceis de interpretar
para quem não é especialista. O Radar do Ar junta tudo num lugar só e coloca um analista que responde em português
simples, com a confiança da resposta e o que fazer.

> **"Hoje é um bom dia para correr em São Paulo?"**
> → *"Sim, o ar está bom: a mediana de PM2.5 é 12,4 µg/m³ em 38 sensores, abaixo do limite de 15 da OMS.
> Confiança alta: muitos sensores concordam. Prefira o período da manhã."*
> <sub>Bastidores (só no trace, nunca na tela): `799 tokens · ultima_leitura · modelo leve · números verificados `</sub>

> **"Nós temos dados de Minas Gerais?"**
> → *"Ainda não temos dados de Minas Gerais. O Radar do Ar monitora a cidade de São Paulo. Você pode consultar os bairros de São Paulo ou sugerir a expansão."*

---

## Arquitetura

<p align="center">
  <a href="docs/img/arquitetura.svg"><img src="docs/img/arquitetura.png" alt="Organograma da arquitetura do Radar do Ar, do sensor ao Telegram, com todas as stacks" width="100%"></a>
  <br><sub>Organograma completo em 8 camadas, do sensor ao Telegram, com todas as stacks. Clique para abrir em SVG. Gerado por <code>python docs/gerar_arquitetura.py</code>.</sub>
</p>

<details>
<summary><b>Versão em Mermaid (fluxo resumido)</b></summary>


```mermaid
flowchart TB
    subgraph FONTES["Fontes"]
        ESP["ESP32<br/><sub>C++ · PM2.5, temp, umidade</sub>"]
        SC["Sensor.Community<br/><sub>5 min · sem chave</sub>"]
        OAQ["OpenAQ v3<br/><sub>30 min · estações oficiais</sub>"]
        INM["INMET<br/><sub>1 h · clima</sub>"]
    end

    ESP -- MQTT/TLS --> BRK["Broker MQTT<br/><sub>Mosquitto · HiveMQ</sub>"]
    BRK --> COL
    SC & OAQ & INM -- HTTP/JSON --> COL["⬇ Coletores<br/><sub>httpx · paho-mqtt · APScheduler</sub>"]

    COL --> PIPE["Pipeline<br/><sub>normaliza · UTC · faixas físicas · anomalias</sub>"]
    PIPE --> DB[(" Postgres / TimescaleDB<br/><sub>leituras · agregados hora/dia</sub>")]

    DB --> API["FastAPI<br/><sub>REST + WebSocket</sub>"]
    DB --> AG

    subgraph AG["Analista de dados"]
        H["Harness"] --> GEM["Gemini<br/><sub>function calling manual</sub>"]
    end

    API <--> AG
    API -- REST + WS --> FE["Dashboard<br/><sub>React · MapLibre · ECharts</sub>"]
    PIPE -- anomalia --> TG["Telegram<br/><sub>@Radariotbot</sub>"]
    AG -- relatório --> PDF["PDF<br/><sub>ReportLab · modelo padrão</sub>"]

    classDef cpp fill:#fde8e1,stroke:#e8590c,color:#000
    classDef py fill:#e3effd,stroke:#2f7bf6,color:#000
    classDef sql fill:#e1f7ec,stroke:#12b886,color:#000
    classDef js fill:#1b1d21,stroke:#22b8d9,color:#fff
    classDef ia fill:#efe5fd,stroke:#8b5cf6,color:#000
    class ESP cpp
    class COL,PIPE,API,TG,PDF py
    class DB sql
    class FE js
    class H,GEM ia
```

</details>

### Stack completa

Resumo por camada:

| Camada | Linguagem | Ferramentas |
|---|---|---|
| Dispositivo | C++ | Firmware Arduino/PlatformIO + **simulador C++17 com cliente MQTT próprio** |
| Mensageria | — | Mosquitto (local) · HiveMQ Cloud com TLS (produção) |
| Ingestão | Python | httpx, paho-mqtt, APScheduler, Pydantic |
| Pipeline | Python | Pydantic, numpy, pandas |
| Banco | SQL | PostgreSQL 16 + TimescaleDB local; Neon Postgres na Vercel |
| API | Python | FastAPI, uvicorn, SQLAlchemy, WebSocket |
| Agente | Python | google-genai (Gemini) com **harness próprio** |
| Análise | Python | statsmodels, statsforecast, numpy, pandas |
| Relatório | Python | ReportLab, matplotlib |
| Telegram | Python | Telethon (MTProto) e Bot API via httpx |
| Frontend | JavaScript | React, Vite, Tailwind, MapLibre GL, ECharts |
| Infra | — | Docker, Docker Compose, GitHub Actions, Vercel |

#### Linguagens

| Linguagem | Versão | Onde | Para quê |
|---|---|---|---|
| **Python** | 3.12 (Docker) · 3.14 (testado localmente) | `backend/` | ingestão, pipeline, análises, API, agente, PDF, bot |
| **C++** | C++17 · Arduino (C++11/14) | `device/` | firmware do ESP32 e simulador nativo |
| **JavaScript** | ES2022 + JSX | `frontend/` | dashboard |
| **SQL** | PostgreSQL 16 | `backend/db/` | schema, hypertables, agregados contínuos |
| **HTML/CSS** | Tailwind 3 | `frontend/` | layout e tema escuro |
| **YAML/JSON** | — | `docker-compose.yml`, `vercel.json`, `.github/` | infraestrutura, deploy e CI |

#### Python (backend)

| Biblioteca | Versão | Papel no projeto |
|---|---|---|
| FastAPI | 0.165 | API REST e WebSocket (`/painel`, `/chat`, `/ao-vivo`, `/relatorios`) |
| uvicorn | 0.55 | servidor ASGI da API (e do site em `:8000`) |
| Pydantic / pydantic-settings | 2.14 / 2.16 | modelo `Leitura`, `FiltroAnalise`, validação e configuração via `.env` |
| SQLAlchemy | 2.1 | acesso ao banco com SQL parametrizado |
| psycopg | 3.3 | driver PostgreSQL |
| httpx | 0.28 | coletores HTTP (Sensor.Community, OpenAQ, INMET, Open-Meteo) e Bot API |
| paho-mqtt | 2.2 | consumidor do tópico `radar/+/leituras` |
| APScheduler | 3.11 | agenda dos coletores e do pós-processamento |
| google-genai | 3.6 | SDK do Gemini (function calling manual, dentro do harness) |
| numpy | 2.5 | z-score robusto, Mann-Kendall, bootstrap, previsão |
| pandas | 2.3 | séries temporais e agregações das análises |
| statsmodels | 0.15 | decomposição STL (tendência e padrão semanal) |
| statsforecast | 2.1 | previsão AutoETS (com fallback Holt amortecido em numpy) |
| ReportLab | 5.1 | geração do PDF padronizado (Python puro) |
| matplotlib | 3.11 | os 19 gráficos do relatório |
| Telethon | 1.46 | bot do Telegram pela rota MTProto |
| pytest | 9.2 | 72 testes (sem rede e sem token) |
| ruff | 0.17 | lint (pyflakes, pycodestyle, isort, bugbear) |

#### C++ (dispositivo)

| Ferramenta | Versão | Papel no projeto |
|---|---|---|
| PlatformIO + framework Arduino | espressif32 | build e upload do firmware |
| PubSubClient | 2.8 | cliente MQTT do ESP32 |
| ArduinoJson | 7 | monta o JSON da leitura |
| DHT sensor library + Adafruit Unified Sensor | 1.4 / 1.1 | temperatura e umidade (DHT22) |
| WiFi.h / WiFiClientSecure | core ESP32 | conexão Wi-Fi e MQTT com TLS |
| Wokwi | — | simulação do ESP32 com DHT22 e potenciômetro |
| **Simulador nativo** (C++17, STL, sockets POSIX/Winsock) | — | 4 dispositivos virtuais; **cliente MQTT 3.1.1 escrito à mão** (`device/sim/mqtt_min.hpp`) |
| g++ (Alpine) | 13 | compila o simulador em binário estático dentro do Docker |

#### JavaScript (frontend)

| Biblioteca | Versão | Papel no projeto |
|---|---|---|
| React | 18.3 | interface (7 telas, componentes, estado) |
| Vite + @vitejs/plugin-react | 6.0 / 4.3 | build e servidor de desenvolvimento com proxy para a API |
| Tailwind CSS + PostCSS + Autoprefixer | 3.4 / 8.4 / 10.4 | tema escuro, vidro, responsividade |
| MapLibre GL | 4.7 | mapa 3D arrastável, sensores com halo e "filtrar por esta área" |
| ECharts | 5.5 | série com previsão, perfil horário, tendência |

#### Dados, infraestrutura e serviços

| Ferramenta | Papel no projeto |
|---|---|
| PostgreSQL 16 + TimescaleDB | hypertable `leituras` e agregados contínuos por hora e dia |
| Eclipse Mosquitto 2 | broker MQTT local |
| Neon | Postgres gerenciado gratuito usado no deploy da Vercel |
| Docker e Docker Compose | banco, broker, API, worker, frontend e simulador C++ |
| GitHub Actions | lint, testes, build do frontend e evals do agente |
| Vercel | deploy gratuito: site estático + função Python (`api/index.py`) + cron diário |

#### APIs e fontes externas

| Serviço | Uso |
|---|---|
| Google Gemini (3.8-flash, 3.5-flash-lite, 3.1-flash-lite) | Analista de dados; escolha de modelo automática |
| Open-Meteo Air Quality (modelo CAMS) e Forecast | PM2.5, PM10, temperatura, umidade e chuva de **50 cidades do estado** |
| Sensor.Community | sensores comunitários reais |
| OpenAQ v3 | estações oficiais (requer chave) |
| INMET | estações meteorológicas automáticas |
| Telegram (MTProto e Bot API) | bot @Radariotbot e alertas |
| CARTO Basemaps / OpenStreetMap | mapa base escuro |

---

## O harness do agente (o coração do projeto)

Um LLM sozinho é caro, imprevisível e às vezes inventa números. O **harness** é a camada de Python em volta do Gemini que
resolve isso **com código, não com prompt**. Cada módulo tem uma responsabilidade e testes próprios.

```mermaid
flowchart LR
    Q(["Pergunta"]) --> G{" guardrails<br/><sub>tema · tamanho · injeção</sub>"}
    G -- recusa --> R0(["resposta<br/><b>0 tokens</b>"])
    G --> C{" cache<br/><sub>TTL 10 min</sub>"}
    C -- hit --> R0
    C --> B{" budget<br/><sub>diário · por chamada</sub>"}
    B -- esgotado --> R0
    B --> RT["router<br/><sub>só as ferramentas<br/>necessárias</sub>"]
    RT --> M["memory<br/><sub>3 turnos</sub>"]
    M --> L

    subgraph LOOP["loop de function calling (≤ 4 passos)"]
        L["llm<br/><sub>cadeia de modelos<br/>+ disjuntor</sub>"] -- chamada --> V["validar args"]
        V --> T["ferramenta<br/><sub>SQL + estatística</sub>"]
        T --> K["compactor<br/><sub>JSON enxuto</sub>"]
        K --> L
    end

    L -- texto --> VF{" verifier<br/><sub>todo número<br/>existe nos dados?</sub>"}
    VF -- não --> CR["1 correção"] --> VF2(["aviso se<br/>ainda falhar"])
    VF -- sim --> OUT(["resposta verificada"])
    OUT -.-> TR[(" tracer<br/><sub>JSONL</sub>")]
```

| # | Módulo | O que faz | Por que importa |
|:-:|---|---|---|
| 1 | [`guardrails.py`](backend/agent/harness/guardrails.py) | Recusa pergunta fora do tema, longa ou com injeção de prompt; valida e corrige os argumentos das ferramentas (enum, faixa, obrigatórios) | Barra cedo = **zero tokens**; o modelo não consegue pedir `dias=99999` |
| 2 | [`cache.py`](backend/agent/harness/cache.py) | Pergunta normalizada → resposta, TTL de 10 min; nunca guarda ações com efeito colateral | Perguntas repetidas saem de graça |
| 3 | [`budget.py`](backend/agent/harness/budget.py) | Limite por chamada (estimado antes) e por dia (medido depois), persistido em disco | Custo previsível; estourou, **para** |
| 4 | [`router.py`](backend/agent/harness/router.py) | Escolhe por palavra-chave quais declarações de função mandar (máx. 4 de 9) | Cada declaração custa tokens em **toda** chamada |
| 5 | [`memory.py`](backend/agent/harness/memory.py) | Só pergunta + resposta final dos últimos 3 turnos | Contexto curto sem perder o fio |
| 6 | [`llm.py`](backend/agent/harness/llm.py) | Function calling **manual**; **cadeia de modelos com disjuntor**: cota diária esgotada → próximo modelo, sem esperar | Continua respondendo mesmo no plano grátis |
| 7 | [`compactor.py`](backend/agent/harness/compactor.py) | Arredonda, reamostra séries para 24 pontos, remove nulos, corta até caber | Resultado de ferramenta 3–5× menor |
| 8 | [`verifier.py`](backend/agent/harness/verifier.py) | Confere **localmente** se cada número da resposta existe nos dados (aceita arredondamento e vírgula) | Meta de 100% de números corretos |
| 9 | [`retry.py`](backend/agent/harness/retry.py) | Backoff só para 429/5xx transitórios; respeita `retryDelay` | Não insiste quando esperar não resolve |
| 10 | [`tracer.py`](backend/agent/harness/tracer.py) | Uma linha JSONL por pergunta com cada passo, tokens e latência | Auditoria e depuração (foi assim que achamos os bugs abaixo) |
| 11 | [`runner.py`](backend/agent/harness/runner.py) | Orquestra tudo; força resposta sem ferramentas no último passo | Nunca entra em loop infinito |
| 12 | [`evals/`](backend/agent/evals/) | 10+ casos com Gemini real e ferramentas de dados fixos | Reprova o CI se acurácia < 95% ou tokens > 2 500 |

### Cadeia de modelos com disjuntor

```mermaid
sequenceDiagram
    autonumber
    participant H as Harness
    participant A as gemini-3.8-flash
    participant B as gemini-3.5-flash-lite
    participant C as gemini-3.1-flash-lite
    H->>A: generate_content
    A-->>H: 429 · cota diária (retryDelay 8h)
    Note over H,A: disjuntor abre: A bloqueado até o reset<br/>(sem esperar, sem nova tentativa)
    H->>B: mesma chamada
    B-->>H: resposta 
    H->>B: próximas perguntas vão direto para B
    Note over H,C: se B também esgotar → C<br/>se todos esgotarem → resposta de limite (0 chamadas)
```

### Bugs reais que o harness pegou durante o desenvolvimento

| Sintoma | Quem detectou | Correção |
|---|---|---|
| Todas as respostas com 0 tokens | **tracer** mostrou `Thinking level MINIMAL is not supported` | Padrão `low` + queda automática de nível por modelo |
| Agente pedia o bairro em vez de responder | **eval** `previsao-amanha` | Regra "local não informado = cidade toda" no prompt (+10 tokens) |
| 4 casos falhando em sequência | **tracer**: `429 · 20 requests/day` no free tier | Cadeia de modelos com disjuntor |
| Tendência forte com p = 0,16 | **teste** do Mann-Kendall | Autocorrelação estimada nos resíduos sem tendência (Yue-Wang) |

---

## Regras de consumo mínimo de tokens

As regras completas estão em **[`REGRAS_TOKENS.md`](REGRAS_TOKENS.md)** (custo) e **[`REGRAS_AGENTE.md`](REGRAS_AGENTE.md)** (autonomia: o agente escolhe ferramentas e modelo sozinho, e **o usuário final nunca vê modelo, tokens ou ferramentas**). Cada regra é aplicada por código e coberta por teste.

| Regra | Valor | Onde |
|---|---|---|
| Entrada por chamada | ≤ 6 000 tokens | `budget.py` |
| Saída por chamada | ≤ 400 tokens | `max_output_tokens` |
| Passos de ferramenta | ≤ 4 | `runner.py` |
| Orçamento diário | 300 000 tokens | `budget.py` |
| Prompt de sistema | ≤ 150 tokens | `test_prompt_de_sistema_curto` |
| Resultado de ferramenta | ≤ 1 500 caracteres | `compactor.py` |
| Média no eval | ≤ 2 500 tokens/pergunta | `run_evals.py` (CI) |

```mermaid
pie showData title Onde os tokens NÃO são gastos
    "Recusas pelo guardrail" : 2
    "Respostas do cache" : 3
    "Gráficos, KPIs e tabelas (Python puro)" : 10
    "Alertas por template" : 4
```

---

## Dashboard

Tema escuro com **mapa em tela cheia ao fundo** (arrastável) e painéis de vidro flutuando por cima.
Todas as imagens abaixo são capturas do app rodando com os dados de demonstração.

<table>
<tr>
<td width="50%"><img src="docs/img/painel-desktop.png" alt="Painel"><br><b>Painel</b>: um painel grande com 3 subdivisões (recorte, indicadores, série), mapa ao vivo, ranking e chat</td>
<td width="50%"><img src="docs/img/comparar-desktop.png" alt="Comparar"><br><b>Comparar</b>: período atual × anterior com IC 95%, tendência (Mann-Kendall) e perfil por hora</td>
</tr>
<tr>
<td><img src="docs/img/previsao-desktop.png" alt="Previsão"><br><b>Previsão</b>: horizonte de 24 h a 30 dias, faixa de 90%, erro real do modelo e dia a dia</td>
<td><img src="docs/img/sensores-desktop.png" alt="Sensores"><br><b>Sensores</b>: busca, filtro por fonte, ordenação; clicar voa até o sensor no mapa</td>
</tr>
<tr>
<td><img src="docs/img/alertas-desktop.png" alt="Alertas"><br><b>Alertas</b>: eventos acima da OMS e picos incomuns, com status do bot do Telegram</td>
<td><img src="docs/img/relatorios-desktop.png" alt="Relatórios"><br><b>Relatórios</b>: modelo padrão do PDF e histórico com código <code>RDA-…</code></td>
</tr>
<tr>
<td colspan="2" align="center"><img src="docs/img/analista-desktop.png" alt="Analista" width="70%"><br><b>Analista de dados</b>: chat em linguagem simples (Leigo, Gestor, Técnico) e o que existe de dados; nenhum bastidor aparece</td>
</tr>
</table>

| Efeito | Onde |
|---|---|
| Mapa escuro arrastável com inclinação 3D e câmera que gira na abertura | `Mapa.jsx` |
| **"Filtrar por esta área"**: arraste/dê zoom e todos os números passam a valer só para a área visível | `MapaControles.jsx` |
| Sensores com **halo pulsante** na cor da qualidade do ar, atualizados ao vivo por WebSocket | `Mapa.jsx` |
| Painéis de vidro (`backdrop-blur`) que sobem no hover com brilho ciano | `index.css` |
| KPIs com **números que contam** até o valor e minigráficos com brilho | `KPIs.jsx` |
| Série com linha luminosa, previsão violeta e faixa de 90% | `Graficos.jsx` |
| Entrada escalonada de todos os cards e esqueletos de carregamento | `animate-entrar` |
| Alertas de anomalia que **deslizam** e somem sozinhos | `Alertas.jsx` |

**Paleta**

| Token | Hex | Uso |
|---|---|---|
| `noite` | `#07090D` | fundo |
| `ciano` | `#22B8D9` | série observada, destaques, mapa |
| `azul` | `#2F7BF6` | item ativo, botão principal, balão do usuário |
| `violeta` / `magenta` | `#8B5CF6` / `#A21CAF` | previsão, brilho da barra lateral |
| `bom` | `#34D399` | ar bom (≤ 15 µg/m³) |
| `moderado` | `#FBBF24` | ar moderado (≤ 37,5) |
| `ruim` | `#F97316` | ar ruim (≤ 75) |
| `critico` | `#EF4444` | muito ruim · limite da OMS |

### Responsivo

<p align="center"><img src="docs/img/celular.png" alt="Radar do Ar no celular: Painel, Previsão e Analista" width="92%"></p>

| Tela | Layout |
|---|---|
| **Celular** | barra de abas inferior, painéis empilhados com rolagem, mapa fixo ao fundo (2 dedos movem o mapa), barra superior compacta |
| **Tablet** | mesmo esquema, com mais espaço e barra superior completa |
| **Desktop** | barra lateral, mapa em tela cheia e painéis flutuando |

---

## Bot do Telegram

<p align="center"><img src="docs/img/telegram-bot.png" alt="Conversa real com o @Radariotbot no Telegram: bairro pior, previsão e ar agora, com o menu de botões" width="92%"></p>
<p align="center"><sub>Captura real do <b>@Radariotbot</b> no Telegram Desktop (Unigram), conversando pela rota MTProto.</sub></p>

| Recurso | Como funciona |
|---|---|
| **Saudação pelo horário** | "Bom dia", "Boa tarde" ou "Boa noite" pelo horário de Brasília, não pelo que o usuário digitou |
| **Apresentação padrão** | "Eu sou o Radar do Ar, seu assistente de qualidade do ar. Estou aqui para te ajudar. O que você precisa?" |
| **Menu de botões fixo** | ar agora, bairro pior, previsão, receber/parar alertas e ajuda, sem decorar comandos |
| **Texto livre** | entende "como está o ar?", "quero receber alertas", "parar alertas", "obrigado", "pronto" |
| **Linguagem para leigos** | sem siglas, sem unidades e sem estatística; classe do ar e o que fazer |
| **Custo** | respostas padronizadas custam 0 tokens; só perguntas livres vão ao Analista |
| **Assinatura automática** | o primeiro contato já assina os alertas; "parar alertas" desliga |
| **Alertas automáticos** | aviso em linguagem simples quando o ar passa do limite da OMS ou tem um pico incomum |

---

## Relatório PDF padronizado

Todo relatório segue o **Modelo padrão Radar do Ar v1.0**: **10 páginas, sempre as mesmas seções na mesma ordem**,
código único `RDA-AAAAMMDD-XXXXXX` em todas as páginas e **19 gráficos**. Gráfico sem dados vira uma caixa tracejada,
para o layout nunca mudar. Gerado com **ReportLab** (Python puro: igual no Windows, Linux e Vercel).

 **[Baixar o relatório de exemplo (PDF)](docs/relatorio-exemplo.pdf)**

<p align="center"><img src="docs/img/pdf-paginas.png" alt="As 10 páginas do relatório padrão" width="100%"></p>

<table>
<tr>
<td width="50%"><img src="docs/img/pdf-capa.png" alt="Capa do relatório"><br><b>Capa</b>: "em uma frase" (escrito pelo Analista e verificado), 5 indicadores, controle do documento, sumário, achados e o que fazer</td>
<td width="50%"><img src="docs/img/pdf-visao-geral.png" alt="Visão geral"><br><b>01 · Visão geral</b>: série com médias móveis e previsão, faixas de qualidade, histograma e calendário</td>
</tr>
<tr>
<td><img src="docs/img/pdf-quando-piora.png" alt="Quando o ar piora"><br><b>02 · Quando o ar piora</b>: hora do dia, mapa de calor hora × dia da semana, semanas críticas</td>
<td><img src="docs/img/pdf-clima.png" alt="Relação com o clima"><br><b>06 · Clima</b>: dispersões com ρ de Spearman, matriz de correlação, chuva × sem chuva</td>
</tr>
<tr>
<td colspan="2" align="center"><img src="docs/img/pdf-previsao.png" alt="Previsão" width="50%"><br><b>07 · Previsão</b>: horizonte com faixa de 90%, backtest real × previsto e distribuição dos erros</td>
</tr>
</table>

| Página | Conteúdo |
|:-:|---|
| 1 | **Capa**: em uma frase · 5 KPIs · controle do documento · sumário · principais achados · o que fazer |
| 2 | **01 Visão geral**: série completa, rosca de faixas, histograma, calendário de calor |
| 3 | **02 Quando o ar piora**: perfil horário, hora × dia da semana, dia da semana, semanas acima da OMS |
| 4 | **03 Comparação**: atual × anterior (linhas e caixas) + tabela com IC 95% |
| 5 | **04 Bairros**: ranking, distribuição por bairro, evolução de cada bairro |
| 6 | **05 Tendência**: Mann-Kendall, Sen's slope e decomposição STL |
| 7 | **06 Clima**: temperatura, umidade, chuva e matriz de correlação |
| 8 | **07 Previsão**: previsão, backtest, erros e tabela dia a dia |
| 9 | **08 Anomalias**: linha do tempo e tabela de eventos |
| 10 | **Anexo técnico**: métodos, premissas, glossário e fontes |

> Todos os números, tabelas e gráficos vêm das análises em Python. O texto das seções é montado a partir dos números
> (0 tokens); o Gemini escreve só o "em uma frase" da capa, **1 chamada por relatório**, passando pelo verificador.

---

## Rodando localmente

**Pré-requisitos:** Docker, Python 3.12+, Node 20+.

```bash
git clone https://github.com/<seu-usuario>/radar_do_ar_iot
cd radar_do_ar_iot
cp .env.example .env            # preencha GEMINI_API_KEY (e as outras se quiser)

docker compose up -d            # TimescaleDB, Mosquitto, API, ingestão e frontend
docker compose exec api python -m scripts.seed_demo   # 60 dias de dados de teste (opcional)
```

| Serviço | URL |
|---|---|
| Dashboard (servido pela própria API a partir do build) | **http://localhost:8000** |
| Dashboard em modo dev (hot reload) | http://localhost:5173 |
| API + docs | http://localhost:8000/docs |
| Consumo do agente | http://localhost:8000/agente/consumo |

<details>
<summary><b>Sem Docker (desenvolvimento)</b></summary>

```bash
# backend
cd backend
python -m venv .venv && .venv/Scripts/activate      # Linux/Mac: source .venv/bin/activate
pip install -e ".[dev,relatorio,alertas]"
python -m db.init                                   # cria o schema
python -m scripts.seed_demo                         # dados de teste (opcional)
(cd ../frontend && npm install && npm run build)    # gera o site em frontend/dist
uvicorn api.main:app --reload                       # API + site em http://localhost:8000
python -m ingestion.scheduler                       # coletores (outro terminal)

# frontend
cd frontend && npm install && npm run dev
```
</details>

<details>
<summary><b>Testes, evals e o agente pelo terminal</b></summary>

```bash
cd backend
pytest -q                                           # 72 testes, sem rede e sem token
python -m agent.evals.run_evals                     # Gemini real, ~11 mil tokens no total
python -m agent.gemini_agent "Qual bairro está pior hoje?"
```
</details>

<details>
<summary><b>ESP32: simulador em C++ (sem placa), Wokwi ou placa real</b></summary>

**Simulador nativo em C++17** (`device/sim/`): cliente MQTT 3.1.1 escrito à mão (CONNECT/PUBLISH/PING sobre TCP),
4 dispositivos em bairros diferentes, mesmo JSON do firmware. Compila com g++ dentro do Docker:

```bash
docker compose up -d mqtt esp32-sim        # compila e publica a cada 10 s
docker compose logs -f esp32-sim           # "publicado {...}"
```

**Wokwi:** abra `device/` no VS Code com **PlatformIO** + **Wokwi**, `pio run` e **Wokwi: Start Simulator**.
**Placa real:** copie `device/include/secrets.example.h` para `secrets.h` e aponte para o broker com TLS.
</details>

<details>
<summary><b>Telegram (@Radariotbot)</b></summary>

O bot roda junto com o worker de ingestão (long polling):

| Comando | O que faz |
|---|---|
| `/start` | assina os alertas automáticos de anomalia |
| `/agora` | qualidade do ar agora (sem IA, 0 tokens) |
| `/parar` | cancela os alertas |
| texto livre | pergunta ao Analista de dados |

```bash
python -m alerts.telegram_bot --status     # diagnóstico: token, rede, bot, assinantes
python -m alerts.telegram_bot --bot        # roda só o bot
```

**Duas rotas, escolhidas sozinhas:**

| Rota | Quando | Configuração |
|---|---|---|
| **Webhook (Bot API)** | deploy na Vercel | `TELEGRAM_TOKEN` + `TELEGRAM_WEBHOOK_SECRET` |
| **Bot API HTTP** (long polling) | local, redes abertas | só `TELEGRAM_TOKEN` |
| **MTProto** (a mesma do app oficial / Unigram) | redes que bloqueiam `api.telegram.org` pelo nome | `TELEGRAM_API_ID` + `TELEGRAM_API_HASH` de [my.telegram.org/apps](https://my.telegram.org/apps) |

Quem manda `/start` entra na lista de assinantes automaticamente; não é preciso descobrir chat id.
</details>

---

## Deploy na Vercel (custo zero)

Tudo roda em planos gratuitos. O mesmo backend do ambiente local vira uma função serverless
(`api/index.py` reexporta `backend/api/main.py`), e o site é publicado como arquivos estáticos.

```mermaid
flowchart LR
    subgraph VERCEL["Vercel (Hobby, grátis)"]
        FE["Site estático<br/><sub>React · frontend/dist</sub>"] --> FN["Função Python<br/><sub>/api/* · FastAPI</sub>"]
    end
    FN --> DB[("Neon Postgres<br/><sub>Free · 0,5 GB</sub>")]
    GH["GitHub Actions<br/><sub>a cada hora</sub>"] -- "POST /api/tarefas/coletar" --> FN
    TG["Telegram"] -- "webhook" --> FN
    FN --> GM["Gemini<br/><sub>free tier</sub>"]
    FN --> OM["Open-Meteo<br/><sub>sem chave</sub>"]
```

| Peça | Serviço gratuito | Limite do plano grátis | Como o projeto cabe |
|---|---|---|---|
| Site e API | **Vercel Hobby** | função Python até 500 MB e 60 s | dependências ~330 MB; PDF gerado em ~8 s |
| Banco | **Neon Free** (integração da Vercel) | 0,5 GB | retenção automática: 150 dias de leituras, 30 dias de PDFs (~250 MB) |
| Coleta de hora em hora | **GitHub Actions** | repositório público: ilimitado; privado: 2.000 min/mês | ~720 min/mês |
| Coleta de reserva | **Vercel Cron** | 1x por dia no Hobby | `vercel.json` |
| IA | **Gemini** free tier | cota diária por modelo | cadeia de modelos com disjuntor |
| Bot | **Telegram** (webhook) | sem custo | uma função por mensagem |

| Diferença do ambiente local | Como o projeto resolve |
|---|---|
| Sem processo permanente (worker, long polling) | coleta por endpoint agendado; bot por **webhook** |
| Sem WebSocket | o mapa atualiza a cada 60 s |
| Sem disco gravável | traces do agente em `/tmp`; PDFs no banco (`BYTEA`) |
| Função termina ao responder | PDF gerado **dentro** da requisição |
| Neon sem agregados contínuos do Timescale | `db/init.py` usa Postgres puro + *materialized views* |
| Sem broker MQTT | ESP32 envia por HTTP: `POST /api/dispositivos/leituras` (header `X-Device-Token`) |

### Passo a passo

1. **Importar o projeto** em [vercel.com/new](https://vercel.com/new) a partir do GitHub. O `vercel.json` já define build,
   saída (`frontend/dist`), a função Python e as rotas: não mude nada na tela de importação.
2. **Criar o banco**: no projeto, *Storage* → *Create Database* → **Neon** (plano Free). A Vercel cria `DATABASE_URL`
   sozinha. Use a URL *pooled* (com `-pooler` no host).
3. **Variáveis de ambiente** (*Settings* → *Environment Variables*):

   | Variável | Valor |
   |---|---|
   | `GEMINI_API_KEY` | sua chave do Gemini |
   | `TELEGRAM_TOKEN` | token do @BotFather |
   | `CRON_SECRET` | texto aleatório longo (protege `/api/tarefas/*`) |
   | `TELEGRAM_WEBHOOK_SECRET` | outro texto aleatório (só letras, números, `_` e `-`) |
   | `DEVICE_TOKEN` | opcional: token do ESP32 |
   | `GEMINI_MODEL`, `GEMINI_THINKING_LEVEL` | opcionais (`gemini-3.8-flash`, `low`) |

   **Não** defina `TELEGRAM_API_ID`/`TELEGRAM_API_HASH` na Vercel: lá o bot usa webhook.
4. **Deploy** e, com a URL final em mãos (ex.: `https://radar-do-ar.vercel.app`), rode uma vez:

   ```bash
   URL=https://radar-do-ar.vercel.app; S=<CRON_SECRET>
   curl -X POST -H "Authorization: Bearer $S" $URL/api/tarefas/instalar            # cria as tabelas
   curl -X POST -H "Authorization: Bearer $S" $URL/api/tarefas/telegram/configurar # liga o webhook do bot
   curl -X POST -H "Authorization: Bearer $S" $URL/api/tarefas/coletar             # primeira coleta
   ```

5. **Carga inicial de 92 dias** (opcional, para os gráficos já nascerem cheios): rode no seu computador, apontando para o
   Neon (são ~550 mil linhas, grande demais para uma função):

   ```bash
   cd backend && DATABASE_URL="<URL do Neon>" RADAR_SERVERLESS=1 python -m ingestion.open_meteo --historico
   ```

6. **Coleta de hora em hora**: no GitHub, *Settings* → *Secrets and variables* → *Actions* → crie `RADAR_URL` (a URL da
   Vercel, sem barra no final) e `CRON_SECRET`. O workflow [`coleta.yml`](.github/workflows/coleta.yml) passa a rodar
   sozinho; para testar, *Actions* → *Coleta horária* → *Run workflow*.
7. **Desligue o bot local** (se estiver rodando no seu PC): com o webhook ativo, o Telegram entrega as mensagens só para a
   Vercel, e o bot local deixa de receber.

---

## Estrutura do repositório

```
radar_do_ar_iot/
├── REGRAS_TOKENS.md          # regras de consumo mínimo de tokens
├── REGRAS_AGENTE.md          # autonomia do agente e bastidores invisíveis
├── vercel.json               # deploy na Vercel (site + função + cron)
├── api/index.py              # entrada da função serverless (reexporta o backend)
├── docker-compose.yml        # ambiente local completo
├── device/                   # C++ · firmware ESP32, Wokwi e simulador C++17 com MQTT próprio (sim/)
├── backend/
│   ├── ingestion/               # Sensor.Community, OpenAQ, INMET, MQTT, agendador
│   ├── pipeline/                # normalização, agregados, anomalias
│   ├── analytics/               # filtros, Mann-Kendall, bootstrap, previsão
│   ├── agent/
│   │   ├── harness/             #  guardrails · cache · budget · router · memory
│   │   │                        #    llm · compactor · verifier · retry · tracer · runner
│   │   ├── evals/               # casos + ferramentas de dados fixos
│   │   ├── tools.py             # 9 ferramentas que o Gemini pode chamar
│   │   ├── prompts.py           # prompts curtos por contrato (≤ 150 tokens)
│   │   └── narrador.py          # texto do PDF, 1 chamada curta por seção
│   ├── api/                     # FastAPI: REST + WebSocket
│   ├── reports/                 # PDF padronizado (ReportLab + 19 gráficos)
│   ├── alerts/                  # Telegram
│   ├── db/                      # schema + modo Timescale/Postgres
│   ├── scripts/seed_demo.py     # dados sintéticos para testar
│   └── tests/                   # 72 testes
├── frontend/                 # React + Vite + Tailwind + MapLibre + ECharts (responsivo)
├── docs/                     # capturas do app e relatório PDF de exemplo
└── .github/workflows/ci.yml  # lint, testes, build e evals
```

---

## API

| Método | Rota | Descrição |
|:-:|---|---|
| `GET` | `/sensores` | sensores com a última leitura (mapa) |
| `GET` | `/series?sensor_id=&metrica=&de=&ate=` | série horária de um sensor |
| `GET` | `/painel?metrica=&dias=&bairro=` | tudo do painel numa chamada: série, KPIs, previsão, ranking |
| `GET` | `/anomalias?horas=` | eventos recentes |
| `POST` | `/analises` | comparação, tendência, perfil horário e previsão para um `FiltroAnalise` |
| `POST` | `/chat` | pergunta ao Analista de dados → resposta + tokens + ferramentas + verificação |
| `GET` | `/agente/consumo` | tokens do dia, orçamento restante e estado da cadeia de modelos |
| `POST` | `/relatorios` | gera o PDF em segundo plano |
| `GET` | `/relatorios/{id}` · `/relatorios/{id}/pdf` | status e download |
| `WS` | `/ao-vivo` | leituras novas em tempo real |

---

## Roadmap

- [x] **1. Base de dados:** coletor Sensor.Community + schema Timescale/Postgres
- [x] **2. Pipeline:** normalização, OpenAQ, INMET, agregados, anomalias
- [x] **3. Dispositivo:** ESP32 no Wokwi publicando via MQTT
- [x] **4. API + dashboard:** FastAPI, mapa ao vivo, gráficos, filtros
- [x] **5. Agente Gemini:** harness, ferramentas, alertas no Telegram
- [x] **6. Análise avançada:** comparações, previsão, backtest, evals
- [x] **7. Relatório PDF:** resumo para todos + anexo técnico
- [ ] Rodar com dados reais por 30 dias e publicar as métricas de erro
- [ ] ESP32 físico com PMS5003 ou SDS011
- [x] Capturas do dashboard (desktop e celular) e PDF de exemplo neste README
- [x] Simulador do ESP32 em C++ publicando no mapa
- [x] Bot do Telegram pela rota MTProto, testado no Telegram Desktop
- [ ] GIF do dashboard e vídeo do Wokwi

---

## Decisões técnicas

<details>
<summary><b>Por que um harness em vez de deixar o SDK chamar as funções sozinho?</b></summary>

O loop automático do `google-genai` é ótimo para protótipo, mas esconde cada passo. Com function calling **manual**,
o harness valida os argumentos, compacta o retorno, conta passos, mede tokens e troca de modelo quando a cota acaba.
Tudo isso é testável com um LLM falso, sem rede.
</details>

<details>
<summary><b>Como o agente evita inventar números?</b></summary>

1. O Gemini **nunca calcula**: toda estatística sai de Python (`analytics/`).
2. O **verifier** extrai cada número da resposta e procura nos JSONs das ferramentas (com tolerância de arredondamento).
3. Se algum não bate, há **uma** chamada de correção; se ainda falhar, a resposta sai marcada como "não verificada".
4. No PDF é mais rígido: texto com número sem fonte é **descartado** e substituído por "veja a tabela".
</details>

<details>
<summary><b>Por que TimescaleDB, e por que funciona sem ele?</b></summary>

Séries temporais com *hypertables* e *continuous aggregates* escalam bem para milhões de leituras. Como o Postgres
gerenciado da Vercel (Neon) não oferece os agregados contínuos, `db/init.py` detecta isso e cria *materialized views* com os mesmos nomes
e colunas. O resto do código não sabe a diferença.
</details>

<details>
<summary><b>Por que MQTT?</b></summary>

É leve, feito para dispositivos com pouca memória e rede instável, e o ESP32 publica um JSON de ~100 bytes por minuto.
O consumidor assina `radar/+/leituras`, então novos dispositivos entram sem mudar o backend.
</details>

<details>
<summary><b>Rigor estatístico</b></summary>

- **Tendência:** Mann-Kendall com variância corrigida para autocorrelação (Yue-Wang, nos resíduos sem tendência) e Sen's slope.
- **Comparação de períodos:** diferença de médias com IC 95% por **block bootstrap** (dias seguidos não são independentes).
- **Previsão:** AutoETS (statsforecast) ou Holt amortecido, backtest 1 passo à frente (MAE, MAPE) e intervalo de 90% por **conformal prediction**.
- **Comunicação:** "coincidiu com", nunca "causou"; confiança em alta/média/baixa com o motivo.
</details>

---

<div align="center">

**Feito com C++, Python, SQL e JavaScript** · dados de Sensor.Community, OpenAQ e INMET

<sub>Limite de referência: diretriz OMS 2021 para PM2.5 (média 24 h = 15 µg/m³).</sub>

</div>
