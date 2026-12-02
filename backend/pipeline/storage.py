"""Gravação idempotente de sensores e leituras no Postgres/TimescaleDB.

Garantias
    - **Idempotência**: a chave de ``leituras`` é (sensor_id, metrica, medido_em) e o insert usa
      ``ON CONFLICT DO NOTHING``; reprocessar um lote não duplica dados.
    - **Metadados não regridem**: no upsert de ``sensores``, campos novos só sobrescrevem os
      antigos quando vierem preenchidos (``COALESCE``).
    - **Cidade sempre definida**: se a fonte não informa, é inferida pela coordenada
      (``core.geo.cidade_mais_proxima``); sem coordenada, usa ``CIDADE_PADRAO``.
"""
from sqlalchemy import text

from core.config import get_settings
from core.db import conexao
from core.geo import cidade_mais_proxima
from core.models import Leitura
from pipeline.normalize import normalizar

SQL_SENSOR = text("""
INSERT INTO sensores (sensor_id, fonte, nome, cidade, bairro, lat, lon)
VALUES (:sensor_id, :fonte, :nome, :cidade, :bairro, :lat, :lon)
ON CONFLICT (sensor_id) DO UPDATE
  SET lat    = COALESCE(EXCLUDED.lat, sensores.lat),
      lon    = COALESCE(EXCLUDED.lon, sensores.lon),
      nome   = COALESCE(EXCLUDED.nome, sensores.nome),
      cidade = COALESCE(EXCLUDED.cidade, sensores.cidade),
      bairro = COALESCE(EXCLUDED.bairro, sensores.bairro)
""")

SQL_LEITURA = text("""
INSERT INTO leituras (medido_em, sensor_id, metrica, valor, unidade)
VALUES (:medido_em, :sensor_id, :metrica, :valor, :unidade)
ON CONFLICT DO NOTHING
""")

#: Tamanho do lote por ``executemany``: equilíbrio entre memória e round-trips no banco.
LOTE = 5000


def _cidade(leitura: Leitura, padrao: str) -> str:
    """Cidade informada pela fonte; senão a do catálogo mais próxima; senão a padrão."""
    if leitura.cidade:
        return leitura.cidade
    if leitura.lat is not None and leitura.lon is not None:
        proxima = cidade_mais_proxima(leitura.lat, leitura.lon)
        if proxima:
            return proxima.nome
    return padrao


def gravar(leituras: list[Leitura]) -> int:
    """Normaliza e grava um lote de leituras (e os sensores que elas referenciam).

    Args:
        leituras: leituras cruas vindas de qualquer coletor.

    Returns:
        Quantidade de leituras válidas enviadas ao banco (inclui eventuais duplicadas,
        que o banco descarta silenciosamente).
    """
    leituras = normalizar(leituras)
    if not leituras:
        return 0
    padrao = get_settings().cidade_padrao
    sensores = {
        le.sensor_id: {"sensor_id": le.sensor_id, "fonte": le.fonte, "nome": le.nome,
                       "cidade": _cidade(le, padrao), "bairro": le.bairro, "lat": le.lat, "lon": le.lon}
        for le in leituras
    }
    linhas = [le.model_dump(include={"medido_em", "sensor_id", "metrica", "valor", "unidade"})
              for le in leituras]
    with conexao() as conn:
        conn.execute(SQL_SENSOR, list(sensores.values()))
        for i in range(0, len(linhas), LOTE):
            conn.execute(SQL_LEITURA, linhas[i:i + LOTE])
    return len(leituras)
