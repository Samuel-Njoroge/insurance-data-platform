#!/usr/bin/env bash
# Start Grafana at http://localhost:3001 with the Pipeline health dashboard and alerts.
# The first run creates grafana/.env with the admin password. To get alerts in Slack,
# set GRAFANA_SLACK_WEBHOOK_URL there and run this script again.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$here"

if [ ! -f .env ]; then
  umask 077
  cat > .env <<EOF
GRAFANA_ADMIN_PASSWORD=$(python3 -c 'import secrets; print(secrets.token_urlsafe(12))')
# Slack incoming webhook for alerts. Leave empty to see alerts only in Grafana.
GRAFANA_SLACK_WEBHOOK_URL=
EOF
  umask 022
fi
set -a && source .env && set +a

# Grafana needs the file before Dagster's first update. Dagster adds to it from then on.
mkdir -p data
python3 -c "import sqlite3, sys; sqlite3.connect(sys.argv[1]).executescript(open(sys.argv[2]).read())" \
  data/monitoring.db schema.sql

# Send alerts to Slack only when a webhook is set. Grafana reads this file when it starts.
contact_points=provisioning/alerting/contact-points.yaml
before="$(cat "$contact_points" 2>/dev/null || true)"
if [ -n "${GRAFANA_SLACK_WEBHOOK_URL:-}" ]; then
  cat > "$contact_points" <<EOF
apiVersion: 1
contactPoints:
  - orgId: 1
    name: Slack
    receivers:
      - uid: slack
        type: slack
        settings:
          url: ${GRAFANA_SLACK_WEBHOOK_URL}
          title: '{{ template "default.title" . }}'
          text: '{{ range .Alerts }}{{ .Annotations.summary }}{{ "\n" }}{{ end }}'
policies:
  - orgId: 1
    receiver: Slack
    group_by: [alertname]
    repeat_interval: 4h
EOF
else
  rm -f "$contact_points"
fi

docker compose --env-file .env up -d --wait
if [ "$before" != "$(cat "$contact_points" 2>/dev/null || true)" ]; then
  docker compose --env-file .env restart grafana
fi

echo "Grafana is running at http://localhost:3001 (user: admin, password: GRAFANA_ADMIN_PASSWORD in grafana/.env)"
if [ -z "${GRAFANA_SLACK_WEBHOOK_URL:-}" ]; then
  echo "Alerts show in Grafana only. Set GRAFANA_SLACK_WEBHOOK_URL in grafana/.env to get them in Slack."
fi
