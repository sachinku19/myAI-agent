from typing import List, Tuple

from app.brain.llm_provider import LLMProvider
from app.brain.prompts import PLANNER_SYSTEM_PROMPT
from app.brain.schemas import (
    IntentType,
    ParsedIntent,
    PlannedStep,
    RawTaskPlan,
    RiskLevel,
    TaskPlan,
    max_risk,
)
from app.core.exceptions import SecurityPolicyError
from app.orchestrator.tool_registry import ToolRegistry


class TaskPlanner:
    """Converts a ParsedIntent into a validated, allowlisted TaskPlan."""

    def __init__(
        self,
        llm_provider: LLMProvider,
        tool_registry: ToolRegistry,
        max_steps: int = 8,
    ) -> None:
        self._llm = llm_provider
        self._registry = tool_registry
        self._max_steps = max_steps

    async def plan(
        self,
        user_message: str,
        parsed_intent: ParsedIntent,
        tools_description: str,
    ) -> Tuple[TaskPlan, str]:
        """Generate and validate a TaskPlan. Returns (TaskPlan, assistant_message)."""
        # Non-executable intents do not invoke tools.
        if parsed_intent.needs_clarification:
            question = (
                parsed_intent.clarification_question
                or "Could you clarify the details of what you'd like me to do?"
            )
            return (
                TaskPlan(
                    intent=parsed_intent.intent,
                    steps=[],
                    risk_level=RiskLevel.LOW,
                    requires_confirmation=False,
                    reasoning="Clarification required before creating an executable plan.",
                ),
                question,
            )

        if parsed_intent.intent == IntentType.UNSUPPORTED_ACTION:
            reason = (
                parsed_intent.unsupported_reason
                or "This request is not supported by the approved tools or is blocked by security policy."
            )
            return (
                TaskPlan(
                    intent=parsed_intent.intent,
                    steps=[],
                    risk_level=parsed_intent.risk_level,
                    requires_confirmation=False,
                    reasoning=reason,
                ),
                reason,
            )

        system_prompt = PLANNER_SYSTEM_PROMPT.replace(
            "{tools_description}", tools_description
        ).replace("{max_steps}", str(self._max_steps))
        user_prompt = (
            f"User request: {user_message}\n"
            f"Parsed intent JSON: {parsed_intent.model_dump_json()}"
        )

        raw_plan = await self._llm.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=RawTaskPlan,
        )

        validated_plan = self.validate_raw_plan(raw_plan, parsed_intent)
        assistant_msg = (raw_plan.assistant_response or "").strip() or self._default_message(
            validated_plan, parsed_intent
        )
        return validated_plan, assistant_msg

    def validate_raw_plan(self, raw_plan: RawTaskPlan, parsed_intent: ParsedIntent) -> TaskPlan:
        """Strictly validate step count, allowlisted tool names, and per-tool schemas."""
        if len(raw_plan.steps) > self._max_steps:
            raise SecurityPolicyError(
                f"Plan exceeded maximum allowed steps ({self._max_steps})."
            )

        if raw_plan.intent == IntentType.GENERAL_QUESTION and raw_plan.steps:
            raise SecurityPolicyError("General questions cannot include executable tool steps.")

        if raw_plan.intent == IntentType.UNSUPPORTED_ACTION and raw_plan.steps:
            raise SecurityPolicyError("Unsupported actions cannot include executable tool steps.")

        validated_steps: List[PlannedStep] = []
        risk_levels: List[RiskLevel] = [parsed_intent.risk_level] if not raw_plan.steps else []
        requires_confirmation = False

        for idx, raw_step in enumerate(raw_plan.steps, start=1):
            tool_def = self._registry.get(raw_step.tool)
            if tool_def is None:
                raise SecurityPolicyError(
                    f"Tool '{raw_step.tool}' is not in the approved tool allowlist."
                )

            validated_args = self._registry.validate_arguments(tool_def.name, raw_step.arguments)
            risk_levels.append(tool_def.risk_level)
            step_confirm = tool_def.requires_confirmation or (tool_def.risk_level == RiskLevel.MEDIUM)
            if step_confirm:
                requires_confirmation = True

            validated_steps.append(
                PlannedStep(
                    step_number=idx,
                    tool=tool_def.name,
                    arguments=validated_args,
                    description=raw_step.description or tool_def.description,
                    risk_level=tool_def.risk_level,
                    requires_confirmation=step_confirm,
                )
            )

        overall_risk = max_risk(risk_levels) if validated_steps else parsed_intent.risk_level
        if overall_risk == RiskLevel.MEDIUM and validated_steps:
            requires_confirmation = True

        return TaskPlan(
            intent=raw_plan.intent,
            steps=validated_steps,
            risk_level=overall_risk,
            requires_confirmation=requires_confirmation,
            reasoning=raw_plan.reasoning,
        )

    @staticmethod
    def _default_message(plan: TaskPlan, intent: ParsedIntent) -> str:
        if not plan.steps:
            return intent.summary
        if plan.requires_confirmation:
            return f"I prepared a {len(plan.steps)}-step plan that requires your confirmation before running."
        return f"Prepared a {len(plan.steps)}-step plan for: {intent.summary}."
