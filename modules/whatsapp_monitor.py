"""
whatsapp_monitor.py

Monitors WhatsApp Web groups for meeting links.

Browser is configured via config.json  "meeting"  "browser"
Supported: "edge" (default) | "chrome"

Workflow:
  1. Open WhatsApp Web via Selenium (persistent profile = QR scan once)
  2. Poll configured subject groups for new messages
  3. Extract meeting links (Google Meet, Zoom, Teams)
  4. Try to detect a meeting time in the same message
  5. If time found  schedule the join; if not  join immediately

Supported link formats

   Google Meet  : meet.google.com/xxx-yyy-zzz
   Zoom         : zoom.us/j/...  or  us02web.zoom.us/j/...
   Microsoft Teams: teams.microsoft.com/l/meetup-join/...
"""

import re
import time
import logging
import threading
import datetime
from typing import Callable

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

from modules.browser_utils import build_edge_with_profile, build_chrome_with_profile

logger = logging.getLogger(__name__)

#  Regex Patterns 

LINK_PATTERNS = {
    "google_meet": re.compile(
        r"https?://meet\.google\.com/[a-z]{3}-[a-z]{4}-[a-z]{3}", re.IGNORECASE
    ),
    "zoom": re.compile(
        r"https?://(?:[a-z0-9]+\.)?zoom\.us/j/\S+", re.IGNORECASE
    ),
    "teams": re.compile(
        r"https?://teams\.microsoft\.com/l/meetup-join/\S+", re.IGNORECASE
    ),
}

# Time patterns: "at 9:00", "at 9 AM", "09:00 AM", "9 o'clock"
TIME_PATTERN = re.compile(
    r"(?:at\s+)?(?:([0-1]?[0-9])(?:[:.]([0-5][0-9]))?\s*([aA][mM]|[pP][mM])?)|(?:([0-2]?[0-9])[:.]([0-5][0-9]))",
    re.IGNORECASE,
)


class WhatsAppMonitor:
    def __init__(self, config: dict, on_meeting_found: Callable):
        """
        Parameters
        
        config           : loaded config.json dict
        on_meeting_found : callback(url, platform, subject, scheduled_time_or_None)
                           scheduled_time is a datetime.datetime or None (join now)
        """
        wa_cfg                = config.get("whatsapp", {})
        self.groups           = wa_cfg.get("groups", [])
        self.poll_interval    = wa_cfg.get("poll_interval_seconds", 30)
        self.profile_dir      = wa_cfg.get("chrome_profile_dir",
                                            "data/whatsapp_profile")
        self.browser          = config.get("meeting", {}).get("browser", "edge").lower()
        self.on_meeting_found = on_meeting_found
        self._driver          = None
        self._stop            = threading.Event()
        self._seen_messages   = set()

    #  Public API 

    def start(self):
        """Open WhatsApp Web and begin monitoring (blocking)."""
        self._open_whatsapp()
        self._monitor_loop()

    def start_background(self):
        """Run in a daemon thread so it doesn't block main."""
        t = threading.Thread(target=self.start, daemon=True, name="WhatsAppMonitor")
        t.start()
        return t

    def stop(self):
        self._stop.set()
        if self._driver:
            try:
                self._driver.quit()
            except Exception:
                pass

    #  Browser Setup 

    def _open_whatsapp(self):
        """Launch browser with a persistent profile so QR scan is remembered."""
        browser_label = "Edge" if self.browser == "edge" else "Chrome"
        logger.info(
            f"Opening WhatsApp Web in Microsoft {browser_label}. "
            "If this is your first run, scan the QR code in the browser window."
        )

        if self.browser == "edge":
            self._driver = build_edge_with_profile(self.profile_dir)
        else:
            self._driver = build_chrome_with_profile(self.profile_dir)

        self.WHATSAPP_URL = "https://web.whatsapp.com/"
        self._driver.get(self.WHATSAPP_URL)
        wait = WebDriverWait(self._driver, 120)

        logger.info(
            "WhatsApp Web opening... If this is your first run, "
            "scan the QR code in the browser window."
        )
        try:
            wait.until(EC.presence_of_element_located(
                (By.XPATH, '//div[@data-testid="chat-list"]')
            ))
            logger.info("WhatsApp Web loaded and logged in.")
        except TimeoutException:
            logger.error(
                "WhatsApp Web timed out waiting for login. "
                "Please scan the QR code within 2 minutes."
            )

    #  Monitor Loop 

    def _monitor_loop(self):
        """Poll each group on the defined interval."""
        logger.info(
            f"Monitoring {len(self.groups)} WhatsApp group(s) "
            f"every {self.poll_interval}s for meeting links."
        )
        while not self._stop.is_set():
            for group_cfg in self.groups:
                try:
                    self._check_group(group_cfg)
                except Exception as e:
                    logger.error(f"Error checking group '{group_cfg.get('name')}': {e}")
            self._stop.wait(self.poll_interval)

    def _check_group(self, group_cfg: dict):
        """Open a group chat and scan recent messages for meeting links."""
        group_name = group_cfg.get("name", "")
        subject    = group_cfg.get("subject", group_name)

        # Search for and click the group
        if not self._open_group(group_name):
            return

        # Grab last ~20 messages
        messages = self._get_recent_messages()
        for msg_id, msg_text in messages:
            if msg_id in self._seen_messages:
                continue
            self._seen_messages.add(msg_id)

            result = self._extract_link(msg_text)
            if not result:
                continue

            url, platform = result
            scheduled_dt  = self._extract_time(msg_text)

            if scheduled_dt:
                logger.info(
                    f"[{group_name}] Meeting link found: {url} "
                    f"| Scheduled at: {scheduled_dt.strftime('%H:%M')}"
                )
            else:
                logger.info(
                    f"[{group_name}] Meeting link found: {url} "
                    f"| No time specified  joining immediately"
                )

            self.on_meeting_found(
                url=url,
                platform=platform,
                subject=subject,
                scheduled_time=scheduled_dt,
            )

    #  Group Navigation 

    def _open_group(self, group_name: str) -> bool:
        """Search for the group by name and click it. Returns True if found."""
        try:
            # Use WhatsApp's search
            search_box = WebDriverWait(self._driver, 10).until(
                EC.presence_of_element_located(
                    (By.XPATH, '//div[@data-testid="chat-list-search"]')
                )
            )
            search_box.click()
            search_box.clear()
            search_box.send_keys(group_name)
            time.sleep(1.5)

            # Click the first result that matches the group name
            results = self._driver.find_elements(
                By.XPATH,
                f'//span[@title="{group_name}"]'
            )
            if not results:
                # Try partial match
                results = self._driver.find_elements(
                    By.XPATH,
                    f'//span[contains(@title, "{group_name}")]'
                )

            if not results:
                logger.debug(f"Group not found: '{group_name}'")
                return False

            results[0].click()
            time.sleep(1.2)
            return True

        except (TimeoutException, NoSuchElementException) as e:
            logger.debug(f"Could not open group '{group_name}': {e}")
            return False

    #  Message Extraction 

    def _get_recent_messages(self) -> list[tuple[str, str]]:
        """Return list of (unique_id, text) for visible messages."""
        results = []
        try:
            msg_elements = self._driver.find_elements(
                By.XPATH,
                '//div[@data-testid="msg-container"]'
            )
            for el in msg_elements[-25:]:   # last 25 messages
                try:
                    # Extract text content
                    text_el = el.find_element(
                        By.XPATH, './/span[@data-testid="msg-text"]'
                    )
                    text = text_el.text.strip()
                    # Use element's position + text as a simple unique id
                    uid = f"{el.location['y']}_{hash(text)}"
                    if text:
                        results.append((uid, text))
                except NoSuchElementException:
                    pass
        except Exception as e:
            logger.debug(f"Message scan error: {e}")
        return results

    #  Link & Time Parsing 

    @staticmethod
    def _extract_link(text: str) -> tuple[str, str] | None:
        """
        Return (url, platform) if a meeting link is found, else None.
        Checks Google Meet, Zoom, and Teams patterns.
        """
        for platform, pattern in LINK_PATTERNS.items():
            match = pattern.search(text)
            if match:
                url = match.group(0).strip().rstrip(".,;)")
                return url, platform
        return None

    @staticmethod
    def _extract_time(text: str) -> datetime.datetime | None:
        """
        Parse a time from message text.
        Returns a datetime for today at that time, or None if not found.
        Only returns times in the future (within the next 12 hours).
        """
        match = TIME_PATTERN.search(text)
        if not match:
            return None

        try:
            groups = match.groups()
            # Pattern 1: group 1,2,3 (e.g. "at 9:30 AM")
            if groups[0]:
                hour   = int(groups[0])
                minute = int(groups[1]) if groups[1] else 0
                ampm   = groups[2]
                if ampm:
                    if ampm.lower() == "pm" and hour != 12:
                        hour += 12
                    elif ampm.lower() == "am" and hour == 12:
                        hour = 0
            # Pattern 2: group 4,5 (e.g. "09:30")
            elif groups[3]:
                hour   = int(groups[3])
                minute = int(groups[4])
            else:
                return None

            now = datetime.datetime.now()
            candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)

            # If the time has already passed today, skip it
            if candidate <= now:
                return None

            # Only schedule up to 12 hours in the future
            if (candidate - now).seconds > 43200:
                return None

            return candidate

        except (ValueError, TypeError):
            return None

