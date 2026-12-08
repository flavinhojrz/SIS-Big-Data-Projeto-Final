import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
AMOSTRA = RAIZ / "tests" / "amostra"
MAPPER = RAIZ / "src" / "preprocess" / "timeline_mapper.py"
REDUCER = RAIZ / "src" / "preprocess" / "timeline_reducer.py"
EXECUTAR = RAIZ / "scripts" / "run_preprocess.sh"
VALIDAR = RAIZ / "scripts" / "validar.py"


def rodar(*args, entrada=None, check=True):
    return subprocess.run(args, input=entrada, capture_output=True, check=check)


def reduzir(registros):
    ordenados = b"\n".join(sorted(registros.splitlines())) + b"\n"
    return rodar(sys.executable, REDUCER, entrada=ordenados).stdout


def ler_saida(saida):
    estacoes = {}
    for linha in saida.decode("utf-8").splitlines():
        meta, vetor = linha.split("\t")
        cod, *campos = meta.split(";")
        assert cod not in estacoes
        estacoes[cod] = (campos, list(map(float, vetor.split(","))))
    return estacoes


class Preprocessamento(unittest.TestCase):
    def test_mapper_agrega_por_mes_e_preserva_extremos_isolados(self):
        antigo = (AMOSTRA / "T001-2000.csv").read_text(encoding="utf-8")
        registros = rodar(sys.executable, MAPPER, entrada=antigo.encode("latin-1")).stdout.decode()
        self.assertIn("H|2000|ESTAÃ‡ÃƒO ANTIGA|RN|-5.75|-35.20", registros)
        meses = [s.split("|") for s in registros.splitlines() if "\tM|" in s]
        self.assertEqual(len(meses), 12)
        self.assertEqual(meses[0][1:], ["2000-01", "12.0", "32.5"])
        self.assertEqual(meses[1][1:], ["2000-02", "12.0", "27.0"])

    def test_pipe_e_648_valores_em_ordem_cronologica(self):
        entrada = b"".join(p.read_bytes() for p in sorted(AMOSTRA.glob("*.csv")))
        saida = reduzir(rodar(sys.executable, MAPPER, entrada=entrada).stdout)
        estacoes = ler_saida(saida)
        self.assertEqual(list(estacoes), ["T001", "T003"])
        meta, vetor = estacoes["T001"]
        self.assertEqual(meta, ["SÃƒO JOSÃ‰", "RN", "-5.75", "-35.20"])
        self.assertEqual(len(vetor), 648)
        pares = iter(vetor)
        for ano in range(2000, 2027):
            for mes in range(1, 13):
                esperado = (10 + mes, 25 + mes)
                if mes == 1:
                    esperado = {2000: (12, 34), 2002: (16, 38)}.get(ano, (14, 36))
                elif mes == 2:
                    esperado = (12, {2000: 27, 2002: 30}.get(ano, 28.5))
                elif mes == 3:
                    esperado = ({2000: 13, 2002: 0}.get(ano, 6.5), 28)
                elif mes == 12:
                    esperado = {2000: (22, 37), 2026: (14.5, 37.5)}.get(ano, (18.25, 37.25))
                with self.subTest(ano=ano, mes=mes):
                    self.assertEqual((next(pares), next(pares)), esperado)
        ano_tipico = [v for m in range(1, 13) for v in (10 + m, 25 + m)]
        self.assertEqual(estacoes["T003"][1], ano_tipico * 27)

    def test_execucao_local_com_subpastas_bom_crlf_e_arquivos_sem_quebra_final(self):
        arquivos = sorted(AMOSTRA.glob("*.csv"))
        mapeado = rodar(sys.executable, MAPPER, *arquivos).stdout
        with tempfile.TemporaryDirectory() as pasta:
            dados = Path(pasta) / "dados"
            for arquivo in arquivos:
                ano = arquivo.name[5:9]
                subpasta = dados / ano
                subpasta.mkdir(parents=True, exist_ok=True)
                conteudo = arquivo.read_text(encoding="utf-8").rstrip("\n").replace("\n", "\r\n")
                codec = "latin-1" if ano == "2000" else "utf-8-sig"
                (subpasta / arquivo.with_suffix(".CSV").name).write_bytes(conteudo.encode(codec))
            saida = Path(pasta) / "resultado local.txt"
            rodar("bash", EXECUTAR, dados, saida)
            self.assertEqual(saida.read_bytes(), reduzir(mapeado))
            self.assertIn("2 estaÃ§Ãµes", rodar(sys.executable, VALIDAR, saida).stdout.decode())

    def test_falta_de_uma_variavel_no_historico_descarta_estacao(self):
        linhas = ["X\tH|2000|TESTE|RN|-5|-35"]
        linhas += [f"X\tM|2000-{m:02d}|10|20" for m in range(1, 12)]
        linhas.append("X\tM|2000-12|10|")
        self.assertEqual(reduzir("\n".join(linhas).encode()), b"")

    def test_imputacao_incompativel_usa_par_historico_do_mes(self):
        linhas = ["X\tH|2000|TESTE|RN|-5|-35"]
        linhas += [f"X\tM|2000-{m:02d}|10|20" for m in range(1, 13)]
        linhas.append("X\tM|2001-01|25|")
        vetor = ler_saida(reduzir("\n".join(linhas).encode()))["X"][1]
        self.assertEqual(vetor[24:26], [10, 20])

    def test_falha_de_leitura_preserva_a_saida_anterior(self):
        with tempfile.TemporaryDirectory() as pasta:
            dados = Path(pasta)
            saida = dados / "resultado.txt"
            saida.write_bytes(b"anterior\n")
            self.assertNotEqual(rodar("bash", EXECUTAR, dados, saida, check=False).returncode, 0)
            (dados / "invalido.csv").write_text("REGIAO:;NE\nDATA;PRECIPITACAO\n")
            self.assertNotEqual(rodar("bash", EXECUTAR, dados, saida, check=False).returncode, 0)
            self.assertEqual(saida.read_bytes(), b"anterior\n")

    def test_validador_rejeita_vetores_invalidos(self):
        valida = "T001;TESTE;RN;-5;-35\t" + ",".join(["10", "20"] * 324) + "\n"
        casos = [valida + valida, valida.replace("10,20", "10", 1),
                 valida.replace("10,20", "24,20", 1), valida.replace("10,20", "NaN,20", 1),
                 valida.replace("10,20", "10,inf", 1), valida.replace("10,20", "-9999,20", 1)]
        with tempfile.TemporaryDirectory() as pasta:
            saida = Path(pasta) / "resultado.txt"
            for conteudo in casos:
                with self.subTest(inicio=conteudo[:45]):
                    saida.write_text(conteudo, encoding="utf-8")
                    resultado = rodar(sys.executable, "-O", VALIDAR, saida, check=False)
                    self.assertNotEqual(resultado.returncode, 0)
                    self.assertIn(b"linha ", resultado.stderr)


if __name__ == "__main__":
    unittest.main()
