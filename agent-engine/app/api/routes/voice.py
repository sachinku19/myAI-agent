from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.schemas.voice import (
    VoiceSpeakRequest,
    VoiceSpeakResponse,
    VoiceStatusResponse,
    VoiceStopRequest,
    VoiceTranscribeResponse,
)

router = APIRouter(prefix="/voice", tags=["Voice"])

MAX_AUDIO_BYTES = 15 * 1024 * 1024  # 15 MB safety cap


@router.post(
    "/transcribe",
    response_model=VoiceTranscribeResponse,
    summary="Transcribe user-initiated microphone audio using Faster-Whisper",
)
async def transcribe_audio(
    request: Request,
    audio: UploadFile = File(...),
) -> VoiceTranscribeResponse:
    content = await audio.read(MAX_AUDIO_BYTES + 1)
    if len(content) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Audio recording exceeds the 15 MB limit.")

    stt = request.app.state.stt_service
    result = await run_in_threadpool(
        stt.transcribe_bytes,
        content,
        audio.filename or "recording.webm",
    )
    return VoiceTranscribeResponse.model_validate(result)


@router.post(
    "/speak",
    response_model=VoiceSpeakResponse,
    summary="Speak a concise NOVA AI response via Windows SAPI TTS",
)
def speak_text(payload: VoiceSpeakRequest, request: Request) -> VoiceSpeakResponse:
    tts = request.app.state.tts_service
    if payload.rate is not None or payload.volume is not None:
        tts.configure(rate=payload.rate, volume=payload.volume)
    result = tts.speak(payload.text)
    return VoiceSpeakResponse.model_validate(result)


@router.get(
    "/status",
    response_model=VoiceStatusResponse,
    summary="Get STT and TTS runtime status",
)
def voice_status(request: Request) -> VoiceStatusResponse:
    return VoiceStatusResponse(
        stt=request.app.state.stt_service.get_status(),
        tts=request.app.state.tts_service.get_status(),
    )


@router.post(
    "/stop",
    response_model=VoiceStatusResponse,
    summary="Stop speech immediately and optionally update mute/rate/volume",
)
def stop_voice(
    request: Request,
    payload: VoiceStopRequest | None = None,
) -> VoiceStatusResponse:
    tts = request.app.state.tts_service
    if payload is not None:
        tts.configure(muted=payload.muted, rate=payload.rate, volume=payload.volume)
    tts.stop()
    return VoiceStatusResponse(
        stt=request.app.state.stt_service.get_status(),
        tts=tts.get_status(),
    )
