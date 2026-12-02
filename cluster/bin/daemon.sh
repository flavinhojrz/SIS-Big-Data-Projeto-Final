#!/usr/bin/env bash
set -euo pipefail
command=$1; service=$2
# LOCAL_ROOT="${SLURM_TMPDIR:-/tmp/${USER}/hadoop-${SLURM_JOB_ID}}"
LOCAL_ROOT=/scratch/local/${USER}
echo "------------------------------"
echo "LOCAL_ROOT=$LOCAL_ROOT"
echo "------------------------------"
# if [ ! -f $LOCAL_ROOT/${SLURM_JOB_ID} ]; then
#     sleep 5
#     if [ ! -f $LOCAL_ROOT/${SLURM_JOB_ID} ]; then
#         rm -rf $LOCAL_ROOT
#     fi
# fi
# rm -rf $LOCAL_ROOT
mkdir -p "$LOCAL_ROOT/hdfs" "$LOCAL_ROOT/yarn/local" "$LOCAL_ROOT/yarn/logs" "$RUN_DIR/logs" "$RUN_DIR/pids"
# touch $LOCAL_ROOT/${SLURM_JOB_ID}
ls $LOCAL_ROOT
chmod 700 "$LOCAL_ROOT" "$LOCAL_ROOT/yarn/local" "$LOCAL_ROOT/yarn/logs"
exec singularity exec --cleanenv --bind "$RUN_DIR/conf:/etc/hadoop-runtime:ro" --bind "$RUN_DIR:/hadoop-shared" --bind "$LOCAL_ROOT:/hadoop-local" "$IMAGE" "/opt/hadoop/bin/$command" "$service"
