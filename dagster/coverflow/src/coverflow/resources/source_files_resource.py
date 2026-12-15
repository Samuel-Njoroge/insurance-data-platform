import dagster as dg

from coverflow.project import dlt_pipeline


class SourceFilesResource(dg.ConfigurableResource):
    """The folder or bucket of CSV extracts from the source systems.

    A local path, or a URL such as s3://coverhouse/raw. See dlt/pipeline.py for the settings.
    """

    location: str

    @property
    def files(self) -> "dlt_pipeline.SourceFiles":
        return dlt_pipeline.SourceFiles(self.location)


source_files_resource = SourceFilesResource(location=dlt_pipeline.default_source_files())
