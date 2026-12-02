#!/usr/bin/env python3
import sys
import unicodedata

ANO_INI = 2000
ANO_FIM = 2026


def normaliza(txt):
    nfkd = unicodedata.normalize("NFKD", txt)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).upper().strip()


def parse_temp(txt):
    s = txt.strip()
    if not s:
        return None
    try:
        v = float(s.replace(",", "."))
    except ValueError:
        return None
    if v <= -999.0:  # -9999 = dado ausente nos arquivos antigos
        return None
    return v


class EstacaoAno:
    def __init__(self):
        self.cod = ""
        self.nome = ""
        self.uf = ""
        self.lat = ""
        self.lon = ""
        self.ano = 0
        self.col_data = None
        self.col_max = None
        self.col_min = None
        self.meses = {}  # 'AAAA-MM' -> [tmin, tmax]

    def pronto(self):
        return self.col_max is not None and self.col_min is not None

    def ler_meta(self, chave, valor):
        valor = valor.strip().replace("|", " ").replace("\t", " ")
        if chave.startswith("CODIGO"):
            self.cod = valor
        elif chave.startswith("ESTA"):
            self.nome = valor
        elif chave == "UF:":
            self.uf = valor
        elif chave.startswith("LATITUDE"):
            self.lat = valor.replace(",", ".")
        elif chave.startswith("LONGITUDE"):
            self.lon = valor.replace(",", ".")

    def ler_colunas(self, campos):
        for i, c in enumerate(campos):
            n = normaliza(c)
            if self.col_data is None and n.startswith("DATA"):
                self.col_data = i
            elif "TEMPERATURA" in n and "MAXIMA NA HORA ANT" in n:
                self.col_max = i
            elif "TEMPERATURA" in n and "MINIMA NA HORA ANT" in n:
                self.col_min = i

    def ler_linha(self, campos):
        if len(campos) <= self.col_min or len(campos) <= self.col_max:
            return
        data = campos[self.col_data].strip().replace("/", "-")
        if len(data) < 7:
            return
        ym = data[:7]
        try:
            ano = int(ym[:4])
            mes = int(ym[5:7])
        except ValueError:
            return
        if not (ANO_INI <= ano <= ANO_FIM and 1 <= mes <= 12):
            return

        self.ano = ano
        tmax = parse_temp(campos[self.col_max])
        tmin = parse_temp(campos[self.col_min])
        if tmin is None or tmax is None or tmin > tmax:
            return

        m = self.meses.get(ym)
        if m is None:
            self.meses[ym] = [tmin, tmax]
        else:
            if tmin < m[0]:
                m[0] = tmin
            if tmax > m[1]:
                m[1] = tmax

    def emitir(self, out):
        if not self.cod or not self.pronto():
            return
        out.write(f"{self.cod}\tH|{self.ano}|{self.nome}|{self.uf}|{self.lat}|{self.lon}\n")
        for ym in sorted(self.meses):
            tmin, tmax = self.meses[ym]
            out.write(f"{self.cod}\tM|{ym}|{tmin:.2f}|{tmax:.2f}\n")


def main():
    out = sys.stdout
    atual = None

    for raw in sys.stdin.buffer:
        linha = raw.decode("utf-8", errors="replace").lstrip("\ufeff").rstrip("\r\n")
        if not linha:
            continue
        campos = linha.split(";")
        chave = normaliza(campos[0])

        if chave.startswith("REGI") and chave.endswith(":"):
            if atual is not None:
                atual.emitir(out)
            atual = EstacaoAno()
            continue

        if atual is None:
            continue

        if not atual.pronto():
            if chave.endswith(":") and len(campos) > 1:
                atual.ler_meta(chave, campos[1])
            elif chave.startswith("DATA"):
                atual.ler_colunas(campos)
            continue

        atual.ler_linha(campos)

    if atual is not None:
        atual.emitir(out)


if __name__ == "__main__":
    main()
