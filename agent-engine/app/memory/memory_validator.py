import re
from typing import Optional, Tuple

SECRET_PATTERNS = (
    (re.compile(r"\bsk-[A-Za-z0-9_-]{12,}"), "OpenAI-style API key"),
    (re.compile(r"\bAIza[A-Za-z0-9_-]{20,}"), "Google API key"),
    (re.compile(r"\bAQ\.[A-Za-z0-9_-]{20,}"), "Google Auth API key"),
    (re.compile(r"\b(ghp|gho|github_pat)_[A-Za-z0-9_]{12,}"), "GitHub token"),
    (re.compile(r"(?i)\b(password|passwd|secret|api[_\s-]?key|access[_\s-]?token|bearer|cvv|pin\s+code|bank\s+account)\b\s*[:=]?\s*\S+"), "credential or sensitive secret"),
    (re.compile(r"\b(?:\d[ -]*?){13,16}\b"), "payment card number"),
)


class MemoryValidator:
    """Blocks sensitive secrets, tokens, and unapproved writes from MongoDB memory."""

    def validate_content(self, content: str, user_approved: bool = True) -> Tuple[bool, Optional[str]]:
        if not user_approved:
            return False, "Memory write rejected: explicit user approval is required."
        cleaned = (content or "").strip()
        if len(cleaned) < 2:
            return False, "Memory content is too short."
        if len(cleaned) > 500:
            return False, "Memory content exceeds 500 characters."
        for pattern, label in SECRET_PATTERNS:
            if pattern.search(cleaned):
                return False, f"Blocked by security policy: refusing to store {label} in memory."
        return True, None
