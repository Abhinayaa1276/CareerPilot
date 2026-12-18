"""Structured logging configuration and HTTP request logging middleware."""
from __future__ import annotations

import logging
import sys
import time
from typing import Any
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings


def configure_logging() -> logging.Logger:
    """Configure root and application loggers without exposing sensitive payloads."""
    level_name = settings.LOG_LEVEL.upper()
    level = getattr(logging, level_name, logging.INFO)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    if not root_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(formatter)
        root_logger.addHandler(handler)
    else:
        for handler in root_logger.handlers:
            handler.setFormatter(formatter)

    # Keep SQLAlchemy engine chatter quiet unless explicitly debugging.
    logging.getLogger("sqlalchemy.engine").setLevel(logging.INFO if settings.DEBUG else logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(level)

    app_logger = logging.getLogger("careerpilot")
    app_logger.setLevel(level)
    return app_logger


logger = logging.getLogger("careerpilot")


class RequestLoggingMiddleware:
    """Pure ASGI middleware attaching a request ID without BaseHTTPMiddleware stream overhead."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        raw_headers = dict(scope.get("headers") or [])
        req_id_bytes = raw_headers.get(b"x-request-id")
        request_id = req_id_bytes.decode("latin-1") if req_id_bytes else str(uuid.uuid4())
        state: dict[str, Any] = scope.setdefault("state", {})
        state["request_id"] = request_id
        start = time.perf_counter()
        status_code = 500
        method = scope.get("method", "GET")
        path = scope.get("path", "")

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message.get("status", 200))
                headers = list(message.get("headers") or [])
                headers.append((b"x-request-id", request_id.encode("latin-1")))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.exception(
                "request_failed request_id=%s method=%s path=%s duration_ms=%s",
                request_id,
                method,
                path,
                duration_ms,
            )
            raise

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.info(
            "request_completed request_id=%s method=%s path=%s status=%s duration_ms=%s",
            request_id,
            method,
            path,
            status_code,
            duration_ms,
        )
