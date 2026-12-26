import csv
from pathlib import Path
from typing import Dict, Optional

from app.tools.files.folder_manager import FolderManager

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".csv", ".xlsx"}
DEFAULT_MAX_FILE_BYTES = 15 * 1024 * 1024  # 15 MB safety limit


class DocumentReader:
    """Local-only safe document reader (never executes macros or scripts)."""

    def __init__(
        self,
        folder_manager: Optional[FolderManager] = None,
        max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    ) -> None:
        self._folders = folder_manager or FolderManager()
        self._max_file_bytes = max_file_bytes

    def read_document(self, path: str, max_chars: int = 4000) -> Dict:
        resolved = self._folders.resolve_folder(path)
        if resolved is None:
            return {
                "success": False,
                "verified": False,
                "error": f"Document path '{path}' is outside user-approved directories.",
            }
        if not resolved.is_file():
            return {
                "success": False,
                "verified": False,
                "error": f"File '{resolved}' does not exist.",
            }

        ext = resolved.suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            return {
                "success": False,
                "verified": False,
                "error": f"Unsupported file type '{ext}'. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}.",
            }

        size = resolved.stat().st_size
        if size > self._max_file_bytes:
            return {
                "success": False,
                "verified": False,
                "error": (
                    f"File '{resolved.name}' ({round(size / (1024*1024), 2)} MB) exceeds "
                    f"the {round(self._max_file_bytes / (1024*1024), 1)} MB safety limit."
                ),
            }

        try:
            if ext == ".pdf":
                text, meta = self._read_pdf(resolved)
            elif ext == ".docx":
                text, meta = self._read_docx(resolved)
            elif ext == ".txt":
                text, meta = self._read_txt(resolved)
            elif ext == ".csv":
                text, meta = self._read_csv(resolved)
            else:
                text, meta = self._read_xlsx(resolved)
        except Exception as exc:
            return {
                "success": False,
                "verified": False,
                "path": str(resolved),
                "error": f"Could not read '{resolved.name}' (file may be corrupted or encrypted): {exc}",
            }

        safe_limit = max(200, min(max_chars, 12000))
        excerpt = text[:safe_limit]
        return {
            "success": True,
            "verified": True,
            "name": resolved.name,
            "path": str(resolved),
            "extension": ext,
            "size_bytes": size,
            "text_length": len(text),
            "truncated": len(text) > len(excerpt),
            "text": excerpt,
            "meta": meta,
            "placeholder": False,
            "note": f"Read '{resolved.name}' ({len(excerpt)} char(s) extracted locally).",
        }

    @staticmethod
    def _read_pdf(path: Path):
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        pages = []
        for idx, page in enumerate(reader.pages[:25], start=1):
            content = (page.extract_text() or "").strip()
            if content:
                pages.append(f"[Page {idx}]\n{content}")
        return "\n\n".join(pages), {"page_count": len(reader.pages)}

    @staticmethod
    def _read_docx(path: Path):
        from docx import Document

        doc = Document(str(path))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        return "\n".join(paragraphs), {"paragraph_count": len(paragraphs)}

    @staticmethod
    def _read_txt(path: Path):
        text = path.read_text(encoding="utf-8", errors="replace").strip()
        return text, {"line_count": len(text.splitlines())}

    @staticmethod
    def _read_csv(path: Path):
        rows = []
        with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
            reader = csv.reader(f)
            for idx, row in enumerate(reader):
                if idx >= 40:
                    break
                rows.append(" | ".join(row))
        return "\n".join(rows), {"preview_rows": len(rows)}

    @staticmethod
    def _read_xlsx(path: Path):
        from openpyxl import load_workbook

        wb = load_workbook(filename=str(path), read_only=True, data_only=True)
        try:
            sheet_names = wb.sheetnames
            lines = []
            for sheet_name in sheet_names[:3]:
                ws = wb[sheet_name]
                lines.append(f"[Sheet: {sheet_name}]")
                for row_idx, row in enumerate(ws.iter_rows(values_only=True)):
                    if row_idx >= 25:
                        break
                    vals = [str(v) if v is not None else "" for v in row[:10]]
                    if any(vals):
                        lines.append(" | ".join(vals))
            return "\n".join(lines), {"sheets": sheet_names}
        finally:
            wb.close()
