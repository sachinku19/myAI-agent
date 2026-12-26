import os
import tempfile
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.brain.file_assistant import DocumentSummary, DOC_SUMMARY_PROMPT
from app.tools.files.document_reader import DocumentReader, SUPPORTED_EXTENSIONS

router = APIRouter(prefix="/files", tags=["Files"])

MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB


@router.post("/summarize", summary="Upload a PDF/DOCX/TXT/CSV/XLSX and summarize locally + LLM")
async def summarize_uploaded_file(
    request: Request,
    file: UploadFile = File(...),
) -> dict:
    original_name = Path(file.filename or "document.pdf").name
    ext = Path(original_name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(SUPPORTED_EXTENSIONS))}.",
        )

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds the 15 MB safety limit.")

    def _extract() -> tuple[str, dict]:
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
                tmp.write(content)
                tmp_path = tmp.name
            p = Path(tmp_path)
            if ext == ".pdf":
                return DocumentReader._read_pdf(p)
            if ext == ".docx":
                return DocumentReader._read_docx(p)
            if ext == ".txt":
                return DocumentReader._read_txt(p)
            if ext == ".csv":
                return DocumentReader._read_csv(p)
            return DocumentReader._read_xlsx(p)
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    try:
        text, meta = await run_in_threadpool(_extract)
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Could not read '{original_name}' (file may be corrupted or encrypted): {exc}",
        ) from exc

    cleaned = (text or "").strip()
    llm = request.app.state.intent_llm
    used_vision_ocr = False

    if not cleaned:
        # Native Gemini multimodal fallback for scanned / image-only PDFs!
        if ext == ".pdf" and hasattr(llm, "generate_structured_with_file"):
            used_vision_ocr = True
            summary_obj = await llm.generate_structured_with_file(
                system_prompt=DOC_SUMMARY_PROMPT,
                user_prompt=(
                    f"Read this scanned/image-based PDF document named '{original_name}' "
                    "and return a concise plain-language summary with key points."
                ),
                file_bytes=content,
                mime_type="application/pdf",
                response_model=DocumentSummary,
            )
            return {
                "success": True,
                "filename": original_name,
                "extension": ext,
                "size_bytes": len(content),
                "text_length": 0,
                "truncated": False,
                "ocr_mode": "gemini_native_pdf",
                "meta": meta,
                "summary": summary_obj.summary,
                "key_points": summary_obj.key_points,
            }
        raise HTTPException(
            status_code=422,
            detail=f"No extractable text found in '{original_name}' (scanned/image-only PDFs require OCR).",
        )

    excerpt = cleaned[:8000]
    summary_obj = await llm.generate_structured(
        system_prompt=DOC_SUMMARY_PROMPT,
        user_prompt=f"Document: {original_name}\n\nContent:\n{excerpt}",
        response_model=DocumentSummary,
    )

    return {
        "success": True,
        "filename": original_name,
        "extension": ext,
        "size_bytes": len(content),
        "text_length": len(cleaned),
        "truncated": len(cleaned) > len(excerpt),
        "ocr_mode": "vision" if used_vision_ocr else "text",
        "meta": meta,
        "summary": summary_obj.summary,
        "key_points": summary_obj.key_points,
    }
