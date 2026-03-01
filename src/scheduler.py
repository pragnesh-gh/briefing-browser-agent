import logging
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger(__name__)


def start_scheduler(run_fn, time_str: str = "07:00", timezone: str = "Asia/Kolkata"):
    hour, minute = map(int, time_str.split(":"))

    scheduler = BlockingScheduler(timezone=timezone)
    scheduler.add_job(
        run_fn,
        CronTrigger(hour=hour, minute=minute, timezone=timezone),
        id="daily_briefing",
        name="Daily Briefing",
    )

    next_run = scheduler.get_jobs()[0].next_run_time
    logger.info(f"Scheduler ready. Next run: {next_run} ({timezone})")
    print(f"\nScheduler started — next run at {next_run}")
    print("Press Ctrl+C to stop.\n")

    try:
        scheduler.start()
    except KeyboardInterrupt:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped by user.")
        print("\nScheduler stopped.")
