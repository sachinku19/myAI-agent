import os
from typing import Dict, Optional
from urllib.parse import quote

from app.tools.communication.communication_validator import CommunicationValidator
from app.tools.communication.message_builder import MessageBuilder
from app.tools.communication.recipient_resolver import RecipientResolver


class WhatsAppManager:
    """Supported-only WhatsApp preparation & user-approved handoff.

    Never reads WhatsApp databases/cookies, never uses unofficial bots/APIs,
    and honestly reports when final Send requires user confirmation inside WhatsApp.
    """

    def __init__(self) -> None:
        self._validator = CommunicationValidator()
        self._resolver = RecipientResolver(self._validator)
        self._builder = MessageBuilder()

    def prepare_message(self, recipient: str, message: str, phone: Optional[str] = None) -> Dict:
        ok_msg, msg_err = self._validator.validate_message_text(message)
        if not ok_msg:
            return {"success": False, "verified": False, "error": msg_err}

        target = phone or recipient
        resolved = self._resolver.resolve(target, channel="whatsapp")
        if not resolved.get("resolved"):
            return {
                "success": False,
                "verified": False,
                "recipient": recipient,
                "message": message.strip(),
                "needs_clarification": True,
                "error": resolved.get("error"),
            }

        digits = self._validator.normalize_phone_digits(resolved["target"])
        preview = self._builder.build_whatsapp_preview(recipient, digits, message.strip())
        return {
            "success": True,
            "verified": True,
            "prepared": True,
            "sent": False,
            "delivery_verified": False,
            "preview": preview,
            "placeholder": False,
            "note": (
                f"Prepared WhatsApp message for {recipient} (+{digits}): \"{message.strip()}\". "
                "Awaiting explicit approval before opening WhatsApp."
            ),
        }

    def send_approved_message(self, recipient: str, phone: str, message: str) -> Dict:
        ok_phone, phone_err = self._validator.validate_phone(phone)
        if not ok_phone:
            return {"success": False, "verified": False, "sent": False, "error": phone_err}
        ok_msg, msg_err = self._validator.validate_message_text(message)
        if not ok_msg:
            return {"success": False, "verified": False, "sent": False, "error": msg_err}

        digits = self._validator.normalize_phone_digits(phone)
        encoded = quote(message.strip())
        web_url = f"https://web.whatsapp.com/send?phone={digits}&text={encoded}"
        try:
            os.startfile(web_url)  # type: ignore[attr-defined]
        except Exception as exc:
            return {"success": False, "verified": False, "sent": False, "error": f"Could not open WhatsApp: {exc}"}

        return {
            "success": True,
            "verified": True,
            "sent": False,
            "draft_opened": True,
            "delivery_verified": False,
            "recipient": recipient,
            "phone": digits,
            "message": message.strip(),
            "handoff_url": web_url,
            "placeholder": False,
            "note": (
                f"Opened pre-filled WhatsApp message draft to {recipient} (+{digits}). "
                "Because WhatsApp does not expose verified automated delivery status for personal accounts, "
                "please review and press Send in WhatsApp."
            ),
        }
