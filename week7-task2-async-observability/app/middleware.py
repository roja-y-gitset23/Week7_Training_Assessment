import time
import uuid

from fastapi import Request

from app.logging_config import log_json


async def logging_middleware(request: Request, call_next):
    # 4 chars to match the sample output; use a full uuid in real production
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:4]
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        log_json(
            request_id=request_id,
            user_id=getattr(request.state, "user_id", None),
            tenant_id=getattr(request.state, "tenant_id", None),
            path=request.url.path,
            status=status,
            duration_ms=round((time.perf_counter() - start) * 1000),
        )