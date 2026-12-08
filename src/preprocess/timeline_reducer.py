#!/usr/bin/env python3
import sys

ANOS = range(2000, 2027)
MESES = range(1, 13)


def combinar(por_mes, periodo, minima, maxima):
    par = por_mes.setdefault(periodo, [None, None])
    if minima:
        valor = float(minima)
        if par[0] is None or valor < par[0]:
            par[0] = valor
    if maxima:
        valor = float(maxima)
        if par[1] is None or valor > par[1]:
            par[1] = valor


def media(valores):
    return sum(valores) / len(valores) if valores else None


def preencher_mes(pares):
    pares = [(None, None) if lo is not None and hi is not None and lo > hi else (lo, hi)
             for lo, hi in pares]
    minima = media([lo for lo, _ in pares if lo is not None])
    maxima = media([hi for _, hi in pares if hi is not None])
    if minima is None or maxima is None:
        return None

    completos = [(lo, hi) for lo, hi in pares if lo is not None and hi is not None]
    preenchidos = []
    for lo, hi in pares:
        par = (minima if lo is None else lo, maxima if hi is None else hi)
        if par[0] > par[1]:
            if completos:
                par = (media([a for a, _ in completos]), media([b for _, b in completos]))
            elif minima <= maxima:
                par = (minima, maxima)
            else:
                return None
        preenchidos.append(par)
    return preenchidos


def fechar_estacao(cod, por_mes, meta, out):
    if cod is None:
        return
    calendario = []
    for mes in MESES:
        serie = [por_mes.get(f"{ano}-{mes:02d}", (None, None)) for ano in ANOS]
        preenchida = preencher_mes(serie)
        if preenchida is None:
            return
        calendario.append(preenchida)

    if meta is None or not meta[0]:
        raise ValueError(f"{cod}: estaÃ§Ã£o sem cabeÃ§alho completo (nome, UF, latitude e longitude)")
    _, _, nome, uf, lat, lon = meta
    vetor = []
    for indice_ano in range(len(ANOS)):
        for serie_mensal in calendario:
            minima, maxima = serie_mensal[indice_ano]
            vetor.extend((f"{minima:.2f}", f"{maxima:.2f}"))
    out.write(f"{cod};{nome};{uf};{lat};{lon}\t{','.join(vetor)}\n")


def reduzir(entrada, saida):
    atual = meta = None
    por_mes = {}
    for linha in entrada:
        cod, valor = linha.rstrip("\r\n").split("\t", 1)
        if cod != atual:
            fechar_estacao(atual, por_mes, meta, saida)
            atual, por_mes, meta = cod, {}, None

        tipo, *campos = valor.split("|")
        if tipo == "M":
            combinar(por_mes, *campos)
        elif tipo == "H":
            ano, nome, uf, lat, lon = campos
            # Preferir o cabeÃ§alho completo mais recente, com desempate estÃ¡vel.
            candidato = (all((nome, uf, lat, lon)), int(ano), nome, uf, lat, lon)
            if meta is None or candidato > meta:
                meta = candidato
        else:
            raise ValueError(f"{cod}: tipo de registro desconhecido: {tipo}")
    fechar_estacao(atual, por_mes, meta, saida)


if __name__ == "__main__":
    reduzir(sys.stdin, sys.stdout)
