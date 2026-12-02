"""Popula o banco com 60 dias de dados SINTÉTICOS (fonte = 'demo') para testar o painel e o chat.

Uso: python -m scripts.seed_demo [--limpar]
Os sensores demo ficam marcados como fonte 'demo' e podem ser removidos com --limpar.
"""
import argparse
import math
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from core.db import conexao
from db.init import init, tem_timescale
from pipeline.aggregate import atualizar
from pipeline.anomalies import detectar_e_gravar

BAIRROS = {  # bairro: (lat, lon, nível base de PM2.5)
    "Mooca": (-23.5587, -46.5997, 21),
    "Brás": (-23.5431, -46.6170, 19),
    "Pinheiros": (-23.5665, -46.6915, 16),
    "Santana": (-23.5017, -46.6252, 14),
    "Butantã": (-23.5716, -46.7088, 12),
}


UNID = {"pm25": "µg/m³", "pm10": "µg/m³", "temperatura": "°C", "umidade": "%", "chuva": "mm"}


def gerar(dias: int = 400) -> int:
    rnd = random.Random(42)
    agora = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    sensores, total = [], 0
    lote: list[dict] = []
    for bairro, (lat, lon, base) in BAIRROS.items():
        for k in range(2):
            sid = f"demo-{bairro.lower().replace('ã', 'a').replace('á', 'a')}-{k}"
            sensores.append({"sensor_id": sid, "fonte": "demo", "nome": f"Demo {bairro} {k}",
                             "cidade": "São Paulo", "bairro": bairro,
                             "lat": lat + rnd.uniform(-.01, .01),
                             "lon": lon + rnd.uniform(-.01, .01)})
            frente = 0.0
            chovendo = 0
            for h in range(dias * 24, 0, -1):
                t = agora - timedelta(hours=h)
                hl = (t.hour - 3) % 24  # hora local
                doy = t.timetuple().tm_yday
                # inverno (jun-ago) seco e frio → mais poluição em SP
                inverno = math.cos(2 * math.pi * (doy - 200) / 365)          # +1 em meados de julho
                fds = 0.8 if t.weekday() >= 5 else 1.0                       # menos trânsito no fim de semana
                pico = 6 * math.exp(-((hl - 20) ** 2) / 8) + 3 * math.exp(-((hl - 8) ** 2) / 4)
                frente = 0.95 * frente + rnd.gauss(0, 0.8)                   # massas de ar (autocorrelação)
                if chovendo:
                    chovendo -= 1
                elif rnd.random() < 0.012 * (1.6 - inverno):                 # chove mais no verão
                    chovendo = rnd.randint(1, 6)
                chuva = rnd.uniform(0.5, 8) if chovendo else 0.0
                tendencia = -0.01 * (dias * 24 - h) / 24                     # leve melhora no período
                pm25 = (base + 6 * inverno) * fds + pico + 3 * frente + tendencia + rnd.gauss(0, 1.5)
                pm25 = max(1.0, pm25 * (0.55 if chovendo else 1.0))          # chuva lava o ar
                temp = 21 - 4 * inverno + 5 * math.sin(2 * math.pi * (hl - 9) / 24) + rnd.gauss(0, 0.8)
                umid = min(100, max(20, 72 - 8 * inverno - 1.8 * (temp - 21) + (18 if chovendo else 0)
                                    + rnd.gauss(0, 3)))
                valores = {"pm25": pm25, "pm10": pm25 * 1.7 + rnd.gauss(0, 1), "temperatura": temp,
                           "umidade": umid}
                if k == 0:
                    valores["chuva"] = chuva
                for metrica, valor in valores.items():
                    lote.append({"medido_em": t, "sensor_id": sid, "metrica": metrica,
                                 "valor": round(max(valor, 0), 1), "unidade": UNID[metrica]})
            total += _gravar(sensores[-1:], lote)
            lote = []
    return total


def _gravar(sensores: list[dict], leituras: list[dict]) -> int:
    with conexao() as conn:
        conn.execute(text("""INSERT INTO sensores (sensor_id, fonte, nome, cidade, bairro, lat, lon)
                             VALUES (:sensor_id, :fonte, :nome, :cidade, :bairro, :lat, :lon)
                             ON CONFLICT (sensor_id) DO NOTHING"""), sensores)
        conn.execute(text("""INSERT INTO leituras (medido_em, sensor_id, metrica, valor, unidade)
                             VALUES (:medido_em, :sensor_id, :metrica, :valor, :unidade)
                             ON CONFLICT DO NOTHING"""), leituras)
    print(f"  {sensores[0]['sensor_id']}: {len(leituras)} leituras")
    return len(leituras)


def limpar() -> None:
    with conexao() as conn:
        for sql in ("DELETE FROM anomalias WHERE sensor_id LIKE 'demo-%'",
                    "DELETE FROM leituras WHERE sensor_id LIKE 'demo-%'",
                    "DELETE FROM sensores WHERE fonte = 'demo'"):
            conn.execute(text(sql))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limpar", action="store_true")
    ap.add_argument("--dias", type=int, default=400)
    a = ap.parse_args()
    print(f"schema: {init()}")
    if a.limpar:
        limpar()
        print("dados demo removidos")
    else:
        print(f"{gerar(a.dias)} leituras demo gravadas")
    atualizar()
    print(f"agregados atualizados ({'timescale' if tem_timescale() else 'postgres'}); "
          f"anomalias: {detectar_e_gravar()}")
