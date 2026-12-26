import os
from typing import Dict

from app.tools.communication.communication_validator import CommunicationValidator
from app.tools.communication.message_builder import MessageBuilder


class CallManager:
    """Confirmation-gated calling workflow using Windows tel: URI handler."""

    def __init__(self) -> None:
        self._validator = CommunicationValidator()
        self._builder = MessageBuilder()

    def prepare_call(self, recipient: str, phone: str) -> Dict:
        ok, err = self._validator.validate_phone(phone)
        if not ok:
            return {"success": False, "verified": False, "error": err}
        digits = self._validator.normalize_phone_digits(phone)
        preview = self._builder.build_call_preview(recipient, digits)
        return {
            "success": True,
            "verified": True,
            "initiated": False,
            "preview": preview,
            "placeholder": False,
            "note": f"Call prepared for {recipient} (+{digits}). Explicit confirmation required.",
        }

    def initiate_approved_call(self, recipient: str, phone: str) -> Dict:
        ok, err = self._validator.validate_phone(phone)
        if not ok:
            return {"success": False, "verified": False, "initiated": False, "error": err}
        digits = self._validator.normalize_phone_digits(phone)
        tel_uri = f"tel:+{digits}"
        os.startfile(tel_uri)  # type: ignore[attr-defined]
        return {
            "success": True,
            "verified": True,
            "initiated": False,
            "dialer_opened": True,
            "recipient": recipient,
            "phone": digits,
            "placeholder": False,
            "note": (
                f"Opened Windows calling interface for {recipient} (+{digits}). "
                "Confirm the call inside the dialer app."
            ),
        }
