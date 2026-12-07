import os
from contextlib import asynccontextmanager

import redis
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from qdrant_client import QdrantClient
from sqlalchemy import String, create_engine, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.worker import process_note

DATABASE_URL = os.environ["DATABASE_URL"]
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
QDRANT_URL = os.getenv("QDRANT_URL", "http://qdrant:6333")

engine = create_engine(DATABASE_URL, pool_pre_ping=True)


class Base(DeclarativeBase):
    pass


class Note(Base):
    __tablename__ = "notes"
    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(String(500))


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Week 7 - Docker Compose", lifespan=lifespan)


class NoteIn(BaseModel):
    text: str


def _status(fn) -> str:
    try:
        fn()
        return "ok"
    except Exception:
        return "down"


def _db():
    with engine.connect() as c:
        c.execute(text("SELECT 1"))


def _redis():
    redis.Redis.from_url(REDIS_URL, socket_connect_timeout=2).ping()


def _qdrant():
    QdrantClient(url=QDRANT_URL, timeout=2).get_collections()


@app.get("/health")
def health():
    body = {"status": "ok", "db": _status(_db), "redis": _status(_redis), "qdrant": _status(_qdrant)}
    if "down" in body.values():
        body["status"] = "down"
        return JSONResponse(body, status_code=503)
    return body


@app.post("/notes", status_code=201)
def create_note(body: NoteIn):
    with Session(engine) as s:
        note = Note(text=body.text)
        s.add(note)
        s.commit()
        note_id = note.id
    try:
        process_note.delay(note_id)  # Celery worker picks this up
    except Exception:
        pass
    return {"id": note_id, "text": body.text}


@app.get("/notes")
def list_notes():
    with Session(engine) as s:
        rows = s.execute(select(Note).order_by(Note.id)).scalars().all()
        return [{"id": n.id, "text": n.text} for n in rows]