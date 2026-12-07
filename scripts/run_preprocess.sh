#!/usr/bin/env bash
set -euo pipefail

RAIZ=$(cd "$(dirname "$0")/.." && pwd)
DADOS="${1:-$RAIZ/data/raw/INMET}"
SAIDA="${2:-$RAIZ/data/processed/preprocess.txt}"
MAPPER="$RAIZ/src/preprocess/timeline_mapper.py"
REDUCER="$RAIZ/src/preprocess/timeline_reducer.py"

export LC_ALL=C PYTHONIOENCODING=utf-8
mkdir -p -- "$(dirname "$SAIDA")"
TEMP=$(mktemp -d -- "$(dirname "$SAIDA")/.preprocess.XXXXXXXX")
trap 'rm -rf -- "$TEMP"' EXIT

find "$DADOS" -type f -iname '*.csv' -print0 > "$TEMP/entradas"
if [[ ! -s "$TEMP/entradas" ]]; then
    echo "Nenhum CSV encontrado em $DADOS" >&2
    exit 1
fi

# Cada processo escreve sua própria saída. Registros de mappers paralelos
# não podem se misturar antes da ordenação por código da estação.
xargs -0 -r -n 200 -P "$(nproc)" bash -c '
    set -eu
    parte=$(mktemp -- "$1/mapper.XXXXXXXX")
    mapper=$2
    shift 2
    exec python3 "$mapper" "$@" > "$parte"
' _ "$TEMP" "$MAPPER" < "$TEMP/entradas"

sort -t $'\t' -k1,1 -- "$TEMP"/mapper.* |
    python3 "$REDUCER" > "$TEMP/preprocess.txt"
mv -fT -- "$TEMP/preprocess.txt" "$SAIDA"
echo "Concluído: $(wc -l < "$SAIDA") estações salvas em $SAIDA"
