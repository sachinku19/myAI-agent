from pathlib import Path
from unittest.mock import patch

from app.brain.file_assistant import DocumentSummary, FileAssistant
from app.tools.files.document_reader import DocumentReader
from app.tools.files.file_intelligence import FileIntelligenceEngine
from app.tools.files.folder_manager import FolderManager
from app.tools.windows.settings_manager import WindowsSettingsManager
from app.tools.windows.system_info import WindowsSystemInfo


def _approved_roots(tmp_path: Path):
    downloads = tmp_path / "Downloads"
    documents = tmp_path / "Documents"
    pictures = tmp_path / "Pictures"
    for d in (downloads, documents, pictures):
        d.mkdir(exist_ok=True)
    return {"downloads": downloads, "documents": documents, "pictures": pictures}


def test_file_intelligence_search_sort_and_duplicates(tmp_path: Path):
    roots = _approved_roots(tmp_path)
    (roots["downloads"] / "small.txt").write_text("hi", encoding="utf-8")
    (roots["downloads"] / "large_resume.pdf").write_bytes(b"%PDF-1.4 " + b"A" * 4000)

    # Create duplicate images
    img_bytes = b"\x89PNG\r\n\x1a\n" + b"X" * 256
    (roots["pictures"] / "photo1.png").write_bytes(img_bytes)
    (roots["pictures"] / "photo1_copy.png").write_bytes(img_bytes)
    (roots["pictures"] / "unique.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"Y" * 128)

    with patch("app.tools.files.folder_manager.get_approved_directories", return_value=roots):
        intel = FileIntelligenceEngine()
        by_size = intel.search(location="Downloads", sort_by="size_desc")
        assert by_size["success"] is True
        assert by_size["files"][0]["name"] == "large_resume.pdf"

        resume = intel.search(query="resume", location="Downloads", file_type="pdf")
        assert resume["count"] == 1

        dups = intel.find_duplicates(location="Pictures", file_type="png")
        assert dups["success"] is True
        assert dups["total_groups"] == 1
        assert dups["duplicate_groups"][0]["count"] == 2


def test_document_reader_txt_csv_corrupted_large_and_unauthorized(tmp_path: Path):
    roots = _approved_roots(tmp_path)
    txt = roots["documents"] / "notes.txt"
    txt.write_text("NOVA AI test document contents.", encoding="utf-8")

    csv_file = roots["documents"] / "data.csv"
    csv_file.write_text("name,role\nNOVA,assistant\n", encoding="utf-8")

    bad_pdf = roots["documents"] / "corrupted.pdf"
    bad_pdf.write_bytes(b"NOT_A_REAL_PDF")

    with patch("app.tools.files.folder_manager.get_approved_directories", return_value=roots):
        reader = DocumentReader(max_file_bytes=200)
        assert "test document" in reader.read_document(str(txt))["text"]
        assert "assistant" in reader.read_document(str(csv_file))["text"]

        corrupted = reader.read_document(str(bad_pdf))
        assert corrupted["success"] is False
        assert "corrupted" in corrupted["error"].lower()

        big = roots["documents"] / "big.txt"
        big.write_text("A" * 500, encoding="utf-8")
        too_big = reader.read_document(str(big))
        assert too_big["success"] is False
        assert "exceeds" in too_big["error"].lower()

        unauth = reader.read_document(r"C:\Windows\win.ini")
        assert unauth["success"] is False
        assert "outside" in unauth["error"].lower()


def test_file_assistant_summarizes_document(tmp_path: Path):
    roots = _approved_roots(tmp_path)
    txt = roots["documents"] / "summary.txt"
    txt.write_text("Quarterly revenue grew 18 percent year over year.", encoding="utf-8")

    class FakeLLM:
        async def generate_structured(self, system_prompt, user_prompt, response_model):
            return DocumentSummary(
                summary="Revenue grew 18% YoY.",
                key_points=["18% YoY growth"],
            )

    with patch("app.tools.files.folder_manager.get_approved_directories", return_value=roots):
        assistant = FileAssistant(FakeLLM(), DocumentReader())
        res = assistant.summarize_document(str(txt))
        assert res["success"] is True
        assert "18%" in res["summary"]


def test_folder_manager_create_rename_move_copy_and_security(tmp_path: Path):
    roots = _approved_roots(tmp_path)
    with patch("app.tools.files.folder_manager.get_approved_directories", return_value=roots):
        fm = FolderManager()

        # Path traversal blocked
        assert fm.resolve_folder(r"Downloads\..\..\Windows") is None

        created = fm.create_folder("Documents", "Invoices")
        assert created["success"] is True

        renamed = fm.rename_folder(created["folder"], "Invoices2026")
        assert renamed["success"] is True

        src_file = roots["downloads"] / "sample.txt"
        src_file.write_text("hello", encoding="utf-8")

        copied = fm.copy_file(str(src_file), "Documents")
        assert copied["success"] is True

        # Overwrite protection when moving same filename into Documents
        blocked_overwrite = fm.move_file(str(src_file), "Documents", overwrite=False)
        assert blocked_overwrite["success"] is False
        assert "already exists" in blocked_overwrite["error"].lower()

        moved = fm.move_file(str(src_file), "Documents", overwrite=True)
        assert moved["success"] is True
        assert not src_file.exists()


def test_system_info_and_settings_manager():
    info = WindowsSystemInfo()
    metrics = info.get_metrics()
    assert "cpu_percent" in metrics
    assert "memory_percent" in metrics
    assert "disk_free_gb" in metrics
    assert "network_connected" in metrics

    mgr = WindowsSettingsManager()
    assert "bluetooth" in mgr.list_supported_pages()
    assert "windows_update" in mgr.list_supported_pages()
    denied = mgr.open_settings("disable_firewall")
    assert denied["success"] is False


def test_phase6_api_snapshot_and_tool_confirmations(client):
    snap = client.get("/api/v1/system/snapshot")
    assert snap.status_code == 200
    body = snap.json()
    assert "metrics" in body
    assert "active_windows" in body
    assert "settings_pages" in body

    tools = {t["name"]: t for t in client.get("/api/v1/agent/tools").json()}
    for medium_tool in ("folder_rename", "file_move", "file_copy", "browser_download", "close_application"):
        assert tools[medium_tool]["risk_level"] == "MEDIUM"
        assert tools[medium_tool]["requires_confirmation"] is True
