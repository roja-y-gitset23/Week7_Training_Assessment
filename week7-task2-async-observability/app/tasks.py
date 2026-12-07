import time

from celery import Celery
from sqlalchemy import create_engine, func, update
from sqlalchemy.orm import Session

from app.config import REDIS_URL, SYNC_DATABASE_URL
from app.logging_config import log_json
from app.models import Document

celery_app = Celery("week7", broker=REDIS_URL, backend=REDIS_URL)
sync_engine = create_engine(SYNC_DATABASE_URL)


@celery_app.task(name="reindex_tenant")
def reindex_tenant(tenant_id: int) -> dict:
    time.sleep(2)  # pretend to rebuild a search index
    with Session(sync_engine) as s:
        result = s.execute(
            update(Document).where(Document.tenant_id == tenant_id).values(indexed_at=func.now())
        )
        s.commit()
    log_json(event="reindex_done", tenant_id=tenant_id, documents=result.rowcount)
    return {"tenant_id": tenant_id, "documents": result.rowcount}