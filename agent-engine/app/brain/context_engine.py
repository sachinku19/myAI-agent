from typing import Dict

from app.memory.memory_manager import MemoryManager
from app.memory.memory_retriever import MemoryRetriever
from app.memory.memory_summarizer import MemorySummarizer


class ContextEngine:
    """Builds compact, deduplicated, privacy-safe context from approved memories & history."""

    def __init__(
        self,
        memory_manager: MemoryManager,
        retriever: MemoryRetriever,
        summarizer: MemorySummarizer,
    ) -> None:
        self._memories = memory_manager
        self._retriever = retriever
        self._summarizer = summarizer

    def build_context(self, user_message: str) -> Dict:
        settings = self._memories.get_settings()
        if not settings.enabled or not settings.auto_context:
            return {"text": "", "memories_used": [], "tasks_used": 0}

        relevant_memories = self._retriever.search_memories(
            user_message, limit=settings.max_context_items
        )
        recent_tasks = self._retriever.retrieve_recent_tasks(user_message, limit=3)
        formatted = self._summarizer.format_context(relevant_memories, recent_tasks)
        return {
            "text": formatted,
            "memories_used": [m["memory_id"] for m in relevant_memories],
            "tasks_used": len(recent_tasks),
        }
