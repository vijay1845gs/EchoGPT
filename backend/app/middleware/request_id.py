"""
backend/app/middleware/request_id.py
Injects a unique X-Request-ID header on every request for distributed tracing.
"""
from __future__ import annotations

import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import logger


class RequestIDMiddleware(BaseHTTPMiddleware):
    """
    Generates a UUID4 request ID per request.
    - Reads X-Request-ID from inbound headers (pass-through if provided).
    - Binds the ID to the loguru context for the request lifecycle.
    - Echoes it back on the response.
    """

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())

        with logger.contextualize(request_id=request_id):
            response: Response = await call_next(request)

        response.headers["X-Request-ID"] = request_id
        return response
