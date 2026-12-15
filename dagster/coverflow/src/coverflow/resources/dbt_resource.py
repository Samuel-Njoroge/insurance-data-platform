import sys
from pathlib import Path

from dagster_dbt import DbtCliResource, DbtProject

from coverflow.project import DBT_PROJECT_DIR

dbt_project = DbtProject(project_dir=DBT_PROJECT_DIR)
# Rebuilds the manifest when running `dagster dev`, so model changes show up on reload.
dbt_project.prepare_if_dev()
if not dbt_project.manifest_path.exists():
    dbt_project.preparer.prepare(dbt_project)

# Use the dbt installed next to this Python, not another version found on PATH.
dbt_resource = DbtCliResource(
    project_dir=dbt_project,
    dbt_executable=str(Path(sys.executable).parent / "dbt"),
)
