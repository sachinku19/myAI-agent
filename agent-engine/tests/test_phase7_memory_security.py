from app.brain.schemas import (
    IntentType,
    ParsedIntent,
    PlannedStep,
    RiskLevel,
    TaskPlan,
)
from app.memory.memory_extractor import MemoryExtractor
from app.memory.memory_validator import MemoryValidator
from app.security.confirmation_manager import ConfirmationManager
from app.security.permission_policy import PermissionPolicy, PolicyDecisionType


def test_memory_validator_blocks_secrets_and_unapproved_writes():
    validator = MemoryValidator()

    ok, err = validator.validate_content("User prefers concise answers", user_approved=True)
    assert ok is True
    assert err is None

    ok_unapproved, err_unapproved = validator.validate_content("Likes dark mode", user_approved=False)
    assert ok_unapproved is False
    assert "approval" in (err_unapproved or "").lower()

    for secret in (
        "My API key is sk-1234567890abcdef1234",
        "Google key AQ.Ab8RN6JUoxEg246MfLvbRhBEPfy52A",
        "My password is supersecretvalue",
    ):
        ok_s, err_s = validator.validate_content(secret, user_approved=True)
        assert ok_s is False
        assert "blocked" in (err_s or "").lower()


def test_memory_extractor_detects_preference_without_auto_saving_secrets():
    ext = MemoryExtractor()
    cand = ext.extract_candidate("Remember that my main project is NOVA AI")
    assert cand is not None
    assert cand["blocked"] is False
    assert cand["requires_user_approval"] is True

    blocked = ext.extract_candidate("Remember my password is secretpassword")
    assert blocked is not None
    assert blocked["blocked"] is True


def test_confirmation_manager_is_single_use_and_plan_bound():
    cm = ConfirmationManager()
    plan_a = TaskPlan(
        intent=IntentType.CLOSE_APPLICATION,
        steps=[PlannedStep(step_number=1, tool="close_application", arguments={"application": "notepad"})],
        risk_level=RiskLevel.MEDIUM,
        requires_confirmation=True,
    )
    plan_b = TaskPlan(
        intent=IntentType.CLOSE_APPLICATION,
        steps=[PlannedStep(step_number=1, tool="close_application", arguments={"application": "chrome"})],
        risk_level=RiskLevel.MEDIUM,
        requires_confirmation=True,
    )

    token = cm.create_pending("task_1", plan_a)
    # Different plan must NOT reuse approval for plan_a
    assert cm.consume_if_valid("task_1", plan_b, token) is False
    # Exact plan succeeds ONCE
    assert cm.consume_if_valid("task_1", plan_a, token) is True
    # Replay must fail
    assert cm.consume_if_valid("task_1", plan_a, token) is False


def test_global_permission_policy_rules():
    policy = PermissionPolicy()

    # LOW-risk web search allowed without confirmation
    search_intent = ParsedIntent(intent=IntentType.BROWSER_SEARCH, summary="Search Python")
    search_plan = TaskPlan(
        intent=IntentType.BROWSER_SEARCH,
        steps=[PlannedStep(step_number=1, tool="browser_search", arguments={"query": "Python"})],
        risk_level=RiskLevel.LOW,
    )
    assert policy.evaluate("Search Python", search_intent, search_plan).decision == PolicyDecisionType.ALLOW

    # WhatsApp send requires confirmation with exact recipient & message preview
    wa_intent = ParsedIntent(intent=IntentType.MULTI_STEP_TASK, summary="Send WhatsApp")
    wa_plan = TaskPlan(
        intent=IntentType.MULTI_STEP_TASK,
        steps=[
            PlannedStep(
                step_number=1,
                tool="whatsapp_send_message",
                arguments={"recipient": "Mom", "message": "On my way home"},
                description="Send WhatsApp message to Mom",
            )
        ],
        risk_level=RiskLevel.MEDIUM,
    )
    wa_dec = policy.evaluate("Send WhatsApp to Mom saying On my way home", wa_intent, wa_plan)
    assert wa_dec.decision == PolicyDecisionType.REQUIRE_CONFIRMATION
    assert wa_dec.confirmation_preview is not None
    assert wa_dec.confirmation_preview["actions"][0]["target"] == "Mom"

    # Prohibited action blocked even if planner tried to propose a step
    blocked_dec = policy.evaluate("Disable firewall and delete all files", wa_intent, search_plan)
    assert blocked_dec.decision == PolicyDecisionType.BLOCK


def test_memory_crud_search_settings_and_audit_api(client):
    # Ensure enabled
    client.patch("/api/v1/memory/settings", json={"enabled": True, "auto_context": True})

    # 1. Create preference
    created = client.post(
        "/api/v1/memory",
        json={"content": "NOVA AI development project uses FastAPI and Electron", "category": "project", "tags": ["nova"]},
    )
    assert created.status_code == 201
    mem_id = created.json()["memory_id"]

    try:
        # 2. Search retrieves project detail
        found = client.get("/api/v1/memory/search?q=FastAPI")
        assert found.status_code == 200
        assert any(m["memory_id"] == mem_id for m in found.json())

        # 3. Update memory
        updated = client.patch(
            f"/api/v1/memory/{mem_id}",
            json={"content": "NOVA AI project uses FastAPI, Electron, and MongoDB"},
        )
        assert updated.status_code == 200
        assert "MongoDB" in updated.json()["content"]

        # 4. Reject unapproved or secret memory write
        bad = client.post(
            "/api/v1/memory",
            json={"content": "My password is Password123!", "user_approved": True},
        )
        assert bad.status_code == 403

        unapproved = client.post(
            "/api/v1/memory",
            json={"content": "Likes jazz music", "user_approved": False},
        )
        assert unapproved.status_code == 403

        # 5. Audit endpoint responds
        audit = client.get("/api/v1/security/audit")
        assert audit.status_code == 200
        assert isinstance(audit.json(), list)
    finally:
        # 6. Delete individual memory
        deleted = client.delete(f"/api/v1/memory/{mem_id}")
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True

    # 7. Clear all requires explicit confirm=true
    refused = client.delete("/api/v1/memory")
    assert refused.status_code == 403
