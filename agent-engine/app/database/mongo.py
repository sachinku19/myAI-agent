import logging
import time
from typing import Optional

from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.core.config import Settings
from app.schemas.system import DatabaseStatus

logger = logging.getLogger("nova_ai.database")


class MongoManager:
    """Manages a single reusable PyMongo client for local MongoDB."""

    def __init__(self, settings: Settings) -> None:
        self._uri = settings.mongodb_uri
        self._db_name = settings.mongodb_db_name
        self._timeout_ms = settings.mongodb_server_selection_timeout_ms
        self._client: Optional[MongoClient] = None

    def connect(self) -> None:
        """Initialize the MongoClient instance and attempt a startup ping."""
        if self._client is None:
            self._client = MongoClient(
                self._uri,
                serverSelectionTimeoutMS=self._timeout_ms,
                connectTimeoutMS=self._timeout_ms,
                socketTimeoutMS=self._timeout_ms,
            )
            logger.info("Initialized MongoDB client for database '%s'", self._db_name)

        status = self.check_connection()
        if status.status == "connected":
            logger.info(
                "Connected to local MongoDB database '%s' (latency=%sms)",
                self._db_name,
                status.latency_ms,
            )
        else:
            logger.warning(
                "Local MongoDB not reachable at startup for database '%s': %s",
                self._db_name,
                status.error,
            )

    def close(self) -> None:
        """Close the MongoClient cleanly."""
        if self._client is not None:
            self._client.close()
            self._client = None
            logger.info("Closed MongoDB client connection.")

    def get_database(self) -> Database:
        """Return the configured MongoDB database handle."""
        if self._client is None:
            self._client = MongoClient(
                self._uri,
                serverSelectionTimeoutMS=self._timeout_ms,
                connectTimeoutMS=self._timeout_ms,
                socketTimeoutMS=self._timeout_ms,
            )
        return self._client[self._db_name]

    def check_connection(self) -> DatabaseStatus:
        """Verify local MongoDB availability via admin ping command."""
        start = time.perf_counter()
        try:
            db = self.get_database()
            db.command("ping")
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            return DatabaseStatus(
                status="connected",
                engine="mongodb",
                database=self._db_name,
                latency_ms=elapsed_ms,
                error=None,
            )
        except PyMongoError as exc:
            logger.warning("MongoDB ping failed: %s", exc)
            return DatabaseStatus(
                status="disconnected",
                engine="mongodb",
                database=self._db_name,
                latency_ms=None,
                error="Unable to reach local MongoDB instance.",
            )
