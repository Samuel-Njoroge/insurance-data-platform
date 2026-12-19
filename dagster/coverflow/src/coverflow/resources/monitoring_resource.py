import sqlite3
from pathlib import Path

import dagster as dg

from coverflow.project import MONITORING_DB, MONITORING_SCHEMA


class MonitoringStore(dg.ConfigurableResource):
    """The SQLite file of run, check and load history that Grafana reads.

    SQLite lets Grafana read the file while Dagster writes to it.
    """

    path: str

    def connect(self) -> sqlite3.Connection:
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        # Grafana may be reading; wait for its lock instead of failing.
        connection = sqlite3.connect(self.path, timeout=30)
        connection.executescript(MONITORING_SCHEMA.read_text())
        return connection


monitoring_store = MonitoringStore(path=str(MONITORING_DB))
