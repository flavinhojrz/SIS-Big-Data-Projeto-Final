#!/usr/bin/env python3
import math
import os
import sys


def carregar_centroides(caminho):
    centroides = []
    with open(caminho, "r", encoding="utf-8") as fp:
        for idx, linha in enumerate(fp):
            linha = linha.strip()
            if not linha:
                continue
            if "\t" in linha:
                cid, vec_str = linha.split("\t", 1)
            else:
                cid, vec_str = str(idx), linha
            vec = [float(x) for x in vec_str.split(",")]
            centroides.append((cid.strip(), vec))
    if not centroides:
        raise ValueError(f"Nenhum centroide encontrado em: {caminho}")
    return centroides


def distancia_euclidiana(v1, v2):
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(v1, v2)))


def main():
    centroids_file = os.environ.get("CENTROIDS_FILE", "centroids.txt")
    centroides = carregar_centroides(centroids_file)

    for linha in sys.stdin:
        linha = linha.strip()
        if not linha:
            continue
        vec_str = linha.split("\t", 1)[1] if "\t" in linha else linha
        vec = [float(x) for x in vec_str.split(",")]

        melhor_id = None
        menor_dist = float("inf")

        for cid, cvec in centroides:
            dist = distancia_euclidiana(vec, cvec)
            if dist < menor_dist:
                menor_dist = dist
                melhor_id = cid

        if melhor_id is not None:
            sys.stdout.write(f"{melhor_id}\t{vec_str}\n")


if __name__ == "__main__":
    main()