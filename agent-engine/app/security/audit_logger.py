import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional

from pymongo import DESCENDING
from pymongo.errors import PyMongoError

from app.database.mongo import MongoManager

logger = logging.getLogger("nova_ai.security.audit")


class AuditLogger:
    """Persists security policy decisions, approvals, rejections, and blocks in MongoDB."""

    COLLECTION_NAME = "security_audit"

    def __init__(self, mongo: Optional[MongoManager] = None) -> None:
        self._mongo = mongo

    def log_event(
        self,
        event_type: str,
        decision: str,
        risk_level: str,
        summary: str,
        task_id: Optional[str] = None,
        input_mode: str = "text",
        tools: Optional[List[str]] = None,
    ) -> None:
        entry: Dict = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            "decision": decision,
            "risk_level": risk_level,
            "summary": (summary or "")[:300],
            "task_id": task_id,
            "input_mode": input_mode,
            "tools": tools or [],
        }
        if self._mongo is None:
            return
        try:
            self._mongo.get_database()[self.COLLECTION_NAME].insert_one(entry)
        except PyMongoError as exc:
            logger.warning("Could not write security audit record: %s", exc)

    def list_events(self, limit: int = 50) -> List[Dict]:
        if self._mongo is None:
            return []
        try:
            cursor = (
                self._mongo.get_database()[self.COLLECTION_NAME]
                .find({}, {"_id": 0})
                .sort("timestamp", DESCENDING)
                .limit(max(1, min(limit, 200)))
            )
            return list(cursor)
        except PyMongoError:
            return []
