"""
main.py
─────────────────────────────────────────────────────────────
Autonomous AI Student Agent — Main Entry Point

Usage
─────
  # Run normally (schedule + WhatsApp monitoring)
  python main.py

  # Disable WhatsApp monitor (use schedule only)
  python main.py --no-whatsapp

  # Test-join a specific meeting immediately
  python main.py --test-join --url "https://meet.google.com/xxx" --platform google_meet

  # Test name detection only
  python main.py --test-detect

  # Test TTS voice output
  python main.py --test-voice

  # Test WhatsApp link/time parsing (no browser)
  python main.py --test-whatsapp
"""

import json
import logging
import argparse
import threading
import time
import datetime
import sys
import os
from dotenv import load_dotenv
from colorlog import ColoredFormatter

# Load .env file first so OPENAI_API_KEY is available to all modules
load_dotenv()

# ─── Setup Logging ────────────────────────────────────────────────────────────

def setup_logging(level: str = "INFO"):
    handler = logging.StreamHandler()
    handler.setFormatter(ColoredFormatter(
        "%(log_color)s%(asctime)s [%(levelname)s]%(reset)s %(name)s — %(message)s",
        datefmt="%H:%M:%S",
        log_colors={
            "DEBUG":    "cyan",
            "INFO":     "green",
            "WARNING":  "yellow",
            "ERROR":    "red",
            "CRITICAL": "bold_red",
        }
    ))
    logging.basicConfig(level=getattr(logging, level.upper(), logging.INFO), handlers=[handler])

# ─── Imports ──────────────────────────────────────────────────────────────────

from modules.meeting_joiner    import MeetingJoiner
from modules.audio_listener    import AudioListener
from modules.speech_to_text    import SpeechToText
from modules.name_detector     import NameDetector
from modules.ai_responder      import AIResponder
from modules.voice_generator   import VoiceGenerator
from modules.audio_output      import AudioOutput
from modules.notes_generator   import NotesGenerator
from modules.whatsapp_monitor  import WhatsAppMonitor
from scheduler                 import ClassScheduler

logger = logging.getLogger("main")


# ─── Config Loader ────────────────────────────────────────────────────────────

def load_config(path: str = "config.json") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# ─── Core Agent Pipeline ──────────────────────────────────────────────────────

class StudentAgent:
    """
    Orchestrates all sub-agents for a single class session.
    """

    def __init__(self, config: dict):
        self.config = config
        self.joiner  = MeetingJoiner(config)
        self.listener = AudioListener(config)
        self.stt      = SpeechToText(config)
        self.detector = NameDetector(config)
        self.responder = AIResponder(config)
        self.voice    = VoiceGenerator(config)
        self.output   = AudioOutput(config)
        self.notes    = NotesGenerator(config)
        self._active  = False

    def run_session(self, meeting_url: str, platform: str, subject: str, duration_minutes: int = 60):
        """
        Full class session pipeline:
        Join → Listen → Transcribe → Detect → Respond → Notes
        """
        logger.info(f"═══ Starting session: {subject} ({duration_minutes} min) ═══")

        # 1. Join meeting
        joined = self.joiner.join(meeting_url, platform)
        if not joined:
            logger.error("Failed to join meeting. Aborting session.")
            return

        # 2. Start audio capture
        self.listener.start()
        self._active = True
        end_time = time.time() + (duration_minutes * 60)

        logger.info("Listening for lecture audio...")
        try:
            while self._active and time.time() < end_time:
                chunk = self.listener.get_chunk(timeout=8)
                if chunk is None:
                    continue

                # 3. Transcribe chunk
                text = self.stt.transcribe_chunk(chunk)
                if not text:
                    continue

                logger.debug(f"Transcript: {text}")

                # 4. Add to notes + responder context
                self.notes.add_segment(text)
                self.responder.add_to_context(text)

                # 5. Detect name
                trigger = self.detector.detect(text)
                if trigger:
                    self._handle_trigger(trigger, text)

        except KeyboardInterrupt:
            logger.info("Session interrupted by user (Ctrl+C).")

        finally:
            # 6. Clean up
            self._active = False
            self.listener.stop()
            self.joiner.leave()

            # 7. Generate notes
            logger.info("Generating lecture notes...")
            notes_path = self.notes.generate(subject=subject)
            if notes_path:
                logger.info(f"Lecture notes saved: {notes_path}")

            logger.info("═══ Session complete ═══")

    def stop(self):
        self._active = False

    # ─── Response Handler ─────────────────────────────────────────

    def _handle_trigger(self, trigger_type: str, context_text: str):
        """Generate a spoken response and play it through the virtual mic."""
        response_text = self.responder.respond(trigger_type, context_text)
        logger.info(f"Responding [{trigger_type}]: '{response_text}'")

        # Synthesise voice
        wav_path = self.voice.synthesise(response_text)

        # Play through virtual microphone
        self.output.play(wav_path)


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Autonomous AI Student Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--config",          default="config.json",  help="Path to config file")
    parser.add_argument("--test-join",       action="store_true",    help="Test-join a meeting immediately")
    parser.add_argument("--test-detect",     action="store_true",    help="Test name detection interactively")
    parser.add_argument("--test-voice",      action="store_true",    help="Test voice synthesis")
    parser.add_argument("--test-whatsapp",   action="store_true",    help="Test WhatsApp link/time parser")
    parser.add_argument("--test-all",        action="store_true",    help="Run all component tests")
    parser.add_argument("--url",             default="",             help="Meeting URL (for --test-join)")
    parser.add_argument("--platform",        default="google_meet",  help="Platform (google_meet|zoom|teams)")
    parser.add_argument("--list-devices",    action="store_true",    help="List audio devices and exit")
    parser.add_argument("--no-whatsapp",     action="store_true",    help="Disable WhatsApp monitoring")
    args = parser.parse_args()

    config = load_config(args.config)
    setup_logging(config.get("log_level", "INFO"))

    # ── List audio devices ──────────────────────────────────────
    if args.list_devices:
        from modules.audio_listener import AudioListener
        AudioListener(config).list_devices()
        sys.exit(0)

    # ── Test: WhatsApp link/time parser ────────────────────────
    if args.test_whatsapp or args.test_all:
        logger.info("=== WhatsApp Parser Test ===")
        test_messages = [
            "Class link: https://meet.google.com/abc-defg-hij at 9:30 AM",
            "Join Zoom now: https://zoom.us/j/123456789",
            "Teams meeting at 11:00 https://teams.microsoft.com/l/meetup-join/abc",
            "No link here, just random text.",
        ]
        for msg in test_messages:
            link = WhatsAppMonitor._extract_link(msg)
            t    = WhatsAppMonitor._extract_time(msg)
            logger.info(f"  Msg : '{msg[:60]}...' " if len(msg) > 60 else f"  Msg : '{msg}'")
            logger.info(f"  Link: {link}  |  Time: {t}")

    # ── Test: name detection ────────────────────────────────────
    if args.test_detect or args.test_all:
        logger.info("=== Name Detection Test ===")
        detector = NameDetector(config)
        test_phrases = [
            "Is Akram present today?",
            "Akram Latif, what is a deadlock?",
            "Let's start the lecture now.",
            "Akram, can you explain process scheduling?",
        ]
        for phrase in test_phrases:
            result = detector.detect(phrase)
            logger.info(f"  '{phrase}' → {result}")

    # ── Test: voice synthesis ───────────────────────────────────
    if args.test_voice or args.test_all:
        logger.info("=== Voice Synthesis Test ===")
        voice = VoiceGenerator(config)
        output = AudioOutput(config)
        wav = voice.speak("Present sir, I am here and listening.")
        output.play(wav)

    # ── Test: join specific meeting ────────────────────────────
    if args.test_join:
        url = args.url or config.get("schedule", [{}])[0].get("meeting_url", "")
        if not url:
            logger.error("Provide a meeting URL with --url or add one to config.json")
            sys.exit(1)
        agent = StudentAgent(config)
        agent.run_session(url, args.platform, subject="Test Session", duration_minutes=5)
        sys.exit(0)

    # ── Normal run: schedule + WhatsApp monitor ─────────────────
    if not any([args.test_join, args.test_detect, args.test_voice,
                args.test_all, args.test_whatsapp]):
        agent = StudentAgent(config)

        # ── Shared join handler (used by both scheduler & WhatsApp) ──
        def join_meeting(url: str, platform: str, subject: str,
                         duration_minutes: int = 60):
            """Run a class session in a background thread."""
            t = threading.Thread(
                target=agent.run_session,
                kwargs={
                    "meeting_url":      url,
                    "platform":         platform,
                    "subject":          subject,
                    "duration_minutes": duration_minutes,
                },
                daemon=True,
                name=f"Session-{subject}",
            )
            t.start()

        # ── Schedule-based trigger ───────────────────────────────
        def on_class_start(cls_entry: dict):
            join_meeting(
                url              = cls_entry["meeting_url"],
                platform         = cls_entry.get("platform", "google_meet"),
                subject          = cls_entry.get("subject", "Lecture"),
                duration_minutes = cls_entry.get("duration_minutes", 60),
            )

        scheduler = ClassScheduler(config, on_class_start)
        next_cls = scheduler.get_next_class()
        if next_cls:
            logger.info(
                f"Next class: {next_cls.get('subject')} at {next_cls.get('time')} "
                f"({next_cls.get('day')})"
            )
        else:
            logger.info("No upcoming classes today. Watching schedule...")

        scheduler.start_background()

        # ── WhatsApp monitor ─────────────────────────────────────
        wa_cfg = config.get("whatsapp", {})
        if wa_cfg.get("enabled", True) and not args.no_whatsapp:

            def on_meeting_found(url: str, platform: str, subject: str,
                                 scheduled_time=None):
                """
                Called by WhatsAppMonitor when it finds a meeting link.
                  scheduled_time=None  → join immediately
                  scheduled_time=datetime → wait until that time
                """
                # Find duration from group config (default 60 min)
                duration = 60
                for g in wa_cfg.get("groups", []):
                    if g.get("subject") == subject:
                        duration = g.get("duration_minutes", 60)
                        break

                if scheduled_time is None:
                    logger.info(
                        f"[WhatsApp] No time in message → joining {subject} now: {url}"
                    )
                    join_meeting(url, platform, subject, duration)
                else:
                    delay = (scheduled_time - datetime.datetime.now()).total_seconds()
                    delay = max(0, int(delay))
                    logger.info(
                        f"[WhatsApp] Scheduled join for {subject} "
                        f"at {scheduled_time.strftime('%H:%M')} "
                        f"(in {delay//60}m {delay%60}s): {url}"
                    )
                    def _delayed_join():
                        time.sleep(delay)
                        join_meeting(url, platform, subject, duration)
                    threading.Thread(target=_delayed_join, daemon=True).start()

            wa_monitor = WhatsAppMonitor(config, on_meeting_found)
            logger.info(
                f"[WhatsApp] Monitoring {len(wa_cfg.get('groups', []))} group(s). "
                "Scan QR code in the browser if prompted."
            )
            wa_monitor.start_background()
        else:
            logger.info("WhatsApp monitoring disabled.")

        # Keep main thread alive
        try:
            while True:
                time.sleep(60)
        except KeyboardInterrupt:
            logger.info("Agent shut down.")


if __name__ == "__main__":
    main()
