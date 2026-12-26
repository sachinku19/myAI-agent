import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

_EXTRA_APPROVED_DIRS: List[Path] = []


def get_approved_directories() -> Dict[str, Path]:
    """Return user-approved root directories only (never Windows system folders)."""
    home = Path.home()
    roots: Dict[str, Path] = {
        "downloads": home / "Downloads",
        "documents": home / "Documents",
        "desktop": home / "Desktop",
        "pictures": home / "Pictures",
        "music": home / "Music",
        "videos": home / "Videos",
    }
    for extra in _EXTRA_APPROVED_DIRS:
        roots[extra.name.lower()] = extra
    return roots


def add_approved_directory(path: str) -> Optional[Path]:
    candidate = Path(os.path.expandvars(path)).expanduser().resolve()
    system_root = Path(os.environ.get("SystemRoot", r"C:\Windows")).resolve()
    if candidate == system_root or system_root in candidate.parents:
        return None
    if candidate.is_dir() and candidate not in _EXTRA_APPROVED_DIRS:
        _EXTRA_APPROVED_DIRS.append(candidate)
        return candidate
    return None


class FolderManager:
    """Safely open, list, create, rename, move, and copy files within approved folders."""

    def resolve_folder(self, name_or_path: str) -> Optional[Path]:
        if not name_or_path or ".." in Path(name_or_path).parts:
            return None
        approved = get_approved_directories()
        key = name_or_path.strip().lower()
        if key in approved:
            return approved[key].resolve()

        candidate = Path(os.path.expandvars(name_or_path)).expanduser()
        try:
            resolved = candidate.resolve()
        except OSError:
            return None

        for allowed_root in approved.values():
            allowed_resolved = allowed_root.resolve()
            if resolved == allowed_resolved or allowed_resolved in resolved.parents:
                return resolved
        return None

    def open_folder(self, folder: str) -> Dict:
        target = self.resolve_folder(folder)
        if target is None:
            allowed = ", ".join(sorted(get_approved_directories().keys()))
            return {
                "success": False,
                "verified": False,
                "folder": folder,
                "error": f"Folder '{folder}' is outside approved directories ({allowed}).",
            }
        if not target.is_dir():
            return {
                "success": False,
                "verified": False,
                "folder": str(target),
                "error": f"Folder '{target}' does not exist.",
            }

        os.startfile(str(target))  # type: ignore[attr-defined]
        return {
            "success": True,
            "verified": True,
            "folder": str(target),
            "placeholder": False,
            "note": f"Opened approved folder: {target}",
        }

    def list_contents(self, folder: str, limit: int = 50) -> Dict:
        target = self.resolve_folder(folder)
        if target is None or not target.is_dir():
            return {
                "success": False,
                "verified": False,
                "error": f"Approved folder '{folder}' not found.",
            }

        items: List[Dict] = []
        for entry in sorted(target.iterdir(), key=lambda p: p.name.lower())[:limit]:
            items.append(self.get_metadata_for_path(entry))

        return {
            "success": True,
            "verified": True,
            "folder": str(target),
            "count": len(items),
            "items": items,
            "placeholder": False,
            "note": f"Listed {len(items)} item(s) in {target}.",
        }

    def create_folder(self, parent: str, name: str) -> Dict:
        parent_dir = self.resolve_folder(parent)
        clean_name = name.strip()
        if parent_dir is None or not parent_dir.is_dir():
            return {"success": False, "verified": False, "error": f"Approved parent folder '{parent}' not found."}
        if not clean_name or any(ch in clean_name for ch in r'\/:*?"<>|') or ".." in clean_name:
            return {"success": False, "verified": False, "error": f"Invalid folder name '{name}'."}

        dest = parent_dir / clean_name
        if dest.exists():
            return {"success": False, "verified": False, "error": f"Folder '{dest}' already exists."}
        dest.mkdir(parents=False, exist_ok=False)
        verified = dest.is_dir()
        return {
            "success": verified,
            "verified": verified,
            "folder": str(dest),
            "placeholder": False,
            "note": f"Created folder '{dest}'.",
        }

    def rename_folder(self, path: str, new_name: str) -> Dict:
        src = self.resolve_folder(path)
        clean_name = new_name.strip()
        if src is None or not src.is_dir():
            return {"success": False, "verified": False, "error": f"Approved folder '{path}' not found."}
        if not clean_name or any(ch in clean_name for ch in r'\/:*?"<>|') or ".." in clean_name:
            return {"success": False, "verified": False, "error": f"Invalid new folder name '{new_name}'."}

        dest = src.parent / clean_name
        if dest.exists():
            return {"success": False, "verified": False, "error": f"Target '{dest}' already exists. Refusing to overwrite."}
        src.rename(dest)
        verified = dest.is_dir() and not src.exists()
        return {
            "success": verified,
            "verified": verified,
            "old_path": str(src),
            "new_path": str(dest),
            "placeholder": False,
            "note": f"Renamed folder to '{dest.name}'.",
        }

    def move_file(self, source: str, destination_folder: str, overwrite: bool = False) -> Dict:
        src = self.resolve_folder(source)
        dest_dir = self.resolve_folder(destination_folder)
        if src is None or not src.is_file():
            return {"success": False, "verified": False, "error": f"Approved source file '{source}' not found."}
        if dest_dir is None or not dest_dir.is_dir():
            return {"success": False, "verified": False, "error": f"Approved destination folder '{destination_folder}' not found."}

        dest = dest_dir / src.name
        if dest.exists() and not overwrite:
            return {
                "success": False,
                "verified": False,
                "error": f"Destination '{dest}' already exists. Explicit overwrite confirmation is required.",
            }
        shutil.move(str(src), str(dest))
        verified = dest.is_file() and not src.exists()
        return {
            "success": verified,
            "verified": verified,
            "source": str(src),
            "destination": str(dest),
            "placeholder": False,
            "note": f"Moved '{src.name}' to {dest_dir}.",
        }

    def copy_file(self, source: str, destination_folder: str, overwrite: bool = False) -> Dict:
        src = self.resolve_folder(source)
        dest_dir = self.resolve_folder(destination_folder)
        if src is None or not src.is_file():
            return {"success": False, "verified": False, "error": f"Approved source file '{source}' not found."}
        if dest_dir is None or not dest_dir.is_dir():
            return {"success": False, "verified": False, "error": f"Approved destination folder '{destination_folder}' not found."}

        dest = dest_dir / src.name
        if dest.exists() and not overwrite:
            return {
                "success": False,
                "verified": False,
                "error": f"Destination '{dest}' already exists. Explicit overwrite confirmation is required.",
            }
        shutil.copy2(str(src), str(dest))
        verified = dest.is_file()
        return {
            "success": verified,
            "verified": verified,
            "source": str(src),
            "destination": str(dest),
            "placeholder": False,
            "note": f"Copied '{src.name}' to {dest_dir}.",
        }

    @staticmethod
    def get_metadata_for_path(path: Path) -> Dict:
        stat = path.stat()
        return {
            "name": path.name,
            "path": str(path),
            "is_directory": path.is_dir(),
            "size_bytes": stat.st_size if path.is_file() else None,
            "extension": path.suffix.lower() if path.is_file() else None,
            "modified_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
        }
