"""
speech_to_text.py
─────────────────────────────────────────────────────────────
Real-time speech transcription using OpenAI Whisper (local).
Accepts raw numpy PCM chunks from AudioListener and returns
transcribed text strings.
"""

import logging
import tempfile
import os
import numpy as np
import soundfile as sf
import whisper

logger = logging.getLogger(__name__)


class SpeechToText:
    """
    Wraps OpenAI Whisper for chunk-based real-time transcription.
    Each audio chunk is saved to a temp wav file and transcribed.
    """

    def __init__(self, config: dict):
        transcription_cfg = config.get("transcription", {})
        model_size        = transcription_cfg.get("whisper_model", "base")
        self.language     = transcription_cfg.get("language", "en")
        self.sample_rate  = config.get("audio", {}).get("sample_rate", 16000)

        logger.info(f"Loading Whisper model: {model_size} ...")
        self.model = whisper.load_model(model_size)
        logger.info("Whisper model loaded.")

    # ─── Public API ──────────────────────────────────────────────

    def transcribe_chunk(self, audio_chunk: np.ndarray) -> str:
        """
        Transcribe a numpy float32 audio chunk.
        Passes the array directly to Whisper — no ffmpeg needed.
        Returns the detected text, or empty string on silence/error.
        """
        if self._is_silent(audio_chunk):
            return ""

        try:
            # Whisper accepts float32 numpy arrays at 16 kHz directly.
            # Re-sample to float32 in [-1, 1] if not already.
            audio = audio_chunk.astype(np.float32)
            if self.sample_rate != 16000:
                # simple linear resample
                import math
                ratio   = 16000 / self.sample_rate
                new_len = math.ceil(len(audio) * ratio)
                audio   = np.interp(
                    np.linspace(0, len(audio) - 1, new_len),
                    np.arange(len(audio)),
                    audio,
                ).astype(np.float32)

            result = self.model.transcribe(
                audio,
                language=self.language,
                fp16=False,
                verbose=False,
            )
            text = result.get("text", "").strip()
            if text:
                logger.debug("Transcribed audio segment")
            return text

        except Exception as e:
            logger.error(f"Transcription error: {e}")
            return ""

    def transcribe_file(self, file_path: str) -> str:
        """Transcribe a full audio file. Used for testing."""
        logger.info(f"Transcribing file: {file_path}")
        result = self.model.transcribe(
            file_path,
            language=self.language,
            fp16=False,
        )
        return result.get("text", "").strip()

    # ─── Internal ────────────────────────────────────────────────

    @staticmethod
    def _is_silent(chunk: np.ndarray, threshold: float = 0.01) -> bool:
        """Return True if the audio chunk is mostly silence."""
        rms = np.sqrt(np.mean(chunk ** 2))
        return rms < threshold
