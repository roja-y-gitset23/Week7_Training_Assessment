from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import ADMIN_DATABASE_URL
from app.models import Base, Document, Tenant, User
from app.security import hash_password

url = make_url(ADMIN_DATABASE_URL)

# 1) create database + non-superuser role
maint = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
with maint.connect() as c:
    if not c.execute(text("SELECT 1 FROM pg_database WHERE datname=:n"), {"n": url.database}).scalar():
        c.execute(text(f'CREATE DATABASE "{url.database}"'))
    if not c.execute(text("SELECT 1 FROM pg_roles WHERE rolname='app_user'")).scalar():
        c.execute(text("CREATE ROLE app_user LOGIN PASSWORD 'app_pass' NOSUPERUSER NOBYPASSRLS"))

# 2) tables + seed data (as admin)
admin = create_engine(url)
Base.metadata.drop_all(admin)
Base.metadata.create_all(admin)

with Session(admin) as s:
    s.add_all([Tenant(id=1, name="Tenant A"), Tenant(id=2, name="Tenant B")])
    s.flush()
    pw = hash_password("password123")
    s.add_all([
        User(username="alice", password_hash=pw, role="admin", tenant_id=1),
        User(username="bob",   password_hash=pw, role="user",  tenant_id=1),
        User(username="carol", password_hash=pw, role="admin", tenant_id=2),
        User(username="dave",  password_hash=pw, role="user",  tenant_id=2),
    ])
    for i in range(1, 4):
        s.add(Document(title=f"Tenant A doc {i}", content="A secret", tenant_id=1))
    for i in range(1, 3):
        s.add(Document(title=f"Tenant B doc {i}", content="B secret", tenant_id=2))
    s.commit()

# 3) permissions + Row Level Security
with admin.begin() as c:
    c.execute(text("GRANT USAGE ON SCHEMA public TO app_user"))
    c.execute(text("GRANT SELECT, INSERT, UPDATE, DELETE ON tenants, users, documents TO app_user"))
    c.execute(text("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_user"))
    c.execute(text("ALTER TABLE documents ENABLE ROW LEVEL SECURITY"))
    c.execute(text("ALTER TABLE documents FORCE ROW LEVEL SECURITY"))
    c.execute(text("DROP POLICY IF EXISTS tenant_isolation ON documents"))
    c.execute(text("""
        CREATE POLICY tenant_isolation ON documents
        USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::int)
    """))

print("Database ready: 2 tenants, 4 users, 5 documents (A=3, B=2), RLS enabled")