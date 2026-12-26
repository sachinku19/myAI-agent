import concurrent.futures
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from pymongo import DESCENDING
from pymongo.errors import PyMongoError

from app.brain.advanced_planner import AdvancedPlanner
from app.brain.context_manager import WorkflowContextManager
from app.brain.schemas import IntentType, PlannedStep, RiskLevel, TaskPlan
from app.brain.task_evaluator import TaskEvaluator
from app.core.exceptions import TaskNotFoundError, TaskStateError
from app.database.mongo import MongoManager
from app.orchestrator.recovery_manager import RecoveryManager
from app.orchestrator.task_scheduler import TaskScheduler
from app.orchestrator.tool_registry import ToolRegistry
from app.orchestrator.verification import ResultVerifier
from app.orchestrator.workflow_state import (
    StepStatus,
    WorkflowRecord,
    WorkflowStatus,
    WorkflowStep,
)
from app.security.permission_policy import PermissionPolicy


class WorkflowEngine:
    """DAG workflow runner with checkpoints, parallel read-only steps, retries, and approval pauses."""

    COLLECTION_NAME = "nova_workflows"

    def __init__(
        self,
        mongo: MongoManager,
        registry: ToolRegistry,
        policy: PermissionPolicy,
        verifier: Optional[ResultVerifier] = None,
    ) -> None:
        self._mongo = mongo
        self._registry = registry
        self._policy = policy
        self._verifier = verifier or ResultVerifier()
        self._planner = AdvancedPlanner(registry, policy.classifier)
        self._scheduler = TaskScheduler()
        self._recovery = RecoveryManager()
        self._evaluator = TaskEvaluator()
        self._indexes_ensured = False

    def _collection(self):
        return self._mongo.get_database()[self.COLLECTION_NAME]

    def ensure_indexes(self) -> None:
        try:
            col = self._collection()
            col.create_index("workflow_id", unique=True, name="idx_workflow_id_unique")
            col.create_index([("created_at", DESCENDING)], name="idx_workflow_created_desc")
            self._indexes_ensured = True
        except PyMongoError:
            pass

    def _save(self, record: WorkflowRecord) -> Dict:
        record.updated_at = datetime.now(timezone.utc).isoformat()
        doc = record.model_dump()
        if not self._indexes_ensured:
            self.ensure_indexes()
        try:
            self._collection().update_one(
                {"workflow_id": record.workflow_id},
                {"$set": doc},
                upsert=True,
            )
        except PyMongoError:
            pass
        return doc

    def get_workflow(self, workflow_id: str) -> Optional[Dict]:
        try:
            return self._collection().find_one({"workflow_id": workflow_id}, {"_id": 0})
        except PyMongoError:
            return None

    def list_workflows(self, limit: int = 30) -> List[Dict]:
        try:
            cursor = (
                self._collection()
                .find({}, {"_id": 0})
                .sort("created_at", DESCENDING)
                .limit(max(1, min(limit, 100)))
            )
            return list(cursor)
        except PyMongoError:
            return []

    def create_and_run(self, user_request: str, raw_steps: List[Dict]) -> Dict:
        steps = self._planner.build_workflow(raw_steps)
        now = datetime.now(timezone.utc).isoformat()
        record = WorkflowRecord(
            workflow_id=f"wf_{uuid.uuid4().hex[:12]}",
            user_request=user_request.strip(),
            status=WorkflowStatus.RUNNING,
            steps=steps,
            created_at=now,
            updated_at=now,
        )
        self._save(record)
        return self._drive(record)

    def _step_plan(self, step: WorkflowStep) -> TaskPlan:
        return TaskPlan(
            intent=IntentType.MULTI_STEP_TASK,
            steps=[
                PlannedStep(
                    step_number=1,
                    tool=step.tool,
                    arguments=step.arguments,
                    description=step.description,
                    risk_level=RiskLevel(step.risk_level),
                    requires_confirmation=step.requires_confirmation,
                )
            ],
            risk_level=RiskLevel(step.risk_level),
            requires_confirmation=step.requires_confirmation,
        )

    def _approval_key(self, workflow_id: str, step_id: str) -> str:
        return f"{workflow_id}:{step_id}"

    def _execute_single_step(self, step: WorkflowStep) -> None:
        tool_def = self._registry.get(step.tool)
        if tool_def is None:
            step.status = StepStatus.FAILED
            step.error = f"Tool '{step.tool}' is not registered."
            return

        step.status = StepStatus.RUNNING
        step.started_at = datetime.now(timezone.utc).isoformat()

        while True:
            step.attempts += 1
            try:
                args = self._registry.validate_arguments(tool_def.name, step.arguments)
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    output = pool.submit(tool_def.handler, args).result(timeout=tool_def.timeout_seconds)
                verified, msg = self._verifier.verify(tool_def.name, output, placeholder=tool_def.placeholder)
                if verified:
                    step.status = StepStatus.COMPLETED
                    step.output = output
                    step.error = None
                    step.completed_at = datetime.now(timezone.utc).isoformat()
                    return
                err_msg = msg
            except concurrent.futures.TimeoutError:
                err_msg = f"Tool '{tool_def.name}' timed out after {tool_def.timeout_seconds}s."
            except Exception as exc:
                err_msg = str(exc)

            if not self._recovery.should_retry(step, err_msg):
                step.status = StepStatus.FAILED
                step.error = err_msg
                step.completed_at = datetime.now(timezone.utc).isoformat()
                return

    def _drive(self, record: WorkflowRecord, approved_step_id: Optional[str] = None) -> Dict:
        ctx = WorkflowContextManager()
        while True:
            if record.cancel_requested:
                for s in record.steps:
                    if s.status in (StepStatus.PENDING, StepStatus.WAITING_APPROVAL):
                        s.status = StepStatus.CANCELLED
                break

            if record.paused:
                break

            batch = self._scheduler.next_ready_batch(record.steps)
            if not batch:
                break

            # Gate confirmation-required steps BEFORE execution
            first = batch[0]
            if first.requires_confirmation and first.step_id != approved_step_id:
                first.status = StepStatus.WAITING_APPROVAL
                key = self._approval_key(record.workflow_id, first.step_id)
                self._policy.confirmations.create_pending(key, self._step_plan(first))
                self._policy.audit.log_event(
                    event_type="workflow_confirmation_requested",
                    decision="REQUIRE_CONFIRMATION",
                    risk_level=first.risk_level,
                    summary=f"Workflow step '{first.step_id}' ({first.tool}) requires approval.",
                    task_id=key,
                    tools=[first.tool],
                )
                break

            # Clear one-time approved_step_id immediately so it cannot apply to any other step
            if first.step_id == approved_step_id:
                approved_step_id = None

            if len(batch) > 1:
                with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(batch), 4)) as pool:
                    futures = [pool.submit(self._execute_single_step, step) for step in batch]
                    for fut in futures:
                        fut.result()
            else:
                self._execute_single_step(first)

            for step in batch:
                if step.status == StepStatus.COMPLETED:
                    ctx.record(step.step_id, step.output)
                elif step.status == StepStatus.FAILED:
                    self._recovery.mark_dependents_skipped(record.steps, step.step_id)

            self._save(record)

        status, summary = self._evaluator.evaluate(
            record.steps,
            cancelled=record.cancel_requested,
            paused=record.paused,
        )
        record.status = status
        record.summary = summary
        return self._save(record)

    def approve_step(self, workflow_id: str, step_id: str) -> Dict:
        raw = self.get_workflow(workflow_id)
        if raw is None:
            raise TaskNotFoundError(workflow_id)
        record = WorkflowRecord.model_validate(raw)
        target = next((s for s in record.steps if s.step_id == step_id), None)
        if target is None:
            raise TaskNotFoundError(step_id)
        if target.status != StepStatus.WAITING_APPROVAL:
            raise TaskStateError(f"Step '{step_id}' is not waiting for approval.")

        key = self._approval_key(workflow_id, step_id)
        if not self._policy.confirmations.consume_if_valid(key, self._step_plan(target)):
            raise TaskStateError("Approval token is missing, tampered, or already consumed.")

        target.status = StepStatus.PENDING
        record.status = WorkflowStatus.RUNNING
        self._policy.audit.log_event(
            event_type="workflow_step_approved",
            decision="ALLOW",
            risk_level=target.risk_level,
            summary=f"Approved workflow step '{step_id}' ({target.tool}).",
            task_id=key,
            tools=[target.tool],
        )
        return self._drive(record, approved_step_id=step_id)

    def pause(self, workflow_id: str) -> Dict:
        raw = self.get_workflow(workflow_id)
        if raw is None:
            raise TaskNotFoundError(workflow_id)
        record = WorkflowRecord.model_validate(raw)
        record.paused = True
        record.status = WorkflowStatus.PAUSED
        record.summary = "Workflow paused by user."
        return self._save(record)

    def resume(self, workflow_id: str) -> Dict:
        raw = self.get_workflow(workflow_id)
        if raw is None:
            raise TaskNotFoundError(workflow_id)
        record = WorkflowRecord.model_validate(raw)
        if record.cancel_requested:
            raise TaskStateError("Cannot resume a cancelled workflow.")
        record.paused = False
        record.status = WorkflowStatus.RUNNING
        return self._drive(record)

    def cancel(self, workflow_id: str) -> Dict:
        raw = self.get_workflow(workflow_id)
        if raw is None:
            raise TaskNotFoundError(workflow_id)
        record = WorkflowRecord.model_validate(raw)
        record.cancel_requested = True
        for s in record.steps:
            if s.status in (StepStatus.PENDING, StepStatus.WAITING_APPROVAL):
                self._policy.confirmations.revoke(self._approval_key(workflow_id, s.step_id))
                s.status = StepStatus.CANCELLED
        record.status = WorkflowStatus.CANCELLED
        record.summary = "Workflow cancelled by user."
        return self._save(record)
