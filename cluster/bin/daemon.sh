#!/usr/bin/env bash
set -euo pipefail
command=$1; service=$2
: "${LOCAL_ROOT:?diretÃ³rio local do job nÃ£o definido}"
mkdir -p "$LOCAL_ROOT/hdfs" "$LOCAL_ROOT/yarn/local" "$LOCAL_ROOT/yarn/logs" "$RUN_DIR/logs" "$RUN_DIR/pids"
chmod 700 "$LOCAL_ROOT" "$LOCAL_ROOT/yarn/local" "$LOCAL_ROOT/yarn/logs"
exec singularity exec --cleanenv --bind "$RUN_DIR/conf:/etc/hadoop-runtime:ro" --bind "$RUN_DIR:/hadoop-shared" --bind "$LOCAL_ROOT:/hadoop-local" "$IMAGE" "/opt/hadoop/bin/$command" "$service"
