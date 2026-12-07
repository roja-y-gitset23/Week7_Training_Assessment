import asyncio
import os
import time
import urllib.request
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, text

from app.cw_logging import log_json, start_shipper

engine = create_engine(
    os.environ["DATABASE_URL"], pool_pre_ping=True, connect_args={"connect_timeout": 3}
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    start_shipper()
    yield


app = FastAPI(title="Week 7 - AWS Deployment (local simulation)", lifespan=lifespan)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    request_id = uuid.uuid4().hex[:4]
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
            path=request.url.path,
            status=status,
            duration_ms=round((time.perf_counter() - start) * 1000),
        )


def check_db() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def check_llm() -> bool:
    if os.getenv("LLM_MODE", "mock") == "mock":
        return True
    try:
        url = os.getenv("OLLAMA_URL", "http://host.docker.internal:11434") + "/api/tags"
        with urllib.request.urlopen(url, timeout=3):
            return True
    except Exception:
        return False


@app.get("/health")
def health():
    db_ok, llm_ok = check_db(), check_llm()
    ok = db_ok and llm_ok
    body = {
        "status": "ok" if ok else "down",
        "db": "ok" if db_ok else "down",
        "llm": "ok" if llm_ok else "down",
    }
    return JSONResponse(body, status_code=200 if ok else 503)


@app.get("/work")
async def work(ms: int = 0):
    await asyncio.sleep(ms / 1000)  # simulated work, used to create slow requests
    return {"slept_ms": ms}