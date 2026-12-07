import os

from celery import Celery

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
celery_app = Celery("week7", broker=REDIS_URL, backend=REDIS_URL)


@celery_app.task(name="process_note")
def process_note(note_id: int) -> int:
    print(f"Processed note {note_id}", flush=True)
    return note_id