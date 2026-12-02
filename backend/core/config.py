"""Configuração central: um único lugar para segredos, limites e diferenças de ambiente.

Fontes, em ordem de prioridade
    1. Variáveis de ambiente (Vercel, Docker, CI).
    2. Arquivo ``.env`` na raiz do repositório (desenvolvimento local; fora do Git).
    3. Valores padrão abaixo.

Ambientes
    - **Local** (Docker Compose ou venv): TimescaleDB, worker de longa duração, bot por MTProto
      ou long polling, disco gravável.
    - **Serverless** (Vercel; detectado pela variável ``VERCEL`` que a plataforma define):
      Postgres puro (Neon), sem processos permanentes, só ``/tmp`` é gravável, bot por webhook.
      ``Settings.serverless`` concentra essa decisão para o resto do código não precisar saber
      em qual plataforma está.
"""
import os
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).resolve().parents[2]
_SERVERLESS = bool(os.getenv("VERCEL") or os.getenv("RADAR_SERVERLESS"))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(RAIZ / ".env", ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    # ------------------------------------------------------------------ Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    #: Reserva quando o principal esgota a cota diária (cada modelo tem cota própria).
    gemini_modelos_reserva: str = "gemini-3.5-flash-lite,gemini-3.1-flash-lite"
    gemini_thinking_level: str = "low"

    @property
    def gemini_modelos(self) -> list[str]:
        """Cadeia de modelos na ordem de preferência, sem duplicatas."""
        reserva = [m.strip() for m in self.gemini_modelos_reserva.split(",") if m.strip()]
        return [self.gemini_model, *[m for m in reserva if m != self.gemini_model]]

    # ------------------------------------- orçamento de tokens (REGRAS_TOKENS.md)
    agente_max_tokens_entrada: int = 6000
    agente_max_tokens_saida: int = 400
    agente_max_passos_ferramenta: int = 4
    agente_orcamento_diario_tokens: int = 300_000
    agente_cache_ttl_s: int = 600
    agente_turnos_historico: int = 3

    # ------------------------------------------------------------------ fontes
    openaq_api_key: str = ""
    inmet_token: str = ""

    # ---------------------------------------------------------------- Telegram
    telegram_token: str = ""
    telegram_chat_id: str = ""
    #: MTProto (rota do app oficial) para redes que bloqueiam api.telegram.org: my.telegram.org/apps.
    #: Ignorado no serverless, que usa webhook pela Bot API.
    telegram_api_id: int = 0
    telegram_api_hash: str = ""
    telegram_proxy: str = ""
    #: Segredo que o Telegram envia no header ``X-Telegram-Bot-Api-Secret-Token`` do webhook.
    telegram_webhook_secret: str = ""

    # ---------------------------------------------------------- segurança/infra
    #: Protege os endpoints de tarefas (/api/tarefas/*). Na Vercel o cron envia
    #: ``Authorization: Bearer <CRON_SECRET>`` automaticamente; o GitHub Actions envia o mesmo.
    cron_secret: str = ""
    #: Token que dispositivos (ESP32) enviam em ``X-Device-Token`` para gravar leituras por HTTP.
    device_token: str = ""

    database_url: str = "postgresql+psycopg://radar:radar@localhost:5432/radar"
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_user: str = ""
    mqtt_pass: str = ""
    mqtt_tls: bool = False          # true em brokers gerenciados (porta 8883)
    cidade_padrao: str = "São Paulo"
    #: Origens liberadas no CORS (separadas por vírgula). Na Vercel o site e a API têm a mesma
    #: origem, então isso só importa no desenvolvimento local (Vite em :5173).
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Área de coleta dos sensores comunitários (bounding box da capital)
    bbox_lat_min: float = -23.80
    bbox_lat_max: float = -23.35
    bbox_lon_min: float = -46.85
    bbox_lon_max: float = -46.35

    #: Retenção em dias (0 = guardar tudo). No serverless o banco gratuito (Neon Free) tem
    #: 0,5 GB: 50 cidades x 5 métricas x 24 h = ~6 mil leituras/dia (~1 MB/dia com índices e
    #: agregados). 150 dias de leituras ficam em ~250 MB, com folga para sempre.
    retencao_leituras_dias: int = 150 if _SERVERLESS else 0
    retencao_anomalias_dias: int = 365 if _SERVERLESS else 0
    retencao_relatorios_dias: int = 30 if _SERVERLESS else 0     # cada PDF tem ~700 KB

    #: Pasta gravável para traces e consumo do agente. No serverless só ``/tmp`` é gravável.
    var_dir: Path = Path("/tmp/radar-var") if _SERVERLESS else RAIZ / "backend" / "var"

    @field_validator("telegram_api_id", mode="before")
    @classmethod
    def _id_vazio(cls, v):
        return 0 if v in ("", None) else v  # TELEGRAM_API_ID= vazio no .env = não configurado

    @field_validator("database_url")
    @classmethod
    def _driver_psycopg(cls, v: str) -> str:
        """Neon/Vercel entregam ``postgres://``; o SQLAlchemy precisa do driver explícito."""
        for prefixo in ("postgres://", "postgresql://"):
            if v.startswith(prefixo):
                return "postgresql+psycopg://" + v[len(prefixo):]
        return v

    @property
    def serverless(self) -> bool:
        """``True`` na Vercel: sem worker, sem MTProto, sem TimescaleDB, PDF síncrono."""
        return _SERVERLESS


@lru_cache
def get_settings() -> Settings:
    """Configuração única do processo (cacheada)."""
    return Settings()
