#!/usr/bin/env bash
# Start, stop and check the local services: Dagster, Superset, Grafana and, when the
# source files are in RustFS, the storage service.
#
#   tools/platform.sh up [--storage]   start everything; --storage also moves the
#                                      source files to RustFS (see storage/README.md)
#   tools/platform.sh down             stop everything; data is kept
#   tools/platform.sh status           show what is running, where, and its memory
#   tools/platform.sh logs [service]   follow the logs: dagster or superset
#
# Each service keeps its own start script, so it can still be run on its own.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
run_dir="$root/.run"
services=(dagster superset)

port_of() {
  case "$1" in
    dagster) echo 3000 ;;
    superset) echo 8088 ;;
  esac
}

url_of() {
  case "$1" in
    dagster) echo "http://localhost:3000" ;;
    superset) echo "http://localhost:8088" ;;
  esac
}

health_of() {
  case "$1" in
    dagster) echo "http://127.0.0.1:3000/server_info" ;;
    superset) echo "http://127.0.0.1:8088/health" ;;
  esac
}

# How long to wait for a service. Superset's first start installs it, which takes minutes.
wait_seconds() {
  if [ "$1" = superset ] && [ ! -x "$root/superset/.venv/bin/superset" ]; then echo 900; else echo 180; fi
}

pid_of() {
  local file="$run_dir/$1.pid"
  [ -f "$file" ] && kill -0 "$(cat "$file")" 2>/dev/null && cat "$file"
}

port_in_use() {
  (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null
}

# RustFS runs when asked to, or when .env already points the source files at it.
storage_wanted() {
  [ "${1:-}" = "--storage" ] || grep -qE '^AWS_ENDPOINT_URL=https?://(127\.0\.0\.1|localhost):9000' "$root/.env" 2>/dev/null
}

storage_compose() {
  docker compose --env-file "$root/.env" -f "$root/storage/compose.yaml" "$@"
}

grafana_compose() {
  docker compose --env-file "$root/grafana/.env" -f "$root/grafana/compose.yaml" "$@"
}

grafana_running() {
  [ -f "$root/grafana/.env" ] && command -v docker >/dev/null &&
    [ -n "$(grafana_compose ps --status running -q 2>/dev/null)" ]
}

container_memory() {
  docker stats --no-stream --format '{{.MemUsage}}' "$1" 2>/dev/null |
    awk '{ value = $1 + 0; if ($1 ~ /GiB/) value *= 1024; else if ($1 ~ /KiB/) value /= 1024; printf "%d MB", value }'
}

storage_running() {
  [ -f "$root/.env" ] && command -v docker >/dev/null &&
    [ -n "$(storage_compose ps --status running -q 2>/dev/null)" ]
}

start_service() {
  local name="$1" port pid
  port="$(port_of "$name")"
  if pid="$(pid_of "$name")"; then
    echo "$name is already running at $(url_of "$name")"
    return
  fi
  if port_in_use "$port"; then
    echo "$name: port $port is used by a program this script didn't start. Stop it first." >&2
    return 1
  fi
  mkdir -p "$run_dir/logs"
  # setsid gives the service its own process group, so `down` stops all of its processes.
  setsid "$root/$name/start.sh" >"$run_dir/logs/$name.log" 2>&1 < /dev/null &
  echo $! >"$run_dir/$name.pid"
  echo "Starting $name. Log: .run/logs/$name.log"
}

wait_for() {
  local name="$1" waited=0 limit
  limit="$(wait_seconds "$name")"
  until curl -sf -o /dev/null "$(health_of "$name")"; do
    if ! pid_of "$name" >/dev/null; then
      echo "$name stopped while starting. The end of its log:" >&2
      tail -n 20 "$run_dir/logs/$name.log" >&2
      return 1
    fi
    if [ "$waited" -ge "$limit" ]; then
      echo "$name is still starting. Follow it with: tools/platform.sh logs $name"
      return
    fi
    sleep 2
    waited=$((waited + 2))
  done
  echo "$name is ready at $(url_of "$name")"
}

stop_service() {
  local name="$1" pid
  if ! pid="$(pid_of "$name")"; then
    rm -f "$run_dir/$name.pid"
    echo "$name is not running"
    return
  fi
  # Ctrl-C first: dg dev shuts its child processes down cleanly on it.
  kill -INT -- "-$pid" 2>/dev/null || true
  for _ in $(seq 20); do
    kill -0 -- "-$pid" 2>/dev/null || break
    sleep 0.5
  done
  kill -TERM -- "-$pid" 2>/dev/null || true
  for _ in $(seq 20); do
    kill -0 -- "-$pid" 2>/dev/null || break
    sleep 0.5
  done
  kill -KILL -- "-$pid" 2>/dev/null || true
  rm -f "$run_dir/$name.pid"
  echo "Stopped $name"
}

memory_of() {
  # Resident memory of every process in the service's group, in MB.
  ps -eo pgid=,rss= | awk -v group="$1" '$1 == group { total += $2 } END { printf "%d MB", total / 1024 }'
}

up() {
  local failed=0
  if storage_wanted "${1:-}"; then
    "$root/storage/start.sh"
  fi
  if command -v docker >/dev/null; then
    "$root/grafana/start.sh" || failed=1
  else
    echo "Docker isn't installed, so Grafana won't start. Dagster and Superset still do."
  fi
  for name in "${services[@]}"; do
    start_service "$name" || failed=1
  done
  for name in "${services[@]}"; do
    if pid_of "$name" >/dev/null; then
      wait_for "$name" || failed=1
    fi
  done
  if [ -f "$root/superset/.env" ]; then
    echo "Superset user: admin. Password: SUPERSET_ADMIN_PASSWORD in superset/.env"
  fi
  return "$failed"
}

down() {
  for name in "${services[@]}"; do
    stop_service "$name"
  done
  if grafana_running; then
    grafana_compose stop
    echo "Stopped Grafana. Its history is kept."
  fi
  if storage_running; then
    storage_compose stop
    echo "Stopped RustFS. Its files are kept."
  fi
}

status() {
  local pid
  printf '%-10s %-9s %-24s %s\n' SERVICE STATE ADDRESS MEMORY
  for name in "${services[@]}"; do
    if pid="$(pid_of "$name")"; then
      printf '%-10s %-9s %-24s %s\n' "$name" running "$(url_of "$name")" "$(memory_of "$pid")"
    else
      printf '%-10s %-9s\n' "$name" stopped
    fi
  done
  if grafana_running; then
    printf '%-10s %-9s %-24s %s\n' grafana running "http://localhost:3001" \
      "$(container_memory coverhouse-monitoring-grafana-1)"
  else
    printf '%-10s %-9s\n' grafana stopped
  fi
  if storage_running; then
    printf '%-10s %-9s %-24s %s\n' rustfs running "http://127.0.0.1:9000" \
      "$(container_memory coverhouse-storage-rustfs-1)"
  elif storage_wanted; then
    printf '%-10s %-9s\n' rustfs stopped
  fi
}

logs() {
  local name="${1:-}"
  if [ -n "$name" ]; then
    if [ ! -f "$run_dir/logs/$name.log" ]; then
      echo "No log for $name. Services: ${services[*]}" >&2
      return 1
    fi
    tail -n 50 -f "$run_dir/logs/$name.log"
  else
    tail -n 20 -f "$run_dir"/logs/*.log
  fi
}

case "${1:-}" in
  up) up "${2:-}" ;;
  down) down ;;
  status) status ;;
  logs) logs "${2:-}" ;;
  *)
    sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'
    exit 1
    ;;
esac
