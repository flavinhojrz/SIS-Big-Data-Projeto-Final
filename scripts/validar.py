#!/usr/bin/env python3
import sys

arq = sys.argv[1] if len(sys.argv) > 1 else "data/processed/preprocess.txt"
with open(arq, encoding="utf-8") as f:
    linhas = [l.rstrip("\r\n") for l in f if l.strip()]

assert linhas, "Arquivo vazio"
vistos = set()

for l in linhas:
    chave, vetor = l.split("\t")
    cod, nome, uf, lat, lon = chave.split(";")
    float(lat)
    float(lon)
    assert cod not in vistos, f"Duplicado: {cod}"
    vistos.add(cod)

    vals = [float(x) for x in vetor.split(",")]
    assert len(vals) == 648, f"{cod}: {len(vals)} valores"
    for m in range(0, 648, 2):
        assert vals[m] <= vals[m + 1] + 1e-6, f"{cod}: tmin > tmax"

print(f"OK: {len(linhas)} estacoes, 648 atributos por linha, sem falhas.")
