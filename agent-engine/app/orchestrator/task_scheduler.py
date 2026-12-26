from typing import List, Set, Tuple

from app.orchestrator.workflow_state import StepStatus, WorkflowStep


class TaskScheduler:
    """Resolves dependency-ready workflow steps and detects cycles."""

    def validate_dag(self, steps: List[WorkflowStep]) -> Tuple[bool, str]:
        ids = {s.step_id for s in steps}
        if len(ids) != len(steps):
            return False, "Duplicate step_id detected in workflow."

        for s in steps:
            for dep in s.depends_on:
                if dep not in ids:
                    return False, f"Step '{s.step_id}' depends on unknown step '{dep}'."

        # Kahn's cycle check
        indegree = {s.step_id: len(s.depends_on) for s in steps}
        adj = {s.step_id: [] for s in steps}
        for s in steps:
            for dep in s.depends_on:
                adj[dep].append(s.step_id)

        queue = [sid for sid, deg in indegree.items() if deg == 0]
        visited = 0
        while queue:
            cur = queue.pop(0)
            visited += 1
            for nxt in adj[cur]:
                indegree[nxt] -= 1
                if indegree[nxt] == 0:
                    queue.append(nxt)

        if visited != len(steps):
            return False, "Cyclic dependency detected in workflow steps."
        return True, ""

    def next_ready_batch(self, steps: List[WorkflowStep]) -> List[WorkflowStep]:
        completed_ids: Set[str] = {s.step_id for s in steps if s.status == StepStatus.COMPLETED}
        ready = [
            s
            for s in steps
            if s.status == StepStatus.PENDING and all(dep in completed_ids for dep in s.depends_on)
        ]
        ready.sort(key=lambda s: s.priority)
        if not ready:
            return []

        # Group independent parallel-safe LOW-risk steps together
        parallel_batch = [
            s for s in ready if s.parallel_safe and s.risk_level == "LOW" and not s.requires_confirmation
        ]
        if len(parallel_batch) > 1:
            return parallel_batch
        return [ready[0]]
