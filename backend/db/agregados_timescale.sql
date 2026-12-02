-- Modo TimescaleDB (docker compose local / VM própria)
CREATE EXTENSION IF NOT EXISTS timescaledb;
SELECT create_hypertable('leituras', 'medido_em', if_not_exists => TRUE, migrate_data => TRUE);

CREATE MATERIALIZED VIEW IF NOT EXISTS leituras_hora
WITH (timescaledb.continuous) AS
SELECT time_bucket('1 hour', medido_em) AS hora, sensor_id, metrica,
       avg(valor) AS media, max(valor) AS maximo, count(*) AS n
FROM leituras GROUP BY hora, sensor_id, metrica
WITH NO DATA;

SELECT add_continuous_aggregate_policy('leituras_hora',
  start_offset => INTERVAL '3 days', end_offset => INTERVAL '1 hour',
  schedule_interval => INTERVAL '30 minutes', if_not_exists => TRUE);

CREATE MATERIALIZED VIEW IF NOT EXISTS leituras_dia
WITH (timescaledb.continuous) AS
SELECT time_bucket('1 day', medido_em) AS dia, sensor_id, metrica,
       avg(valor) AS media, max(valor) AS maximo, count(*) AS n
FROM leituras GROUP BY dia, sensor_id, metrica
WITH NO DATA;

SELECT add_continuous_aggregate_policy('leituras_dia',
  start_offset => INTERVAL '7 days', end_offset => INTERVAL '1 hour',
  schedule_interval => INTERVAL '1 hour', if_not_exists => TRUE);
