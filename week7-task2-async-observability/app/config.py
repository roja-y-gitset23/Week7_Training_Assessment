import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

DATABASE_URL = os.environ["DATABASE_URL"]  # postgresql+asyncpg://...
SYNC_DATABASE_URL = DATABASE_URL.replace("+asyncpg", "+psycopg2")  # used by Celery worker
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")