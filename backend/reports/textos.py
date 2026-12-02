"""Textos automáticos do relatório, gerados em Python a partir dos números (0 tokens).

O Gemini só escreve o "em uma frase" do resumo (REGRAS_TOKENS.md §2.3 e §5.15).
"""
import pandas as pd

DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
UNI = {"pm25": "µg/m³", "pm10": "µg/m³", "temperatura": "°C", "umidade": "%", "chuva": "mm"}
NOME = {"pm25": "PM2.5", "pm10": "PM10", "temperatura": "temperatura", "umidade": "umidade"}


def n(v, casas=1) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "—"
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def data(d) -> str:
    return pd.Timestamp(d).strftime("%d/%m/%Y")


def _pm(d) -> bool:
    return d["filtro"].metrica in ("pm25", "pm10")


def visao_geral(d) -> list[str]:
    r, m = d["resumo"], d["filtro"].metrica
    if not r:
        return ["Não há dados suficientes neste recorte."]
    u = UNI[m]
    t = [f"A média do período foi de <b>{n(r['media'])} {u}</b> (mediana {n(r['mediana'])}), "
         f"variando de {n(r['min'])} em {data(r['dia_min'])} a <b>{n(r['max'])} em {data(r['dia_max'])}</b>."]
    if _pm(d) and r["dias_acima"] is not None:
        frac = r["dias_acima"] / max(r["dias"], 1)
        t.append(f"Em <b>{r['dias_acima']} de {r['dias']} dias</b> ({n(frac * 100, 0)}%) a média diária passou do limite "
                 f"recomendado pela OMS ({n(d['limite'], 0)} {u}). A maior sequência seguida acima do limite foi de "
                 f"<b>{r['maior_sequencia_acima']} dias</b>.")
    t.append(f"95% dos dias ficaram abaixo de {n(r['p95'])} {u}; o desvio-padrão foi de {n(r['desvio'])} {u}.")
    return t


def quando_piora(d) -> list[str]:
    r, p, u = d["resumo"], d["perfil"], UNI[d["filtro"].metrica]
    t = []
    if "pior_hora" in p:
        t.append(f"O pior horário é por volta das <b>{p['pior_hora']}h</b> (média {n(p['media_pior_hora'])} {u}) e o melhor, "
                 f"às <b>{p['melhor_hora']}h</b> ({n(p['media_melhor_hora'])} {u}).")
    if r and r.get("media_dia_util") is not None and r.get("media_fim_semana") is not None:
        dif = (r["media_fim_semana"] / r["media_dia_util"] - 1) * 100 if r["media_dia_util"] else 0
        t.append(f"Nos fins de semana a média foi {n(abs(dif), 0)}% {'menor' if dif < 0 else 'maior'} que nos dias úteis "
                 f"({n(r['media_fim_semana'])} contra {n(r['media_dia_util'])} {u}). O dia da semana mais carregado foi "
                 f"<b>{DIAS[r['pior_dia_semana']]}</b>.")
    if _pm(d) and "pior_hora" in p:
        t.append(f"<b>O que fazer:</b> prefira atividades ao ar livre perto das {p['melhor_hora']}h e evite exercício intenso "
                 f"perto das {p['pior_hora']}h.")
    return t or ["Sem dados horários suficientes."]


def comparacao(d) -> list[str]:
    c, u = d["comparacao"], UNI[d["filtro"].metrica]
    if c.get("variacao_pct") is None:
        return [c.get("aviso") or c.get("erro") or "Sem período anterior para comparar."]
    r = c["resultado"]
    sentido = "caiu" if c["variacao_pct"] < 0 else "subiu"
    t = [f"A média <b>{sentido} {n(abs(c['variacao_pct']), 0)}%</b> em relação ao período anterior "
         f"({n(c['media_anterior'])} → {n(c['media_atual'])} {u})."]
    if r and r.get("ic95"):
        lo, hi = r["ic95"]
        cruza = lo < 0 < hi
        t.append(f"Intervalo de confiança de 95% da diferença: {n(lo, 2)} a {n(hi, 2)} {u}. "
                 + ("Como o intervalo inclui o zero, <b>a mudança pode ser só variação natural</b>."
                    if cruza else "Como o intervalo não inclui o zero, a mudança é consistente."))
        t.append(f"Confiança <b>{r['confianca']}</b>: {r['motivo_confianca']}.")
    if c.get("dias_acima_oms_anterior") is not None:
        t.append(f"Dias acima da OMS: {c['dias_acima_oms_anterior']} antes, {c['dias_acima_oms_atual']} agora.")
    return t


def bairros(d) -> list[str]:
    df = d["por_bairro"]
    if df.empty:
        return ["Sem dados por bairro."]
    m = df.groupby("bairro")["v"].mean().sort_values(ascending=False)
    u = UNI[d["filtro"].metrica]
    t = [f"<b>{m.index[0]}</b> teve a maior média ({n(m.iloc[0])} {u}) e <b>{m.index[-1]}</b> a menor ({n(m.iloc[-1])} {u}), "
         f"uma diferença de {n((m.iloc[0] / m.iloc[-1] - 1) * 100 if m.iloc[-1] else 0, 0)}%."]
    if _pm(d) and d["limite"]:
        acima = [b for b, v in m.items() if v > d["limite"]]
        t.append(f"Bairros com média acima da OMS: {', '.join(acima)}." if acima
                 else "Nenhum bairro ficou com média do período acima do limite da OMS.")
    return t


def tendencia(d) -> list[str]:
    t, s = d["tendencia"], d["stl"]
    if "resultado" not in t:
        return [t.get("erro", "Sem dados para tendência.")]
    r = t["resultado"]
    pv = "p < 0,001" if r["p_valor"] < 0.001 else f"p = {n(r['p_valor'], 3)}"
    frases = [f"Tendência <b>{t['sentido']}</b>: inclinação de Sen de {n(r['estimativa'], 3)} {r['unidade']} "
              f"(Mann-Kendall {pv}, corrigido para autocorrelação)."]
    if s:
        frases.append(f"Força do padrão semanal: {n(s['forca_sazonal'] * 100, 0)}% · força da tendência: "
                      f"{n(s['forca_tendencia'] * 100, 0)}% (decomposição STL, período de 7 dias).")
    return frases


def clima(d) -> list[str]:
    cm, m = d["correlacoes"], d["filtro"].metrica
    if cm is None or m not in cm:
        return ["Sem dados de clima suficientes para cruzar."]
    t = []
    for v, nome in (("temperatura", "temperatura"), ("umidade", "umidade"), ("chuva", "chuva")):
        if v in cm and v != m and not pd.isna(cm.loc[m, v]):
            rho = cm.loc[m, v]
            if abs(rho) < .1:
                t.append(f"Praticamente <b>sem relação</b> com {nome} (ρ de Spearman = {n(rho, 2)}).")
                continue
            forca = "forte" if abs(rho) >= .6 else "moderada" if abs(rho) >= .3 else "fraca"
            t.append(f"Relação <b>{forca}</b> com {nome} (ρ de Spearman = {n(rho, 2)}): quando a {nome} sobe, "
                     f"o {NOME.get(m, m)} tende a {'subir' if rho > 0 else 'cair'}.")
    c = d["clima"]
    if "chuva" in c and m in c and m != "chuva":
        par = c[[m, "chuva"]].dropna()
        com, sem = par.loc[par.chuva >= 1, m], par.loc[par.chuva < 1, m]
        if len(com) >= 2 and len(sem) >= 2 and sem.mean():
            dif = (com.mean() / sem.mean() - 1) * 100
            t.append(f"Em dias com chuva a média foi {n(abs(dif), 0)}% {'menor' if dif < 0 else 'maior'} "
                     f"({n(com.mean())} contra {n(sem.mean())} nos dias secos).")
    t.append("Correlação mostra o que <i>coincide</i>, não o que <i>causa</i>.")
    return t


def previsao(d) -> list[str]:
    p, u = d["previsao"], UNI[d["filtro"].metrica]
    if "amanha" not in p:
        return [p.get("erro", "Sem previsão.")]
    a = p["amanha"]
    t = [f"Amanhã: <b>{n(a['v'])} {u}</b>, com 90% de chance de ficar entre {n(a['lo'])} e {n(a['hi'])} {u}."]
    t.append(f"Erro médio do modelo nos últimos {p['dias_backtest']} dias: <b>{n(p['mae'])} {u}</b> "
             f"(MAPE {n(p['mape'], 0)}%). Modelo: {p['metodo']}.")
    if d["limite"]:
        acima = [x for x in p["previsao"] if x["v"] > d["limite"]]
        if acima:
            dias_ = ", ".join(pd.Timestamp(x["d"]).strftime("%d/%m") for x in acima[:6])
            t.append(f"<b>Atenção</b> em {dias_}: a previsão passa do limite da OMS.")
        else:
            t.append("Nenhum dia do horizonte previsto passa do limite da OMS.")
    return t


def anomalias(d) -> list[str]:
    ev = d["anomalias"]
    if not ev:
        return ["Nenhum evento incomum registrado no período."]
    oms = sum(1 for e in ev if e["metodo"] == "limite_oms")
    return [f"{len(ev)} eventos no período: {oms} acima do limite da OMS e {len(ev) - oms} picos incomuns "
            f"(z-score robusto ≥ 3,5 no próprio sensor)."]


def achados(d) -> list[str]:
    """4 achados fixos da capa: comparação, horário, bairro e previsão."""
    _r, c, p, h, u = d["resumo"], d["comparacao"], d["previsao"], d["perfil"], UNI[d["filtro"].metrica]
    t = []
    if c.get("variacao_pct") is not None:
        t.append(f"<b>{'Melhorou' if c['variacao_pct'] < 0 else 'Piorou'} {n(abs(c['variacao_pct']), 0)}%</b> "
                 f"em relação ao período anterior.")
    else:
        t.append("Sem período anterior suficiente para comparar.")
    t.append(f"Pior horário: <b>{h['pior_hora']}h</b>; melhor: <b>{h['melhor_hora']}h</b>." if "pior_hora" in h
             else "Sem dados horários suficientes.")
    df = d["por_bairro"]
    if not df.empty:
        m = df.groupby("bairro")["v"].mean().sort_values(ascending=False)
        t.append(f"Bairro mais afetado: <b>{m.index[0]}</b> ({n(m.iloc[0])} {u}).")
    else:
        t.append("Sem dados por bairro.")
    if "amanha" in p:
        t.append(f"Previsão de amanhã: <b>{n(p['amanha']['v'])} {u}</b> (erro médio {n(p['mae'])}).")
    else:
        t.append("Previsão indisponível: histórico curto.")
    return t


def recomendacoes(d) -> list[str]:
    """Recomendações fixas por regra (sem LLM)."""
    r, h, p, lim = d["resumo"], d["perfil"], d["previsao"], d["limite"]
    t = []
    if "melhor_hora" in h:
        t.append(f"Prefira atividades ao ar livre perto das <b>{h['melhor_hora']}h</b>.")
        t.append(f"Evite exercício intenso perto das <b>{h['pior_hora']}h</b>.")
    if lim and "previsao" in p:
        acima = [x for x in p["previsao"] if x["v"] > lim]
        t.append("Dias de atenção na previsão: " + ", ".join(pd.Timestamp(x["d"]).strftime("%d/%m") for x in acima[:5]) + "."
                 if acima else "Nenhum dia da previsão passa do limite da OMS.")
    if r and lim and r.get("dias_acima", 0) > r.get("dias", 1) / 3:
        t.append("Mais de 1 em cada 3 dias acima do limite: grupos sensíveis devem reduzir exposição.")
    else:
        t.append("Grupos sensíveis (crianças, idosos, asmáticos) devem acompanhar os alertas no Telegram.")
    return t


def resumo_padrao(d) -> str:
    """Usado se o Gemini estiver sem cota: frase montada só com os números."""
    r, c, u = d["resumo"], d["comparacao"], UNI[d["filtro"].metrica]
    if not r:
        return "Não há dados suficientes neste recorte."
    s = f"A média foi de {n(r['media'])} {u}"
    if c.get("variacao_pct") is not None:
        s += f", {n(abs(c['variacao_pct']), 0)}% {'abaixo' if c['variacao_pct'] < 0 else 'acima'} do período anterior"
    if r.get("dias_acima") is not None:
        s += f", com {r['dias_acima']} dias acima do limite da OMS"
    return s + "."
