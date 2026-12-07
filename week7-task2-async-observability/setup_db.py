import asyncio

import asyncpg
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import DATABASE_URL
from app.database import SessionLocal, engine
from app.models import Base, Document, User


async def main():
    url = make_url(DATABASE_URL)
    conn = await asyncpg.connect(
        user=url.username, password=url.password, host=url.host,
        port=url.port or 5432, database="postgres",
    )
    exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname=$1", url.database)
    if not exists:
        await conn.execute(f'CREATE DATABASE "{url.database}"')
    await conn.close()

    async with engine.begin() as c:
        await c.run_sync(Base.metadata.drop_all)
        await c.run_sync(Base.metadata.create_all)

    async with SessionLocal() as s:  # type: AsyncSession
        s.add(User(email="alice@tenant1.com", name="Alice", tenant_id=1))
        s.add_all([Document(title=f"Tenant 1 doc {i}", tenant_id=1) for i in range(1, 4)])
        s.add_all([Document(title=f"Tenant 2 doc {i}", tenant_id=2) for i in range(1, 3)])
        await s.commit()
    await engine.dispose()
    print("Database ready: 1 user, 5 documents (tenant 1 = 3, tenant 2 = 2)")


asyncio.run(main())