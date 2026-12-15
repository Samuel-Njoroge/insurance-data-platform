"""Daily loads. Both start switched off; turn them on in the UI."""

import dagster as dg

from coverflow.partitions import TIMEZONE, monthly_updates, partition_range_tags

EVERY_MORNING = "0 6 * * *"

daily_reference_load = dg.ScheduleDefinition(
    name="daily_reference_load", job_name="ingest_reference", cron_schedule=EVERY_MORNING, execution_timezone=TIMEZONE
)


@dg.schedule(job_name="ingest_transactions", cron_schedule=EVERY_MORNING, execution_timezone=TIMEZONE)
def daily_transactions_load(context: dg.ScheduleEvaluationContext):
    """Load this month and last month, so changes made late on the last day aren't missed."""
    months = monthly_updates.get_partition_keys(current_time=context.scheduled_execution_time)[-2:]
    return dg.RunRequest(tags=partition_range_tags(months[0], months[-1]))
