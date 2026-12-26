import asyncio
import concurrent.futures
from typing import Dict, List

from pydantic import BaseModel, Field

from app.brain.llm_provider import LLMProvider
from app.tools.files.document_reader import DocumentReader


class DocumentSummary(BaseModel):
    summary: str
    key_points: List[str] = Field(default_factory=list)


DOC_SUMMARY_PROMPT = """You are NOVA AI's local document assistant.
Summarize ONLY the provided extracted text from the user's file.
Never invent facts not present in the document.
Return ONLY valid JSON matching:
{
  "summary": "concise plain-language summary",
  "key_points": ["point 1", "point 2"]
}
"""


class FileAssistant:
    """Summarizes validated local documents using the existing LLMProvider abstraction."""

    def __init__(self, llm_provider: LLMProvider, reader: DocumentReader) -> None:
        self._llm = llm_provider
        self._reader = reader

    def summarize_document(self, path: str, max_chars: int = 5000) -> Dict:
        doc = self._reader.read_document(path=path, max_chars=max_chars)
        if not doc.get("success"):
            return doc

        text = (doc.get("text") or "").strip()
        if not text:
            return {
                "success": False,
                "verified": False,
                "path": doc.get("path"),
                "error": f"No extractable text found in '{doc.get('name')}'.",
            }

        user_prompt = f"Document: {doc['name']}\nContent:\n{text}"

        def _run() -> DocumentSummary:
            return asyncio.run(
                self._llm.generate_structured(
                    system_prompt=DOC_SUMMARY_PROMPT,
                    user_prompt=user_prompt,
                    response_model=DocumentSummary,
                )
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            summary_obj = pool.submit(_run).result(timeout=40.0)

        return {
            "success": True,
            "verified": True,
            "name": doc["name"],
            "path": doc["path"],
            "summary": summary_obj.summary,
            "key_points": summary_obj.key_points,
            "meta": doc.get("meta", {}),
            "placeholder": False,
            "note": f"Summarized '{doc['name']}': {summary_obj.summary}",
        }
