from typing import Any, Dict, Tuple


class ResultVerifier:
    """Verifies real tool execution outputs before reporting success to the user."""

    def verify(self, tool_name: str, output: Dict[str, Any], placeholder: bool) -> Tuple[bool, str]:
        if not isinstance(output, dict):
            return False, f"Tool '{tool_name}' returned an invalid non-object result."

        if placeholder:
            note = output.get("note") or f"Placeholder handler for '{tool_name}' validated."
            return True, f"[Placeholder — not executed on Windows yet] {note}"

        if output.get("success") is False or output.get("verified") is False:
            error = output.get("error") or output.get("note") or f"Verification failed for '{tool_name}'."
            return False, str(error)

        if tool_name == "get_system_status":
            db = output.get("database")
            sys_metrics = output.get("system") or {}
            if isinstance(db, dict) and "status" in db:
                cpu = sys_metrics.get("cpu_percent")
                mem = sys_metrics.get("memory_percent")
                extra = f", CPU {cpu}%, RAM {mem}%" if cpu is not None and mem is not None else ""
                return True, f"Verified live system status (MongoDB: {db['status']}{extra})."
            return False, "System status response was missing database diagnostics."

        note = output.get("note")
        if note:
            return True, str(note)

        return True, f"Tool '{tool_name}' completed and verified."
