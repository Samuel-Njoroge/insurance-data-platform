"""Check that Grafana loaded the monitoring setup and that every query in it runs.

Checks the data source, the Pipeline health dashboard and the alert rules, then runs
each panel's and each rule's SQL against monitoring.db. Uses only the standard library.

    python3 grafana/check.py [http://localhost:3001]

The admin password comes from GRAFANA_ADMIN_PASSWORD, or else from grafana/.env.
"""

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPECTED_RULES = {"job-failed", "check-failing", "run-stuck", "monitoring-stopped", "raw-data-stale"}


def password() -> str:
    if os.environ.get("GRAFANA_ADMIN_PASSWORD"):
        return os.environ["GRAFANA_ADMIN_PASSWORD"]
    for line in (HERE / ".env").read_text().splitlines():
        if line.startswith("GRAFANA_ADMIN_PASSWORD="):
            return line.split("=", 1)[1]
    raise SystemExit("No GRAFANA_ADMIN_PASSWORD in the environment or grafana/.env")


class Grafana:
    def __init__(self, url: str):
        self.url = url.rstrip("/")
        token = base64.b64encode(f"admin:{password()}".encode()).decode()
        self.headers = {"Authorization": f"Basic {token}", "Content-Type": "application/json"}

    def call(self, path: str, body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.url + path, data=data, headers=self.headers)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            return {"http_error": error.code, "body": error.read().decode()[:500]}

    def query(self, model: dict):
        query = {key: value for key, value in model.items() if key != "datasource"}
        query.update(refId="A", datasource={"uid": "monitoring"})
        result = self.call("/api/ds/query", {"queries": [query], "from": "now-30d", "to": "now"})
        if "http_error" in result:
            return result["body"]
        return result.get("results", {}).get("A", {}).get("error")


def main() -> int:
    grafana = Grafana(sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3001")
    for _ in range(60):
        try:
            if grafana.call("/api/health").get("database") == "ok":
                break
        except OSError:
            pass
        time.sleep(2)
    else:
        print("FAIL Grafana didn't become healthy")
        return 1

    problems = []
    health = grafana.call("/api/datasources/uid/monitoring/health")
    if health.get("status") != "OK":
        problems.append(f"data source: {health}")

    dashboard = grafana.call("/api/dashboards/uid/pipeline-health")
    panels = dashboard.get("dashboard", {}).get("panels", [])
    if not panels:
        problems.append(f"dashboard pipeline-health not loaded: {dashboard}")
    for panel in panels:
        error = grafana.query(panel["targets"][0])
        if error:
            problems.append(f"panel '{panel['title']}': {error}")

    rules = grafana.call("/api/v1/provisioning/alert-rules")
    found = {rule["uid"] for rule in rules} if isinstance(rules, list) else set()
    if found != EXPECTED_RULES:
        problems.append(f"alert rules: expected {sorted(EXPECTED_RULES)}, found {sorted(found)}")
    for rule in rules if isinstance(rules, list) else []:
        error = grafana.query(rule["data"][0]["model"])
        if error:
            problems.append(f"alert rule '{rule['title']}': {error}")

    print(f"Data source {health.get('status')}, {len(panels)} panels, {len(found)} alert rules checked")
    for problem in problems:
        print(f"FAIL {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
