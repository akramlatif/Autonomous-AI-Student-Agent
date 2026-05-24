"""
scheduler.py
─────────────────────────────────────────────────────────────
Reads the class schedule from config.json and triggers the
main agent pipeline at the correct day and time.
"""

import json
import logging
import schedule
import time
import threading
from datetime import datetime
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
        self._running       = False

    def start(self):
        """Register all class times and start the scheduler loop."""
        if not self.schedule_list:
            logger.warning("No classes found in schedule. Add entries to config.json.")
            return

        for cls in self.schedule_list:
            self._register(cls)

        logger.info(f"Scheduler started. {len(self.schedule_list)} class(es) scheduled.")
        self._running = True
        self._run_loop()

    def start_background(self):
        """Run scheduler in a daemon thread (non-blocking)."""
        t = threading.Thread(target=self.start, daemon=True)
        t.start()

    def stop(self):
        """Stop the scheduler loop."""
        self._running = False
        schedule.clear()
        logger.info("Scheduler stopped.")

    def get_next_class(self) -> dict | None:
        """Return the next scheduled class dict, or None."""
        now = datetime.now()
        current_day = now.strftime("%A").lower()
        current_time = now.strftime("%H:%M")

        for cls in self.schedule_list:
            if cls.get("day", "").lower() == current_day:
                if cls.get("time", "") > current_time:
                    return cls
        return None

    # ─── Internal ────────────────────────────────────────────────

    def _register(self, cls: dict):
        day  = cls.get("day", "").lower()
        time_str = cls.get("time", "09:00")
        subject  = cls.get("subject", "Class")

        scheduler_method = getattr(schedule.every(), day, None)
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
        while self._running:
            schedule.run_pending()
            time.sleep(30)
