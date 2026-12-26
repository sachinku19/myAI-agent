import json
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, Type, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.core.exceptions import (
    LLMConfigurationError,
    LLMProviderError,
    LLMTimeoutError,
)

logger = logging.getLogger("nova_ai.brain.llm")

T = TypeVar("T", bound=BaseModel)


class LLMProvider(ABC):
    """Abstract interface for structured-JSON LLM providers."""

    @abstractmethod
    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: Type[T],
    ) -> T:
        """Invoke the LLM and return a validated Pydantic model instance."""


def _parse_json_object(raw_text: str) -> Dict[str, Any]:
    """Strip accidental markdown fences and parse a JSON object."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise LLMProviderError(f"LLM did not return valid JSON: {exc.msg}") from exc

    if not isinstance(data, dict):
        raise LLMProviderError("LLM response must be a JSON object.")
    return data


def _validate_model(raw_text: str, response_model: Type[T]) -> T:
    data = _parse_json_object(raw_text)
    try:
        return response_model.model_validate(data)
    except ValidationError as exc:
        logger.warning("LLM structured output failed validation: %s", exc.errors())
        raise LLMProviderError("LLM response failed schema validation.") from exc


class OpenAICompatibleProvider(LLMProvider):
    """Cloud LLM provider supporting OpenAI-compatible Chat Completions JSON APIs."""

    def __init__(self, settings: Settings) -> None:
        self._api_key = settings.llm_api_key.strip()
        self._base_url = settings.llm_base_url.rstrip("/")
        self._model = settings.llm_model
        self._timeout = settings.llm_timeout_seconds

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: Type[T],
    ) -> T:
        if not self._api_key:
            raise LLMConfigurationError()

        url = f"{self._base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            logger.warning("LLM request timed out after %ss", self._timeout)
            raise LLMTimeoutError() from exc
        except httpx.RequestError as exc:
            logger.warning("LLM network request failed: %s", type(exc).__name__)
            raise LLMProviderError("Unable to reach the configured AI model endpoint.") from exc

        if response.status_code == 401:
            raise LLMConfigurationError("LLM API key was rejected by the provider.")
        if response.status_code >= 400:
            logger.warning("LLM API returned HTTP %s", response.status_code)
            raise LLMProviderError(f"AI model provider returned HTTP {response.status_code}.")

        try:
            body = response.json()
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMProviderError("Unexpected response structure from AI model provider.") from exc

        if not isinstance(content, str):
            raise LLMProviderError("AI model response content must be text.")

        return _validate_model(content, response_model)


class GeminiProvider(LLMProvider):
    """Cloud LLM provider for Google Gemini generateContent JSON API."""

    def __init__(self, settings: Settings) -> None:
        self._api_key = settings.llm_api_key.strip()
        self._base_url = settings.llm_base_url.rstrip("/") or "https://generativelanguage.googleapis.com/v1beta"
        self._model = settings.llm_model or "gemini-2.0-flash"
        self._timeout = settings.llm_timeout_seconds

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: Type[T],
    ) -> T:
        if not self._api_key:
            raise LLMConfigurationError()

        url = f"{self._base_url}/models/{self._model}:generateContent"
        headers = {
            "x-goog-api-key": self._api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
            },
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            logger.warning("Gemini request timed out after %ss", self._timeout)
            raise LLMTimeoutError() from exc
        except httpx.RequestError as exc:
            logger.warning("Gemini network request failed: %s", type(exc).__name__)
            raise LLMProviderError("Unable to reach the Gemini API endpoint.") from exc

        if response.status_code in (401, 403):
            raise LLMConfigurationError("Gemini API key was rejected by the provider.")
        if response.status_code >= 400:
            logger.warning("Gemini API returned HTTP %s", response.status_code)
            raise LLMProviderError(f"Gemini provider returned HTTP {response.status_code}.")

        try:
            body = response.json()
            content = body["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMProviderError("Unexpected response structure from Gemini provider.") from exc

        return _validate_model(content, response_model)

    async def generate_structured_with_file(
        self,
        system_prompt: str,
        user_prompt: str,
        file_bytes: bytes,
        mime_type: str,
        response_model: Type[T],
    ) -> T:
        """Analyze scanned/image-only PDFs natively using Gemini multimodal inlineData."""
        import base64

        if not self._api_key:
            raise LLMConfigurationError()

        url = f"{self._base_url}/models/{self._model}:generateContent"
        headers = {
            "x-goog-api-key": self._api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": user_prompt},
                        {
                            "inlineData": {
                                "mimeType": mime_type,
                                "data": base64.b64encode(file_bytes).decode("ascii"),
                            }
                        },
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
            },
        }

        try:
            async with httpx.AsyncClient(timeout=max(self._timeout, 40.0)) as client:
                response = await client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError() from exc
        except httpx.RequestError as exc:
            raise LLMProviderError("Unable to reach the Gemini API endpoint.") from exc

        if response.status_code in (401, 403):
            raise LLMConfigurationError("Gemini API key was rejected by the provider.")
        if response.status_code >= 400:
            raise LLMProviderError(f"Gemini provider returned HTTP {response.status_code}.")

        try:
            body = response.json()
            content = body["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMProviderError("Unexpected response structure from Gemini provider.") from exc

        return _validate_model(content, response_model)


def create_llm_provider(settings: Settings) -> LLMProvider:
    """Factory returning the configured LLMProvider instance."""
    provider = settings.llm_provider.strip().lower()
    if provider == "gemini":
        return GeminiProvider(settings)
    if provider in ("openai", "openai_compatible", ""):
        return OpenAICompatibleProvider(settings)
    raise LLMConfigurationError(f"Unsupported LLM_PROVIDER '{settings.llm_provider}'.")
