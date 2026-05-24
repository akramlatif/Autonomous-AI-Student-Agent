"""
meeting_joiner.py
─────────────────────────────────────────────────────────────
Automates joining online class meetings on Google Meet,
Zoom (web), and Microsoft Teams (web) using Selenium.

Browser is configured via config.json → "meeting" → "browser"
Supported: "edge" (default) | "chrome"
"""

import time
import logging
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

from modules.browser_utils import build_driver

logger = logging.getLogger(__name__)


class MeetingJoiner:
    """Joins an online meeting using browser automation."""

    PLATFORM_HANDLERS = {
        "google_meet": "_join_google_meet",
        "zoom":         "_join_zoom",
        "teams":        "_join_teams",
    }

    def __init__(self, config: dict):
        self.config  = config
        self.meeting = config.get("meeting", {})
        self.student = config.get("student", {})
        self.driver  = None

    # ─── Public API ──────────────────────────────────────────────

    def join(self, meeting_url: str, platform: str) -> bool:
        """Open the browser and join the meeting. Returns True on success."""
        logger.info(f"Joining {platform} meeting: {meeting_url}")
        self._start_browser()

        handler_name = self.PLATFORM_HANDLERS.get(platform)
        if not handler_name:
            logger.error(f"Unsupported platform: {platform}")
            return False

        handler = getattr(self, handler_name)
        return handler(meeting_url)

    def leave(self):
        """Close the browser / leave the meeting."""
        if self.driver:
            logger.info("Leaving meeting and closing browser.")
            try:
                self.driver.quit()
            except Exception:
                pass
            self.driver = None

    # ─── Browser Setup ───────────────────────────────────────────

    def _start_browser(self):
        headless    = self.meeting.get("join_headless", False)
        self.driver = build_driver(self.config, headless=headless)
        self.wait   = WebDriverWait(self.driver, 25)
        browser     = self.meeting.get("browser", "edge").capitalize()
        logger.info(f"{browser} browser launched for meeting.")


    # ─── Google Meet ─────────────────────────────────────────────

    def _join_google_meet(self, url: str) -> bool:
        try:
            self.driver.get(url)
            time.sleep(3)

            # Dismiss mic/cam pre-join dialog (turn off camera)
            self._safe_click(By.XPATH, '//div[@data-is-muted and contains(@aria-label,"camera")]')

            # Click "Ask to join" or "Join now"
            join_btn = self.wait.until(EC.element_to_be_clickable(
                (By.XPATH, '//span[contains(text(),"Ask to join") or contains(text(),"Join now")]')
            ))
            join_btn.click()
            logger.info("Google Meet: join button clicked.")

            # Enter display name if prompted (when not signed in)
            try:
                name_input = WebDriverWait(self.driver, 8).until(
                    EC.presence_of_element_located((By.XPATH, '//input[@placeholder="Your name"]'))
                )
                name_input.clear()
                name_input.send_keys(self.student.get("name", "Student"))
                self._safe_click(By.XPATH, '//span[contains(text(),"Ask to join")]')
            except TimeoutException:
                pass  # already signed in

            logger.info("Google Meet: successfully joined.")
            return True

        except Exception as e:
            logger.error(f"Google Meet join failed: {e}")
            return False

    # ─── Zoom Web ────────────────────────────────────────────────

    def _join_zoom(self, url: str) -> bool:
        try:
            # Zoom links typically open the app; we force the web client
            if "zoom.us/j/" in url:
                url = url.replace("zoom.us/j/", "zoom.us/wc/join/")

            self.driver.get(url)
            time.sleep(4)

            # Dismiss potential HTML modals for mic/cam
            self._safe_click(By.XPATH, '//button[contains(., "Continue without")]', timeout=3)

            # Enter name
            try:
                name_input = self.wait.until(
                    EC.presence_of_element_located((By.ID, "input-for-name"))
                )
            except TimeoutException:
                # Fallback to older Zoom UI
                name_input = self.wait.until(
                    EC.presence_of_element_located((By.ID, "inputname"))
                )
            
            name_input.clear()
            name_input.send_keys(self.student.get("name", "Student"))
            time.sleep(1)

            # Click Join
            try:
                self._safe_click(By.XPATH, '//button[contains(., "Join")]', timeout=3)
            except Exception:
                self._safe_click(By.ID, "joinBtn", timeout=3)
                
            logger.info("Zoom Web: join button clicked.")
            return True

        except Exception as e:
            logger.error(f"Zoom join failed: {e}")
            return False

    # ─── Microsoft Teams Web ─────────────────────────────────────

    def _join_teams(self, url: str) -> bool:
        try:
            self.driver.get(url)
            time.sleep(4)

            # "Continue on this browser"
            self._safe_click(By.XPATH, '//a[contains(text(),"Continue on this browser")]')
            time.sleep(2)

            # Enter name
            name_input = self.wait.until(
                EC.presence_of_element_located((By.XPATH, '//input[@placeholder="Type your name"]'))
            )
            name_input.clear()
            name_input.send_keys(self.student.get("name", "Student"))

            # Join
            self._safe_click(By.XPATH, '//button[contains(text(),"Join now")]')
            logger.info("Teams: join button clicked.")
            return True

        except Exception as e:
            logger.error(f"Teams join failed: {e}")
            return False

    # ─── Helpers ─────────────────────────────────────────────────

    def _safe_click(self, by, value, timeout=8):
        """Click an element if it exists within timeout, silently skip if not."""
        try:
            el = WebDriverWait(self.driver, timeout).until(
                EC.element_to_be_clickable((by, value))
            )
            el.click()
        except (TimeoutException, NoSuchElementException):
            pass
