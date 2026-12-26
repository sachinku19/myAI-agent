from typing import Dict, List


class MemorySummarizer:
    """Formats compact, deduplicated context snippets for the LLM."""

    def format_context(
        self,
        memories: List[Dict],
        recent_tasks: List[Dict],
        max_chars: int = 1200,
    ) -> str:
        lines: List[str] = []
        seen = set()

        if memories:
            lines.append("Approved user memories:")
            for m in memories:
                content = (m.get("content") or "").strip()
                if not content or content.lower() in seen:
                    continue
                seen.add(content.lower())
                lines.append(f"- [{m.get('category', 'general')}] {content}")

        if recent_tasks:
            lines.append("Recent task context:")
            for t in recent_tasks:
                msg = (t.get("user_message") or "").strip()
                if not msg or msg.lower() in seen:
                    continue
                seen.add(msg.lower())
                lines.append(
                    f"- User: \"{msg}\" -> {t.get('status')} ({t.get('intent', {}).get('intent', 'UNKNOWN')})"
                )

        joined = "\n".join(lines).strip()
        if len(joined) > max_chars:
            joined = joined[:max_chars].rsplit("\n", 1)[0]
        return joined
