import os
from typing import Dict
from urllib.parse import quote

from app.tools.communication.communication_validator import CommunicationValidator
from app.tools.communication.message_builder import MessageBuilder


class EmailManager:
    """Safe email draft composer & official mailto: handoff (never simulates SMTP delivery)."""

    def __init__(self) -> None:
        self._validator = CommunicationValidator()
        self._builder = MessageBuilder()

    def prepare_draft(self, to: str, subject: str, body: str) -> Dict:
        ok_email, email_err = self._validator.validate_email(to)
        if not ok_email:
            return {"success": False, "verified": False, "error": email_err}
        ok_body, body_err = self._validator.validate_message_text(body)
        if not ok_body:
            return {"success": False, "verified": False, "error": body_err}

        clean_subj = (subject or "").strip() or "(No subject)"
        preview = self._builder.build_email_preview(to.strip(), clean_subj, body.strip())
        return {
            "success": True,
            "verified": True,
            "draft": True,
            "sent": False,
            "preview": preview,
            "placeholder": False,
            "note": f"Prepared email draft to {to.strip()} (Subject: '{clean_subj}').",
        }

    def open_approved_email(self, to: str, subject: str, body: str) -> Dict:
        ok_email, email_err = self._validator.validate_email(to)
        if not ok_email:
            return {"success": False, "verified": False, "sent": False, "error": email_err}
        ok_body, body_err = self._validator.validate_message_text(body)
        if not ok_body:
            return {"success": False, "verified": False, "sent": False, "error": body_err}

        mailto = f"mailto:{to.strip()}?subject={quote((subject or '').strip())}&body={quote(body.strip())}"
        os.startfile(mailto)  # type: ignore[attr-defined]
        return {
            "success": True,
            "verified": True,
            "sent": False,
            "draft_opened": True,
            "delivery_verified": False,
            "to": to.strip(),
            "subject": (subject or "").strip(),
            "placeholder": False,
            "note": (
                f"Opened pre-filled email draft to {to.strip()} in your default mail client. "
                "No email was sent automatically; press Send after reviewing."
            ),
        }
