import re
from typing import Dict, List, Set

from app.database.task_repository import TaskRepository
from app.memory.memory_manager import MemoryManager

STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "what", "when", "where",
    "have", "was", "were", "are", "you", "your", "can", "will", "please", "nova",
    "open", "show", "find", "tell", "use", "get", "about", "into", "last",
}


def _tokens(text: str) -> Set[str]:
    words = re.findall(r"[a-z0-9_]+", (text or "").lower())
    return {w for w in words if len(w) >= 3 and w not in STOP_WORDS}


class MemoryRetriever:
    """Retrieves relevant user-approved memories and recent task history."""

    def __init__(self, memory_manager: MemoryManager, task_repository: TaskRepository) -> None:
        self._memories = memory_manager
        self._tasks = task_repository

    def search_memories(self, query: str, limit: int = 10) -> List[Dict]:
        all_items = self._memories.list_memories(limit=200)
        q_clean = (query or "").strip().lower()
        q_tokens = _tokens(q_clean)
        if not q_clean:
            return all_items[:limit]

        scored = []
        for item in all_items:
            haystack = f"{item.get('content', '')} {' '.join(item.get('tags', []))} {item.get('category', '')}".lower()
            score = 0
            if q_clean in haystack:
                score += 5
            item_tokens = _tokens(haystack)
            overlap = len(q_tokens & item_tokens)
            score += overlap * 2
            if score > 0:
                scored.append((score, item))

        scored.sort(key=lambda pair: (pair[0], pair[1].get("updated_at", "")), reverse=True)
        return [item for _, item in scored[:limit]]

    def retrieve_recent_tasks(self, query: str, limit: int = 4) -> List[Dict]:
        recent = self._tasks.list_tasks(limit=25)
        q_tokens = _tokens(query)
        if not q_tokens:
            return recent[:limit]

        scored = []
        for task in recent:
            text = f"{task.get('user_message', '')} {task.get('response', '')}"
            overlap = len(q_tokens & _tokens(text))
            score = overlap * 2 + (1 if task.get("status") == "completed" else 0)
            scored.append((score, task))
        scored.sort(key=lambda pair: (pair[0], pair[1].get("created_at", "")), reverse=True)
        return [t for _, t in scored[:limit]]
