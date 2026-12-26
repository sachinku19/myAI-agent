from unittest.mock import patch

from app.brain.schemas import IntentType, PlannedStep, RiskLevel, TaskPlan
from app.security.confirmation_manager import ConfirmationManager
from app.tools.communication.call_manager import CallManager
from app.tools.communication.communication_validator import CommunicationValidator
from app.tools.communication.email_manager import EmailManager
from app.tools.communication.recipient_resolver import RecipientResolver
from app.tools.communication.whatsapp_manager import WhatsAppManager
from app.tools.media.media_player import MediaPlayerController


def test_media_player_controls_play_pause_resume_stop_volume():
    player = MediaPlayerController()
    with patch("app.tools.media.media_player._send_vk") as mock_vk:
        assert player.control("pause")["success"] is True
        assert player.control("resume")["success"] is True
        assert player.control("stop")["success"] is True
        assert player.control("volume_up", steps=2)["success"] is True
        assert player.control("invalid_action")["success"] is False
        assert mock_vk.call_count >= 5


def test_communication_validator_and_ambiguous_recipient():
    val = CommunicationValidator()
    assert val.validate_phone("+91 9876543210")[0] is True
    assert val.validate_phone("not-a-phone")[0] is False
    assert val.validate_email("rahul@example.com")[0] is True
    assert val.validate_email("bad-email")[0] is False
    assert val.validate_message_text("Your OTP is 123456")[0] is False
    assert val.validate_message_text("I will arrive at 5 PM.")[0] is True

    resolver = RecipientResolver(val)
    contacts = [
        {"name": "Rahul Sharma", "phone": "+919876543210"},
        {"name": "Rahul Verma", "phone": "+919999999999"},
    ]
    ambiguous = resolver.resolve("Rahul", contacts=contacts, channel="whatsapp")
    assert ambiguous["resolved"] is False
    assert ambiguous["ambiguous"] is True


def test_whatsapp_prepare_and_approved_handoff_honesty():
    wa = WhatsAppManager()
    # Missing phone asks for clarification
    missing = wa.prepare_message("Rahul", "I will arrive at 5 PM.")
    assert missing["success"] is False
    assert missing["needs_clarification"] is True

    # Valid prepare does NOT send
    prep = wa.prepare_message("Rahul", "I will arrive at 5 PM.", phone="+919876543210")
    assert prep["success"] is True
    assert prep["sent"] is False
    assert prep["delivery_verified"] is False
    assert prep["preview"]["recipient"] == "Rahul"

    # Blocks secret OTP message
    blocked = wa.prepare_message("Rahul", "My password is secret123", phone="+919876543210")
    assert blocked["success"] is False

    # Approved handoff opens URL (mocked) and honestly reports delivery_verified=False
    with patch("os.startfile") as mock_start:
        sent = wa.send_approved_message("Rahul", "+919876543210", "I will arrive at 5 PM.")
        assert sent["success"] is True
        assert sent["draft_opened"] is True
        assert sent["delivery_verified"] is False
        mock_start.assert_called_once()


def test_approval_tamper_rejection_for_recipient_and_message():
    cm = ConfirmationManager()
    original = TaskPlan(
        intent=IntentType.MULTI_STEP_TASK,
        steps=[
            PlannedStep(
                step_number=1,
                tool="whatsapp_send_message",
                arguments={"recipient": "Rahul", "phone": "+919876543210", "message": "Arriving at 5 PM"},
            )
        ],
        risk_level=RiskLevel.MEDIUM,
        requires_confirmation=True,
    )
    changed_recipient = TaskPlan(
        intent=IntentType.MULTI_STEP_TASK,
        steps=[
            PlannedStep(
                step_number=1,
                tool="whatsapp_send_message",
                arguments={"recipient": "Other", "phone": "+911111111111", "message": "Arriving at 5 PM"},
            )
        ],
        risk_level=RiskLevel.MEDIUM,
        requires_confirmation=True,
    )
    changed_message = TaskPlan(
        intent=IntentType.MULTI_STEP_TASK,
        steps=[
            PlannedStep(
                step_number=1,
                tool="whatsapp_send_message",
                arguments={"recipient": "Rahul", "phone": "+919876543210", "message": "Send $500"},
            )
        ],
        risk_level=RiskLevel.MEDIUM,
        requires_confirmation=True,
    )

    token = cm.create_pending("task_wa_1", original)
    assert cm.consume_if_valid("task_wa_1", changed_recipient, token) is False
    assert cm.consume_if_valid("task_wa_1", changed_message, token) is False
    assert cm.consume_if_valid("task_wa_1", original, token) is True
    # Single-use replay rejected
    assert cm.consume_if_valid("task_wa_1", original, token) is False


def test_email_and_call_drafts_never_auto_send():
    email = EmailManager()
    draft = email.prepare_draft("test@example.com", "Project Update", "Phase 8 is ready.")
    assert draft["success"] is True
    assert draft["sent"] is False

    call = CallManager()
    call_prev = call.prepare_call("Sister", "+919876543210")
    assert call_prev["success"] is True
    assert call_prev["initiated"] is False


def test_phase8_tools_registered_with_mandatory_confirmations(client):
    tools = {t["name"]: t for t in client.get("/api/v1/agent/tools").json()}

    # LOW-risk media allowed without confirmation
    for low_tool in ("media_search", "media_play", "media_control", "media_status", "whatsapp_prepare", "email_prepare", "call_prepare"):
        assert tools[low_tool]["risk_level"] == "LOW"
        assert tools[low_tool]["requires_confirmation"] is False

    # External-impact tools MUST require explicit user confirmation
    for ext_tool in ("whatsapp_send_message", "send_email", "make_call"):
        assert tools[ext_tool]["risk_level"] == "MEDIUM"
        assert tools[ext_tool]["requires_confirmation"] is True
