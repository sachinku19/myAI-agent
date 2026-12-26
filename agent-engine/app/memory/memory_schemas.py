from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class MemoryCategory(str, Enum):
    PREFERENCE = "preference"
    PROJECT = "project"
    APPLICATION = "application"
    INSTRUCTION = "instruction"
    GENERAL = "general"


class MemoryCreateRequest(BaseModel):
    content: str = Field(..., min_length=2, max_length=500)
    category: MemoryCategory = MemoryCategory.GENERAL
    tags: List[str] = Field(default_factory=list, max_length=10)
    user_approved: bool = True


class MemoryUpdateRequest(BaseModel):
    content: Optional[str] = Field(default=None, min_length=2, max_length=500)
    category: Optional[MemoryCategory] = None
    tags: Optional[List[str]] = Field(default=None, max_length=10)


class MemoryRecord(BaseModel):
    memory_id: str
    content: str
    category: MemoryCategory
    tags: List[str] = Field(default_factory=list)
    user_approved: bool = True
    created_at: str
    updated_at: str


class MemorySettings(BaseModel):
    enabled: bool = True
    auto_context: bool = True
    max_context_items: int = Field(default=5, ge=1, le=12)


class MemorySettingsUpdate(BaseModel):
    enabled: Optional[bool] = None
    auto_context: Optional[bool] = None
    max_context_items: Optional[int] = Field(default=None, ge=1, le=12)
