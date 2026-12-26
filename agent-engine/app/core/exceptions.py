import logging
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("nova_ai.exceptions")


class NovaBaseError(Exception):
    """Base domain exception for NOVA AI."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class DatabaseUnavailableError(NovaBaseError):
    """Raised when local MongoDB cannot be reached."""

    def __init__(self, message: str = "Local MongoDB is unavailable.") -> None:
        super().__init__(message=message, status_code=503)


class LLMConfigurationError(NovaBaseError):
    """Raised when the LLM provider is missing required configuration (e.g., API key)."""

    def __init__(self, message: str = "LLM provider is not configured. Set LLM_API_KEY in .env.") -> None:
        super().__init__(message=message, status_code=503)


class LLMTimeoutError(NovaBaseError):
    """Raised when the LLM provider request times out."""

    def __init__(self, message: str = "The AI model request timed out. Please try again.") -> None:
        super().__init__(message=message, status_code=504)


class LLMProviderError(NovaBaseError):
    """Raised when the LLM provider fails or returns invalid structured output."""

    def __init__(self, message: str = "The AI model returned an invalid response.") -> None:
        super().__init__(message=message, status_code=502)


class SecurityPolicyError(NovaBaseError):
    """Raised when an action violates security policy or uses an unapproved tool."""

    def __init__(self, message: str = "Action blocked by security policy.") -> None:
        super().__init__(message=message, status_code=403)


class TaskNotFoundError(NovaBaseError):
    """Raised when a requested agent task does not exist."""

    def __init__(self, task_id: str) -> None:
        super().__init__(message=f"Task '{task_id}' was not found.", status_code=404)


class TaskStateError(NovaBaseError):
    """Raised when a task cannot transition from its current state."""

    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=409)


def _error_payload(code: str, message: str, detail: object | None = None) -> dict:
    payload: dict = {
        "error": {
            "code": code,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    }
    if detail is not None:
        payload["error"]["detail"] = detail
    return payload


def register_exception_handlers(app: FastAPI) -> None:
    """Attach consistent exception handlers to the FastAPI application."""

    @app.exception_handler(NovaBaseError)
    async def handle_nova_error(_request: Request, exc: NovaBaseError) -> JSONResponse:
        logger.warning("Domain error (%s): %s", exc.status_code, exc.message)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload("NOVA_ERROR", exc.message),
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload("HTTP_ERROR", str(exc.detail)),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        logger.info("Validation error: %s", exc.errors())
        return JSONResponse(
            status_code=422,
            content=_error_payload("VALIDATION_ERROR", "Invalid request payload.", exc.errors()),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception: %s", exc)
        return JSONResponse(
            status_code=500,
            content=_error_payload("INTERNAL_ERROR", "An unexpected internal error occurred."),
        )
