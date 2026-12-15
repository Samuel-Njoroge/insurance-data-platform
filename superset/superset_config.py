"""Superset settings. start.sh sets the environment variables used here."""

import os
from pathlib import Path

HERE = Path(__file__).resolve().parent

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]

# Users, charts and dashboards are kept here.
SQLALCHEMY_DATABASE_URI = f"sqlite:///{HERE / 'data' / 'superset.db'}"

# Blue and orange stay distinguishable for colour-blind readers.
EXTRA_CATEGORICAL_COLOR_SCHEMES = [
    {
        "id": "coverhouse",
        "label": "Coverhouse",
        "description": "",
        "isDefault": True,
        "colors": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
    }
]
