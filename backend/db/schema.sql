-- Radar do Ar — tabelas (Postgres puro; vale para TimescaleDB e para o Postgres do Render)
-- As agregações ficam em agregados_timescale.sql OU agregados_postgres.sql (ver db/init.py).

CREATE TABLE IF NOT EXISTS sensores (
  sensor_id  TEXT PRIMARY KEY,
  fonte      TEXT NOT NULL,          -- sensor_community | openaq | inmet | esp32 | demo
  nome       TEXT,
  cidade     TEXT,
  bairro     TEXT,
  lat        DOUBLE PRECISION,
  lon        DOUBLE PRECISION,
  ativo      BOOLEAN NOT NULL DEFAULT true
);

CREATE TABLE IF NOT EXISTS leituras (
  medido_em  TIMESTAMPTZ NOT NULL,
  sensor_id  TEXT NOT NULL REFERENCES sensores,
  metrica    TEXT NOT NULL,          -- pm25 | pm10 | temperatura | umidade | chuva | vento
  valor      DOUBLE PRECISION NOT NULL,
  unidade    TEXT NOT NULL,
  PRIMARY KEY (sensor_id, metrica, medido_em)
);
CREATE INDEX IF NOT EXISTS idx_leituras_metrica_tempo ON leituras (metrica, medido_em DESC);

CREATE TABLE IF NOT EXISTS anomalias (
  id             BIGSERIAL PRIMARY KEY,
  detectado_em   TIMESTAMPTZ NOT NULL DEFAULT now(),
  medido_em      TIMESTAMPTZ,
  sensor_id      TEXT REFERENCES sensores,
  metrica        TEXT,
  valor          DOUBLE PRECISION,
  score          DOUBLE PRECISION,
  metodo         TEXT,               -- zscore | limite_oms
  alerta_enviado BOOLEAN DEFAULT false
);
CREATE INDEX IF NOT EXISTS idx_anomalias_detectado ON anomalias (detectado_em DESC);

-- PDFs ficam no banco: o disco do Render é efêmero
CREATE TABLE IF NOT EXISTS relatorios (
  id          UUID PRIMARY KEY,
  criado_em   TIMESTAMPTZ NOT NULL DEFAULT now(),
  status      TEXT NOT NULL DEFAULT 'pendente',   -- pendente | pronto | erro
  filtro      JSONB NOT NULL,
  pdf         BYTEA,
  erro        TEXT
);

-- Assinantes do bot do Telegram (/start assina, /parar cancela)
CREATE TABLE IF NOT EXISTS assinantes (
  chat_id    BIGINT PRIMARY KEY,
  nome       TEXT,
  ativo      BOOLEAN NOT NULL DEFAULT true,
  criado_em  TIMESTAMPTZ NOT NULL DEFAULT now()
);
