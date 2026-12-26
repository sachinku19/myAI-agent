import re
from typing import Dict, Optional

from app.memory.memory_schemas import MemoryCategory
from app.memory.memory_validator import MemoryValidator

EXPLICIT_PATTERNS = (
    (re.compile(r"(?i)^remember(?:\s+that)?\s+(.+)$"), MemoryCategory.INSTRUCTION),
    (re.compile(r"(?i)^my\s+preferred\s+(.+)$"), MemoryCategory.PREFERENCE),
    (re.compile(r"(?i)^i\s+prefer\s+(.+)$"), MemoryCategory.PREFERENCE),
    (re.compile(r"(?i)^i\s+am\s+working\s+on\s+(.+)$"), MemoryCategory.PROJECT),
)


class MemoryExtractor:
    """Detects explicit user memory candidates without auto-saving secrets or uncertain facts."""

    def __init__(self, validator: Optional[MemoryValidator] = None) -> None:
        self._validator = validator or MemoryValidator()

    def extract_candidate(self, message: str) -> Optional[Dict]:
        text = (message or "").strip()
        for pattern, category in EXPLICIT_PATTERNS:
            match = pattern.match(text)
            if match:
                candidate = text if category != MemoryCategory.INSTRUCTION else match.group(1).strip()
                ok, reason = self._validator.validate_content(candidate, user_approved=True)
                if not ok:
                    return {"blocked": True, "reason": reason, "category": category.value}
                return {
                    "blocked": False,
                    "content": candidate,
                    "category": category.value,
                    "requires_user_approval": True,
                }
        return None
