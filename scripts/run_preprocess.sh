#!/usr/bin/env bash
set -euo pipefail

RAIZ=$(cd "$(dirname "$0")/.." && pwd)
DADOS="${1:-$RAIZ/data/raw/INMET}"
SAIDA="${2:-$RAIZ/data/processed/preprocess.txt}"
MAPPER="$RAIZ/src/preprocess/timeline_mapper.py"
REDUCER="$RAIZ/src/preprocess/timeline_reducer.py"

export LC_ALL=C
mkdir -p "$(dirname "$SAIDA")"

find "$DADOS" -maxdepth 1 -type f -iname '*.csv' -print0 | sort -z |
  xargs -0 -n 200 -P "$(nproc)" sh -c 'cat "$@" | python3 "$0"' "$MAPPER" |
  sort -t $'\t' -k1,1 |
  python3 "$REDUCER" > "$SAIDA"

echo "Concluido: $(wc -l < "$SAIDA") estacoes salvas em $SAIDA"
