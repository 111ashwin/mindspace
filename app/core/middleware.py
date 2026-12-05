import logging
import time
import uuid

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

log = logging.getLogger("mindspace")


def install(app):
    @app.middleware("http")
    async def trace(request: Request, call_next):
        rid = uuid.uuid4().hex
        start = time.monotonic()
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        log.info(
            "request_id=%s method=%s status=%s duration_ms=%.1f",
            rid,
            request.method,
            response.status_code,
            (time.monotonic() - start) * 1000,
        )
        return response

    @app.exception_handler(IntegrityError)
    async def conflict(request, exc):
        return JSONResponse(status_code=409, content={"detail": "Conflicting record"})
