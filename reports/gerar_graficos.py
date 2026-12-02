#!/usr/bin/env python3
import collections
import glob
import multiprocessing as mp
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA_INMET = os.path.join(RAIZ, "data", "raw", "INMET")
ARQ_PRE = os.path.join(RAIZ, "data", "processed", "preprocess.txt")
PASTA_DOCS = os.path.join(RAIZ, "reports", "figures")


def ler_csv(caminho):
    with open(caminho, encoding="utf-8", errors="replace") as fp:
        linhas = fp.read().splitlines()
    wmo = linhas[3].split(";")[1].strip()
    ano = int(caminho[-8:-4])
    meses = {}
    for l in linhas[9:]:
        if not l:
            continue
        p = l.split(";")
        if len(p) <= 10 or not p[9].strip() or not p[10].strip():
            continue
        vmax = float(p[9].replace(",", "."))
        vmin = float(p[10].replace(",", "."))
        if vmax <= -999.0 or vmin <= -999.0 or vmin > vmax:
            continue
        ym = p[0].strip().replace("/", "-")[:7]
        m = meses.get(ym)
        if m is None:
            meses[ym] = [vmin, vmax]
        else:
            m[0] = min(m[0], vmin)
            m[1] = max(m[1], vmax)
    return ano, wmo, meses


def main():
    os.makedirs(PASTA_DOCS, exist_ok=True)
    arqs = sorted(glob.glob(os.path.join(PASTA_INMET, "*.CSV")))
    with mp.get_context("fork").Pool(os.cpu_count() or 4) as pool:
        res = pool.map(ler_csv, arqs, chunksize=50)

    por_ano = collections.Counter(r[0] for r in res)
    meses_est = collections.defaultdict(dict)
    todas = set()
    for _, wmo, meses in res:
        todas.add(wmo)
        for ym, ext in meses.items():
            meses_est[wmo][ym] = ext

    validas = {}
    with open(ARQ_PRE, encoding="utf-8") as fp:
        for l in fp:
            if "\t" in l:
                k, v = l.rstrip("\r\n").split("\t", 1)
                validas[k.split(";")[0]] = np.array([float(x) for x in v.split(",")])

    # 1. Arquivos por ano
    anos = list(range(2000, 2027))
    cores = ["#2b5c8f" if a <= 2018 else "#d95f02" for a in anos]
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(anos, [por_ano[a] for a in anos], color=cores, width=0.8)
    ax.set_title("Arquivos CSV por ano (2000-2026)")
    ax.set_xlabel("Ano")
    ax.set_ylabel("Arquivos")
    ax.set_xticks(anos)
    ax.set_xticklabels(anos, rotation=45, fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    fig.savefig(os.path.join(PASTA_DOCS, "arquivos_por_ano.png"), dpi=160, bbox_inches="tight")
    plt.close(fig)

    # 2. Estacoes validas vs descartadas + meses medidos
    n_tot, n_val = len(todas), len(validas)
    qtd_meses = [len(meses_est[c]) for c in validas]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))
    ax1.bar(["Validas", "Descartadas"], [n_val, n_tot - n_val], color=["#2ca02c", "#d62728"], width=0.5)
    ax1.set_title(f"Estacoes ({n_val} de {n_tot})")
    ax1.set_ylabel("Quantidade")
    ax1.grid(axis="y", alpha=0.3)

    ax2.hist(qtd_meses, bins=20, color="#1f77b4", edgecolor="white")
    ax2.set_title("Meses medidos por estacao (max = 324)")
    ax2.set_xlabel("Meses com dados reais")
    ax2.grid(axis="y", alpha=0.3)
    fig.savefig(os.path.join(PASTA_DOCS, "cobertura_estacoes.png"), dpi=160, bbox_inches="tight")
    plt.close(fig)

    # 3. Exemplo Natal (A304)
    vec = validas["A304"]
    reais = meses_est["A304"]
    t, tmin, tmax, imp = [], [], [], []
    for i, a in enumerate(range(2000, 2027)):
        for j, m in enumerate(range(1, 13)):
            p = (i * 12 + j) * 2
            t.append(a + (m - 0.5) / 12.0)
            tmin.append(vec[p])
            tmax.append(vec[p + 1])
            imp.append(f"{a}-{m:02d}" not in reais)
    t, tmin, tmax, imp = map(np.array, (t, tmin, tmax, imp))

    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(t, tmax, color="#d62728", lw=1, alpha=0.7, label="Tmax")
    ax.plot(t, tmin, color="#1f77b4", lw=1, alpha=0.7, label="Tmin")
    ax.scatter(t[imp], tmax[imp], color="#ff7f0e", s=16, zorder=4, label="Preenchido pela media")
    ax.scatter(t[imp], tmin[imp], color="#ff7f0e", s=16, zorder=4)
    ax.set_title("Estacao Natal (A304) - 648 valores (2000 a 2026)")
    ax.set_xlabel("Ano")
    ax.set_ylabel("Temperatura (C)")
    ax.legend(loc="lower right", fontsize=9)
    ax.grid(alpha=0.3)
    fig.savefig(os.path.join(PASTA_DOCS, "natal_a304.png"), dpi=160, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main()
