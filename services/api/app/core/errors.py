"""Shared request helpers: pagination, error envelopes, correlation IDs."""
import uuid
from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Domain error rendered as a structured JSON envelope."""

    def __init__(self, code: str, message: str, status_code: int = 400, field_errors=None):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.field_errors = field_errors or []
        super().__init__(message)


def correlation_id(request: Request) -> str:
    return request.headers.get("x-correlation-id") or uuid.uuid4().hex[:16]


def error_envelope(code: str, message: str, correlation: str, field_errors=None) -> dict[str, Any]:
    return {"code": code, "message": message, "correlation_id": correlation,
            "field_errors": field_errors or []}


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=error_envelope(exc.code, exc.message, correlation_id(request), exc.field_errors),
        headers={"X-Correlation-Id": correlation_id(request)},
    )


def not_found() -> HTTPException:
    """404 that does not disclose whether an object exists (IDOR mitigation)."""
    return HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Not found"})


class Page:
    """Offset pagination parameters."""

    def __init__(self, page: int = 1, page_size: int = 25):
        self.page = max(1, page)
        self.page_size = min(max(1, page_size), 200)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def paginated(items: list[Any], total: int, page: Page) -> dict:
    return {
        "items": items,
        "total": total,
        "page": page.page,
        "page_size": page.page_size,
        "pages": (total + page.page_size - 1) // page.page_size,
    }
