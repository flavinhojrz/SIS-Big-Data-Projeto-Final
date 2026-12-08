import re
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt

BASE_DIR = Path(__file__).resolve().parent
PREPROCESS_PATH = BASE_DIR / "preprocess.txt"
ITERATIONS_DIR = BASE_DIR / "iterations"
OUT_DIR = BASE_DIR / "graficos"

UFS_BRASIL = {
    "AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO",
    "MA", "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR",
    "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO",
}


def parse_float_tokens(texto: str) -> np.ndarray:
    tokens = [t for t in re.split(r"[,;\s]+", texto.strip()) if t]
    valores = []
    for t in tokens:
        low = t.lower()
        if low in {"nan", "none", "null", "na", "-999", "-999.0", "-9999"}:
            valores.append(np.nan)
        else:
            valores.append(float(t))
    return np.array(valores, dtype=np.float64)


def carregar_preprocess(caminho: Path):
    if not caminho.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {caminho}")

    estacoes = []
    vetores = []
    dimensoes = {}

    with caminho.open("r", encoding="utf-8", errors="replace") as f:
        for num_linha, linha in enumerate(f, start=1):
            linha = linha.strip()
            if not linha:
                continue

            partes = linha.split("\t")
            if len(partes) >= 2:
                meta_raw = "\t".join(partes[:-1])
                vec_raw = partes[-1]
            else:
                tokens = linha.split(",")
                meta_raw = tokens[0]
                vec_raw = ",".join(tokens[1:])

            vec = parse_float_tokens(vec_raw)
            dimensoes[len(vec)] = dimensoes.get(len(vec), 0) + 1

            meta_tokens = [m.strip() for m in re.split(r"[|;\t]+", meta_raw) if m.strip()]
            cod = meta_tokens[0] if meta_tokens else f"EST_{num_linha}"
            uf = next((m.upper() for m in meta_tokens if m.upper() in UFS_BRASIL), "N/D")

            coords = []
            for m in meta_tokens[1:]:
                try:
                    coords.append(float(m.replace(",", ".")))
                except ValueError:
                    pass
            lat = coords[0] if len(coords) >= 2 and -35.0 <= coords[0] <= 6.0 else np.nan
            lon = coords[1] if len(coords) >= 2 and -75.0 <= coords[1] <= -30.0 else np.nan

            estacoes.append({"cod": cod, "uf": uf, "lat": lat, "lon": lon, "linha": num_linha})
            vetores.append(vec)

    print("=== 1. VALIDAÇÃO DE preprocess.txt ===")
    print(f"Total de estações lidas: {len(vetores)}")
    print(f"Distribuição de dimensões dos vetores: {dimensoes}")

    dim_principal = max(dimensoes, key=dimensoes.get)
    validos = [i for i, v in enumerate(vetores) if len(v) == dim_principal]
    if len(validos) != len(vetores):
        print(f"Aviso: {len(vetores) - len(validos)} linhas com dimensão divergente ignoradas.")

    X = np.vstack([vetores[i] for i in validos])
    estacoes = [estacoes[i] for i in validos]

    n_nan = np.isnan(X).sum()
    n_inf = np.isinf(X).sum()
    finitos = X[np.isfinite(X)]
    outliers = np.sum((finitos < -25.0) | (finitos > 55.0))

    print(f"Matriz final: {X.shape[0]} estações x {X.shape[1]} atributos")
    print(f"Valores ausentes (NaN): {n_nan} ({100.0 * n_nan / X.size:.2f}%) | Infinitos: {n_inf}")
    print(f"Faixa de temperatura: min={finitos.min():.2f} °C | max={finitos.max():.2f} °C | média={finitos.mean():.2f} °C")
    print(f"Valores fora da faixa [-25, 55] °C: {outliers}")

    contagem_uf = {}
    for e in estacoes:
        contagem_uf[e["uf"]] = contagem_uf.get(e["uf"], 0) + 1
    top_ufs = sorted(contagem_uf.items(), key=lambda kv: kv[1], reverse=True)[:10]
    print("Top UFs presentes:", ", ".join(f"{uf}={qtd}" for uf, qtd in top_ufs))
    return estacoes, X


def carregar_iteracoes(pasta: Path, dim_esperada: int):
    if not pasta.exists():
        raise FileNotFoundError(f"Pasta de iterações não encontrada: {pasta}")

    subpastas = sorted(
        [p for p in pasta.iterdir() if p.is_dir() and p.name.isdigit()],
        key=lambda p: int(p.name),
    )
    if not subpastas:
        raise RuntimeError(f"Nenhuma subpasta numérica encontrada em {pasta}")

    historico = {}
    for sp in subpastas:
        it = int(sp.name)
        arquivos_part = sorted(sp.glob("part-*"))
        centroides = {}
        linhas_sem_id = []

        for arq in arquivos_part:
            with arq.open("r", encoding="utf-8", errors="replace") as f:
                for linha in f:
                    linha = linha.strip()
                    if not linha:
                        continue
                    partes = linha.split("\t")
                    if len(partes) == 1:
                        linhas_sem_id.append(parse_float_tokens(partes[0]))
                    elif len(partes) == 2:
                        cid_txt = re.sub(r"\D", "", partes[0])
                        cid = int(cid_txt) if cid_txt != "" else len(centroides)
                        centroides[cid] = parse_float_tokens(partes[1])
                    else:
                        cid_txt = re.sub(r"\D", "", partes[0])
                        cid = int(cid_txt) if cid_txt != "" else len(centroides)
                        centroides[cid] = parse_float_tokens(" ".join(partes[1:]))

        if linhas_sem_id and not centroides:
            C = np.vstack(linhas_sem_id)
        else:
            C = np.vstack([centroides[k] for k in sorted(centroides.keys())])

        if C.shape[1] != dim_esperada:
            raise ValueError(f"Iteração {it}: dimensão dos centroides ({C.shape[1]}) difere de X ({dim_esperada})")
        historico[it] = C

    print("\n=== 2. VALIDAÇÃO DAS ITERAÇÕES DO K-MEANS ===")
    print(f"Iterações carregadas: {min(historico)} até {max(historico)} (total: {len(historico)})")
    print(f"Centroides por iteração: {historico[max(historico)].shape[0]} clusters x {dim_esperada} atributos")
    return historico


def distancias_quadradas_nan(X: np.ndarray, C: np.ndarray) -> np.ndarray:
    n_samples, n_features = X.shape
    k = C.shape[0]
    dist2 = np.zeros((n_samples, k), dtype=np.float64)
    valido_x = np.isfinite(X)

    for j in range(k):
        c = C[j]
        valido = valido_x & np.isfinite(c)
        diff = np.where(valido, X - c, 0.0)
        contagem = np.maximum(valido.sum(axis=1), 1)
        dist2[:, j] = (diff ** 2).sum(axis=1) * (n_features / contagem)
    return dist2


def analisar_e_plotar(estacoes, X: np.ndarray, historico: dict):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    iters = sorted(historico.keys())

    wcss_lista = []
    desloc_medio = []
    desloc_max = []

    for idx, it in enumerate(iters):
        C = historico[it]
        dist2 = distancias_quadradas_nan(X, C)
        wcss_lista.append(np.min(dist2, axis=1).sum())

        if idx > 0:
            C_prev = historico[iters[idx - 1]]
            # Alinha centroides pelo vizinho mais próximo para evitar permutação de IDs
            d_cc = np.linalg.norm(C[:, None, :] - C_prev[None, :, :], axis=2)
            shifts = d_cc.min(axis=1)
            desloc_medio.append(shifts.mean())
            desloc_max.append(shifts.max())

    # Gráfico 1: Convergência (WCSS + Deslocamento dos Centroides)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))
    ax1.plot(iters, wcss_lista, marker="o", linewidth=2, color="#1f77b4")
    ax1.set_title("Convergência da Inércia (WCSS)")
    ax1.set_xlabel("Iteração")
    ax1.set_ylabel("Soma das Distâncias Quadradas (WCSS)")
    ax1.grid(True, alpha=0.3)

    ax2.plot(iters[1:], desloc_medio, marker="o", label="Deslocamento médio", color="#2ca02c")
    ax2.plot(iters[1:], desloc_max, marker="s", linestyle="--", label="Deslocamento máximo", color="#d62728")
    ax2.set_title("Movimento dos Centroides por Iteração")
    ax2.set_xlabel("Iteração")
    ax2.set_ylabel("Norma L2 do deslocamento")
    ax2.legend()
    ax2.grid(True, alpha=0.3)

    fig.tight_layout()
    fig.savefig(OUT_DIR / "01_convergencia_kmeans.png", dpi=150)
    plt.close(fig)

    # Análise da iteração final
    it_final = iters[-1]
    C_final = historico[it_final]
    dist2_final = distancias_quadradas_nan(X, C_final)
    labels = np.argmin(dist2_final, axis=1)
    k = C_final.shape[0]

    print(f"\n=== 3. RESUMO DOS {k} CLUSTERS (ITERAÇÃO {it_final}) ===")
    print(f"WCSS Inicial (Iter {iters[0]}): {wcss_lista[0]:,.2f} -> WCSS Final (Iter {it_final}): {wcss_lista[-1]:,.2f}")

    # Assume pares (Tmin, Tmax) ao longo dos meses se dimensão for par
    tem_pares = (X.shape[1] % 2 == 0)
    for c_id in range(k):
        mask = labels == c_id
        qtd = int(mask.sum())
        pct = 100.0 * qtd / len(labels)
        sub_c = C_final[c_id]
        ufs_cluster = [estacoes[i]["uf"] for i in np.where(mask)[0] if estacoes[i]["uf"] != "N/D"]
        top_uf_str = ""
        if ufs_cluster:
            unicos, cnts = np.unique(ufs_cluster, return_counts=True)
            ordem = np.argsort(-cnts)[:3]
            top_uf_str = " | Principais UFs: " + ", ".join(f"{unicos[i]}({cnts[i]})" for i in ordem)

        if tem_pares:
            tmin_med = np.nanmean(sub_c[0::2])
            tmax_med = np.nanmean(sub_c[1::2])
            print(f"Cluster {c_id}: {qtd:3d} estações ({pct:5.1f}%) | Tmin média={tmin_med:5.2f}°C | Tmax média={tmax_med:5.2f}°C{top_uf_str}")
        else:
            print(f"Cluster {c_id}: {qtd:3d} estações ({pct:5.1f}%) | Média do centroide={np.nanmean(sub_c):5.2f}°C{top_uf_str}")

    # Gráfico 2: Climatologia sazonal (12 meses) de Tmin e Tmax por cluster
    if tem_pares and (X.shape[1] // 2) % 12 == 0:
        n_anos = (X.shape[1] // 2) // 12
        meses = np.arange(1, 13)
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5), sharey=False)
        cores = plt.cm.tab10(np.linspace(0, 1, k))

        for c_id in range(k):
            tmin_ciclo = C_final[c_id, 0::2].reshape(n_anos, 12).mean(axis=0)
            tmax_ciclo = C_final[c_id, 1::2].reshape(n_anos, 12).mean(axis=0)
            ax1.plot(meses, tmin_ciclo, marker="o", color=cores[c_id], label=f"Cluster {c_id} (n={(labels == c_id).sum()})")
            ax2.plot(meses, tmax_ciclo, marker="o", color=cores[c_id], label=f"Cluster {c_id}")

        ax1.set_title("Ciclo Anual Médio - Temperatura Mínima (Tmin)")
        ax1.set_xlabel("Mês")
        ax1.set_ylabel("Temperatura (°C)")
        ax1.set_xticks(meses)
        ax1.grid(True, alpha=0.3)
        ax1.legend(fontsize=8, ncol=2)

        ax2.set_title("Ciclo Anual Médio - Temperatura Máxima (Tmax)")
        ax2.set_xlabel("Mês")
        ax2.set_ylabel("Temperatura (°C)")
        ax2.set_xticks(meses)
        ax2.grid(True, alpha=0.3)

        fig.tight_layout()
        fig.savefig(OUT_DIR / "02_perfil_sazonal_clusters.png", dpi=150)
        plt.close(fig)

    # Gráfico 3: Tamanho dos clusters e distribuição geográfica (se lat/lon disponíveis)
    lats = np.array([e["lat"] for e in estacoes])
    lons = np.array([e["lon"] for e in estacoes])
    tem_geo = np.isfinite(lats).sum() > 10 and np.isfinite(lons).sum() > 10

    fig, axes = plt.subplots(1, 2 if tem_geo else 1, figsize=(13 if tem_geo else 7, 5))
    ax_bar = axes[0] if tem_geo else axes
    contagens = [(labels == c_id).sum() for c_id in range(k)]
    cores = plt.cm.tab10(np.linspace(0, 1, k))
    ax_bar.bar([f"C{c_id}" for c_id in range(k)], contagens, color=cores)
    ax_bar.set_title("Quantidade de Estações por Cluster")
    ax_bar.set_xlabel("Cluster")
    ax_bar.set_ylabel("Número de Estações")
    ax_bar.grid(True, axis="y", alpha=0.3)

    if tem_geo:
        ax_map = axes[1]
        for c_id in range(k):
            m = (labels == c_id) & np.isfinite(lats) & np.isfinite(lons)
            ax_map.scatter(lons[m], lats[m], s=28, alpha=0.85, color=cores[c_id], label=f"C{c_id}")
        ax_map.set_title("Distribuição Espacial das Estações por Cluster")
        ax_map.set_xlabel("Longitude")
        ax_map.set_ylabel("Latitude")
        ax_map.grid(True, alpha=0.3)
        ax_map.legend(fontsize=8, ncol=2)

    fig.tight_layout()
    fig.savefig(OUT_DIR / "03_distribuicao_clusters.png", dpi=150)
    plt.close(fig)

    # Gráfico 4: Projeção PCA 2D das estações e dos centroides
    X_imp = np.where(np.isfinite(X), X, np.nanmean(X, axis=0))
    X_imp = np.where(np.isfinite(X_imp), X_imp, 0.0)
    media_global = X_imp.mean(axis=0)
    X_cent = X_imp - media_global
    _, s, vt = np.linalg.svd(X_cent, full_matrices=False)
    var_exp = (s ** 2) / np.sum(s ** 2)
    X_pca = X_cent @ vt[:2].T
    C_pca = (np.where(np.isfinite(C_final), C_final, media_global) - media_global) @ vt[:2].T

    fig, ax = plt.subplots(figsize=(8, 6))
    for c_id in range(k):
        m = labels == c_id
        ax.scatter(X_pca[m, 0], X_pca[m, 1], s=22, alpha=0.7, color=cores[c_id], label=f"Cluster {c_id}")
    ax.scatter(C_pca[:, 0], C_pca[:, 1], s=180, marker="X", color="black", edgecolor="white", linewidth=1.2, label="Centroides")
    ax.set_title("Projeção PCA (2D) dos 8 Clusters Meteorológicos")
    ax.set_xlabel(f"PC1 ({100.0 * var_exp[0]:.1f}% da variância)")
    ax.set_ylabel(f"PC2 ({100.0 * var_exp[1]:.1f}% da variância)")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8, ncol=2)

    fig.tight_layout()
    fig.savefig(OUT_DIR / "04_pca_clusters.png", dpi=150)
    plt.close(fig)
    print(f"\nGráficos salvos com sucesso em: {OUT_DIR}")


if __name__ == "__main__":
    estacoes, X = carregar_preprocess(PREPROCESS_PATH)
    historico = carregar_iteracoes(ITERATIONS_DIR, dim_esperada=X.shape[1])
    analisar_e_plotar(estacoes, X, historico)