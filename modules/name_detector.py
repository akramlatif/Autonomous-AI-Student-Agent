"""
name_detector.py
─────────────────────────────────────────────────────────────
Scans transcribed text for the student's name or trigger words.
Fires a classification: 'attendance', 'question', or None.
"""

import re
import logging

logger = logging.getLogger(__name__)


class NameDetector:
    """
    Detects student name mentions and classifies the context.

    Detection classes
    ─────────────────
    'attendance' — teacher is taking attendance (roll call pattern)
    'question'   — teacher addressed the student with a question
    None         — student name not found
    """

    # Patterns that suggest attendance roll-call
    ATTENDANCE_PATTERNS = [
        r"\bpresent\b",
        r"\broll\s*call\b",
        r"\battendance\b",
        r"\bare\s+you\s+there\b",
        r"\bhere\b",
    ]

    # Patterns after the name that suggest a question
    QUESTION_PATTERNS = [
        r"\?",
        r"\bwhat\b",
        r"\bwhy\b",
        r"\bhow\b",
        r"\bwhere\b",
        r"\bwhen\b",
        r"\bwho\b",
        r"\bcan you\b",
        r"\bcould you\b",
        r"\bdo you\b",
        r"\bwould you\b",
        r"\bplease\b",
        r"\btell\b",
        r"\bexplain\b",
    ]

    def __init__(self, config: dict):
        student_cfg       = config.get("student", {})
        self.trigger_words = [
            w.lower() for w in student_cfg.get(
                "trigger_words", ["Akram", "Akram Latif"]
            )
        ]
        # Build a combined regex for name detection
        escaped = [re.escape(w) for w in self.trigger_words]
        self.name_re = re.compile(
            r"\b(" + "|".join(escaped) + r")\b", re.IGNORECASE
        )

    # ─── Public API ──────────────────────────────────────────────

    def detect(self, text: str) -> str | None:
        """
        Analyse text and return:
          'attendance' — name heard in an attendance context
          'question'   — name heard + question context follows
          None         — name not found
        """
        if not text:
            return None

        match = self.name_re.search(text)
        if not match:
            return None

        text_lower = text.lower()
        after_name = text_lower[match.end():]   # text that follows the name

        # Check for question markers after the name
        for pattern in self.QUESTION_PATTERNS:
            if re.search(pattern, after_name, re.IGNORECASE):
                logger.info(f"Name detected (question): '{text.strip()}'")
                return "question"

        # Check for attendance markers anywhere in the sentence
        for pattern in self.ATTENDANCE_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE):
                logger.info(f"Name detected (attendance): '{text.strip()}'")
                return "attendance"

        # Name found but context is unclear → treat as attendance
        logger.info(f"Name detected (generic): '{text.strip()}'")
        return "attendance"
