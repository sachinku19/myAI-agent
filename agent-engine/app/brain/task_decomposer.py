from typing import Any, Dict, List

from app.core.exceptions import SecurityPolicyError
from app.orchestrator.tool_registry import ToolRegistry
from app.orchestrator.workflow_state import WorkflowStep
from app.security.risk_classifier import RiskClassifier


class TaskDecomposer:
    """Normalizes and validates workflow steps against the central ToolRegistry and RiskClassifier."""

    def __init__(self, registry: ToolRegistry, classifier: RiskClassifier) -> None:
        self._registry = registry
        self._classifier = classifier

    def decompose_and_validate(self, raw_steps: List[Dict[str, Any]]) -> List[WorkflowStep]:
        if not raw_steps:
            raise SecurityPolicyError("Workflow must contain at least one step.")
        if len(raw_steps) > 12:
            raise SecurityPolicyError("Workflow exceeds maximum allowed steps (12).")

        validated: List[WorkflowStep] = []
        for idx, item in enumerate(raw_steps, start=1):
            tool_name = str(item.get("tool", "")).strip().lower()
            tool_def = self._registry.get(tool_name)
            if tool_def is None:
                raise SecurityPolicyError(f"Tool '{tool_name}' is not in the approved allowlist.")

            args = self._registry.validate_arguments(tool_def.name, item.get("arguments") or {})
            risk = self._classifier.classify_tool(tool_def.name, tool_def.risk_level)
            requires_confirm = tool_def.requires_confirmation or risk.value == "MEDIUM"

            step = WorkflowStep(
                step_id=str(item.get("step_id") or f"step_{idx}"),
                tool=tool_def.name,
                arguments=args,
                description=str(item.get("description") or tool_def.description),
                depends_on=list(item.get("depends_on") or []),
                priority=int(item.get("priority") or 1),
                parallel_safe=bool(item.get("parallel_safe", False)) and not requires_confirm and risk.value == "LOW",
                requires_confirmation=requires_confirm,
                risk_level=risk.value,
                max_retries=0 if requires_confirm else min(int(item.get("max_retries") or 0), 2),
            )
            validated.append(step)
        return validated
