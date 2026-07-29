"""
X-Request-ID middleware — generates or propagates a unique request ID.

Every inbound request gets a UUID attached. If the client already sent an
``X-Request-ID`` header, it's reused (useful for distributed tracing).
The ID is injected into the response headers and made available to
structured logging via the ASGI scope.
"""

from __future__ import annotations

import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("x-request-id") or str(uuid.uuid4())

        # Attach to ASGI scope so downstream code can access it
        request.state.request_id = request_id

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response
