#!/usr/bin/env bash
#SBATCH --job-name=hadoop-sif
#SBATCH --nodes=30
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=12G
#SBATCH --time=20:00:00
#SBATCH --output=hadoop.out
#SBATCH --error=hadoop.err
#SBATCH --partition=intel-128
#SBATCH --exclude=r1i0n2,r1i0n5,r1i1n0

module load singularity

set -Eeuo pipefail

if [[ -d "$PWD/bin" && -f "$PWD/INMET_kmeans.sh" ]]; then
    JOB_ROOT="$PWD"
elif [[ -d "$PWD/cluster/bin" ]]; then
    JOB_ROOT="$PWD/cluster"
else
    echo "Execute sbatch a partir da raiz do projeto ou da pasta cluster/." >&2
    exit 1
fi
PROJECT_ROOT="$(cd "$JOB_ROOT/.." && pwd)"

if [[ -z "${IMAGE:-}" ]]; then
    if [[ -f "$JOB_ROOT/hadoop.sif" ]]; then
        IMAGE="$JOB_ROOT/hadoop.sif"
    elif [[ -f "$PROJECT_ROOT/hadoop.sif" ]]; then
        IMAGE="$PROJECT_ROOT/hadoop.sif"
    else
        IMAGE="$HOME/hadoop.sif"
    fi
fi

SHARED_BASE="${SHARED_BASE:-$JOB_ROOT/runs}"
RUN_DIR="$SHARED_BASE/$SLURM_JOB_ID"
LOCAL_ROOT="/scratch/local/${USER:?}/inmet-hadoop-${SLURM_JOB_ID:?}"
export JOB_ROOT PROJECT_ROOT IMAGE RUN_DIR LOCAL_ROOT

mkdir -p "$RUN_DIR" "$RUN_DIR/logs" "$RUN_DIR/pids" "$RUN_DIR/namenode" "$RUN_DIR/hadoop-tmp"
mapfile -t HOSTS < <(scontrol show hostnames "$SLURM_JOB_NODELIST")
MASTER="${HOSTS[0]}"; export MASTER
if (( ${#HOSTS[@]} < 2 )); then echo 'Need at least two nodes' >&2; exit 1; fi

bash "$JOB_ROOT/bin/make-config.sh"

pids=()
start() {
    local host=$1 cmd=$2 service=$3
    srun --overlap --nodes=1 --ntasks=1 --nodelist="$host" --cpus-per-task=1 \
        "$JOB_ROOT/bin/daemon.sh" "$cmd" "$service" >"$RUN_DIR/logs/${host}-${service}.log" 2>&1 &
    pids+=("$!")
}

cleanup() {
    local status=$?
    trap - EXIT INT TERM
    echo "Cleaning up SLURM job $SLURM_JOB_ID (status $status)"
    for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
    wait 2>/dev/null || true
    srun --nodes="${#HOSTS[@]}" --ntasks="${#HOSTS[@]}" --ntasks-per-node=1 \
        rm -rf -- "$LOCAL_ROOT" || echo "Limpeza local pendente: $LOCAL_ROOT" >&2
    exit "$status"
}
trap cleanup EXIT INT TERM

if [[ ! -f "$RUN_DIR/namenode/current/VERSION" ]]; then
    "$JOB_ROOT/bin/client.sh" /opt/hadoop/bin/hdfs namenode -format -nonInteractive -force >"$RUN_DIR/logs/format.log" 2>&1
fi

start "$MASTER" hdfs namenode
start "$MASTER" yarn resourcemanager
start "$MASTER" mapred historyserver
for host in "${HOSTS[@]:1}"; do
    start "$host" hdfs datanode
    start "$host" yarn nodemanager
done

ready=0
for i in $(seq 1 90); do
    if "$JOB_ROOT/bin/client.sh" /opt/hadoop/bin/hdfs dfsadmin -report 2>/dev/null | grep -Eq 'Live datanodes \([1-9]' && \
       "$JOB_ROOT/bin/client.sh" /opt/hadoop/bin/yarn node -list 2>/dev/null | grep -Eq 'Total Nodes:[[:space:]]*[1-9]'; then
        ready=1; break
    fi
    sleep 3
done
if (( ! ready )); then echo "HDFS/YARN not ready; inspect $RUN_DIR/logs" >&2; exit 1; fi

CLIENT="$JOB_ROOT/bin/client.sh"
"$CLIENT" /opt/hadoop/bin/hdfs dfs -mkdir -p /input
"$CLIENT" /opt/hadoop/bin/hdfs dfs -put -f "$PROJECT_ROOT/data/raw/INMET" "/input/"
"$CLIENT" /opt/hadoop/bin/hdfs fsck /

echo "----------------------------------------------------"

"$CLIENT" /opt/hadoop/bin/hadoop jar /opt/hadoop/share/hadoop/tools/lib/hadoop-streaming-3.4.1.jar \
    -D mapreduce.job.name=INMET_preprocess \
    -D mapreduce.input.fileinputformat.input.dir.recursive=true \
    -D mapreduce.input.fileinputformat.split.minsize=9223372036854775807 \
    -files "$PROJECT_ROOT/src/preprocess/timeline_mapper.py,$PROJECT_ROOT/src/preprocess/timeline_reducer.py" \
    -input "/input/INMET" \
    -output "/preprocess" \
    -mapper 'python3 timeline_mapper.py' \
    -reducer 'python3 timeline_reducer.py'

"$CLIENT" /opt/hadoop/bin/hdfs dfs -getmerge "/preprocess" /hadoop-shared/preprocess.txt
echo "Preprocessing results: $RUN_DIR/preprocess.txt ($(wc -l < "$RUN_DIR/preprocess.txt") estacoes)"

echo "----------------------------------------------------"

K=8
SEED=42
MAX_ITER=20
ITERATIONS="$RUN_DIR/iterations"

mkdir -p "$ITERATIONS/0"
"$CLIENT" /opt/hadoop/bin/hdfs dfs -mkdir -p /iterations/0

python3 "$JOB_ROOT/initial_centroids.py" "$K" "$RUN_DIR/preprocess.txt" "$SEED" > "$ITERATIONS/0/part-00000"
"$CLIENT" /opt/hadoop/bin/hdfs dfs -put -f "$ITERATIONS/0/part-00000" /iterations/0/part-00000

echo "----------------------------------------------------"

for i in $(seq 1 "$MAX_ITER"); do
    PREV=$((i - 1))
    "$CLIENT" /opt/hadoop/bin/hadoop jar /opt/hadoop/share/hadoop/tools/lib/hadoop-streaming-3.4.1.jar \
        -D mapreduce.job.name="INMET_kmeans_iter_${i}" \
        -D mapreduce.job.reduces=1 \
        -D mapreduce.map.memory.mb=1024 \
        -D mapreduce.reduce.memory.mb=1024 \
        -files "$PROJECT_ROOT/src/kmeans/mapper.py,$PROJECT_ROOT/src/kmeans/reducer.py,$ITERATIONS/$PREV/part-00000#centroids.txt" \
        -cmdenv CENTROIDS_FILE=centroids.txt \
        -mapper "python3 mapper.py" \
        -reducer "python3 reducer.py" \
        -input /preprocess \
        -output "/iterations/$i"

    "$CLIENT" /opt/hadoop/bin/hdfs dfs -get "/iterations/$i" "/hadoop-shared/iterations/$i"

    if diff -q "$ITERATIONS/$i/part-00000" "$ITERATIONS/$PREV/part-00000" > /dev/null; then
        echo "Convergiu na iteracao $i"
        break
    fi
done

"$CLIENT" /opt/hadoop/bin/hdfs dfs -cat "/iterations/$i/part-*"

# Copia final para diretÃ³rio estÃ¡vel na raiz do projeto (facilita o scp)
OUT_FINAL="$PROJECT_ROOT/results/$SLURM_JOB_ID"
mkdir -p "$OUT_FINAL"
cp -f "$RUN_DIR/preprocess.txt" "$OUT_FINAL/"
cp -rf "$RUN_DIR/iterations" "$OUT_FINAL/"
ln -sfn "$OUT_FINAL" "$PROJECT_ROOT/results/latest"
echo "Arquivos prontos para download em: $OUT_FINAL"