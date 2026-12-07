from sqlalchemy import select, text

from app.database import SessionLocal, tenant_session
from app.models import Document

for tid, name, expected in [(1, "A", 3), (2, "B", 2)]:
    db = tenant_session(tid)
    rows = db.execute(select(Document)).scalars().all()  # NO tenant filter
    ids = sorted({r.tenant_id for r in rows})
    print(f"Tenant {name} query WITHOUT filter -> {len(rows)} rows, tenant_ids={ids}")
    assert len(rows) == expected and ids == [tid]
    db.close()

db = tenant_session(1)
row = db.execute(select(Document).where(Document.id == 4)).scalar_one_or_none()
print(f"Tenant A reads Tenant B doc id 4 WITHOUT filter -> {row}")
assert row is None
db.close()

db = SessionLocal()  # app.tenant_id never set
count = db.execute(text("SELECT count(*) FROM documents")).scalar()
print(f"No tenant set -> {count} rows")
assert count == 0
db.close()

print("RLS PASSED: tenant A can never read tenant B data")