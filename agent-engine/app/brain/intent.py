from typing import List

from app.brain.llm_provider import LLMProvider
from app.brain.prompts import INTENT_SYSTEM_PROMPT
from app.brain.schemas import IntentType, ParsedIntent, RiskLevel


class IntentAnalyzer:
    """Classifies natural-language user messages into structured ParsedIntent objects."""

    def __init__(self, llm_provider: LLMProvider) -> None:
        self._llm = llm_provider

    async def analyze(self, user_message: str, tools_description: str) -> ParsedIntent:
        system_prompt = INTENT_SYSTEM_PROMPT.replace("{tools_description}", tools_description)
        intent = await self._llm.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_message,
            response_model=ParsedIntent,
        )
        return self._post_process(intent)

    @staticmethod
    def _post_process(intent: ParsedIntent) -> ParsedIntent:
        """Enforce conservative safety invariants regardless of LLM output."""
        if intent.intent == IntentType.UNSUPPORTED_ACTION:
            return intent.model_copy(
                update={
                    "required_tools": [],
                    "requires_confirmation": False,
                }
            )
        if intent.intent == IntentType.CLOSE_APPLICATION and intent.risk_level == RiskLevel.LOW:
            return intent.model_copy(
                update={
                    "risk_level": RiskLevel.MEDIUM,
                    "requires_confirmation": True,
                }
            )
        if intent.intent == IntentType.GENERAL_QUESTION:
            return intent.model_copy(
                update={
                    "required_tools": [],
                    "risk_level": RiskLevel.LOW,
                    "requires_confirmation": False,
                }
            )
        return intent


def format_tools_for_prompt(tool_summaries: List[dict]) -> str:
    """Compact tool summary (5x smaller than full JSON schema) for faster LLM responses."""
    lines = []
    for tool in tool_summaries:
        schema = tool.get("parameters_schema") or {}
        props = schema.get("properties") or {}
        req = set(schema.get("required") or [])
        arg_list = ", ".join(
            f"{name}{'*' if name in req else ''}:{meta.get('type', 'any')}"
            for name, meta in props.items()
        )
        lines.append(f"- {tool['name']}({arg_list}) [{tool['risk_level']}]: {tool['description']}")
    return "\n".join(lines) if lines else "No tools registered."
