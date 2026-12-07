from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import DATABASE_URL

# timeout = seconds asyncpg waits to connect (so /health fails fast when DB is stopped)
engine = create_async_engine(DATABASE_URL, pool_pre_ping=True, connect_args={"timeout": 3})
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_db():
    async with SessionLocal() as session:
        yield session