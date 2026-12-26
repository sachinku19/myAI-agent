from typing import Dict


class MessageBuilder:
    """Builds transparent, exact preview objects for user confirmation before sending."""

    def build_whatsapp_preview(self, recipient_name: str, phone: str, message: str) -> Dict:
        return {
            "channel": "whatsapp",
            "recipient": recipient_name,
            "phone": phone,
            "message": message,
            "consequences": (
                "Opens a pre-filled WhatsApp message draft to this exact recipient. "
                "Verify the recipient and press Send inside WhatsApp if prompted."
            ),
        }

    def build_email_preview(self, to: str, subject: str, body: str) -> Dict:
        return {
            "channel": "email",
            "recipient": to,
            "subject": subject,
            "body": body,
            "consequences": "Prepares an email draft addressed to this exact recipient. No email is sent silently.",
        }

    def build_call_preview(self, recipient_name: str, phone: str) -> Dict:
        return {
            "channel": "call",
            "recipient": recipient_name,
            "phone": phone,
            "consequences": "Opens the Windows calling interface (tel:) for this exact number.",
        }
