"""
audio_listener.py
─────────────────────────────────────────────────────────────
Captures live audio from a system audio device (or virtual
loopback) and yields raw PCM chunks for transcription.
"""

import queue
import logging
import threading
import numpy as np
import sounddevice as sd

logger = logging.getLogger(__name__)


class AudioListener:
    """
    Streams microphone / loopback audio in background thread.
    Consumers call `get_chunk()` to receive numpy float32 arrays.
    """

    def __init__(self, config: dict):
        audio_cfg         = config.get("audio", {})
        self.device       = audio_cfg.get("capture_device", "default")
        self.sample_rate  = audio_cfg.get("sample_rate", 16000)
        self.chunk_secs   = audio_cfg.get("chunk_duration_seconds", 5)
        self.chunk_frames = int(self.sample_rate * self.chunk_secs)
        self._queue       = queue.Queue(maxsize=20)
        self._stop_event  = threading.Event()
        self._stream      = None

    # ─── Public API ──────────────────────────────────────────────

    def start(self):
        """Begin audio capture in a background stream."""
        device_idx = self._resolve_device()
        logger.info(
            f"AudioListener: capturing from device '{self.device}' "
            f"at {self.sample_rate} Hz, {self.chunk_secs}s chunks."
        )
        self._queue = queue.Queue(maxsize=20)
        self._stop_event.clear()
        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="float32",
            device=device_idx,
            blocksize=self.chunk_frames,
            callback=self._audio_callback,
        )
        self._stream.start()

    def stop(self):
        """Stop audio capture."""
        self._stop_event.set()
        if self._stream:
            stream, self._stream = self._stream, None
            try:
                stream.stop()
            finally:
                stream.close()
        logger.info("AudioListener: stopped.")

    def get_chunk(self, timeout: float = 10.0) -> np.ndarray | None:
        """
        Block until an audio chunk is available and return it.
        Returns None on timeout or after stop().
        """
        try:
            return self._queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def list_devices(self):
        """Print all available audio devices (useful for setup)."""
        print(sd.query_devices())

    # ─── Internal ────────────────────────────────────────────────

    def _audio_callback(self, indata: np.ndarray, frames: int, time_info, status):
        if status:
            logger.warning(f"AudioListener status: {status}")
        if not self._stop_event.is_set():
            chunk = indata[:, 0].copy()   # mono
            try:
                self._queue.put_nowait(chunk)
            except queue.Full:
                # Drop oldest chunk if consumer is slow
                try:
                    self._queue.get_nowait()
                    self._queue.put_nowait(chunk)
                except queue.Empty:
                    pass

    def _resolve_device(self):
        """Return device index or None (use system default)."""
        if self.device == "default" or self.device is None:
            return None
        # Try matching by name substring
        devices = sd.query_devices()
        for idx, dev in enumerate(devices):
            if self.device.lower() in dev["name"].lower() and dev["max_input_channels"] > 0:
                logger.info(f"Using audio device [{idx}]: {dev['name']}")
                return idx
        logger.warning(
            f"Audio device '{self.device}' not found — using system default."
        )
        return None
