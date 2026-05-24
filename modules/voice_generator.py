"""
voice_generator.py
─────────────────────────────────────────────────────────────
Converts text into cloned speech using Coqui XTTS-v2.
Requires a reference `.wav` voice sample from the student.
"""

import os
import logging
import tempfile
try:
    from TTS.api import TTS
    HAS_TTS = True
except ImportError:
    HAS_TTS = False
    TTS = None

logger = logging.getLogger(__name__)

# Default output path for synthesised audio
_DEFAULT_OUT = os.path.join(tempfile.gettempdir(), "agent_response.wav")


class VoiceGenerator:
    """
    Generates speech from text using XTTS-v2 zero-shot voice cloning.
    The model downloads automatically on first run (~2 GB).
    """

    def __init__(self, config: dict):
        voice_cfg           = config.get("voice_cloning", {})
        self.model_name     = voice_cfg.get(
            "model", "tts_models/multilingual/multi-dataset/xtts_v2"
        )
        self.reference_wav  = voice_cfg.get("reference_audio", "data/voice_samples/reference.wav")
        self.language       = voice_cfg.get("language", "en")
        self.speed          = voice_cfg.get("speed", 1.0)
        self._tts           = None   # lazy init

    # ─── Public API ──────────────────────────────────────────────

    def synthesise(self, text: str, output_path: str = _DEFAULT_OUT) -> str:
        """
        Convert `text` to speech using the cloned voice.
        Returns the path to the generated .wav file.
        """
        if not HAS_TTS:
            logger.warning(f"Simulated synthesis of: '{text}' (TTS not installed)")
            self._ensure_reference()
            import shutil
            shutil.copyfile(self.reference_wav, output_path)
            return output_path
            
        self._ensure_model()
        self._ensure_reference()

        logger.info(f"Synthesising: '{text}'")
        self._tts.tts_to_file(
            text=text,
            file_path=output_path,
            speaker_wav=self.reference_wav,
            language=self.language,
            speed=self.speed,
        )
        logger.info(f"Audio saved: {output_path}")
        return output_path

    def speak(self, text: str) -> str:
        """Alias for synthesise() — convenience method."""
        return self.synthesise(text)

    # ─── Internal ────────────────────────────────────────────────

    def _ensure_model(self):
        """Load TTS model on first use (lazy initialisation)."""
        if not HAS_TTS:
            logger.warning(f"Voice cloning is disabled (TTS package missing). Would have spoken: '{self.model_name}'")
            return
            
        if self._tts is None:
            logger.info(f"Loading TTS model: {self.model_name} (first run may take a while…)")
            self._tts = TTS(model_name=self.model_name, progress_bar=True, gpu=False)
            logger.info("TTS model ready.")

    def _ensure_reference(self):
        """Validate that the reference voice sample exists."""
        if not os.path.isfile(self.reference_wav):
            raise FileNotFoundError(
                f"Voice reference file not found: '{self.reference_wav}'\n"
                "Please record your voice and save it as 'data/voice_samples/reference.wav'.\n"
                "See data/voice_samples/README.md for instructions."
            )
