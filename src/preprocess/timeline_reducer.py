#!/usr/bin/env python3
import sys

ANOS = range(2000, 2027)
MESES = range(1, 13)


def fechar_estacao(cod, regs, meta, out):
    if cod is None:
        return

    por_mes = {}
    for ym, tmin, tmax in regs:
        r = por_mes.get(ym)
        if r is None:
            por_mes[ym] = [tmin, tmax]
        else:
            if tmin < r[0]:
                r[0] = tmin
            if tmax > r[1]:
                r[1] = tmax

    medias = {}
    for m in MESES:
        vals = [por_mes[f"{a}-{m:02d}"] for a in ANOS if f"{a}-{m:02d}" in por_mes]
        if not vals:  # descarta estacao se faltar algum mes em todos os anos
            return
        medias[m] = (
            sum(v[0] for v in vals) / len(vals),
            sum(v[1] for v in vals) / len(vals),
        )

    vetor = []
    for a in ANOS:
        for m in MESES:
            tmin, tmax = por_mes.get(f"{a}-{m:02d}", medias[m])
            vetor.append(f"{tmin:.2f}")
            vetor.append(f"{tmax:.2f}")

    nome, uf, lat, lon = meta if meta else ("", "", "", "")
    out.write(f"{cod};{nome};{uf};{lat};{lon}\t{','.join(vetor)}\n")


def main():
    out = sys.stdout
    atual = None
    regs = []
    meta = None
    ano_meta = -1

    for linha in sys.stdin:
        linha = linha.rstrip("\r\n")
        if "\t" not in linha:
            continue
        cod, valor = linha.split("\t", 1)

        if cod != atual:
            fechar_estacao(atual, regs, meta, out)
            atual, regs, meta, ano_meta = cod, [], None, -1

        p = valor.split("|")
        if p[0] == "M" and len(p) == 4:
            regs.append((p[1], float(p[2]), float(p[3])))
        elif p[0] == "H" and len(p) == 6:
            ano = int(p[1])
            if ano >= ano_meta:
                ano_meta = ano
                meta = (p[2], p[3], p[4], p[5])

    fechar_estacao(atual, regs, meta, out)


if __name__ == "__main__":
    main()
