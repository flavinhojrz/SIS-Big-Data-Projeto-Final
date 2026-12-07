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
JOB_ROOT=$PWD
IMAGE="${IMAGE:-$JOB_ROOT/hadoop.sif}"
SHARED_BASE="${SHARED_BASE:-$JOB_ROOT/runs}"
RUN_DIR="$SHARED_BASE/$SLURM_JOB_ID"

LOCAL_ROOT="/scratch/local/${USER:?}/inmet-hadoop-${SLURM_JOB_ID:?}"
export JOB_ROOT IMAGE RUN_DIR LOCAL_ROOT
mkdir -p "$RUN_DIR" "$RUN_DIR/logs" "$RUN_DIR/pids" "$RUN_DIR/namenode" "$RUN_DIR/hadoop-tmp"
mapfile -t HOSTS < <(scontrol show hostnames "$SLURM_JOB_NODELIST")
MASTER="${HOSTS[0]}"; export MASTER
if (( ${#HOSTS[@]} < 2 )); then echo 'Need at least two nodes' >&2; exit 1; fi
bash "$JOB_ROOT/bin/make-config.sh"
# Run a separate persistent srun step per daemon, pinned to its host.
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
 # Apagar somente os dados locais deste job, depois que os daemons pararem.
 srun --nodes="${#HOSTS[@]}" --ntasks="${#HOSTS[@]}" --ntasks-per-node=1 \
   rm -rf -- "$LOCAL_ROOT" || echo "Limpeza local pendente: $LOCAL_ROOT" >&2
 exit "$status"
}
trap cleanup EXIT INT TERM
# Format only new HDFS namespace. Never format a reused directory.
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
# Wait for HDFS and YARN readiness (bounded, fail if unavailable).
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

"$CLIENT" /opt/hadoop/bin/hdfs dfs -put -f ../data/raw/INMET "/input/"

"$CLIENT" hdfs fsck /

echo "----------------------------------------------------"

# O mapper precisa das oito linhas de metadados no início de cada CSV.
# TextInputFormat deve entregar cada arquivo inteiro, inclusive em subpastas por ano.
"$CLIENT" /opt/hadoop/bin/hadoop jar /opt/hadoop/share/hadoop/tools/lib/hadoop-streaming-3.4.1.jar \
  -D mapreduce.job.name=INMET_preprocess \
  -D mapreduce.input.fileinputformat.input.dir.recursive=true \
  -D mapreduce.input.fileinputformat.split.minsize=9223372036854775807 \
  -files "../src/preprocess/timeline_mapper.py","../src/preprocess/timeline_reducer.py" \
  -input "/input/INMET" \
  -output "/preprocess" \
  -mapper 'python3 timeline_mapper.py' \
  -reducer 'python3 timeline_reducer.py'

"$CLIENT" /opt/hadoop/bin/hdfs dfs -getmerge "/preprocess" /hadoop-shared/preprocess.txt
cat "$RUN_DIR/preprocess.txt"
echo "Preprocessing results: $RUN_DIR/preprocess.txt"

echo "----------------------------------------------------"

echo "Generating initial centroids..."
K=10
ITERATIONS="$RUN_DIR/iterations"

"$CLIENT" mkdir -p $ITERATIONS/0
"$CLIENT" hdfs dfs -mkdir -p /iterations/0

"$CLIENT" python3 initial_centroids.py $K > $ITERATIONS/0/part-00000
"$CLIENT" hdfs dfs -put -f $ITERATIONS/0/part-00000 /iterations/0/part-00000

echo "----------------------------------------------------"

for i in $(seq 1 20);
do
    "$CLIENT" hadoop jar /opt/hadoop/share/hadoop/tools/lib/hadoop-streaming-3.4.1.jar \
        -D mapreduce.job.reduces=1 \
        -D mapreduce.map.memory.mb=1024 \
        -D mapreduce.reduce.memory.mb=1024 \
        -files "examples/INMET/kmeans_mapper.py","examples/INMET/kmeans_reducer.py" \
        -mapper "python3 kmeans_mapper.py $(expr $i - 1)" \
        -reducer "python3 kmeans_reducer.py" \
        -input /preprocess \
        -output /iterations/$i

    "$CLIENT" hdfs dfs -get /iterations/$i $ITERATIONS/$i

    if [ $(diff $ITERATIONS/$i/part-00000 $ITERATIONS/$(expr $i - 1)/part-00000 | wc -l) -eq 0 ]; then
        break
    fi
done

"$CLIENT" hdfs dfs -cat /iterations/$i/part-*

