from typing import Dict, List, Optional

from app.tools.communication.communication_validator import CommunicationValidator


class RecipientResolver:
    """Resolves user-provided recipients without ever guessing ambiguous contacts."""

    def __init__(self, validator: Optional[CommunicationValidator] = None) -> None:
        self._validator = validator or CommunicationValidator()

    def resolve(
        self,
        recipient: str,
        contacts: Optional[List[Dict]] = None,
        channel: str = "whatsapp",
    ) -> Dict:
        raw = (recipient or "").strip()
        if not raw:
            return {
                "resolved": False,
                "ambiguous": False,
                "error": "No recipient specified. Please provide a contact name, phone number, or email.",
            }

        if channel == "email":
            ok, _ = self._validator.validate_email(raw)
            if ok:
                return {"resolved": True, "ambiguous": False, "name": raw, "target": raw, "verified_contact": True}

        if channel in ("whatsapp", "call"):
            ok, _ = self._validator.validate_phone(raw)
            if ok:
                return {
                    "resolved": True,
                    "ambiguous": False,
                    "name": raw,
                    "target": self._validator.normalize_phone_digits(raw),
                    "verified_contact": True,
                }

        matches = []
        needle = raw.lower()
        for c in contacts or []:
            name = (c.get("name") or "").lower()
            if needle in name:
                matches.append(c)

        if len(matches) == 1:
            m = matches[0]
            target = m.get("email") if channel == "email" else m.get("phone", "")
            return {
                "resolved": bool(target),
                "ambiguous": False,
                "name": m.get("name"),
                "target": target,
                "verified_contact": True,
            }
        if len(matches) > 1:
            return {
                "resolved": False,
                "ambiguous": True,
                "candidates": matches,
                "error": f"Multiple contacts match '{raw}'. Please clarify which recipient to use.",
            }

        return {
            "resolved": False,
            "ambiguous": False,
            "name": raw,
            "target": None,
            "verified_contact": False,
            "error": (
                f"Could not resolve a verified {'email' if channel == 'email' else 'phone number'} for '{raw}'. "
                "Please provide the exact number or email."
            ),
        }
