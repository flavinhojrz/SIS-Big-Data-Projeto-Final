#!/usr/bin/env python3
import sys


def emitir(cid, somas, total):
    if cid is None or total == 0:
        return
    media = [s / total for s in somas]
    media_str = ",".join(f"{x:.6f}" for x in media)
    sys.stdout.write(f"{cid}\t{media_str}\n")


def main():
    atual_id = None
    somas = []
    total = 0

    for linha in sys.stdin:
        linha = linha.strip()
        if not linha or "\t" not in linha:
            continue

        cid, vec_str = linha.split("\t", 1)
        vec = [float(x) for x in vec_str.split(",")]

        if atual_id is None:
            atual_id = cid
            somas = [0.0] * len(vec)

        if cid != atual_id:
            emitir(atual_id, somas, total)
            atual_id = cid
            somas = [0.0] * len(vec)
            total = 0

        for i, val in enumerate(vec):
            somas[i] += val
        total += 1

    emitir(atual_id, somas, total)


if __name__ == "__main__":
    main()