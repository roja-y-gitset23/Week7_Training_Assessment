import asyncio
import os
from dataclasses import dataclass

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.background import send_welcome_email
from app.database import engine, get_db
from app.middleware import logging_middleware
from app.models import Chat, Document, User
from app.tasks import reindex_tenant

app = FastAPI(title="Week 7 - Async, Background Jobs and Observability")
app.middleware("http")(logging_middleware)


@dataclass
class Identity:
    user_id: int
    tenant_id: int


async def get_identity(
    request: Request,
    x_user_id: int = Header(1),
    x_tenant_id: int = Header(1),
) -> Identity:
    # Demo identity from headers (in the full app this comes from the JWT).
    request.state.user_id = x_user_id
    request.state.tenant_id = x_tenant_id
    return Identity(x_user_id, x_tenant_id)


class ChatIn(BaseModel):
    message: str


class UserIn(BaseModel):
    email: str
    name: str


async def fake_llm(message: str) -> str:
    await asyncio.sleep(0.6)  # simulated LLM latency (non-blocking)
    return f"Echo: {message}"


# ---------- async endpoint 1 ----------
@app.get("/documents")
async def list_documents(ident: Identity = Depends(get_identity), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Document).where(Document.tenant_id == ident.tenant_id).order_by(Document.id)
    )
    return [
        {"id": d.id, "title": d.title, "indexed_at": d.indexed_at}
        for d in result.scalars().all()
    ]


# ---------- async endpoint 2 ----------
@app.post("/chat")
async def chat(body: ChatIn, ident: Identity = Depends(get_identity), db: AsyncSession = Depends(get_db)):
    answer = await fake_llm(body.message)
    db.add(Chat(tenant_id=ident.tenant_id, user_id=ident.user_id, message=body.message, answer=answer))
    await db.commit()
    return {"answer": answer}


# ---------- BackgroundTasks: welcome email ----------
@app.post("/users", status_code=201)
async def create_user(
    body: UserIn,
    background_tasks: BackgroundTasks,
    ident: Identity = Depends(get_identity),
    db: AsyncSession = Depends(get_db),
):
    user = User(email=body.email, name=body.name, tenant_id=ident.tenant_id)
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "Email already exists")
    background_tasks.add_task(send_welcome_email, user.email, user.name)
    return {"id": user.id, "email": user.email, "welcome_email": "queued"}


# ---------- Celery: re-index tenant documents ----------
@app.post("/reindex", status_code=202)
async def reindex(ident: Identity = Depends(get_identity)):
    job = reindex_tenant.delay(ident.tenant_id)
    return {"task_id": job.id, "tenant_id": ident.tenant_id, "status": "queued"}


# ---------- health ----------
async def check_db() -> bool:
    async def _ping():
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))

    try:
        await asyncio.wait_for(_ping(), timeout=3)
        return True
    except Exception:
        return False


async def check_llm() -> bool:
    # Mock LLM check. Set LLM_DOWN=1 in .env to simulate an LLM outage.
    return os.getenv("LLM_DOWN", "0") != "1"


@app.get("/health")
async def health():
    db_ok, llm_ok = await check_db(), await check_llm()
    all_ok = db_ok and llm_ok
    body = {
        "status": "ok" if all_ok else "down",
        "db": "ok" if db_ok else "down",
        "llm": "ok" if llm_ok else "down",
    }
    return JSONResponse(body, status_code=200 if all_ok else 503)