from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.voice.speech_to_text import SpeechToTextService
from app.voice.text_to_speech import TextToSpeechService, sanitize_for_speech


def test_stt_rejects_empty_audio():
    svc = SpeechToTextService()
    res = svc.transcribe_bytes(b"", filename="empty.webm")
    assert res["success"] is False
    assert res["status"] == "empty_audio"
    assert res["text"] == ""


def test_stt_transcribes_valid_audio_with_mocked_whisper():
    svc = SpeechToTextService()
    fake_model = MagicMock()
    fake_model.transcribe.return_value = (
        [SimpleNamespace(text="Open Notepad", avg_logprob=-0.12, no_speech_prob=0.05)],
        SimpleNamespace(language="en", duration=1.4),
    )

    with patch.object(svc, "_ensure_model", return_value=fake_model):
        res = svc.transcribe_bytes(b"0" * 1024, filename="cmd.webm")

    assert res["success"] is True
    assert res["status"] == "completed"
    assert res["text"] == "Open Notepad"
    assert res["confidence"] > 0.8
    assert res["duration_seconds"] == 1.4


def test_stt_handles_silence_and_low_confidence():
    svc = SpeechToTextService()
    silent_model = MagicMock()
    silent_model.transcribe.return_value = ([], SimpleNamespace(language="en", duration=1.2))
    with patch.object(svc, "_ensure_model", return_value=silent_model):
        res = svc.transcribe_bytes(b"1" * 1024, filename="silence.webm")
    assert res["success"] is False
    assert res["status"] == "silence"

    noisy_model = MagicMock()
    noisy_model.transcribe.return_value = (
        [SimpleNamespace(text="mumble", avg_logprob=-3.5, no_speech_prob=0.92)],
        SimpleNamespace(language="en", duration=1.0),
    )
    with patch.object(svc, "_ensure_model", return_value=noisy_model):
        res = svc.transcribe_bytes(b"2" * 1024, filename="noise.webm")
    assert res["success"] is False
    assert res["status"] == "low_confidence"


def test_stt_handles_unavailable_package():
    svc = SpeechToTextService()
    with patch.object(svc, "_ensure_model", side_effect=ImportError("no faster_whisper")):
        res = svc.transcribe_bytes(b"3" * 1024, filename="cmd.webm")
    assert res["success"] is False
    assert res["status"] == "unavailable"


def test_tts_sanitizes_technical_output():
    raw = r'Opened C:\Users\demo\Downloads {"status": "ok"} ```print(1)``` done!'
    cleaned = sanitize_for_speech(raw)
    assert "C:\\Users" not in cleaned
    assert "{" not in cleaned
    assert "```" not in cleaned
    assert "Opened" in cleaned


def test_tts_mute_configure_and_stop():
    tts = TextToSpeechService(rate=0, volume=80)
    status = tts.configure(muted=True, rate=3, volume=65)
    assert status["is_muted"] is True
    assert status["rate"] == 3
    assert status["volume"] == 65

    muted_res = tts.speak("Hello NOVA")
    assert muted_res["success"] is True
    assert muted_res["status"] == "muted"

    stopped = tts.stop()
    assert stopped["is_speaking"] is False


def test_voice_api_endpoints(client):
    status = client.get("/api/v1/voice/status")
    assert status.status_code == 200
    body = status.json()
    assert "stt" in body and "tts" in body
    assert body["stt"]["available"] is True
    assert body["tts"]["available"] is True

    # Empty upload rejected gracefully
    empty = client.post(
        "/api/v1/voice/transcribe",
        files={"audio": ("empty.webm", b"", "audio/webm")},
    )
    assert empty.status_code == 200
    assert empty.json()["status"] == "empty_audio"

    # Mocked valid voice transcription
    fake_stt = {
        "success": True,
        "status": "completed",
        "text": "Hello NOVA",
        "language": "en",
        "confidence": 0.94,
        "duration_seconds": 1.1,
        "error": None,
    }
    with patch.object(client.app.state.stt_service, "transcribe_bytes", return_value=fake_stt):
        trans = client.post(
            "/api/v1/voice/transcribe",
            files={"audio": ("hello.webm", b"x" * 1024, "audio/webm")},
        )
    assert trans.status_code == 200
    assert trans.json()["text"] == "Hello NOVA"

    # Mute -> speak -> stop via API
    stop_res = client.post("/api/v1/voice/stop", json={"muted": True, "rate": 2, "volume": 75})
    assert stop_res.status_code == 200
    assert stop_res.json()["tts"]["is_muted"] is True

    speak_res = client.post("/api/v1/voice/speak", json={"text": "Testing muted speech"})
    assert speak_res.status_code == 200
    assert speak_res.json()["status"] == "muted"

    # Restore unmuted state
    client.post("/api/v1/voice/stop", json={"muted": False})


def test_voice_pipeline_persists_input_mode_and_enforces_confirmation(client):
    from app.brain.schemas import IntentType, ParsedIntent, RawPlannedStep, RawTaskPlan, RiskLevel
    from tests.test_agent_phase2 import _cleanup_task, _wire_mock_llm

    _wire_mock_llm(
        client.app,
        [
            ParsedIntent(
                intent=IntentType.CLOSE_APPLICATION,
                confidence=0.95,
                summary="Close Notepad",
                application="notepad",
                required_tools=["close_application"],
                risk_level=RiskLevel.MEDIUM,
                requires_confirmation=True,
            ),
            RawTaskPlan(
                intent=IntentType.CLOSE_APPLICATION,
                steps=[
                    RawPlannedStep(
                        tool="close_application",
                        arguments={"application": "notepad"},
                        description="Close Notepad",
                    )
                ],
                reasoning="Medium-risk action requires user confirmation even via voice.",
            ),
        ],
    )

    resp = client.post(
        "/api/v1/agent/chat",
        json={
            "message": "Close Notepad",
            "input_mode": "voice",
            "stt_confidence": 0.91,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    try:
        assert body["status"] == "pending_confirmation"
        assert body["requires_confirmation"] is True
        stored = client.app.state.task_repository.find_by_task_id(body["task_id"])
        assert stored is not None
        assert stored["input_mode"] == "voice"
        assert stored["stt_confidence"] == 0.91
        assert "audio" not in stored
    finally:
        _cleanup_task(client.app, body["task_id"])
