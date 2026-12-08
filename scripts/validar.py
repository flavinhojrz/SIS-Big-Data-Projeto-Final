#!/usr/bin/env python3
import math
import sys
from pathlib import Path

SAIDA = Path(__file__).resolve().parents[1] / "data" / "processed" / "preprocess.txt"


def validar(entrada):
    vistos = set()
    for numero, linha in enumerate(entrada, start=1):
        try:
            chave, vetor = linha.rstrip("\r\n").split("\t")
            cod, nome, uf, lat, lon = chave.split(";")
            if not all(campo.strip() for campo in (cod, nome, uf)):
                raise ValueError("cÃ³digo, nome ou UF ausente")
            if not (-90 <= float(lat) <= 90 and -180 <= float(lon) <= 180):
                raise ValueError("coordenada invÃ¡lida")
            if cod in vistos:
                raise ValueError(f"cÃ³digo duplicado: {cod}")

            valores = [float(x) for x in vetor.split(",")]
            if len(valores) != 648:
                raise ValueError(f"{cod}: esperado 648, obtido {len(valores)}")
            for i in range(0, 648, 2):
                minima, maxima = valores[i:i + 2]
                if not (math.isfinite(minima) and math.isfinite(maxima) and -999 < minima <= maxima):
                    ano, mes = 2000 + i // 24, 1 + (i // 2) % 12
                    raise ValueError(f"{cod}: extremos invÃ¡lidos em {ano}-{mes:02d}")
            vistos.add(cod)
        except ValueError as erro:
            raise ValueError(f"linha {numero}: {erro}") from erro
    if not vistos:
        raise ValueError("arquivo vazio")
    return len(vistos)


if __name__ == "__main__":
    caminho = Path(sys.argv[1]) if len(sys.argv) > 1 else SAIDA
    try:
        with caminho.open(encoding="utf-8") as entrada:
            total = validar(entrada)
    except (OSError, ValueError) as erro:
        sys.exit(f"Falha na validaÃ§Ã£o de {caminho}: {erro}")
    print(f"OK: {total} estaÃ§Ãµes, 648 atributos por linha, sem falhas.")
