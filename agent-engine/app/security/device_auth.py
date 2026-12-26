import hashlib
import secrets
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from pymongo.errors import PyMongoError

from app.database.mongo import MongoManager


class RateLimiter:
    """Simple sliding-window in-memory rate limiter."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60) -> None:
        self._max = max_requests
        self._window = window_seconds
        self._lock = threading.Lock()
        self._hits: Dict[str, deque] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            dq = self._hits[key]
            while dq and now - dq[0] > self._window:
                dq.popleft()
            if len(dq) >= self._max:
                return False
            dq.append(now)
            return True


class DeviceAuthManager:
    """Manages local pairing codes, registered Android devices, and hashed bearer tokens."""

    COLLECTION_NAME = "nova_devices"

    def __init__(self, mongo: MongoManager, token_ttl_hours: int = 24) -> None:
        self._mongo = mongo
        self._token_ttl_hours = token_ttl_hours
        self._lock = threading.Lock()
        self._pairing_codes: Dict[str, float] = {}  # code -> expiry monotonic
        self.rate_limiter = RateLimiter(max_requests=60, window_seconds=60)

    def _collection(self):
        return self._mongo.get_database()[self.COLLECTION_NAME]

    @staticmethod
    def _hash_token(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def ensure_indexes(self) -> None:
        try:
            col = self._collection()
            col.create_index("device_id", unique=True, name="idx_device_id_unique")
            col.create_index("token_hash", unique=True, sparse=True, name="idx_token_hash_unique")
        except PyMongoError:
            pass

    def issue_pairing_code(self, ttl_seconds: int = 300) -> Dict:
        code = f"{secrets.randbelow(900000) + 100000}"
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)
        with self._lock:
            # Prune expired codes
            now_m = time.monotonic()
            self._pairing_codes = {k: v for k, v in self._pairing_codes.items() if v > now_m}
            self._pairing_codes[code] = now_m + ttl_seconds
        return {
            "pairing_code": code,
            "expires_at": expires_at.isoformat(),
            "ttl_seconds": ttl_seconds,
        }

    def pair_device(self, pairing_code: str, device_name: str, platform: str = "android") -> Optional[Dict]:
        clean_code = (pairing_code or "").strip()
        with self._lock:
            expiry = self._pairing_codes.get(clean_code)
            if expiry is None or expiry <= time.monotonic():
                self._pairing_codes.pop(clean_code, None)
                return None
            # Single-use pairing code
            del self._pairing_codes[clean_code]

        raw_token = f"nova_{secrets.token_urlsafe(32)}"
        token_hash = self._hash_token(raw_token)
        device_id = f"dev_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(hours=self._token_ttl_hours)

        record = {
            "device_id": device_id,
            "device_name": (device_name or "Android Device").strip()[:80],
            "platform": (platform or "android").strip()[:32],
            "token_hash": token_hash,
            "revoked": False,
            "created_at": now.isoformat(),
            "expires_at": expires_at.isoformat(),
        }
        self._collection().insert_one(record)
        return {
            "device_id": device_id,
            "device_name": record["device_name"],
            "access_token": raw_token,
            "token_type": "bearer",
            "expires_at": record["expires_at"],
        }

    def verify_token(self, raw_token: str) -> Optional[Dict]:
        if not raw_token or not raw_token.startswith("nova_"):
            return None
        token_hash = self._hash_token(raw_token)
        doc = self._collection().find_one({"token_hash": token_hash}, {"_id": 0, "token_hash": 0})
        if not doc or doc.get("revoked"):
            return None
        try:
            exp = datetime.fromisoformat(doc["expires_at"])
            if exp <= datetime.now(timezone.utc):
                return None
        except Exception:
            return None
        return doc

    def revoke_token(self, raw_token: str) -> bool:
        if not raw_token:
            return False
        token_hash = self._hash_token(raw_token)
        res = self._collection().update_one(
            {"token_hash": token_hash},
            {"$set": {"revoked": True}},
        )
        return res.modified_count > 0

    def list_devices(self) -> List[Dict]:
        cursor = self._collection().find({}, {"_id": 0, "token_hash": 0})
        return list(cursor)
