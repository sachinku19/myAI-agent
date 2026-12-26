import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from app.tools.files.folder_manager import FolderManager

SKIP_DIRS = {"node_modules", ".git", "__pycache__", ".venv", "venv", "$recycle.bin"}


class FileSearchService:
    """Fast, read-only search inside approved user directories (never searches system dirs)."""

    def __init__(self, folder_manager: Optional[FolderManager] = None) -> None:
        self._folders = folder_manager or FolderManager()

    def search_files(
        self,
        query: str = "",
        location: str = "Downloads",
        file_type: Optional[str] = None,
        sort_by: str = "modified_desc",
        limit: int = 20,
        max_depth: int = 2,
        time_budget_seconds: float = 8.0,
    ) -> Dict:
        root = self._folders.resolve_folder(location)
        if root is None:
            return {
                "success": False,
                "verified": False,
                "location": location,
                "error": f"Search location '{location}' is not an approved user directory.",
            }
        if not root.is_dir():
            return {
                "success": False,
                "verified": False,
                "location": str(root),
                "error": f"Directory '{root}' does not exist.",
            }

        clean_query = query.strip().lower()
        clean_ext = None
        if file_type:
            raw_ext = file_type.strip().lower()
            clean_ext = raw_ext if raw_ext.startswith(".") else f".{raw_ext}"

        deadline = time.monotonic() + time_budget_seconds
        matches: List[Dict] = []
        partial = False

        # Iterative BFS walk with depth limit & skip list for fast Downloads scanning
        stack: List[tuple[Path, int]] = [(root, 0)]
        while stack:
            if time.monotonic() >= deadline:
                partial = True
                break
            current_dir, depth = stack.pop()
            try:
                with os.scandir(current_dir) as entries:
                    for entry in entries:
                        if time.monotonic() >= deadline:
                            partial = True
                            break
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                if depth < max_depth and entry.name.lower() not in SKIP_DIRS:
                                    stack.append((Path(entry.path), depth + 1))
                                continue
                            if not entry.is_file(follow_symlinks=False):
                                continue
                            name = entry.name
                            lower_name = name.lower()
                            if clean_ext and not lower_name.endswith(clean_ext):
                                continue
                            if clean_query and clean_query not in lower_name:
                                continue
                            stat = entry.stat(follow_symlinks=False)
                            matches.append(
                                {
                                    "name": name,
                                    "path": entry.path,
                                    "size_bytes": stat.st_size,
                                    "extension": Path(name).suffix.lower(),
                                    "modified_at": datetime.fromtimestamp(
                                        stat.st_mtime, tz=timezone.utc
                                    ).isoformat(),
                                    "_mtime": stat.st_mtime,
                                }
                            )
                        except OSError:
                            continue
            except OSError:
                continue

        if sort_by == "name_asc":
            matches.sort(key=lambda m: m["name"].lower())
        else:
            matches.sort(key=lambda m: m["_mtime"], reverse=True)

        results = []
        for item in matches[: max(1, min(limit, 100))]:
            item.pop("_mtime", None)
            results.append(item)

        suffix = " (partial scan — time limit reached)" if partial else ""
        return {
            "success": True,
            "verified": True,
            "location": str(root),
            "query": query,
            "file_type": clean_ext,
            "count": len(results),
            "total_matches": len(matches),
            "files": results,
            "placeholder": False,
            "note": (
                f"Found {len(matches)} matching file(s) in {root}{suffix}."
                if matches
                else f"No matching files found in {root}{suffix}."
            ),
        }
