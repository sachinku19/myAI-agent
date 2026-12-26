import hashlib
import json
import threading
import time
import uuid
from typing import Dict, Optional

from app.brain.schemas import TaskPlan

DEFAULT_APPROVAL_TTL_SECONDS = 600.0  # 10 minutes


class ConfirmationManager:
    """Issues single-use, time-limited, plan-bound confirmation tokens.

    Guarantees that one user approval can never be reused, expired-approved,
    or applied to a different action/recipient/message.
    """

    def __init__(self, ttl_seconds: float = DEFAULT_APPROVAL_TTL_SECONDS) -> None:
        self._lock = threading.Lock()
        self._ttl_seconds = ttl_seconds
        self._tokens: Dict[str, Dict] = {}

    @staticmethod
    def fingerprint_plan(task_id: str, plan: TaskPlan) -> str:
        canonical = json.dumps(
            {
                "task_id": task_id,
                "steps": [
                    {"tool": s.tool, "arguments": s.arguments}
                    for s in plan.steps
                ],
            },
            sort_keys=True,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def create_pending(self, task_id: str, plan: TaskPlan) -> str:
        token = f"cfm_{uuid.uuid4().hex[:16]}"
        fp = self.fingerprint_plan(task_id, plan)
        expires_at = time.monotonic() + self._ttl_seconds
        with self._lock:
            now = time.monotonic()
            self._tokens = {k: v for k, v in self._tokens.items() if v["expires_at"] > now}
            self._tokens[task_id] = {
                "token": token,
                "fingerprint": fp,
                "expires_at": expires_at,
            }
        return token

    def consume_if_valid(self, task_id: str, plan: TaskPlan, token: Optional[str] = None) -> bool:
        fp = self.fingerprint_plan(task_id, plan)
        with self._lock:
            entry = self._tokens.get(task_id)
            if entry is None:
                return False
            if entry["expires_at"] <= time.monotonic():
                del self._tokens[task_id]
                return False
            if entry["fingerprint"] != fp:
                return False
            if token is not None and entry["token"] != token:
                return False
            # Single-use: consume immediately
            del self._tokens[task_id]
            return True

    def revoke(self, task_id: str) -> None:
        with self._lock:
            self._tokens.pop(task_id, None)
