from typing import List, Set

from app.orchestrator.workflow_state import StepStatus, WorkflowStep

NON_RETRYABLE_TOOLS: Set[str] = {
    "whatsapp_send_message",
    "send_email",
    "make_call",
    "browser_download",
    "file_move",
    "file_copy",
    "folder_rename",
    "close_application",
}


class RecoveryManager:
    """Retry policy: safe read-only LOW-risk ops may retry; external-impact ops NEVER auto-retry."""

    def should_retry(self, step: WorkflowStep, error_message: str) -> bool:
        if step.tool.strip().lower() in NON_RETRYABLE_TOOLS:
            return False
        if step.risk_level != "LOW" or step.requires_confirmation:
            return False
        if step.attempts >= (step.max_retries + 1):
            return False
        lower = (error_message or "").lower()
        if "blocked" in lower or "permission" in lower or "invalid arguments" in lower:
            return False
        return True

    def mark_dependents_skipped(self, steps: List[WorkflowStep], failed_step_id: str) -> None:
        impacted = {failed_step_id}
        changed = True
        while changed:
            changed = False
            for s in steps:
                if s.step_id not in impacted and s.status == StepStatus.PENDING:
                    if any(dep in impacted for dep in s.depends_on):
                        s.status = StepStatus.SKIPPED
                        s.error = f"Skipped due to upstream step '{failed_step_id}'."
                        impacted.add(s.step_id)
                        changed = True
