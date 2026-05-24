"""
notes_generator.py
─────────────────────────────────────────────────────────────
Accumulates lecture transcript then uses an LLM to produce:
  • Structured bullet-point lecture notes
  • A short summary paragraph
Output is saved as a Markdown file in data/lecture_notes/.
"""

import os
import logging
import datetime
import requests
from openai import OpenAI

logger = logging.getLogger(__name__)


class NotesGenerator:
    """
    Post-class note generation from accumulated transcription text.
    """

    def __init__(self, config: dict):
        llm_cfg             = config.get("llm", {})
        notes_cfg           = config.get("notes", {})

        self.use_local_llm  = llm_cfg.get("use_local_llm", False)
        self.openai_model   = llm_cfg.get("openai_model", "gpt-4o-mini")
        self.ollama_model   = llm_cfg.get("ollama_model", "llama3")
        self.ollama_url     = llm_cfg.get("ollama_base_url", "http://localhost:11434")
        self.api_key        = os.environ.get(llm_cfg.get("api_key_env", "OPENAI_API_KEY"), "")
        self.output_dir     = notes_cfg.get("output_dir", "data/lecture_notes")

        self._transcript_segments: list[str] = []
        os.makedirs(self.output_dir, exist_ok=True)

    # ─── Public API ──────────────────────────────────────────────

    def add_segment(self, text: str) -> None:
        """Add a transcription segment to the session transcript."""
        if text.strip():
            self._transcript_segments.append(text.strip())

    def generate(self, subject: str = "Lecture") -> str:
        """
        Generate notes from the accumulated transcript.
        Returns the path to the saved Markdown file.
        """
        if not self._transcript_segments:
            logger.warning("No transcript segments to generate notes from.")
            return ""

        full_transcript = "\n".join(self._transcript_segments)
        logger.info(f"Generating notes for: {subject} ({len(self._transcript_segments)} segments)")

        notes_md = self._call_llm(full_transcript, subject)
        file_path = self._save(notes_md, subject)
        self._transcript_segments.clear()
        return file_path

    def generate_from_file(self, transcript_path: str, subject: str = "Lecture") -> str:
        """Generate notes from a saved transcript text file (for testing)."""
        with open(transcript_path, "r", encoding="utf-8") as f:
            text = f.read()
        notes_md = self._call_llm(text, subject)
        return self._save(notes_md, subject)

    # ─── LLM Calls ───────────────────────────────────────────────

    def _call_llm(self, transcript: str, subject: str) -> str:
        prompt = (
            f"You are a university student named Akram Latif. "
            f"Below is the raw transcript of a '{subject}' lecture. "
            f"Create STRUCTURED LECTURE NOTES with:\n"
            f"1. **Key Topics** (bullet points)\n"
            f"2. **Detailed Notes** (sub-bullets under each topic)\n"
            f"3. **Summary** (2-3 sentence paragraph at the end)\n\n"
            f"Keep the notes concise and well-organised.\n\n"
            f"TRANSCRIPT:\n{transcript[:8000]}"   # cap at ~8k chars
        )

        if self.use_local_llm:
            return self._ollama(prompt)
        return self._openai(prompt)

    def _openai(self, prompt: str) -> str:
        try:
            client = OpenAI(api_key=self.api_key)
            resp = client.chat.completions.create(
                model=self.openai_model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=1200,
                temperature=0.3,
            )
            return resp.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"OpenAI notes error: {e}")
            return f"# Notes generation failed\n\nError: {e}\n\n## Raw Transcript\n{prompt}"

    def _ollama(self, prompt: str) -> str:
        try:
            payload = {
                "model": self.ollama_model,
                "prompt": prompt,
                "stream": False,
                "options": {"num_predict": 1200, "temperature": 0.3},
            }
            resp = requests.post(
                f"{self.ollama_url}/api/generate", json=payload, timeout=120
            )
            resp.raise_for_status()
            return resp.json().get("response", "").strip()
        except Exception as e:
            logger.error(f"Ollama notes error: {e}")
            return f"# Notes generation failed\n\nError: {e}"

    # ─── File I/O ────────────────────────────────────────────────

    def _save(self, content: str, subject: str) -> str:
        timestamp   = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M")
        safe_subject = subject.replace(" ", "_").replace("/", "-")
        filename    = f"{timestamp}_{safe_subject}.md"
        file_path   = os.path.join(self.output_dir, filename)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(f"# {subject} — Lecture Notes\n")
            f.write(f"**Date**: {datetime.datetime.now().strftime('%B %d, %Y %H:%M')}\n\n")
            f.write(content)

        logger.info(f"Notes saved: {file_path}")
        return file_path
