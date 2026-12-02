#!/usr/bin/env bash
set -euo pipefail
exec singularity exec --cleanenv --bind "$RUN_DIR/conf:/etc/hadoop-runtime:ro" --bind "$RUN_DIR:/hadoop-shared" --bind "$JOB_ROOT:/project:ro" "$IMAGE" "$@"
