"""Centralized application exceptions and FastAPI error handlers."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

logger = logging.getLogger("careerpilot.exceptions")


class AppError(Exception):
    """Base domain exception mapped to a structured HTTP JSON response."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        code: str = "app_error",
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", details: Any = None) -> None:
        super().__init__(message=message, status_code=404, code="not_found", details=details)


class ConflictError(AppError):
    def __init__(self, message: str = "Resource conflict", details: Any = None) -> None:
        super().__init__(message=message, status_code=409, code="conflict", details=details)


class AuthenticationError(AppError):
    def __init__(self, message: str = "Authentication failed", details: Any = None) -> None:
        super().__init__(message=message, status_code=401, code="unauthorized", details=details)


class AuthorizationError(AppError):
    def __init__(self, message: str = "Insufficient permissions", details: Any = None) -> None:
        super().__init__(message=message, status_code=403, code="forbidden", details=details)


class ValidationAppError(AppError):
    def __init__(self, message: str = "Validation failed", details: Any = None) -> None:
        super().__init__(message=message, status_code=422, code="validation_error", details=details)


class ExternalServiceError(AppError):
    def __init__(self, message: str = "External service unavailable", details: Any = None) -> None:
        super().__init__(message=message, status_code=503, code="external_service_error", details=details)


def _error_payload(
    request: Request,
    detail: Any,
    code: str,
    message: str,
    details: Any = None,
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", None)
    payload: dict[str, Any] = {
        "detail": detail,
        "error": {
            "code": code,
            "message": message,
        },
    }
    if details is not None:
        payload["error"]["details"] = details
    if request_id:
        payload["error"]["request_id"] = request_id
    return payload


def register_exception_handlers(app: FastAPI) -> None:
    """Register centralized exception handlers for HTTP, validation, DB, and unexpected errors."""

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(
                request=request,
                detail=exc.message,
                code=exc.code,
                message=exc.message,
                details=exc.details,
            ),
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else "HTTP error"
        return JSONResponse(
            status_code=exc.status_code,
            headers=exc.headers,
            content=_error_payload(
                request=request,
                detail=exc.detail,
                code=f"http_{exc.status_code}",
                message=message,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = jsonable_encoder(exc.errors())
        return JSONResponse(
            status_code=422,
            content=_error_payload(
                request=request,
                detail=errors,
                code="request_validation_error",
                message="Request validation failed",
                details=errors,
            ),
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
        logger.warning("database_integrity_error path=%s error=%s", request.url.path, exc.__class__.__name__)
        return JSONResponse(
            status_code=409,
            content=_error_payload(
                request=request,
                detail="Database constraint violation",
                code="database_conflict",
                message="Database constraint violation",
            ),
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.error("database_error path=%s error=%s", request.url.path, exc.__class__.__name__)
        return JSONResponse(
            status_code=500,
            content=_error_payload(
                request=request,
                detail="Database operation failed",
                code="database_error",
                message="Database operation failed",
            ),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_exception path=%s error=%s", request.url.path, exc.__class__.__name__)
        return JSONResponse(
            status_code=500,
            content=_error_payload(
                request=request,
                detail="Internal server error",
                code="internal_server_error",
                message="Internal server error",
            ),
        )
