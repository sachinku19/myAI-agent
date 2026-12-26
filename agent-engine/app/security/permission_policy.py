from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional

from app.brain.schemas import IntentType, ParsedIntent, RiskLevel, TaskPlan
from app.security.action_validator import ActionValidator
from app.security.audit_logger import AuditLogger
from app.security.confirmation_manager import ConfirmationManager
from app.security.risk_classifier import RiskClassifier


class PolicyDecisionType(str, Enum):
    ALLOW = "ALLOW"
    REQUIRE_CONFIRMATION = "REQUIRE_CONFIRMATION"
    BLOCK = "BLOCK"


@dataclass(frozen=True)
class PolicyDecision:
    decision: PolicyDecisionType
    risk_level: RiskLevel
    reason: str
    requires_confirmation: bool
    confirmation_preview: Optional[Dict] = None


class PermissionPolicy:
    """Global centralized security policy enforced for every text & voice tool call."""

    def __init__(
        self,
        classifier: Optional[RiskClassifier] = None,
        validator: Optional[ActionValidator] = None,
        confirmations: Optional[ConfirmationManager] = None,
        audit_logger: Optional[AuditLogger] = None,
    ) -> None:
        self.classifier = classifier or RiskClassifier()
        self.validator = validator or ActionValidator()
        self.confirmations = confirmations or ConfirmationManager()
        self.audit = audit_logger or AuditLogger()

    def build_confirmation_preview(self, plan: TaskPlan) -> Dict:
        actions: List[Dict] = []
        for step in plan.steps:
            actions.append(
                {
                    "step_number": step.step_number,
                    "tool": step.tool,
                    "target": step.arguments.get("application")
                    or step.arguments.get("destination_folder")
                    or step.arguments.get("url")
                    or step.arguments.get("recipient")
                    or step.arguments.get("path")
                    or "specified target",
                    "exact_arguments": step.arguments,
                    "description": step.description,
                }
            )
        return {
            "intended_action": plan.intent.value,
            "actions": actions,
            "consequences": "Executing these steps will modify application, file, or external state.",
        }

    def evaluate(
        self,
        user_message: str,
        intent: ParsedIntent,
        plan: TaskPlan,
        input_mode: str = "text",
    ) -> PolicyDecision:
        if self.classifier.is_prohibited_text(user_message):
            reason = "Blocked by security policy: destructive, credential, payment, or security-bypass operations are prohibited."
            self.audit.log_event(
                event_type="policy_check",
                decision="BLOCK",
                risk_level=RiskLevel.HIGH.value,
                summary=reason,
                input_mode=input_mode,
            )
            return PolicyDecision(PolicyDecisionType.BLOCK, RiskLevel.HIGH, reason, False)

        valid, val_err = self.validator.validate_plan(plan)
        if not valid:
            self.audit.log_event(
                event_type="action_validation",
                decision="BLOCK",
                risk_level=RiskLevel.HIGH.value,
                summary=val_err or "Unsafe action arguments.",
                input_mode=input_mode,
                tools=[s.tool for s in plan.steps],
            )
            return PolicyDecision(
                PolicyDecisionType.BLOCK,
                RiskLevel.HIGH,
                val_err or "Unsafe action arguments.",
                False,
            )

        if intent.intent == IntentType.UNSUPPORTED_ACTION:
            reason = intent.unsupported_reason or "This action is not supported by NOVA AI's approved tools."
            return PolicyDecision(PolicyDecisionType.BLOCK, intent.risk_level, reason, False)

        if plan.risk_level == RiskLevel.HIGH or intent.risk_level == RiskLevel.HIGH:
            reason = "Blocked by security policy: HIGH-risk actions cannot be executed by NOVA AI."
            return PolicyDecision(PolicyDecisionType.BLOCK, RiskLevel.HIGH, reason, False)

        if not plan.steps:
            return PolicyDecision(
                PolicyDecisionType.ALLOW,
                RiskLevel.LOW,
                "Informational response requires no tool execution.",
                False,
            )

        step_risks = [self.classifier.classify_tool(s.tool, s.risk_level) for s in plan.steps]
        needs_confirm = (
            any(r == RiskLevel.MEDIUM for r in step_risks)
            or plan.risk_level == RiskLevel.MEDIUM
            or plan.requires_confirmation
            or intent.requires_confirmation
        )

        if needs_confirm:
            return PolicyDecision(
                PolicyDecisionType.REQUIRE_CONFIRMATION,
                RiskLevel.MEDIUM,
                "Explicit user confirmation is required before executing this action.",
                True,
                confirmation_preview=self.build_confirmation_preview(plan),
            )

        return PolicyDecision(
            PolicyDecisionType.ALLOW,
            RiskLevel.LOW,
            "All planned steps are LOW-risk approved tools.",
            False,
        )

    def ensure_user_confirmed(self, user_confirmed: Optional[bool], plan: TaskPlan) -> bool:
        if not plan.requires_confirmation and plan.risk_level == RiskLevel.LOW:
            return True
        return user_confirmed is True
