import time

from app.brain.schemas import IntentType, PlannedStep, RiskLevel, TaskPlan
from app.core.logging import redact_secrets
from app.security.confirmation_manager import ConfirmationManager


def test_secret_redaction_strips_keys_tokens_and_passwords():
    raw = (
        "key=sk-1234567890abcdef12345678 "
        "google=AQ.Ab8RN6JUoxEg246MfLvbRhBEPfy52A "
        "tok=nova_abcdefghijklmnopqrstuvwxyz "
        "Authorization: Bearer super_secret_jwt "
        "password=myTopSecretPassword"
    )
    redacted = redact_secrets(raw)
    assert "sk-1234567890" not in redacted
    assert "AQ.Ab8RN6JU" not in redacted
    assert "nova_abcdefgh" not in redacted
    assert "super_secret_jwt" not in redacted
    assert "myTopSecretPassword" not in redacted


def test_confirmation_token_expires_after_ttl():
    cm = ConfirmationManager(ttl_seconds=0.05)
    plan = TaskPlan(
        intent=IntentType.CLOSE_APPLICATION,
        steps=[PlannedStep(step_number=1, tool="close_application", arguments={"application": "notepad"})],
        risk_level=RiskLevel.MEDIUM,
        requires_confirmation=True,
    )
    token = cm.create_pending("task_ttl", plan)
    time.sleep(0.1)
    assert cm.consume_if_valid("task_ttl", plan, token) is False


def test_restart_invalidates_pending_approvals():
    plan = TaskPlan(
        intent=IntentType.CLOSE_APPLICATION,
        steps=[PlannedStep(step_number=1, tool="close_application", arguments={"application": "chrome"})],
        risk_level=RiskLevel.MEDIUM,
        requires_confirmation=True,
    )
    before_restart = ConfirmationManager()
    token = before_restart.create_pending("task_restart", plan)

    after_restart = ConfirmationManager()
    assert after_restart.consume_if_valid("task_restart", plan, token) is False


def test_recent_logs_endpoint_responds_cleanly(client):
    res = client.get("/api/v1/system/logs/recent")
    assert res.status_code == 200
    body = res.json()
    assert "lines" in body
    assert isinstance(body["lines"], list)
