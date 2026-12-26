import asyncio
import ctypes
import logging
import os
import re
import tempfile
import threading
import time
from typing import Dict, List, Optional

logger = logging.getLogger("nova_ai.voice.tts")

MAX_SPOKEN_CHARS = 320
DEFAULT_NEURAL_VOICE = os.getenv("NOVA_TTS_VOICE", "en-US-AvaNeural").strip() or "en-US-AvaNeural"
AVAILABLE_NEURAL_VOICES = [
    "en-US-AvaNeural",
    "en-US-AriaNeural",
    "en-US-EmmaNeural",
    "en-US-AndrewNeural",
    "en-US-BrianNeural",
    "en-IN-NeerjaNeural",
    "en-IN-PrabhatNeural",
]
PREFERRED_VOICE_KEYWORDS = ("natural", "aria", "jenny", "zira", "eva", "hazel", "david")

_SPEECH_REPLACEMENTS = [
    (re.compile(r"\bPDFs\b"), "P D Fs"),
    (re.compile(r"\bPDF\b"), "P D F"),
    (re.compile(r"\bCPU\b"), "C P U"),
    (re.compile(r"\bGPU\b"), "G P U"),
    (re.compile(r"\bNOC\b"), "N O C"),
    (re.compile(r"\b(\d+)\s*KB\b", re.IGNORECASE), r"\1 kilobytes"),
    (re.compile(r"\b(\d+)\s*MB\b", re.IGNORECASE), r"\1 megabytes"),
    (re.compile(r"\b(\d+)\s*GB\b", re.IGNORECASE), r"\1 gigabytes"),
    (re.compile(r"\b(\d+)\s*%"), r"\1 percent"),
    (re.compile(r"\s*&\s*"), " and "),
    (re.compile(r"\be\.g\.\b", re.IGNORECASE), "for example"),
    (re.compile(r"\bi\.e\.\b", re.IGNORECASE), "that is"),
]


def sanitize_for_speech(text: str, max_chars: int = MAX_SPOKEN_CHARS) -> str:
    """Convert raw text into natural, warm, human-friendly spoken phrasing."""
    cleaned = text.strip()
    cleaned = re.sub(r"```.*?```", " ", cleaned, flags=re.DOTALL)
    cleaned = re.sub(r"\{.*?\}", " ", cleaned, flags=re.DOTALL)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"[A-Za-z]:\\[^\s'\"]+", "that folder", cleaned)
    cleaned = re.sub(r"https?://\S+", "the webpage", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"[*_#~>|]+", " ", cleaned)
    cleaned = re.sub(r"(?m)^\s*[-•]\s+", ". ", cleaned)
    cleaned = re.sub(r"\b(\w+)_(\w+)\b", r"\1 \2", cleaned)
    cleaned = re.sub(r"\s*[-—]+\s*", ", ", cleaned)
    for pattern, replacement in _SPEECH_REPLACEMENTS:
        cleaned = pattern.sub(replacement, cleaned)
    cleaned = re.sub(r"\s*([,.!?])\s*", r"\1 ", cleaned)
    cleaned = re.sub(r"([.!?])\s*[,.]+", r"\1 ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,.;:")

    if not cleaned:
        return ""

    if len(cleaned) > max_chars:
        # Prefer cutting cleanly at a sentence boundary so speech never sounds abruptly chopped
        window = cleaned[:max_chars]
        last_sentence = max(window.rfind(". "), window.rfind("? "), window.rfind("! "))
        if last_sentence >= max_chars // 3:
            cleaned = window[: last_sentence + 1].strip()
        else:
            cleaned = window.rsplit(" ", 1)[0].rstrip(",; ") + "."
    elif cleaned[-1] not in ".!?":
        cleaned += "."

    return cleaned


def _mci_send(command: str) -> tuple[int, str]:
    """Send a command string to Windows winmm MCI for dependency-free MP3 playback."""
    buf = ctypes.create_unicode_buffer(256)
    rc = ctypes.windll.winmm.mciSendStringW(command, buf, len(buf) - 1, 0)
    return rc, buf.value


class TextToSpeechService:
    """Human-like Neural TTS via Microsoft Edge Neural Voices with Windows SAPI fallback."""

    def __init__(
        self,
        rate: int = 0,
        volume: int = 94,
        preferred_voice: Optional[str] = None,
    ) -> None:
        self._lock = threading.Lock()
        self._rate = max(-10, min(10, rate))
        self._volume = max(0, min(100, volume))
        self._preferred_voice = (preferred_voice or DEFAULT_NEURAL_VOICE).strip()
        self._selected_voice_name: Optional[str] = self._preferred_voice
        self._engine_name: str = "edge_neural" if self._has_edge_tts() else "windows_sapi"
        self._muted = False
        self._is_speaking = False
        self._last_error: Optional[str] = None
        self._voice_ref = None
        self._active_mci_alias: Optional[str] = None
        self._play_token = 0
        self._thread: Optional[threading.Thread] = None

    @staticmethod
    def _has_edge_tts() -> bool:
        try:
            import edge_tts  # noqa: F401
            return True
        except ImportError:
            return False

    @staticmethod
    def _has_sapi() -> bool:
        try:
            import pythoncom  # noqa: F401
            import win32com.client  # noqa: F401
            return True
        except ImportError:
            return False

    def is_available(self) -> bool:
        return self._has_edge_tts() or self._has_sapi()

    def _edge_rate_str(self, rate: int) -> str:
        # Slight +4% default pace feels warm, crisp, and naturally conversational
        pct = 4 + (rate * 5)
        pct = max(-40, min(50, pct))
        return f"{pct:+d}%"

    def _pick_sapi_voice(self, voice_obj) -> Optional[str]:
        try:
            voices = voice_obj.GetVoices()
            candidates: List[tuple[int, str, object]] = []
            pref = self._preferred_voice.lower()
            for i in range(voices.Count):
                token = voices.Item(i)
                desc = (token.GetDescription() or "").strip()
                low = desc.lower()
                score = 0
                if pref and pref in low:
                    score = 100
                else:
                    for rank, kw in enumerate(PREFERRED_VOICE_KEYWORDS):
                        if kw in low:
                            score = max(score, 50 - rank)
                candidates.append((score, desc, token))
            if candidates:
                candidates.sort(key=lambda item: item[0], reverse=True)
                best_score, best_name, best_token = candidates[0]
                if best_score > 0:
                    voice_obj.Voice = best_token
                return best_name
        except Exception:
            pass
        return None

    def get_status(self) -> Dict:
        return {
            "available": self.is_available(),
            "engine": self._engine_name,
            "voice": self._selected_voice_name,
            "is_speaking": self._is_speaking,
            "is_muted": self._muted,
            "rate": self._rate,
            "volume": self._volume,
            "last_error": self._last_error,
        }

    def configure(
        self,
        muted: Optional[bool] = None,
        rate: Optional[int] = None,
        volume: Optional[int] = None,
        preferred_voice: Optional[str] = None,
    ) -> Dict:
        with self._lock:
            if muted is not None:
                self._muted = bool(muted)
                if self._muted:
                    self._abort_current_locked()
            if rate is not None:
                self._rate = max(-10, min(10, int(rate)))
            if volume is not None:
                self._volume = max(0, min(100, int(volume)))
            if preferred_voice is not None and preferred_voice.strip():
                self._preferred_voice = preferred_voice.strip()
                self._selected_voice_name = self._preferred_voice
        return self.get_status()

    def stop(self) -> Dict:
        with self._lock:
            self._abort_current_locked()
        return self.get_status()

    def _abort_current_locked(self) -> None:
        self._play_token += 1
        alias = self._active_mci_alias
        if alias:
            try:
                _mci_send(f"stop {alias}")
                _mci_send(f"close {alias}")
            except Exception:
                pass
            self._active_mci_alias = None
        voice = self._voice_ref
        if voice is not None:
            try:
                voice.Speak("", 3)
            except Exception:
                pass
            self._voice_ref = None
        self._is_speaking = False

    def _synthesize_and_play_neural(
        self,
        spoken_text: str,
        voice_name: str,
        rate_str: str,
        volume: int,
        token: int,
    ) -> bool:
        """Generate natural MP3 using edge-tts and play cleanly via Windows MCI."""
        import edge_tts

        tmp_path: Optional[str] = None
        alias = f"nova_tts_{token}"
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
                tmp_path = tmp.name

            async def _save_audio() -> None:
                comm = edge_tts.Communicate(
                    text=spoken_text,
                    voice=voice_name,
                    rate=rate_str,
                    volume="+0%",
                    pitch="+0Hz",
                )
                await comm.save(tmp_path)

            asyncio.run(_save_audio())

            with self._lock:
                if token != self._play_token or self._muted:
                    return True

            if not tmp_path or not os.path.exists(tmp_path) or os.path.getsize(tmp_path) < 200:
                return False

            rc, _ = _mci_send(f'open "{tmp_path}" type mpegvideo alias {alias}')
            if rc != 0:
                logger.warning("MCI open failed (code %s) for neural TTS audio.", rc)
                return False

            with self._lock:
                if token != self._play_token or self._muted:
                    _mci_send(f"close {alias}")
                    return True
                self._active_mci_alias = alias
                self._engine_name = "edge_neural"
                self._selected_voice_name = voice_name

            mci_volume = max(0, min(1000, int(volume * 10)))
            _mci_send(f"setaudio {alias} volume to {mci_volume}")
            _mci_send(f"play {alias} from 0")

            # Wait politely until playback finishes or user cancels/interrupts
            while True:
                with self._lock:
                    if token != self._play_token or self._muted:
                        break
                rc, mode = _mci_send(f"status {alias} mode")
                if rc != 0 or mode.strip().lower() != "playing":
                    break
                time.sleep(0.08)

            return True
        except Exception as exc:
            logger.warning("Neural edge-tts failed, falling back to SAPI: %s", exc)
            return False
        finally:
            try:
                _mci_send(f"stop {alias}")
                _mci_send(f"close {alias}")
            except Exception:
                pass
            with self._lock:
                if self._active_mci_alias == alias:
                    self._active_mci_alias = None
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    def _play_sapi_fallback(self, spoken_text: str, rate: int, volume: int, token: int) -> None:
        import pythoncom
        import win32com.client

        pythoncom.CoInitialize()
        try:
            with self._lock:
                if token != self._play_token or self._muted:
                    return
            voice = win32com.client.Dispatch("SAPI.SpVoice")
            chosen = self._pick_sapi_voice(voice)
            voice.Rate = rate
            voice.Volume = volume
            with self._lock:
                if token != self._play_token or self._muted:
                    return
                self._voice_ref = voice
                self._engine_name = "windows_sapi"
                if chosen:
                    self._selected_voice_name = chosen
            voice.Speak(spoken_text, 0)
        finally:
            with self._lock:
                self._voice_ref = None
            pythoncom.CoUninitialize()

    def speak(self, text: str) -> Dict:
        spoken_text = sanitize_for_speech(text)
        if not spoken_text:
            return {
                "success": False,
                "status": "empty_text",
                "spoken_text": "",
                "error": "No speakable text provided.",
            }

        with self._lock:
            if self._muted:
                return {
                    "success": True,
                    "status": "muted",
                    "spoken_text": spoken_text,
                    "error": None,
                }
            if not self.is_available():
                err = "No TTS engine available (install edge-tts or pywin32)."
                self._last_error = err
                return {
                    "success": False,
                    "status": "unavailable",
                    "spoken_text": "",
                    "error": err,
                }
            self._abort_current_locked()
            self._is_speaking = True
            self._last_error = None
            token = self._play_token
            rate = self._rate
            volume = self._volume
            voice_name = self._preferred_voice
            rate_str = self._edge_rate_str(rate)
            use_neural = self._has_edge_tts() and voice_name in AVAILABLE_NEURAL_VOICES or (
                self._has_edge_tts() and "Neural" in voice_name
            )

        def _run_speech() -> None:
            try:
                played = False
                if use_neural:
                    played = self._synthesize_and_play_neural(
                        spoken_text=spoken_text,
                        voice_name=voice_name,
                        rate_str=rate_str,
                        volume=volume,
                        token=token,
                    )
                if not played and self._has_sapi():
                    with self._lock:
                        if token != self._play_token or self._muted:
                            return
                    self._play_sapi_fallback(spoken_text, rate, volume, token)
            except Exception as exc:
                logger.warning("TTS playback failed: %s", exc)
                with self._lock:
                    self._last_error = f"Audio output unavailable: {exc}"
            finally:
                with self._lock:
                    if token == self._play_token:
                        self._is_speaking = False

        thread = threading.Thread(target=_run_speech, daemon=True, name="nova-tts-worker")
        self._thread = thread
        thread.start()

        return {
            "success": True,
            "status": "speaking",
            "spoken_text": spoken_text,
            "error": None,
        }
