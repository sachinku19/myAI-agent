import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.brain.context_engine import ContextEngine
from app.brain.fast_path import FastPathRouter
from app.brain.intent import IntentAnalyzer, format_tools_for_prompt
from app.brain.planner import TaskPlanner
from app.brain.schemas import IntentType, StepExecutionResult, TaskPlan, TaskStatus
from app.brain.unified_brain import UnifiedBrain
from app.core.exceptions import TaskNotFoundError, TaskStateError
from app.database.task_repository import TaskRepository
from app.orchestrator.executor import PlanExecutor
from app.orchestrator.tool_registry import ToolRegistry
from app.security.permissions import PermissionPolicy, PolicyDecisionType


class TaskManager:
    """Coordinates context retrieval, understanding, planning, security gating, persistence, and execution."""

    def __init__(
        self,
        intent_analyzer: IntentAnalyzer,
        planner: TaskPlanner,
        tool_registry: ToolRegistry,
        policy: PermissionPolicy,
        executor: PlanExecutor,
        repository: TaskRepository,
        context_engine: Optional[ContextEngine] = None,
    ) -> None:
        self._intent_analyzer = intent_analyzer
        self._planner = planner
        self._registry = tool_registry
        self._policy = policy
        self._executor = executor
        self._repository = repository
        self._context = context_engine
        self._fast_path = FastPathRouter()
        llm = getattr(intent_analyzer, "_llm", None)
        self._unified = UnifiedBrain(llm) if llm is not None else None

    async def handle_chat(
        self,
        user_message: str,
        idempotency_key: Optional[str] = None,
        input_mode: str = "text",
        stt_confidence: Optional[float] = None,
    ) -> Dict[str, Any]:
        if idempotency_key:
            existing = self._repository.find_by_idempotency_key(idempotency_key)
            if existing:
                return existing

        fast = self._fast_path.match(user_message)
        if fast is not None:
            parsed_intent, plan, assistant_message = fast
        else:
            context_text = ""
            if self._context is not None:
                ctx = self._context.build_context(user_message)
                context_text = ctx.get("text", "")

            enriched_message = (
                f"Context from approved memory and recent history:\n{context_text}\n\nUser request: {user_message}"
                if context_text
                else user_message
            )

            tools_description = format_tools_for_prompt(self._registry.list_public_tools())
            if self._unified is not None and not hasattr(self._intent_analyzer._llm, "_responses"):
                unified = await self._unified.understand_and_plan(enriched_message, tools_description)
                parsed_intent = self._intent_analyzer._post_process(unified.intent)
                plan = self._planner.validate_raw_plan(unified.plan, parsed_intent)
                assistant_message = (unified.plan.assistant_response or "").strip() or self._planner._default_message(plan, parsed_intent)
            else:
                parsed_intent = await self._intent_analyzer.analyze(enriched_message, tools_description)
                plan, assistant_message = await self._planner.plan(
                    user_message=enriched_message,
                    parsed_intent=parsed_intent,
                    tools_description=tools_description,
                )

        decision = self._policy.evaluate(user_message, parsed_intent, plan, input_mode=input_mode)
        now = datetime.now(timezone.utc).isoformat()
        task_id = f"task_{uuid.uuid4().hex[:12]}"

        status: TaskStatus
        blocked_reason: Optional[str] = None
        results: List[StepExecutionResult] = []
        requires_confirmation = decision.requires_confirmation
        confirmation_preview = decision.confirmation_preview

        if parsed_intent.needs_clarification:
            status = TaskStatus.CLARIFICATION_NEEDED
            requires_confirmation = False
        elif decision.decision == PolicyDecisionType.BLOCK:
            status = TaskStatus.BLOCKED
            blocked_reason = decision.reason
            requires_confirmation = False
            assistant_message = decision.reason
            plan = plan.model_copy(update={"steps": [], "requires_confirmation": False})
        elif parsed_intent.intent == IntentType.GENERAL_QUESTION or not plan.steps:
            status = TaskStatus.ANSWERED
            requires_confirmation = False
        elif decision.decision == PolicyDecisionType.REQUIRE_CONFIRMATION:
            status = TaskStatus.PENDING_CONFIRMATION
            requires_confirmation = True
            self._policy.confirmations.create_pending(task_id, plan)
            self._policy.audit.log_event(
                event_type="confirmation_requested",
                decision="REQUIRE_CONFIRMATION",
                risk_level=plan.risk_level.value,
                summary=f"Confirmation requested for {len(plan.steps)} step(s).",
                task_id=task_id,
                input_mode=input_mode,
                tools=[s.tool for s in plan.steps],
            )
        else:
            status = TaskStatus.RUNNING
            final_status, results = self._executor.execute_plan(plan, user_confirmed=False)
            status = final_status
            assistant_message = self._compose_execution_summary(assistant_message, results)
            self._policy.audit.log_event(
                event_type="tool_execution",
                decision="ALLOW",
                risk_level=plan.risk_level.value,
                summary=assistant_message,
                task_id=task_id,
                input_mode=input_mode,
                tools=[s.tool for s in plan.steps],
            )

        record: Dict[str, Any] = {
            "task_id": task_id,
            "user_message": user_message,
            "input_mode": input_mode,
            "stt_confidence": stt_confidence,
            "intent": parsed_intent.model_dump(),
            "plan": plan.model_dump(),
            "status": status.value,
            "requires_confirmation": requires_confirmation,
            "confirmation_decision": None,
            "confirmation_preview": confirmation_preview,
            "blocked_reason": blocked_reason,
            "response": assistant_message,
            "results": [r.model_dump() for r in results],
            "created_at": now,
            "updated_at": now,
        }
        if idempotency_key:
            record["idempotency_key"] = idempotency_key

        return self._repository.create_task(record)

    def approve_task(self, task_id: str) -> Dict[str, Any]:
        task = self._repository.find_by_task_id(task_id)
        if task is None:
            raise TaskNotFoundError(task_id)

        if task["status"] != TaskStatus.PENDING_CONFIRMATION.value:
            raise TaskStateError(
                f"Task '{task_id}' cannot be approved because its status is '{task['status']}'."
            )

        plan = TaskPlan.model_validate(task["plan"])
        # Single-use plan-bound approval check: prevents replay or approving a different plan
        token_ok = self._policy.confirmations.consume_if_valid(task_id, plan)
        if not token_ok:
            raise TaskStateError(
                f"Confirmation token for '{task_id}' is missing, expired, or already used."
            )

        self._repository.update_task(
            task_id,
            {
                "status": TaskStatus.RUNNING.value,
                "confirmation_decision": "approved",
            },
        )

        final_status, results = self._executor.execute_plan(plan, user_confirmed=True)
        summary = self._compose_execution_summary("Approved and processed.", results)
        self._policy.audit.log_event(
            event_type="confirmation_approved",
            decision="ALLOW",
            risk_level=plan.risk_level.value,
            summary=summary,
            task_id=task_id,
            input_mode=task.get("input_mode", "text"),
            tools=[s.tool for s in plan.steps],
        )

        updated = self._repository.update_task(
            task_id,
            {
                "status": final_status.value,
                "requires_confirmation": False,
                "response": summary,
                "results": [r.model_dump() for r in results],
            },
        )
        return updated or task

    def reject_task(self, task_id: str) -> Dict[str, Any]:
        task = self._repository.find_by_task_id(task_id)
        if task is None:
            raise TaskNotFoundError(task_id)

        if task["status"] != TaskStatus.PENDING_CONFIRMATION.value:
            raise TaskStateError(
                f"Task '{task_id}' cannot be rejected because its status is '{task['status']}'."
            )

        self._policy.confirmations.revoke(task_id)
        self._policy.audit.log_event(
            event_type="confirmation_rejected",
            decision="REJECT",
            risk_level=task.get("plan", {}).get("risk_level", "MEDIUM"),
            summary="Task cancelled by user. No tools executed.",
            task_id=task_id,
            input_mode=task.get("input_mode", "text"),
        )

        updated = self._repository.update_task(
            task_id,
            {
                "status": TaskStatus.REJECTED.value,
                "confirmation_decision": "rejected",
                "requires_confirmation": False,
                "response": "Task cancelled by user. No tools were executed.",
            },
        )
        return updated or task

    def list_tasks(self, limit: int = 50) -> List[Dict[str, Any]]:
        return self._repository.list_tasks(limit=limit)

    def list_tools(self) -> List[Dict[str, Any]]:
        return self._registry.list_public_tools()

    def stop_agent(self) -> Dict[str, Any]:
        return self._executor.request_stop()

    def get_execution_state(self) -> Dict[str, Any]:
        return self._executor.get_state()

    @staticmethod
    def _compose_execution_summary(
        base_message: str, results: List[StepExecutionResult]
    ) -> str:
        if not results:
            return base_message

        has_placeholder = any(r.placeholder for r in results)
        completed = sum(1 for r in results if r.status == "completed")
        failed = sum(1 for r in results if r.status == "failed")

        if failed:
            return f"Execution stopped: {completed} completed, {failed} failed. Review step details for errors."
        if has_placeholder:
            return (
                f"Plan validated ({completed}/{len(results)} steps checked with "
                "placeholder tools — actual Windows execution is scheduled for Phase 3)."
            )
        return f"Completed {completed}/{len(results)} step(s) successfully."
