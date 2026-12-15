#!/usr/bin/env bash
# Save the dashboards, with their charts and datasets, to assets/ so they can be committed.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
[ -f data/.ready ] || { echo "Run superset/start.sh first."; exit 1; }
set -a && source .env && set +a
export SUPERSET_CONFIG_PATH="$PWD/superset_config.py" FLASK_APP="superset.app:create_app()"

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
.venv/bin/superset export-dashboards --dashboard-file "$tmp/export.zip"
.venv/bin/python -m zipfile -e "$tmp/export.zip" "$tmp"
export_dir="$(echo "$tmp"/dashboard_export_*)"
[ -f "$export_dir/metadata.yaml" ] || { echo "Nothing was exported, so assets/ is unchanged."; exit 1; }

rm -rf assets
mv "$export_dir" assets
echo "Saved to superset/assets. Review the changes with git diff, then commit them."
