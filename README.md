# Sistemas Big Data - Projeto Final (INMET)

Agrupamento de estacoes meteorologicas do INMET por perfil de temperatura mensal (2000 a 2026) usando MapReduce (Hadoop Streaming).

## Estrutura do projeto

```text
data/
  raw/                  # CSVs brutos do INMET (local: data/raw/INMET/)
  processed/            # saida do pre-processamento (preprocess.txt)
src/
  preprocess/           # Parte 1: mapper e reducer (648 atributos por estacao)
cluster/                # scripts SLURM e Hadoop para rodar no NPAD
scripts/                # execucao local e validacao
reports/                # script de analise e graficos gerados
```

## Parte 1 - Pre-processamento

Com os dados extraidos em `data/raw/INMET/`, rode:

```bash
./scripts/run_preprocess.sh
python3 scripts/validar.py
```

Saida gerada em `data/processed/preprocess.txt`:

```text
CODIGO;NOME;UF;LATITUDE;LONGITUDE<TAB>v1,v2,...,v648
```

### Resumo dos dados (7,4 GB)

- 10.687 arquivos CSV (2000 a 2026)
- 705 estacoes no total -> **626 validas** e **79 descartadas** (sem historico nos 12 meses)
- Arquivo final: `2,4 MB`

![Arquivos por ano](reports/figures/arquivos_por_ano.png)

![Cobertura das estacoes](reports/figures/cobertura_estacoes.png)

![Estacao Natal A304](reports/figures/natal_a304.png)
