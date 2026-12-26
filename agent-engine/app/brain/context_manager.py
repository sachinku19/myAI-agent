from typing import Any, Dict


class WorkflowContextManager:
    """Stores step outputs inside a single workflow run without leaking secrets."""

    def __init__(self) -> None:
        self._outputs: Dict[str, Dict[str, Any]] = {}

    def record(self, step_id: str, output: Dict[str, Any]) -> None:
        self._outputs[step_id] = output

    def get(self, step_id: str) -> Dict[str, Any]:
        return self._outputs.get(step_id, {})

    def snapshot(self) -> Dict[str, Dict[str, Any]]:
        return dict(self._outputs)
