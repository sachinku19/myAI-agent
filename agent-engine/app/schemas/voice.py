from typing import Optional

from pydantic import BaseModel, Field


class VoiceTranscribeResponse(BaseModel):
    success: bool
    status: str
    text: str
    language: str
    confidence: float
    duration_seconds: float
    error: Optional[str] = None


class VoiceSpeakRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    rate: Optional[int] = Field(default=None, ge=-10, le=10)
    volume: Optional[int] = Field(default=None, ge=0, le=100)


class VoiceSpeakResponse(BaseModel):
    success: bool
    status: str
    spoken_text: str
    error: Optional[str] = None


class VoiceStopRequest(BaseModel):
    muted: Optional[bool] = None
    rate: Optional[int] = Field(default=None, ge=-10, le=10)
    volume: Optional[int] = Field(default=None, ge=0, le=100)


class VoiceSTTStatus(BaseModel):
    available: bool
    model: str
    loaded: bool
    language: str
    is_processing: bool
    last_error: Optional[str] = None


class VoiceTTSStatus(BaseModel):
    available: bool
    engine: str
    is_speaking: bool
    is_muted: bool
    rate: int
    volume: int
    last_error: Optional[str] = None


class VoiceStatusResponse(BaseModel):
    stt: VoiceSTTStatus
    tts: VoiceTTSStatus
