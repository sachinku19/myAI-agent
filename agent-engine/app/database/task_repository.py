import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pymongo import DESCENDING
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.core.exceptions import DatabaseUnavailableError
from app.database.mongo import MongoManager

logger = logging.getLogger("nova_ai.database.tasks")


class TaskRepository:
    """MongoDB repository persisting NOVA AI commands, plans, results, and approvals."""

    COLLECTION_NAME = "agent_tasks"

    def __init__(self, mongo: MongoManager) -> None:
        self._mongo = mongo
        self._indexes_ensured = False

    def _collection(self):
        return self._mongo.get_database()[self.COLLECTION_NAME]

    def ensure_indexes(self) -> None:
        """Create indexes safely without failing app startup if MongoDB is offline."""
        try:
            col = self._collection()
            col.create_index("task_id", unique=True, name="idx_task_id_unique")
            col.create_index(
                "idempotency_key",
                unique=True,
                sparse=True,
                name="idx_idempotency_key_sparse_unique",
            )
            col.create_index([("created_at", DESCENDING)], name="idx_created_at_desc")
            col.create_index("status", name="idx_status")
            self._indexes_ensured = True
            logger.info("Ensured indexes on MongoDB collection '%s'.", self.COLLECTION_NAME)
        except PyMongoError as exc:
            logger.warning("Could not ensure MongoDB indexes yet: %s", exc)

    def create_task(self, document: Dict[str, Any]) -> Dict[str, Any]:
        if not self._indexes_ensured:
            self.ensure_indexes()
        try:
            col = self._collection()
            doc = dict(document)
            col.insert_one(doc)
            doc.pop("_id", None)
            return doc
        except DuplicateKeyError:
            # Idempotent retry hit
            if document.get("idempotency_key"):
                existing = self.find_by_idempotency_key(document["idempotency_key"])
                if existing:
                    return existing
            raise
        except PyMongoError as exc:
            logger.error("Failed to insert task into MongoDB: %s", exc)
            raise DatabaseUnavailableError("Unable to persist task to local MongoDB.") from exc

    def find_by_task_id(self, task_id: str) -> Optional[Dict[str, Any]]:
        try:
            doc = self._collection().find_one({"task_id": task_id}, {"_id": 0})
            return doc
        except PyMongoError as exc:
            logger.error("Failed to read task '%s' from MongoDB: %s", task_id, exc)
            raise DatabaseUnavailableError("Unable to read task from local MongoDB.") from exc

    def find_by_idempotency_key(self, key: str) -> Optional[Dict[str, Any]]:
        try:
            return self._collection().find_one({"idempotency_key": key}, {"_id": 0})
        except PyMongoError as exc:
            logger.warning("Idempotency lookup failed: %s", exc)
            return None

    def update_task(self, task_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        try:
            payload = dict(updates)
            payload["updated_at"] = datetime.now(timezone.utc).isoformat()
            col = self._collection()
            col.update_one({"task_id": task_id}, {"$set": payload})
            return self.find_by_task_id(task_id)
        except PyMongoError as exc:
            logger.error("Failed to update task '%s' in MongoDB: %s", task_id, exc)
            raise DatabaseUnavailableError("Unable to update task in local MongoDB.") from exc

    def list_tasks(self, limit: int = 50) -> List[Dict[str, Any]]:
        safe_limit = max(1, min(limit, 200))
        try:
            cursor = (
                self._collection()
                .find({}, {"_id": 0})
                .sort("created_at", DESCENDING)
                .limit(safe_limit)
            )
            return list(cursor)
        except PyMongoError as exc:
            logger.error("Failed to list tasks from MongoDB: %s", exc)
            raise DatabaseUnavailableError("Unable to read task history from local MongoDB.") from exc
