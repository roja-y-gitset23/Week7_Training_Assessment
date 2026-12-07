from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import APP_DATABASE_URL

engine = create_engine(APP_DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


def tenant_session(tenant_id: int):
    """Session whose transaction has app.tenant_id set (used by RLS)."""
    db = SessionLocal()
    # set_config(..., true) == SET LOCAL: lasts only for this transaction
    db.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant_id)})
    return db