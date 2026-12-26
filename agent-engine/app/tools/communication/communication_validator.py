import re
from typing import Optional, Tuple

PHONE_RE = re.compile(r"^\+?[0-9][0-9\s\-]{6,18}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SENSITIVE_MSG_RE = re.compile(
    r"(?i)\b(password|otp|one[- ]time[- ]passcode|cvv|pin\s*code|api[_\s-]?key)\b"
)


class CommunicationValidator:
    """Validates recipients, phone numbers, emails, and message content."""

    def validate_phone(self, phone: str) -> Tuple[bool, Optional[str]]:
        clean = (phone or "").strip()
        if not PHONE_RE.match(clean):
            return False, f"Invalid phone number format '{phone}'."
        return True, None

    def normalize_phone_digits(self, phone: str) -> str:
        return re.sub(r"[^0-9]", "", phone or "")

    def validate_email(self, email: str) -> Tuple[bool, Optional[str]]:
        clean = (email or "").strip()
        if not EMAIL_RE.match(clean):
            return False, f"Invalid email address '{email}'."
        return True, None

    def validate_message_text(self, message: str) -> Tuple[bool, Optional[str]]:
        clean = (message or "").strip()
        if not clean:
            return False, "Message text cannot be empty."
        if len(clean) > 2000:
            return False, "Message text exceeds 2000 characters."
        if SENSITIVE_MSG_RE.search(clean):
            return (
                False,
                "Blocked by security policy: refusing to prepare or send passwords, OTPs, CVVs, or API keys.",
            )
        return True, None
