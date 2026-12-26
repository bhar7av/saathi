"""Local speech-to-text with faster-whisper (lazy loaded on first request)."""

from __future__ import annotations

import os
import tempfile
import threading
from pathlib import Path

from .config import Settings


class STTUnavailable(RuntimeError):
    pass


class SpeechToText:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._model = None
        self._error: str | None = None
        self._lock = threading.Lock()

    @property
    def enabled(self) -> bool:
        return self.settings.stt_provider.lower() != "none"

    def _load(self):
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is not None:
                return self._model
            if not self.enabled:
                raise STTUnavailable("Voice input is disabled (STT_PROVIDER=none).")
            try:
                from faster_whisper import WhisperModel
            except Exception as exc:  # noqa: BLE001
                self._error = f"faster-whisper is not installed: {exc}"
                raise STTUnavailable(self._error) from exc
            try:
                self._model = WhisperModel(
                    self.settings.whisper_model,
                    device=self.settings.whisper_device,
                    compute_type=self.settings.whisper_compute_type,
                )
            except Exception as exc:  # noqa: BLE001
                self._error = f"Could not load Whisper model: {exc}"
                raise STTUnavailable(self._error) from exc
        return self._model

    def transcribe(
        self, audio: bytes, filename: str = "audio.webm", language: str | None = None
    ) -> tuple[str, str]:
        if not audio:
            raise ValueError("Empty audio")
        model = self._load()
        suffix = Path(filename or "audio.webm").suffix or ".webm"
        handle, path = tempfile.mkstemp(suffix=suffix)
        try:
            with os.fdopen(handle, "wb") as file:
                file.write(audio)
            segments, info = model.transcribe(
                path,
                language=language if language in ("en", "hi") else None,
                vad_filter=True,
                beam_size=1,
            )
            text = " ".join(segment.text.strip() for segment in segments).strip()
            detected = (getattr(info, "language", None) or "en").lower()
            return text, "hi" if detected.startswith("hi") else "en"
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass

    def status(self) -> dict:
        return {
            "enabled": self.enabled,
            "model": self.settings.whisper_model,
            "loaded": self._model is not None,
            "error": self._error,
        }
