from typing import Any, Dict, List

from app.brain.task_decomposer import TaskDecomposer
from app.core.exceptions import SecurityPolicyError
from app.orchestrator.task_scheduler import TaskScheduler
from app.orchestrator.tool_registry import ToolRegistry
from app.orchestrator.workflow_state import WorkflowStep
from app.security.risk_classifier import RiskClassifier


class AdvancedPlanner:
    """Builds validated DAG workflow plans using only registered tools."""

    def __init__(self, registry: ToolRegistry, classifier: RiskClassifier) -> None:
        self._decomposer = TaskDecomposer(registry, classifier)
        self._scheduler = TaskScheduler()

    def build_workflow(self, raw_steps: List[Dict[str, Any]]) -> List[WorkflowStep]:
        steps = self._decomposer.decompose_and_validate(raw_steps)
        ok, err = self._scheduler.validate_dag(steps)
        if not ok:
            raise SecurityPolicyError(err)
        return steps
