from pathlib import Path

import dagster as dg

from coverflow.project import dlt_pipeline


class SourceFilesResource(dg.ConfigurableResource):
    """The folder of CSV extracts from the source systems."""

    directory: str

    @property
    def path(self) -> Path:
        return Path(self.directory)

    def file(self, table: str) -> Path:
        return self.path / f"{table}.csv"


source_files_resource = SourceFilesResource(directory=str(dlt_pipeline.DEFAULT_INPUT_DIR))
