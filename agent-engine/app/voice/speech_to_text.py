import logging
import math
import os
import tempfile
import threading
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger("nova_ai.voice.stt")

SUPPORTED_AUDIO_EXTENSIONS = {".wav", ".webm", ".ogg", ".mp3", ".m4a", ".flac"}


COMMAND_INITIAL_PROMPT = (
    "NOVA, open Chrome, open Notepad, open Calculator, open VS Code, open File Explorer, "
    "open Downloads, open Documents, open Bluetooth settings, open Display settings, "
    "find the latest PDF in Downloads, list open windows, system status, what time is it, "
    "search for Python tutorials, compare React courses, play music, pause, resume, "
    "stop speaking, close Notepad, send a WhatsApp message."
)


class SpeechToTextService:
    """Preloaded Faster-Whisper STT engine tuned for accurate English voice commands.

    Raw audio bytes are processed via a short-lived temp file deleted immediately
    after transcription; recordings are never saved permanently or sent to MongoDB.
    """

    def __init__(
        self,
        model_size: str = "base.en",
        device: str = "cpu",
        compute_type: str = "int8",
        language: str = "en",
        min_confidence: float = 0.15,
    ) -> None:
        self._model_size = model_size
        self._device = device
        self._compute_type = compute_type
        self._language = language
        self._min_confidence = min_confidence
        self._model = None
        self._lock = threading.Lock()
        self._is_processing = False
        self._last_error: Optional[str] = None

    def preload_in_background(self) -> None:
        """Warm up the Whisper model on a background daemon thread at startup."""
        def _warm() -> None:
            try:
                self._ensure_model()
                logger.info("Faster-Whisper model '%s' preloaded and ready.", self._model_size)
            except Exception as exc:
                logger.warning("STT background preload skipped: %s", exc)

        threading.Thread(target=_warm, daemon=True, name="nova-stt-preload").start()

    def is_package_available(self) -> bool:
        try:
            import faster_whisper  # noqa: F401
            return True
        except ImportError:
            return False

    def _ensure_model(self):
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is not None:
                return self._model
            from faster_whisper import WhisperModel

            logger.info(
                "Loading Faster-Whisper model '%s' (%s/%s)...",
                self._model_size,
                self._device,
                self._compute_type,
            )
            self._model = WhisperModel(
                self._model_size,
                device=self._device,
                compute_type=self._compute_type,
                cpu_threads=max(2, min(4, os.cpu_count() or 2)),
            )
            return self._model

    def get_status(self) -> Dict:
        return {
            "available": self.is_package_available(),
            "model": self._model_size,
            "loaded": self._model is not None,
            "language": self._language,
            "is_processing": self._is_processing,
            "last_error": self._last_error,
        }

    def transcribe_bytes(self, audio_bytes: bytes, filename: str = "recording.webm") -> Dict:
        if not audio_bytes or len(audio_bytes) < 200:
            return {
                "success": False,
                "status": "empty_audio",
                "text": "",
                "language": self._language,
                "confidence": 0.0,
                "duration_seconds": 0.0,
                "error": "No speech audio received (recording was empty or too short).",
            }

        ext = Path(filename).suffix.lower() if filename else ".webm"
        if ext not in SUPPORTED_AUDIO_EXTENSIONS:
            ext = ".webm"

        tmp_path: Optional[str] = None
        self._is_processing = True
        self._last_error = None
        try:
            model = self._ensure_model()

            with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
                tmp.write(audio_bytes)
                tmp_path = tmp.name

            segments, info = model.transcribe(
                tmp_path,
                language=self._language,
                initial_prompt=COMMAND_INITIAL_PROMPT,
                beam_size=2,
                best_of=1,
                temperature=0.0,
                condition_on_previous_text=False,
                without_timestamps=True,
                vad_filter=False,
            )

            collected_texts = []
            logprobs = []
            no_speech_probs = []
            for seg in segments:
                txt = (seg.text or "").strip()
                if txt:
                    collected_texts.append(txt)
                    logprobs.append(seg.avg_logprob)
                    no_speech_probs.append(seg.no_speech_prob)

            full_text = " ".join(collected_texts).strip()
            duration = round(float(getattr(info, "duration", 0.0) or 0.0), 2)

            if not full_text:
                return {
                    "success": False,
                    "status": "silence",
                    "text": "",
                    "language": getattr(info, "language", self._language),
                    "confidence": 0.0,
                    "duration_seconds": duration,
                    "error": "Only silence or background noise was detected. Please try speaking again.",
                }

            avg_logprob = sum(logprobs) / len(logprobs) if logprobs else -2.0
            confidence = round(max(0.0, min(1.0, math.exp(avg_logprob))), 3)
            avg_no_speech = sum(no_speech_probs) / len(no_speech_probs) if no_speech_probs else 0.0

            if avg_no_speech > 0.85 or confidence < self._min_confidence:
                return {
                    "success": False,
                    "status": "low_confidence",
                    "text": full_text,
                    "language": getattr(info, "language", self._language),
                    "confidence": confidence,
                    "duration_seconds": duration,
                    "error": "Could not understand speech clearly due to background noise or low confidence.",
                }

            return {
                "success": True,
                "status": "completed",
                "text": full_text,
                "language": getattr(info, "language", self._language),
                "confidence": confidence,
                "duration_seconds": duration,
                "error": None,
            }
        except ImportError:
            err = "faster-whisper is not installed in the backend environment."
            self._last_error = err
            return {
                "success": False,
                "status": "unavailable",
                "text": "",
                "language": self._language,
                "confidence": 0.0,
                "duration_seconds": 0.0,
                "error": err,
            }
        except Exception as exc:
            logger.exception("Speech-to-text transcription failed: %s", exc)
            self._last_error = str(exc)
            return {
                "success": False,
                "status": "failed",
                "text": "",
                "language": self._language,
                "confidence": 0.0,
                "duration_seconds": 0.0,
                "error": f"Transcription failed: {exc}",
            }
        finally:
            self._is_processing = False
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
