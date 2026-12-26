from typing import List, Tuple

from app.orchestrator.workflow_state import StepStatus, WorkflowStatus, WorkflowStep


class TaskEvaluator:
    """Evaluates overall workflow status from its step states."""

    def evaluate(
        self,
        steps: List[WorkflowStep],
        cancelled: bool = False,
        paused: bool = False,
    ) -> Tuple[WorkflowStatus, str]:
        if cancelled:
            return WorkflowStatus.CANCELLED, "Workflow cancelled by user."
        if any(s.status == StepStatus.WAITING_APPROVAL for s in steps):
            waiting = [s.tool for s in steps if s.status == StepStatus.WAITING_APPROVAL]
            return (
                WorkflowStatus.WAITING_APPROVAL,
                f"Paused awaiting explicit user approval for: {', '.join(waiting)}.",
            )
        if paused and any(s.status == StepStatus.PENDING for s in steps):
            return WorkflowStatus.PAUSED, "Workflow paused by user."

        failed = [s for s in steps if s.status == StepStatus.FAILED]
        completed = [s for s in steps if s.status == StepStatus.COMPLETED]
        if failed:
            return (
                WorkflowStatus.FAILED,
                f"Workflow finished with failure: {len(completed)} completed, {len(failed)} failed.",
            )
        if len(completed) == len(steps):
            return WorkflowStatus.COMPLETED, f"Workflow completed ({len(completed)}/{len(steps)} steps)."
        return WorkflowStatus.RUNNING, f"Workflow in progress ({len(completed)}/{len(steps)} completed)."
