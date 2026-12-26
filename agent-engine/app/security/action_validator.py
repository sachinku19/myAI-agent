from typing import Optional, Tuple

from app.brain.schemas import TaskPlan

PROHIBITED_ARG_PATTERNS = (
    "powershell -enc",
    "cmd.exe /c",
    "eval(",
    "exec(",
    "__import__",
)


class ActionValidator:
    """Validates targets and parameters across every planned tool step."""

    def validate_plan(self, plan: TaskPlan) -> Tuple[bool, Optional[str]]:
        for step in plan.steps:
            raw = str(step.arguments).lower()
            for pat in PROHIBITED_ARG_PATTERNS:
                if pat in raw:
                    return (
                        False,
                        f"Blocked unsafe argument pattern '{pat}' in step {step.step_number} ({step.tool}).",
                    )
        return True, None
