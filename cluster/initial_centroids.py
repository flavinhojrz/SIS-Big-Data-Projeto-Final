#!/usr/bin/env python3

import os
import random
import subprocess
import sys


def ler_linhas(fonte=None):
    if fonte and os.path.isfile(fonte):
        with open(fonte, "r", encoding="utf-8") as fp:
            return fp.read().splitlines()
    saida = subprocess.check_output(
        ["/opt/hadoop/bin/hdfs", "dfs", "-cat", "/preprocess/part-*"],
        text=True,
    )
    return saida.splitlines()


def main():
    if len(sys.argv) < 2:
        sys.stderr.write("Uso: initial_centroids.py <K> [arquivo_preprocess] [seed]\n")
        sys.exit(1)

    k = int(sys.argv[1])
    fonte = sys.argv[2] if len(sys.argv) >= 3 and sys.argv[2] else None
    seed = int(sys.argv[3]) if len(sys.argv) >= 4 else 42

    linhas_validas = [l.strip() for l in ler_linhas(fonte) if l.strip()]
    vetores = [l.split("\t", 1)[1] if "\t" in l else l for l in linhas_validas]

    if len(vetores) < k:
        raise ValueError(f"Apenas {len(vetores)} estaÃ§Ãµes vÃ¡lidas para K={k}.")

    random.seed(seed)
    selecionados = random.sample(vetores, k=k)

    for cid, vec in enumerate(selecionados):
        sys.stdout.write(f"{cid}\t{vec}\n")


if __name__ == "__main__":
    main()