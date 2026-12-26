import hashlib
import os
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from app.tools.files.file_search import SKIP_DIRS, FileSearchService
from app.tools.files.folder_manager import FolderManager


class FileIntelligenceEngine:
    """Advanced read-only file intelligence strictly scoped to user-approved directories."""

    def __init__(self, folder_manager: Optional[FolderManager] = None) -> None:
        self._folders = folder_manager or FolderManager()
        self._search = FileSearchService(self._folders)

    def search(
        self,
        query: str = "",
        location: str = "Downloads",
        file_type: Optional[str] = None,
        sort_by: str = "modified_desc",
        min_size_bytes: Optional[int] = None,
        max_size_bytes: Optional[int] = None,
        limit: int = 20,
    ) -> Dict:
        res = self._search.search_files(
            query=query,
            location=location,
            file_type=file_type,
            sort_by="modified_desc" if sort_by not in ("name_asc", "size_desc") else sort_by,
            limit=100,
        )
        if not res.get("success"):
            return res

        files = res.get("files", [])
        if min_size_bytes is not None:
            files = [f for f in files if (f.get("size_bytes") or 0) >= min_size_bytes]
        if max_size_bytes is not None:
            files = [f for f in files if (f.get("size_bytes") or 0) <= max_size_bytes]

        if sort_by == "size_desc":
            files.sort(key=lambda f: f.get("size_bytes") or 0, reverse=True)
        elif sort_by == "name_asc":
            files.sort(key=lambda f: f.get("name", "").lower())

        trimmed = files[: max(1, min(limit, 100))]
        return {
            **res,
            "count": len(trimmed),
            "total_matches": len(files),
            "files": trimmed,
            "note": f"Found {len(files)} matching file(s) in {res['location']}.",
        }

    def get_metadata(self, path: str) -> Dict:
        resolved = self._folders.resolve_folder(path)
        if resolved is None:
            return {
                "success": False,
                "verified": False,
                "error": f"Path '{path}' is outside user-approved directories.",
            }
        if not resolved.exists():
            return {
                "success": False,
                "verified": False,
                "error": f"Path '{resolved}' does not exist.",
            }
        meta = self._folders.get_metadata_for_path(resolved)
        return {
            "success": True,
            "verified": True,
            "metadata": meta,
            "placeholder": False,
            "note": f"Retrieved metadata for '{resolved.name}'.",
        }

    def find_duplicates(
        self,
        location: str = "Pictures",
        file_type: Optional[str] = None,
        max_files: int = 300,
        time_budget_seconds: float = 10.0,
    ) -> Dict:
        root = self._folders.resolve_folder(location)
        if root is None or not root.is_dir():
            return {
                "success": False,
                "verified": False,
                "error": f"Approved directory '{location}' not found.",
            }

        ext_filter = None
        if file_type:
            raw = file_type.strip().lower()
            ext_filter = raw if raw.startswith(".") else f".{raw}"

        deadline = time.monotonic() + time_budget_seconds
        by_size: Dict[int, List[Path]] = defaultdict(list)
        scanned = 0

        stack = [(root, 0)]
        while stack and scanned < max_files and time.monotonic() < deadline:
            cur, depth = stack.pop()
            try:
                with os.scandir(cur) as entries:
                    for entry in entries:
                        if scanned >= max_files or time.monotonic() >= deadline:
                            break
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                if depth < 2 and entry.name.lower() not in SKIP_DIRS:
                                    stack.append((Path(entry.path), depth + 1))
                                continue
                            if not entry.is_file(follow_symlinks=False):
                                continue
                            if ext_filter and not entry.name.lower().endswith(ext_filter):
                                continue
                            st = entry.stat(follow_symlinks=False)
                            if st.st_size > 0:
                                by_size[st.st_size].append(Path(entry.path))
                                scanned += 1
                        except OSError:
                            continue
            except OSError:
                continue

        # Only hash files sharing the exact same byte size
        by_hash: Dict[str, List[Dict]] = defaultdict(list)
        for size, paths in by_size.items():
            if len(paths) < 2:
                continue
            for p in paths:
                if time.monotonic() >= deadline:
                    break
                digest = self._sha256_file(p)
                if digest:
                    by_hash[digest].append(
                        {
                            "name": p.name,
                            "path": str(p),
                            "size_bytes": size,
                            "modified_at": datetime.fromtimestamp(
                                p.stat().st_mtime, tz=timezone.utc
                            ).isoformat(),
                        }
                    )

        groups = [
            {"sha256": h[:16], "count": len(items), "files": items}
            for h, items in by_hash.items()
            if len(items) > 1
        ]
        return {
            "success": True,
            "verified": True,
            "location": str(root),
            "scanned_files": scanned,
            "duplicate_groups": groups,
            "total_groups": len(groups),
            "placeholder": False,
            "note": (
                f"Scanned {scanned} file(s) in {root}; found {len(groups)} duplicate group(s)."
            ),
        }

    def open_file(self, path: str) -> Dict:
        resolved = self._folders.resolve_folder(path)
        if resolved is None:
            return {
                "success": False,
                "verified": False,
                "error": f"Path '{path}' is outside user-approved directories.",
            }
        if not resolved.is_file():
            return {
                "success": False,
                "verified": False,
                "error": f"File '{resolved}' does not exist.",
            }
        os.startfile(str(resolved))  # type: ignore[attr-defined]
        return {
            "success": True,
            "verified": True,
            "path": str(resolved),
            "name": resolved.name,
            "placeholder": False,
            "note": f"Opened '{resolved.name}' with its default Windows application.",
        }

    @staticmethod
    def _sha256_file(path: Path, chunk_size: int = 65536) -> Optional[str]:
        try:
            h = hashlib.sha256()
            with path.open("rb") as f:
                while True:
                    chunk = f.read(chunk_size)
                    if not chunk:
                        break
                    h.update(chunk)
            return h.hexdigest()
        except OSError:
            return None
