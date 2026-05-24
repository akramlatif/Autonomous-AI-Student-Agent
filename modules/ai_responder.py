"""
ai_responder.py
─────────────────────────────────────────────────────────────
Generates contextual responses for the student agent.

• 'attendance' trigger  → instant "Present sir" (no LLM)
• 'question' trigger    → calls OpenAI or local Ollama LLM
"""

import os
import logging
import requests

logger = logging.getLogger(__name__)


class AIResponder:
    """Generate student-like responses using rule-based logic + LLM."""

    def __init__(self, config: dict):
        student_cfg             = config.get("student", {})
        llm_cfg                 = config.get("llm", {})

        self.default_response   = student_cfg.get("default_response", "Present sir")
        self.use_local_llm      = llm_cfg.get("use_local_llm", False)
        self.openai_model       = llm_cfg.get("openai_model", "gpt-4o-mini")
        self.ollama_model       = llm_cfg.get("ollama_model", "llama3")
        self.ollama_url         = llm_cfg.get("ollama_base_url", "http://localhost:11434")
        self.system_prompt      = llm_cfg.get("system_prompt", "You are Akram Latif, a university student.")
        self.max_tokens         = llm_cfg.get("max_tokens", 80)
        self.api_key            = os.environ.get(llm_cfg.get("api_key_env", "OPENAI_API_KEY"), "")

        # Context buffer: last N transcription lines for question answering
        self.context_buffer: list[str] = []
        self.context_limit = 10

    # ─── Public API ──────────────────────────────────────────────

    def respond(self, trigger_type: str, question_text: str = "") -> str:
        """
        Return the text the student should say.

        Parameters
        ──────────
        trigger_type : 'attendance' | 'question'
        question_text: The sentence in which the teacher addressed the student
        """
        if trigger_type == "attendance":
            logger.info(f"Responding to attendance: '{self.default_response}'")
            return self.default_response

        if trigger_type == "question":
            logger.info(f"Generating answer for question: '{question_text}'")
            return self._ask_llm(question_text)

        return self.default_response

    def add_to_context(self, text: str):
        """Add a transcription segment to the rolling context buffer."""
        self.context_buffer.append(text)
        if len(self.context_buffer) > self.context_limit:
            self.context_buffer.pop(0)

    # ─── LLM Backends ────────────────────────────────────────────

    def _ask_llm(self, question: str) -> str:
        if self.use_local_llm:
            return self._ask_ollama(question)
        return self._ask_openai(question)

    def _ask_openai(self, question: str) -> str:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.api_key)

            context_str = "\n".join(self.context_buffer[-5:])
            messages = [
                {"role": "system", "content": self.system_prompt},
                {
                    "role": "user",
                    "content": (
                        f"[Class context (last few minutes)]\n{context_str}\n\n"
                        f"[Teacher said]: {question}\n\n"
                        "Reply as Akram Latif briefly."
                    ),
                },
            ]
            response = client.chat.completions.create(
                model=self.openai_model,
                messages=messages,
                max_tokens=self.max_tokens,
                temperature=0.5,
            )
            reply = response.choices[0].message.content.strip()
            logger.info(f"OpenAI reply: {reply}")
            return reply

        except Exception as e:
            logger.error(f"OpenAI error: {e}")
            return "Sorry sir, could you please repeat that?"

    def _ask_ollama(self, question: str) -> str:
        try:
            context_str = "\n".join(self.context_buffer[-5:])
            prompt = (
                f"{self.system_prompt}\n\n"
                f"[Class context]\n{context_str}\n\n"
                f"[Teacher]: {question}\n"
                f"[Akram]:"
            )
            payload = {
                "model": self.ollama_model,
                "prompt": prompt,
                "stream": False,
                "options": {"num_predict": self.max_tokens, "temperature": 0.5},
            }
            resp = requests.post(
                f"{self.ollama_url}/api/generate",
                json=payload,
                timeout=30,
            )
            resp.raise_for_status()
            reply = resp.json().get("response", "").strip()
            logger.info(f"Ollama reply: {reply}")
            return reply

        except Exception as e:
            logger.error(f"Ollama error: {e}")
            return "Sorry sir, could you please repeat that?"
