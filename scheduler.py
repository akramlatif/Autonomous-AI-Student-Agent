"""
scheduler.py
─────────────────────────────────────────────────────────────
Reads the class schedule from config.json and triggers the
main agent pipeline at the correct day and time.
"""

import logging
import schedule
import threading
from datetime import datetime, timedelta
from typing import Callable

logger = logging.getLogger(__name__)


class ClassScheduler:
    """
    Reads the schedule from config and calls a callback function
    at the specified day/time for each class.
    """

    DAY_MAP = {
        "monday":    "monday",
        "tuesday":   "tuesday",
        "wednesday": "wednesday",
        "thursday":  "thursday",
        "friday":    "friday",
        "saturday":  "saturday",
        "sunday":    "sunday",
    }

    def __init__(self, config: dict, on_class_start: Callable):
        """
        Parameters
        ──────────
        config          : loaded config.json as dict
        on_class_start  : callback(class_entry: dict) called when a class begins
        """
        self.schedule_list  = config.get("schedule", [])
        self.on_class_start = on_class_start
        self._scheduler = schedule.Scheduler()
        self._stop = threading.Event()

    def start(self):
        """Register all class times and start the scheduler loop."""
        if not self.schedule_list:
            logger.warning("No classes found in schedule. Add entries to config.json.")
            return

        self._scheduler.clear()
        for cls in self.schedule_list:
            if self._valid(cls):
                self._register(cls)
            else:
                logger.warning("Skipping invalid schedule entry. Use a weekday and HH:MM.")
        if not self._scheduler.jobs:
            return

        logger.info(f"Scheduler started. {len(self._scheduler.jobs)} class(es) scheduled.")
        self._run_loop()

    def start_background(self):
        """Run scheduler in a daemon thread (non-blocking)."""
        t = threading.Thread(target=self.start, daemon=True)
        t.start()

    def stop(self):
        """Stop the scheduler loop."""
        self._stop.set()
        self._scheduler.clear()
        logger.info("Scheduler stopped.")

    @classmethod
    def _valid(cls, entry):
        if not isinstance(entry, dict) or str(entry.get("day")).lower() not in cls.DAY_MAP:
            return False
        try:
            value = entry.get("time", "09:00")
            return datetime.strptime(value, "%H:%M").strftime("%H:%M") == value
        except (ValueError, TypeError):
            return False

    def get_next_class(self, now: datetime | None = None) -> dict | None:
        """Return the earliest future occurrence, including across weekends."""
        now = now or datetime.now()
        earliest = None
        selected = None
        for entry in self.schedule_list:
            if not self._valid(entry):
                continue
            weekday = list(self.DAY_MAP).index(entry["day"].lower())
            hour, minute = map(int, entry.get("time", "09:00").split(":"))
            when = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            when += timedelta(days=(weekday - now.weekday()) % 7)
            if when <= now:
                when += timedelta(days=7)
            if earliest is None or when < earliest:
                earliest, selected = when, entry
        return selected

    def _register(self, cls: dict):
        day  = cls.get("day", "").lower()
        time_str = cls.get("time", "09:00")
        subject  = cls.get("subject", "Class")

        scheduler_method = getattr(self._scheduler.every(), day, None)
        if not scheduler_method:
            logger.warning(f"Unknown day '{day}' for subject '{subject}'. Skipping.")
            return

        scheduler_method.at(time_str).do(self._trigger, cls)
        logger.info(f"Scheduled: {subject} every {day.capitalize()} at {time_str}")

    def _trigger(self, cls: dict):
        subject = cls.get("subject", "Class")
        logger.info(f"Class starting: {subject}")
        try:
            self.on_class_start(cls)
        except Exception as e:
            logger.error(f"Error starting class '{subject}': {e}")

    def _run_loop(self):
        while not self._stop.is_set():
            self._scheduler.run_pending()
            self._stop.wait(5)
