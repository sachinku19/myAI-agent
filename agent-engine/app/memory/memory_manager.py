import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from pymongo import DESCENDING
from pymongo.errors import PyMongoError

from app.core.exceptions import DatabaseUnavailableError, SecurityPolicyError, TaskNotFoundError
from app.database.mongo import MongoManager
from app.memory.memory_schemas import (
    MemoryCategory,
    MemorySettings,
    MemorySettingsUpdate,
)
from app.memory.memory_validator import MemoryValidator


class MemoryManager:
    """Local MongoDB manager for user-approved memories and memory preferences."""

    MEMORIES_COLLECTION = "nova_memories"
    SETTINGS_COLLECTION = "nova_settings"
    SETTINGS_DOC_ID = "memory_settings"

    def __init__(self, mongo: MongoManager, validator: Optional[MemoryValidator] = None) -> None:
        self._mongo = mongo
        self._validator = validator or MemoryValidator()
        self._indexes_ensured = False

    def _memories(self):
        return self._mongo.get_database()[self.MEMORIES_COLLECTION]

    def _settings(self):
        return self._mongo.get_database()[self.SETTINGS_COLLECTION]

    def ensure_indexes(self) -> None:
        try:
            col = self._memories()
            col.create_index("memory_id", unique=True, name="idx_memory_id_unique")
            col.create_index("category", name="idx_memory_category")
            col.create_index([("updated_at", DESCENDING)], name="idx_memory_updated_desc")
            self._indexes_ensured = True
        except PyMongoError:
            pass

    def get_settings(self) -> MemorySettings:
        try:
            doc = self._settings().find_one({"_id": self.SETTINGS_DOC_ID})
            if not doc:
                return MemorySettings()
            doc.pop("_id", None)
            return MemorySettings.model_validate(doc)
        except PyMongoError:
            return MemorySettings()

    def update_settings(self, update: MemorySettingsUpdate) -> MemorySettings:
        current = self.get_settings().model_dump()
        for key, value in update.model_dump(exclude_none=True).items():
            current[key] = value
        try:
            self._settings().update_one(
                {"_id": self.SETTINGS_DOC_ID},
                {"$set": current},
                upsert=True,
            )
            return MemorySettings.model_validate(current)
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Unable to update memory settings in MongoDB.") from exc

    def create_memory(
        self,
        content: str,
        category: MemoryCategory = MemoryCategory.GENERAL,
        tags: Optional[List[str]] = None,
        user_approved: bool = True,
    ) -> Dict:
        settings = self.get_settings()
        if not settings.enabled:
            raise SecurityPolicyError("Memory is currently disabled in settings.")

        ok, err = self._validator.validate_content(content, user_approved=user_approved)
        if not ok:
            raise SecurityPolicyError(err or "Memory write rejected.")

        if not self._indexes_ensured:
            self.ensure_indexes()

        now = datetime.now(timezone.utc).isoformat()
        record = {
            "memory_id": f"mem_{uuid.uuid4().hex[:12]}",
            "content": content.strip(),
            "category": category.value if isinstance(category, MemoryCategory) else str(category),
            "tags": [t.strip().lower() for t in (tags or []) if t.strip()][:10],
            "user_approved": True,
            "created_at": now,
            "updated_at": now,
        }
        try:
            self._memories().insert_one(dict(record))
            return record
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Unable to save memory to local MongoDB.") from exc

    def list_memories(self, category: Optional[str] = None, limit: int = 100) -> List[Dict]:
        query = {"category": category} if category else {}
        try:
            cursor = (
                self._memories()
                .find(query, {"_id": 0})
                .sort("updated_at", DESCENDING)
                .limit(max(1, min(limit, 200)))
            )
            return list(cursor)
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Unable to read memories from MongoDB.") from exc

    def get_memory(self, memory_id: str) -> Optional[Dict]:
        try:
            return self._memories().find_one({"memory_id": memory_id}, {"_id": 0})
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Unable to read memory from MongoDB.") from exc

    def update_memory(
        self,
        memory_id: str,
        content: Optional[str] = None,
        category: Optional[MemoryCategory] = None,
        tags: Optional[List[str]] = None,
    ) -> Dict:
        existing = self.get_memory(memory_id)
        if existing is None:
            raise TaskNotFoundError(memory_id)

        updates: Dict = {"updated_at": datetime.now(timezone.utc).isoformat()}
        if content is not None:
            ok, err = self._validator.validate_content(content, user_approved=True)
            if not ok:
                raise SecurityPolicyError(err or "Invalid memory update.")
            updates["content"] = content.strip()
        if category is not None:
            updates["category"] = category.value
        if tags is not None:
            updates["tags"] = [t.strip().lower() for t in tags if t.strip()][:10]

        try:
            self._memories().update_one({"memory_id": memory_id}, {"$set": updates})
            return self.get_memory(memory_id) or existing
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Unable to update memory in MongoDB.") from exc

    def delete_memory(self, memory_id: str) -> bool:
        try:
            res = self._memories().delete_one({"memory_id": memory_id})
            return res.deleted_count > 0
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Unable to delete memory from MongoDB.") from exc

    def clear_all_memories(self, confirm: bool = False) -> int:
        if not confirm:
            raise SecurityPolicyError("Explicit confirmation (confirm=true) is required to clear all memories.")
        try:
            res = self._memories().delete_many({})
            return int(res.deleted_count)
        except PyMongoError as exc:
            raise DatabaseUnavailableError("Unable to clear memories in MongoDB.") from exc
