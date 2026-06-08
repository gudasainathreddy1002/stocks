"""
APScheduler setup for ALPHA-30 MACRO GATE.

Schedules automatic data refresh on the last working day of each month at 15:30 IST.
"""

import logging
from datetime import datetime
from typing import Callable, Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
import pytz

from config import IST_TIMEZONE, SCHEDULE_HOUR, SCHEDULE_MINUTE
from utils import format_ist_timestamp, get_ist_now, get_last_working_day_of_month, get_next_scheduled_run

logger = logging.getLogger(__name__)


class MacroScheduler:
    """
    Manages scheduled and manual dashboard refresh jobs.
    """

    def __init__(self, refresh_callback: Callable[[bool], None]) -> None:
        """
        Initialize scheduler with a refresh callback.

        Args:
            refresh_callback: Function called on scheduled run.
                              Signature: callback(is_scheduled: bool) -> None
        """
        self._refresh_callback = refresh_callback
        self._tz = pytz.timezone(IST_TIMEZONE)
        self._scheduler = BackgroundScheduler(timezone=self._tz)
        self._job_id = "alpha30_monthly_run"

    def _scheduled_job(self) -> None:
        """Execute scheduled refresh and email notification."""
        logger.info("Scheduled job triggered at %s", format_ist_timestamp())
        try:
            self._refresh_callback(is_scheduled=True)
            logger.info("Scheduled refresh completed successfully")
        except Exception as exc:
            logger.error("Scheduled refresh failed: %s", exc, exc_info=True)

    def _is_last_working_day(self, dt: datetime) -> bool:
        """
        Check if given datetime falls on the last working day of its month.

        Args:
            dt: Datetime to check (IST).

        Returns:
            True if dt.date equals last working day of the month.
        """
        if dt.tzinfo is None:
            dt = self._tz.localize(dt)
        else:
            dt = dt.astimezone(self._tz)

        last_wd = get_last_working_day_of_month(dt)
        return dt.date() == last_wd.date()

    def _schedule_next_monthly_run(self) -> None:
        """Schedule the next monthly run at last working day 15:30 IST."""
        next_run = get_next_scheduled_run()
        logger.info("Scheduling next run at %s", format_ist_timestamp(next_run))

        try:
            self._scheduler.remove_job(self._job_id)
        except Exception:
            pass

        self._scheduler.add_job(
            self._on_monthly_trigger,
            trigger=DateTrigger(run_date=next_run, timezone=self._tz),
            id=self._job_id,
            replace_existing=True,
            misfire_grace_time=3600,
        )

    def _on_monthly_trigger(self) -> None:
        """Handle monthly trigger and reschedule next run."""
        now = get_ist_now()
        if self._is_last_working_day(now):
            self._scheduled_job()
        else:
            logger.warning(
                "Monthly trigger fired but today (%s) is not last working day; skipping",
                now.date(),
            )
        self._schedule_next_monthly_run()

    def start(self) -> None:
        """Start the background scheduler and register initial job."""
        if self._scheduler.running:
            logger.warning("Scheduler already running")
            return

        self._scheduler.start()
        self._schedule_next_monthly_run()

        # Daily check at 15:30 IST as backup for last working day detection
        self._scheduler.add_job(
            self._daily_check,
            trigger=CronTrigger(
                hour=SCHEDULE_HOUR,
                minute=SCHEDULE_MINUTE,
                timezone=self._tz,
            ),
            id="alpha30_daily_check",
            replace_existing=True,
            misfire_grace_time=300,
        )

        logger.info(
            "Scheduler started — next run: %s",
            format_ist_timestamp(get_next_scheduled_run()),
        )

    def _daily_check(self) -> None:
        """Daily backup check at 15:30 IST on last working day."""
        now = get_ist_now()
        if self._is_last_working_day(now):
            logger.info("Daily check: today is last working day — triggering scheduled run")
            self._scheduled_job()

    def stop(self) -> None:
        """Shut down the scheduler gracefully."""
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)
            logger.info("Scheduler stopped")

    def trigger_manual_refresh(self) -> None:
        """Trigger immediate manual refresh (no email)."""
        logger.info("Manual refresh triggered at %s", format_ist_timestamp())
        try:
            self._refresh_callback(is_scheduled=False)
        except Exception as exc:
            logger.error("Manual refresh failed: %s", exc, exc_info=True)
            raise


def create_scheduler(refresh_callback: Callable[[bool], None]) -> MacroScheduler:
    """
    Factory function to create and return a MacroScheduler instance.

    Args:
        refresh_callback: Callback for refresh operations.

    Returns:
        Configured MacroScheduler.
    """
    return MacroScheduler(refresh_callback)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    def dummy_refresh(is_scheduled: bool) -> None:
        """Test callback."""
        print(f"Refresh called (scheduled={is_scheduled})")

    sched = create_scheduler(dummy_refresh)
    print("Next run:", get_next_scheduled_run())
    print("Last working day:", get_last_working_day_of_month())
    sched.start()
    print("Scheduler running. Press Ctrl+C to exit.")
    try:
        import time
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        sched.stop()
