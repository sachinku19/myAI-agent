import concurrent.futures
import logging
import threading
from typing import Dict, List, Optional, Tuple

from app.brain.schemas import StepExecutionResult, TaskPlan, TaskStatus
from app.core.exceptions import SecurityPolicyError
from app.orchestrator.tool_registry import ToolRegistry
from app.orchestrator.verification import ResultVerifier
from app.security.permissions import PermissionPolicy

logger = logging.getLogger("nova_ai.orchestrator.executor")


class PlanExecutor:
    """Executes validated TaskPlan steps sequentially with timeout, verification, and Stop Agent."""

    def __init__(
        self,
        registry: ToolRegistry,
        verifier: ResultVerifier,
        policy: PermissionPolicy,
    ) -> None:
        self._registry = registry
        self._verifier = verifier
        self._policy = policy
        # Single dedicated thread keeps Playwright sync context thread-affine.
        self._worker = concurrent.futures.ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="nova-tool-worker",
        )
        self._stop_event = threading.Event()
        self._state_lock = threading.Lock()
        self._is_running = False
        self._current_tool: Optional[str] = None
        self._current_step: Optional[int] = None
        self._total_steps = 0

    def request_stop(self) -> Dict:
        """Signal the emergency Stop Agent flag to halt upcoming steps."""
        self._stop_event.set()
        logger.warning("Emergency Stop Agent requested.")
        return self.get_state()

    def clear_stop(self) -> None:
        self._stop_event.clear()

    def get_state(self) -> Dict:
        with self._state_lock:
            return {
                "is_running": self._is_running,
                "stop_requested": self._stop_event.is_set(),
                "current_tool": self._current_tool,
                "current_step": self._current_step,
                "total_steps": self._total_steps,
            }

    def shutdown(self) -> None:
        self._worker.shutdown(wait=False, cancel_futures=True)

    def execute_plan(
        self,
        plan: TaskPlan,
        user_confirmed: bool = False,
    ) -> Tuple[TaskStatus, List[StepExecutionResult]]:
        if not self._policy.ensure_user_confirmed(user_confirmed, plan):
            raise SecurityPolicyError(
                "Plan requires explicit user confirmation before execution."
            )

        self.clear_stop()
        results: List[StepExecutionResult] = []
        failed = False
        stopped = False

        with self._state_lock:
            self._is_running = True
            self._total_steps = len(plan.steps)
            self._current_step = None
            self._current_tool = None

        try:
            for step in plan.steps:
                if self._stop_event.is_set():
                    stopped = True
                    results.append(
                        StepExecutionResult(
                            step_number=step.step_number,
                            tool=step.tool,
                            arguments=step.arguments,
                            status="skipped",
                            placeholder=False,
                            verified=False,
                            message="Stopped by user (Stop Agent).",
                            output={},
                            error="Execution stopped by user.",
                        )
                    )
                    continue

                if failed:
                    results.append(
                        StepExecutionResult(
                            step_number=step.step_number,
                            tool=step.tool,
                            arguments=step.arguments,
                            status="skipped",
                            placeholder=False,
                            verified=False,
                            message="Skipped because a previous step failed.",
                            output={},
                            error=None,
                        )
                    )
                    continue

                tool_def = self._registry.get(step.tool)
                if tool_def is None:
                    failed = True
                    results.append(
                        StepExecutionResult(
                            step_number=step.step_number,
                            tool=step.tool,
                            arguments=step.arguments,
                            status="failed",
                            placeholder=False,
                            verified=False,
                            message=f"Tool '{step.tool}' is not registered.",
                            output={},
                            error="Unapproved tool.",
                        )
                    )
                    continue

                with self._state_lock:
                    self._current_step = step.step_number
                    self._current_tool = tool_def.name

                try:
                    validated_args = self._registry.validate_arguments(tool_def.name, step.arguments)
                    future = self._worker.submit(tool_def.handler, validated_args)
                    output = future.result(timeout=tool_def.timeout_seconds)

                    verified, message = self._verifier.verify(
                        tool_def.name, output, placeholder=tool_def.placeholder
                    )
                    results.append(
                        StepExecutionResult(
                            step_number=step.step_number,
                            tool=tool_def.name,
                            arguments=validated_args,
                            status="completed" if verified else "failed",
                            placeholder=tool_def.placeholder,
                            verified=verified,
                            message=message,
                            output=output,
                            error=None if verified else message,
                        )
                    )
                    if not verified:
                        failed = True
                except concurrent.futures.TimeoutError:
                    failed = True
                    logger.warning(
                        "Step %s (%s) timed out after %ss",
                        step.step_number,
                        tool_def.name,
                        tool_def.timeout_seconds,
                    )
                    results.append(
                        StepExecutionResult(
                            step_number=step.step_number,
                            tool=tool_def.name,
                            arguments=step.arguments,
                            status="failed",
                            placeholder=tool_def.placeholder,
                            verified=False,
                            message=f"Tool '{tool_def.name}' timed out after {tool_def.timeout_seconds}s.",
                            output={},
                            error="Execution timeout.",
                        )
                    )
                except Exception as exc:
                    logger.exception("Step %s (%s) failed: %s", step.step_number, tool_def.name, exc)
                    failed = True
                    results.append(
                        StepExecutionResult(
                            step_number=step.step_number,
                            tool=tool_def.name,
                            arguments=step.arguments,
                            status="failed",
                            placeholder=tool_def.placeholder,
                            verified=False,
                            message=f"Step '{tool_def.name}' failed: {exc}",
                            output={},
                            error=str(exc),
                        )
                    )
        finally:
            with self._state_lock:
                self._is_running = False
                self._current_step = None
                self._current_tool = None
                self._total_steps = 0

        final_status = TaskStatus.FAILED if (failed or stopped) else TaskStatus.COMPLETED
        return final_status, results
