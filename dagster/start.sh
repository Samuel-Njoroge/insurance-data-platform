#!/usr/bin/env bash
# Start Dagster with the repository's virtual environment and settings.
# Extra arguments go to `dg dev`, for example: dagster/start.sh --port 3001
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export DAGSTER_HOME="$root/dagster/coverflow/deployment"
export PATH="$root/venv/bin:$PATH" VIRTUAL_ENV="$root/venv"
cd "$root/dagster/coverflow"
exec dg dev "$@"
