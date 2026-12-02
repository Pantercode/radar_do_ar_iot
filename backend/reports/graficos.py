"""Gráficos do relatório (matplotlib → PNG). Cada função recebe o dict de `dados_relatorio.coletar`
e devolve bytes PNG, ou None quando não há dados suficientes."""
import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import BoundaryNorm, ListedColormap  # noqa: E402

CIANO, AZUL, VIOLETA, TEXTO, SUAVE, LINHA = "#1596B3", "#2F7BF6", "#7C4DEB", "#1B1D21", "#6E7178", "#E3DFD6"
BOM, MODERADO, RUIM, CRITICO = "#2FA87A", "#E0A21B", "#EA6A1F", "#D63B3B"
FAIXAS = [0, 15, 37.5, 75, 1000]
CORES_FAIXA = [BOM, MODERADO, RUIM, CRITICO]
DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
UNI = {"pm25": "µg/m³", "pm10": "µg/m³", "temperatura": "°C", "umidade": "%", "chuva": "mm"}
NOME = {"pm25": "PM2.5", "pm10": "PM10", "temperatura": "Temperatura", "umidade": "Umidade", "chuva": "Chuva"}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8.5, "axes.edgecolor": LINHA, "axes.labelcolor": SUAVE,
    "xtick.color": SUAVE, "ytick.color": SUAVE, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#EFECE6", "grid.linewidth": .6, "axes.axisbelow": True,
    "axes.titleweight": "bold", "axes.titlesize": 9.5, "axes.titlecolor": TEXTO, "axes.titlelocation": "left",
    "legend.frameon": False, "legend.fontsize": 7.5, "figure.dpi": 150,
})


def _cor(v: float) -> str:
    for teto, cor in zip(FAIXAS[1:], CORES_FAIXA, strict=False):
        if v <= teto:
            return cor
    return CRITICO


def _png(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return buf.getvalue()


def _fmt_datas(ax):
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=8))


def _pm(d) -> bool:
    return d["filtro"].metrica in ("pm25", "pm10")


# 1 ─ Série diária com médias móveis, limite e previsão
def serie_completa(d):
    s = d["serie"]
    if len(s) < 3:
        return None
    fig, ax = plt.subplots(figsize=(7.4, 2.9))
    ax.plot(s.index, s.values, color=CIANO, lw=1.2, alpha=.55, label="Média diária")
    ax.plot(s.index, s.rolling(7, min_periods=3).mean(), color=AZUL, lw=2, label="Média móvel 7 dias")
    if len(s) >= 30:
        ax.plot(s.index, s.rolling(30, min_periods=10).mean(), color=VIOLETA, lw=2, label="Média móvel 30 dias")
    if d["limite"]:
        ax.axhline(d["limite"], color=CRITICO, ls="--", lw=1, label=f"Limite OMS ({d['limite']:g})")
        ax.fill_between(s.index, d["limite"], s.values, where=s.values > d["limite"], color=CRITICO, alpha=.12, lw=0)
    p = d["previsao"]
    if "previsao" in p:
        px = pd.to_datetime([x["d"] for x in p["previsao"]])
        ax.plot(px, [x["v"] for x in p["previsao"]], color=VIOLETA, ls="--", lw=1.6, label="Previsão")
        ax.fill_between(px, [x["lo"] for x in p["previsao"]], [x["hi"] for x in p["previsao"]],
                        color=VIOLETA, alpha=.15, lw=0, label="Faixa de 90%")
    ax.set_ylabel(UNI[d["filtro"].metrica])
    ax.set_ylim(bottom=0)
    _fmt_datas(ax)
    ax.legend(ncol=3, loc="upper left", bbox_to_anchor=(0, 1.22))
    return _png(fig)


# 2 ─ Calendário de calor (semana × dia da semana)
def calendario(d):
    s = d["serie"]
    if len(s) < 7 or not _pm(d):
        return None
    df = pd.DataFrame({"v": s.values}, index=s.index)
    df["semana"] = ((df.index - df.index[0]).days + df.index[0].dayofweek) // 7
    df["dow"] = df.index.dayofweek
    grade = df.pivot_table(index="dow", columns="semana", values="v")
    cmap = ListedColormap(CORES_FAIXA)
    norm = BoundaryNorm(FAIXAS, cmap.N)
    larg = min(7.4, 1.2 + 0.16 * grade.shape[1])
    fig, ax = plt.subplots(figsize=(larg, 1.9))
    ax.pcolormesh(grade.values, cmap=cmap, norm=norm, edgecolors="white", linewidth=1.2)
    ax.set_yticks(np.arange(7) + .5, DIAS)
    ax.invert_yaxis()
    inicio = df.index[0] - pd.Timedelta(days=df.index[0].dayofweek)
    passo = max(1, -(-grade.shape[1] // 6))  # no máximo 6 rótulos
    ax.set_xticks(np.arange(0, grade.shape[1], passo) + .5,
                  [(inicio + pd.Timedelta(weeks=int(c))).strftime("%d/%m") for c in grade.columns[::passo]], fontsize=7)
    ax.grid(False)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_title("Cada quadrado é um dia, na cor da qualidade do ar", fontsize=8, color=SUAVE, fontweight="normal")
    return _png(fig)


# 3 ─ Distribuição dos dias por faixa
def distribuicao(d):
    s = d["serie"]
    if len(s) < 5:
        return None
    fig, ax = plt.subplots(figsize=(3.6, 2.6))
    if _pm(d):
        for lo, hi, cor in zip(FAIXAS[:-1], FAIXAS[1:], CORES_FAIXA, strict=False):
            ax.axvspan(lo, min(hi, s.max() * 1.15), color=cor, alpha=.08, lw=0)
    ax.hist(s.values, bins=min(20, max(6, len(s) // 4)), color=CIANO, edgecolor="white", alpha=.9)
    ax.axvline(s.mean(), color=AZUL, lw=1.6, label=f"média {s.mean():.1f}")
    ax.axvline(s.median(), color=VIOLETA, lw=1.6, ls="--", label=f"mediana {s.median():.1f}")
    ax.set_xlim(0, s.max() * 1.15)
    ax.set_xlabel(UNI[d["filtro"].metrica])
    ax.set_ylabel("dias")
    ax.legend()
    return _png(fig)


# 4 ─ Pizza/rosca das faixas de qualidade
def faixas_rosca(d):
    s = d["serie"]
    if len(s) < 3 or not _pm(d):
        return None
    cont = pd.cut(s, FAIXAS, labels=["Bom", "Moderado", "Ruim", "Muito ruim"]).value_counts().reindex(
        ["Bom", "Moderado", "Ruim", "Muito ruim"]).fillna(0)
    cont = cont[cont > 0]
    cores = {"Bom": BOM, "Moderado": MODERADO, "Ruim": RUIM, "Muito ruim": CRITICO}
    fig, ax = plt.subplots(figsize=(3.6, 2.6))
    ax.pie(cont.values, colors=[cores[k] for k in cont.index], startangle=90, counterclock=False,
           wedgeprops={"width": .38, "edgecolor": "white", "linewidth": 2})
    ax.text(0, 0, f"{len(s)}\ndias", ha="center", va="center", fontsize=11, fontweight="bold", color=TEXTO)
    ax.legend([f"{k}: {int(v)} ({v / len(s):.0%})" for k, v in cont.items()], loc="center left",
              bbox_to_anchor=(1, .5))
    return _png(fig)


# 5 ─ Perfil por hora do dia
def perfil_horario(d):
    p = d["perfil"]
    if "por_hora" not in p:
        return None
    h = [x["h"] for x in p["por_hora"]]
    v = [x["v"] for x in p["por_hora"]]
    fig, ax = plt.subplots(figsize=(3.6, 2.5))
    cores = [_cor(x) for x in v] if _pm(d) else [CIANO] * len(v)
    ax.bar(h, v, color=cores, width=.8)
    ax.bar([p["pior_hora"]], [p["media_pior_hora"]], color="none", edgecolor=TEXTO, lw=1.4, width=.8)
    ax.set_xticks(range(0, 24, 3), [f"{x}h" for x in range(0, 24, 3)])
    ax.set_ylabel(UNI[d["filtro"].metrica])
    return _png(fig)


# 6 ─ Mapa de calor hora × dia da semana
def hora_semana(d):
    h = d["horaria"]
    if h.empty or len(h) < 48:
        return None
    df = pd.DataFrame({"v": h.values, "h": h.index.hour, "dow": h.index.dayofweek})
    grade = df.pivot_table(index="dow", columns="h", values="v", aggfunc="mean").reindex(range(7))
    fig, ax = plt.subplots(figsize=(3.6, 2.5))
    im = ax.imshow(grade.values, aspect="auto", cmap="YlOrRd" if _pm(d) else "viridis")
    ax.set_yticks(range(7), DIAS)
    ax.set_xticks(range(0, 24, 3), [f"{x}h" for x in range(0, 24, 3)])
    ax.grid(False)
    cb = fig.colorbar(im, ax=ax, fraction=.046, pad=.03)
    cb.outline.set_visible(False)
    cb.ax.tick_params(labelsize=7)
    return _png(fig)


# 7 ─ Dia útil × fim de semana e média por dia da semana
def dia_semana(d):
    s = d["serie"]
    if len(s) < 7:
        return None
    m = s.groupby(s.index.dayofweek).mean().reindex(range(7))
    fig, ax = plt.subplots(figsize=(3.6, 2.5))
    cores = [VIOLETA if i >= 5 else AZUL for i in range(7)]
    ax.bar(DIAS, m.values, color=cores, width=.65)
    for i, v in enumerate(m.values):
        if not np.isnan(v):
            ax.text(i, v, f"{v:.1f}", ha="center", va="bottom", fontsize=7, color=TEXTO)
    if d["limite"]:
        ax.axhline(d["limite"], color=CRITICO, ls="--", lw=1)
    ax.set_ylabel(UNI[d["filtro"].metrica])
    return _png(fig)


# 8 ─ Período atual × anterior (linhas sobrepostas + caixas)
def comparacao(d):
    a, b = d["serie"], d["anterior"]
    if len(a) < 3 or len(b) < 3:
        return None
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 2.6), gridspec_kw={"width_ratios": [3, 1]})
    ax1.plot(range(len(b)), b.values, color=SUAVE, lw=1.4, label="Período anterior")
    ax1.plot(range(len(a)), a.values, color=CIANO, lw=1.8, label="Período atual")
    ax1.fill_between(range(len(a)), a.values, color=CIANO, alpha=.1)
    if d["limite"]:
        ax1.axhline(d["limite"], color=CRITICO, ls="--", lw=1)
    ax1.set_xlabel("dia do período")
    ax1.set_ylabel(UNI[d["filtro"].metrica])
    ax1.legend(loc="upper left")
    bp = ax2.boxplot([b.values, a.values], tick_labels=["Anterior", "Atual"], patch_artist=True, widths=.55,
                     medianprops={"color": TEXTO})
    for patch, cor in zip(bp["boxes"], [SUAVE, CIANO], strict=False):
        patch.set_facecolor(cor)
        patch.set_alpha(.35)
    return _png(fig)


# 9 ─ Ranking de bairros (barras horizontais)
def ranking(d):
    df = d["por_bairro"]
    if df.empty:
        return None
    m = df.groupby("bairro")["v"].mean().sort_values()
    fig, ax = plt.subplots(figsize=(3.6, 0.5 + 0.32 * len(m)))
    cores = [_cor(v) for v in m.values] if _pm(d) else [CIANO] * len(m)
    ax.barh(m.index, m.values, color=cores, height=.62)
    for i, v in enumerate(m.values):
        ax.text(v, i, f" {v:.1f}", va="center", fontsize=7.5, color=TEXTO)
    if d["limite"]:
        ax.axvline(d["limite"], color=CRITICO, ls="--", lw=1)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel(UNI[d["filtro"].metrica])
    return _png(fig)


# 10 ─ Distribuição por bairro (caixas)
def caixas_bairros(d):
    df = d["por_bairro"]
    if df.empty or df["bairro"].nunique() < 2:
        return None
    ordem = df.groupby("bairro")["v"].median().sort_values(ascending=False).index
    fig, ax = plt.subplots(figsize=(3.6, 2.6))
    bp = ax.boxplot([df.loc[df.bairro == b, "v"].values for b in ordem], tick_labels=list(ordem), patch_artist=True,
                    widths=.55, medianprops={"color": TEXTO}, flierprops={"markersize": 2.5, "alpha": .5})
    for patch, b in zip(bp["boxes"], ordem, strict=False):
        patch.set_facecolor(_cor(df.loc[df.bairro == b, "v"].median()) if _pm(d) else CIANO)
        patch.set_alpha(.55)
    if d["limite"]:
        ax.axhline(d["limite"], color=CRITICO, ls="--", lw=1)
    ax.tick_params(axis="x", rotation=30)
    ax.set_ylabel(UNI[d["filtro"].metrica])
    return _png(fig)


# 11 ─ Evolução de cada bairro
def linhas_bairros(d):
    df = d["por_bairro"]
    if df.empty or df["bairro"].nunique() < 2:
        return None
    paleta = [CIANO, AZUL, VIOLETA, RUIM, BOM, MODERADO, CRITICO, SUAVE]
    fig, ax = plt.subplots(figsize=(7.4, 2.5))
    for i, (b, g) in enumerate(df.groupby("bairro")):
        s = g.set_index(pd.to_datetime(g["dia"]))["v"].rolling(7, min_periods=3).mean()
        ax.plot(s.index, s.values, lw=1.6, color=paleta[i % len(paleta)], label=b)
    if d["limite"]:
        ax.axhline(d["limite"], color=CRITICO, ls="--", lw=1)
    _fmt_datas(ax)
    ax.set_ylabel(f"{UNI[d['filtro'].metrica]} (média móvel 7 d)")
    ax.legend(ncol=5, loc="upper left", bbox_to_anchor=(0, 1.2))
    return _png(fig)


# 12 ─ Decomposição STL
def stl(d):
    r = d["stl"]
    if not r:
        return None
    fig, axs = plt.subplots(3, 1, figsize=(7.4, 3.8), sharex=True)
    for ax, (chave, titulo, cor) in zip(axs, [("tendencia", "Tendência", AZUL),
                                              ("sazonal", "Padrão semanal", VIOLETA),
                                              ("residuo", "Resíduo (o que sobra)", SUAVE)], strict=False):
        s = r[chave]
        if chave == "residuo":
            ax.bar(s.index, s.values, color=cor, width=.8)
        else:
            ax.plot(s.index, s.values, color=cor, lw=1.6)
        ax.set_title(titulo, fontsize=8)
    _fmt_datas(axs[-1])
    fig.tight_layout()
    return _png(fig)


# 13 ─ Relação com o clima (dispersões)
def clima(d):
    c = d["clima"]
    m = d["filtro"].metrica
    vars_ = [v for v in ("temperatura", "umidade", "chuva") if v in c and c[v].notna().sum() > 5 and v != m]
    if c[m].notna().sum() < 6 or not vars_:
        return None
    fig, axs = plt.subplots(1, len(vars_), figsize=(7.4, 2.4))
    axs = np.atleast_1d(axs)
    for ax, v in zip(axs, vars_, strict=False):
        par = c[[v, m]].dropna()
        ax.scatter(par[v], par[m], s=10, color=CIANO, alpha=.55, edgecolors="none")
        if len(par) > 3 and par[v].std() > 0:
            k, b0 = np.polyfit(par[v], par[m], 1)
            xs = np.linspace(par[v].min(), par[v].max(), 20)
            ax.plot(xs, k * xs + b0, color=VIOLETA, lw=1.8)
            rho = par[v].corr(par[m], method="spearman")
            ax.set_title(f"{NOME[v]}  ρ = {rho:+.2f}", fontsize=8.5)
        ax.set_xlabel(UNI[v])
    axs[0].set_ylabel(f"{NOME[m]} ({UNI[m]})")
    fig.tight_layout()
    return _png(fig)


# 14 ─ Matriz de correlação
def correlacao(d):
    cm = d["correlacoes"]
    if cm is None or cm.shape[0] < 2:
        return None
    fig, ax = plt.subplots(figsize=(3.6, 2.8))
    im = ax.imshow(cm.values, cmap="RdBu_r", vmin=-1, vmax=1)
    rot = [NOME.get(c, c) for c in cm.columns]
    ax.set_xticks(range(len(rot)), rot, rotation=30, ha="right")
    ax.set_yticks(range(len(rot)), rot)
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(j, i, f"{cm.values[i, j]:+.2f}", ha="center", va="center", fontsize=7.5,
                    color="white" if abs(cm.values[i, j]) > .5 else TEXTO)
    ax.grid(False)
    fig.colorbar(im, ax=ax, fraction=.046, pad=.03).outline.set_visible(False)
    return _png(fig)


# 15 ─ Dias com chuva × sem chuva
def chuva(d):
    c = d["clima"]
    m = d["filtro"].metrica
    if "chuva" not in c or c["chuva"].notna().sum() < 5 or m == "chuva":
        return None
    par = c[[m, "chuva"]].dropna()
    com, sem = par.loc[par.chuva >= 1, m], par.loc[par.chuva < 1, m]
    if len(com) < 2 or len(sem) < 2:
        return None
    fig, ax = plt.subplots(figsize=(3.6, 2.5))
    bp = ax.boxplot([sem.values, com.values], tick_labels=[f"Sem chuva\n({len(sem)} dias)", f"Com chuva\n({len(com)} dias)"],
                    patch_artist=True, widths=.5, medianprops={"color": TEXTO})
    for patch, cor in zip(bp["boxes"], [RUIM, AZUL], strict=False):
        patch.set_facecolor(cor)
        patch.set_alpha(.4)
    ax.set_ylabel(UNI[m])
    return _png(fig)


# 16 ─ Previsão em detalhe (últimos 30 dias + horizonte)
def previsao(d):
    p, s = d["previsao"], d["serie"]
    if "previsao" not in p or len(s) < 3:
        return None
    ult = s.iloc[-30:]
    px = pd.to_datetime([x["d"] for x in p["previsao"]])
    fig, ax = plt.subplots(figsize=(7.4, 2.5))
    ax.plot(ult.index, ult.values, color=CIANO, lw=1.8, marker="o", ms=2.5, label="Observado")
    ax.plot([ult.index[-1], *px], [ult.values[-1], *[x["v"] for x in p["previsao"]]],
            color=VIOLETA, lw=1.8, ls="--", marker="o", ms=3, label="Previsão")
    ax.fill_between(px, [x["lo"] for x in p["previsao"]], [x["hi"] for x in p["previsao"]],
                    color=VIOLETA, alpha=.15, lw=0, label="Faixa de 90%")
    if d["limite"]:
        ax.axhline(d["limite"], color=CRITICO, ls="--", lw=1, label="Limite OMS")
    ax.axvline(ult.index[-1], color=SUAVE, lw=.8, ls=":")
    _fmt_datas(ax)
    ax.set_ylim(bottom=0)
    ax.legend(ncol=4, loc="upper left", bbox_to_anchor=(0, 1.2))
    return _png(fig)


# 17 ─ Backtest: real × previsto e distribuição dos erros
def backtest(d):
    bt = d["previsao"].get("backtest")
    if not bt or len(bt) < 5:
        return None
    x = pd.to_datetime([b["d"] for b in bt])
    real = np.array([b["real"] for b in bt])
    prev = np.array([b["previsto"] for b in bt])
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 2.4), gridspec_kw={"width_ratios": [2.3, 1]})
    ax1.plot(x, real, color=CIANO, lw=1.6, label="Real")
    ax1.plot(x, prev, color=VIOLETA, lw=1.4, ls="--", label="Previsto 1 dia antes")
    _fmt_datas(ax1)
    ax1.legend(loc="upper left")
    err = prev - real
    ax2.hist(err, bins=12, color=VIOLETA, alpha=.7, edgecolor="white")
    ax2.axvline(0, color=TEXTO, lw=1)
    ax2.set_xlabel(f"erro ({UNI[d['filtro'].metrica]})")
    ax2.set_title(f"viés médio {err.mean():+.2f}", fontsize=8)
    fig.tight_layout()
    return _png(fig)


# 18 ─ Dias acima do limite por semana
def acima_por_semana(d):
    s = d["serie"]
    if len(s) < 14 or not d["limite"]:
        return None
    sem = (s > d["limite"]).resample("W-MON").sum()
    fig, ax = plt.subplots(figsize=(3.6, 2.5))
    ax.bar(sem.index, sem.values, width=5, color=[CRITICO if v >= 4 else RUIM if v >= 2 else MODERADO for v in sem.values])
    ax.set_ylim(0, 7.5)
    ax.set_ylabel("dias acima na semana")
    _fmt_datas(ax)
    return _png(fig)


# 19 ─ Linha do tempo das anomalias
def anomalias(d):
    ev, s = d["anomalias"], d["serie"]
    if not ev or len(s) < 3:
        return None
    fig, ax = plt.subplots(figsize=(7.4, 2.2))
    ax.plot(s.index, s.values, color=SUAVE, lw=1, alpha=.6)
    for e in ev:
        t = pd.Timestamp(e["medido_em"] or e["detectado_em"]).tz_localize(None)
        cor = CRITICO if e["metodo"] == "limite_oms" else AZUL
        ax.scatter([t], [e["valor"]], s=18 + 6 * min(abs(e["score"] or 1), 8), color=cor, alpha=.75, edgecolors="white", zorder=3)
    ax.scatter([], [], color=CRITICO, label="acima da OMS")
    ax.scatter([], [], color=AZUL, label="pico incomum")
    _fmt_datas(ax)
    ax.legend(loc="upper left")
    ax.set_ylabel(UNI[d["filtro"].metrica])
    return _png(fig)


TODOS = {
    "serie_completa": serie_completa, "calendario": calendario, "distribuicao": distribuicao,
    "faixas_rosca": faixas_rosca, "perfil_horario": perfil_horario, "hora_semana": hora_semana,
    "dia_semana": dia_semana, "comparacao": comparacao, "ranking": ranking, "caixas_bairros": caixas_bairros,
    "linhas_bairros": linhas_bairros, "stl": stl, "clima": clima, "correlacao": correlacao, "chuva": chuva,
    "previsao": previsao, "backtest": backtest, "acima_por_semana": acima_por_semana, "anomalias": anomalias,
}


def gerar_todos(d) -> dict[str, bytes | None]:
    saida = {}
    for nome, fn in TODOS.items():
        try:
            saida[nome] = fn(d)
        except Exception:  # noqa: BLE001 — um gráfico ruim não derruba o relatório
            plt.close("all")
            saida[nome] = None
    return saida
