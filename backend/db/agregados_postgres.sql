-- Modo Postgres puro (Neon, na Vercel): materialized views atualizadas após cada coleta
-- (pipeline/aggregate.py, chamado por pipeline/tarefas.py). Mesmos nomes e colunas do modo Timescale.
CREATE MATERIALIZED VIEW IF NOT EXISTS leituras_hora AS
SELECT date_trunc('hour', medido_em) AS hora, sensor_id, metrica,
       avg(valor) AS media, max(valor) AS maximo, count(*) AS n
FROM leituras GROUP BY 1, 2, 3;
CREATE UNIQUE INDEX IF NOT EXISTS ux_leituras_hora ON leituras_hora (sensor_id, metrica, hora);
CREATE INDEX IF NOT EXISTS idx_leituras_hora_tempo ON leituras_hora (metrica, hora);

CREATE MATERIALIZED VIEW IF NOT EXISTS leituras_dia AS
SELECT date_trunc('day', medido_em) AS dia, sensor_id, metrica,
       avg(valor) AS media, max(valor) AS maximo, count(*) AS n
FROM leituras GROUP BY 1, 2, 3;
CREATE UNIQUE INDEX IF NOT EXISTS ux_leituras_dia ON leituras_dia (sensor_id, metrica, dia);
CREATE INDEX IF NOT EXISTS idx_leituras_dia_tempo ON leituras_dia (metrica, dia);
