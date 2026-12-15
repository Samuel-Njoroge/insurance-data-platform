#!/usr/bin/env bash
# Start Superset at http://localhost:8088. The first run installs it, creates the
# admin user and imports the dashboards in assets/. Pass a port to use another one.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
port="${1:-8088}"

if [ ! -x .venv/bin/superset ]; then
  echo "Installing Superset. This can take several minutes."
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
fi

if [ ! -f .env ]; then
  umask 077
  cat > .env <<EOF
SUPERSET_SECRET_KEY=$(.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(42))')
SUPERSET_ADMIN_PASSWORD=$(.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(12))')
EOF
  umask 022
fi
set -a && source .env && set +a

export SUPERSET_CONFIG_PATH="$PWD/superset_config.py" FLASK_APP="superset.app:create_app()"
superset=.venv/bin/superset
mkdir -p data

if [ ! -f data/.ready ]; then
  echo "Setting up Superset for the first time."
  $superset db upgrade
  $superset fab create-admin --username admin --firstname Admin --lastname User \
    --email admin@localhost --password "$SUPERSET_ADMIN_PASSWORD"
  $superset init
  $superset import-directory --overwrite assets
  touch data/.ready
fi

[ -f data/marts.duckdb ] || echo "No data yet: run the publish_marts job in Dagster."
echo "Superset is starting at http://localhost:$port (user: admin, password: in superset/.env)"
exec .venv/bin/gunicorn --bind "127.0.0.1:$port" --workers 1 --worker-class gthread --threads 8 \
  --timeout 120 "superset.app:create_app()"
