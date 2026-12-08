#!/usr/bin/env bash
set -euo pipefail

K=${1:-8}
MAX_ITER=${2:-20}
SEED=${3:-42}

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCAL_DIR="$ROOT_DIR/local"
ITERATIONS="$LOCAL_DIR/iterations"
INPUT_FILE="$ROOT_DIR/data/processed/preprocess.txt"

rm -rf "$ITERATIONS"
mkdir -p "$ITERATIONS/0"

if [[ ! -s "$INPUT_FILE" ]]; then
    if compgen -G "$ROOT_DIR/data/raw/INMET/*.CSV" > /dev/null || compgen -G "$ROOT_DIR/data/raw/INMET/*/*.CSV" > /dev/null; then
        echo "[INFO] Gerando data/processed/preprocess.txt a partir de data/raw/INMET..."
        bash "$ROOT_DIR/scripts/run_preprocess.sh" "$ROOT_DIR/data/raw/INMET" "$INPUT_FILE"
    else
        echo "[INFO] Usando tests/amostra para gerar base de teste local..."
        INPUT_FILE="$LOCAL_DIR/preprocess_amostra.txt"
        bash "$ROOT_DIR/scripts/run_preprocess.sh" "$ROOT_DIR/tests/amostra" "$INPUT_FILE"
        TOTAL_ESTACOES=$(grep -c '[^[:space:]]' "$INPUT_FILE")
        if (( K > TOTAL_ESTACOES )); then
            echo "[AVISO] Ajustando K=$K para K=$TOTAL_ESTACOES (total de estaÃ§Ãµes na amostra)."
            K=$TOTAL_ESTACOES
        fi
    fi
fi

echo "[INFO] Gerando centroides iniciais (K=$K, seed=$SEED)..."
python3 "$ROOT_DIR/cluster/initial_centroids.py" "$K" "$INPUT_FILE" "$SEED" > "$ITERATIONS/0/part-00000"

for i in $(seq 1 "$MAX_ITER"); do
    PREV=$((i - 1))
    mkdir -p "$ITERATIONS/$i"

    CENTROIDS_FILE="$ITERATIONS/$PREV/part-00000" \
        python3 "$ROOT_DIR/src/kmeans/mapper.py" < "$INPUT_FILE" \
        | LC_ALL=C sort -t$'\t' -k1,1 \
        | python3 "$ROOT_DIR/src/kmeans/reducer.py" > "$ITERATIONS/$i/part-00000"

    echo "[ITER $i] ConcluÃ­da."

    if diff -q "$ITERATIONS/$i/part-00000" "$ITERATIONS/$PREV/part-00000" > /dev/null; then
        echo "[CONVERGÃŠNCIA] Estabilizou na iteraÃ§Ã£o $i."
        break
    fi
done

echo "SaÃ­da salva em: $ITERATIONS"