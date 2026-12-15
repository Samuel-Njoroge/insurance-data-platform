import dagster as dg

TIMEZONE = "Africa/Nairobi"

# One partition per month of updated_at. Rows updated before the start date are never
# loaded, which the rows_match_source_file check would report. end_offset=1 adds the
# current month, so changes don't wait for the month to finish.
monthly_updates = dg.MonthlyPartitionsDefinition(start_date="2023-08-01", timezone=TIMEZONE, end_offset=1)


def partition_range_tags(start: str, end: str) -> dict[str, str]:
    """Run tags that select every partition from start to end in a single run."""
    return {"dagster/asset_partition_range_start": start, "dagster/asset_partition_range_end": end}
