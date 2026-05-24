"""
audio_output.py
─────────────────────────────────────────────────────────────
Plays a synthesised .wav file through the Virtual Audio Cable
device so it appears as microphone input in the meeting app.
"""

import logging
import sounddevice as sd
import soundfile as sf
import numpy as np

logger = logging.getLogger(__name__)


class AudioOutput:
    """
    Routes synthesised speech to the Virtual Audio Cable output,
    which is configured as the meeting microphone.
    """

    def __init__(self, config: dict):
        audio_cfg        = config.get("audio", {})
        self.device_name = audio_cfg.get(
            "output_device", "CABLE Input (VB-Audio Virtual Cable)"
        )
        self._device_idx = None  # resolved lazily

    # ─── Public API ──────────────────────────────────────────────

    def play(self, wav_path: str) -> None:
        """
        Play a .wav file through the virtual audio cable device.
        Blocks until playback is complete.
        """
        device_idx = self._resolve_output_device()
        data, samplerate = sf.read(wav_path, dtype="float32")

        # Ensure mono
        if data.ndim > 1:
            data = data[:, 0]

        logger.info(
            f"Playing '{wav_path}' → device [{device_idx}] '{self.device_name}'"
        )
        sd.play(data, samplerate=samplerate, device=device_idx)
        sd.wait()
        logger.info("Playback complete.")

    def play_array(self, audio: np.ndarray, samplerate: int = 22050) -> None:
        """Play a raw numpy audio array directly."""
        device_idx = self._resolve_output_device()
        sd.play(audio, samplerate=samplerate, device=device_idx)
        sd.wait()

    def list_devices(self) -> None:
        """Helper: print all audio devices to stdout (for setup/debugging)."""
        print(sd.query_devices())

    # ─── Internal ────────────────────────────────────────────────

    def _resolve_output_device(self) -> int | None:
        if self._device_idx is not None:
            return self._device_idx

        devices = sd.query_devices()
        for idx, dev in enumerate(devices):
            if (
                self.device_name.lower() in dev["name"].lower()
                and dev["max_output_channels"] > 0
            ):
                logger.info(f"Output device found [{idx}]: {dev['name']}")
                self._device_idx = idx
                return idx

        logger.warning(
            f"Output device '{self.device_name}' not found. "
            "Using system default speakers. "
            "Install VB-Audio Virtual Cable for meeting microphone routing."
        )
        return None  # sounddevice uses system default
