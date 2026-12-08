#!/usr/bin/env python3
import csv
import math
import sys
import unicodedata
from datetime import date

ANO_INI = 2000
ANO_FIM = 2026


def normaliza(txt):
    nfkd = unicodedata.normalize("NFKD", txt)
    return " ".join("".join(c for c in nfkd if not unicodedata.combining(c)).upper().split())


def parse_temp(txt):
    try:
        valor = float(txt.strip().replace(",", "."))
    except ValueError:
        return None
    return valor if math.isfinite(valor) and valor > -999.0 else None


def ano_mes(txt):
    texto = txt.strip().replace("/", "-")
    try:
        dia = date.fromisoformat(texto)
    except ValueError:
        return None
    if ANO_INI <= dia.year <= ANO_FIM:
        return dia.year, dia.month
    return None


class EstacaoAno:
    def __init__(self):
        self.cod = self.nome = self.uf = self.lat = self.lon = ""
        self.ano = 0
        self.colunas = None
        self.meses = {}  # (ano, mÃªs) -> [mÃ­nima, mÃ¡xima]

    def ler_meta(self, chave, valor):
        valor = valor.strip().replace("|", " ").replace(";", " ").replace("\t", " ")
        if chave.startswith("CODIGO"):
            self.cod = valor
        elif chave == "ESTACAO":
            self.nome = valor
        elif chave == "UF":
            self.uf = valor
        elif chave == "LATITUDE":
            self.lat = valor.replace(",", ".")
        elif chave == "LONGITUDE":
            self.lon = valor.replace(",", ".")

    def ler_colunas(self, campos):
        indices = {}
        for i, campo in enumerate(campos):
            nome = normaliza(campo)
            if nome == "DATA" or nome.startswith("DATA "):
                indices["data"] = i
            elif "TEMPERATURA" in nome and "ORVALHO" not in nome:
                if "MAXIMA NA HORA ANT" in nome:
                    indices["max"] = i
                elif "MINIMA NA HORA ANT" in nome:
                    indices["min"] = i
        faltantes = {"data", "min", "max"} - indices.keys()
        if faltantes:
            raise ValueError(f"{self.cod}: colunas ausentes no CSV: {', '.join(sorted(faltantes))}")
        self.colunas = indices["data"], indices["min"], indices["max"]

    def ler_linha(self, campos):
        col_data, col_min, col_max = self.colunas
        if col_data >= len(campos):
            return
        periodo = ano_mes(campos[col_data])
        if periodo is None:
            return
        self.ano = max(self.ano, periodo[0])
        tmin = parse_temp(campos[col_min]) if col_min < len(campos) else None
        tmax = parse_temp(campos[col_max]) if col_max < len(campos) else None
        if tmin is None and tmax is None:
            return
        if tmin is not None and tmax is not None and tmin > tmax:
            return
        par = self.meses.setdefault(periodo, [None, None])
        if tmin is not None and (par[0] is None or tmin < par[0]):
            par[0] = tmin
        if tmax is not None and (par[1] is None or tmax > par[1]):
            par[1] = tmax

    def emitir(self, out):
        if self.colunas is None or not self.cod:
            raise ValueError("CabeÃ§alho INMET incompleto: faltou o cÃ³digo WMO ou a linha das colunas")
        out.write(f"{self.cod}\tH|{self.ano}|{self.nome}|{self.uf}|{self.lat}|{self.lon}\n")
        for (ano, mes), par in sorted(self.meses.items()):
            tmin, tmax = ("" if v is None else str(v) for v in par)
            out.write(f"{self.cod}\tM|{ano}-{mes:02d}|{tmin}|{tmax}\n")


def ler_estacoes(entrada):
    atual = None
    for raw in entrada:
        try:
            linha = raw.decode("utf-8")
        except UnicodeDecodeError:
            linha = raw.decode("latin-1")
        linha = linha.lstrip("\ufeff").rstrip("\r\n")
        if not linha.strip():
            continue
        campos = next(csv.reader([linha], delimiter=";")) if '"' in linha else linha.split(";")
        if campos[0].strip().upper().startswith("REGI"):
            if atual is not None:
                yield atual
            atual = EstacaoAno()
        elif atual is None:
            raise ValueError("CSV sem o cabeÃ§alho inicial REGIAO (verifique tambÃ©m o split de entrada)")
        elif atual.colunas is not None:
            atual.ler_linha(campos)
        elif campos[0].strip().endswith(":"):
            if len(campos) > 1:
                atual.ler_meta(normaliza(campos[0]).rstrip(":").strip(), campos[1])
        else:
            atual.ler_colunas(campos)
    if atual is not None:
        yield atual


def mapear(entrada, saida):
    for estacao in ler_estacoes(entrada):
        estacao.emitir(saida)


if __name__ == "__main__":
    if sys.argv[1:]:
        for caminho in sys.argv[1:]:
            with open(caminho, "rb") as entrada:
                mapear(entrada, sys.stdout)
    else:
        mapear(sys.stdin.buffer, sys.stdout)
