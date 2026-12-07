import json
import os
import queue
import sys
import threading
import time

import boto3

LOG_GROUP = os.getenv("CW_LOG_GROUP", "/week7/api")
LOG_STREAM = os.getenv("CW_LOG_STREAM", "api-container")
_queue: "queue.Queue[dict]" = queue.Queue()


def log_json(**fields):
    line = json.dumps(fields)
    print(line, flush=True)
    _queue.put({"timestamp": int(time.time() * 1000), "message": line})


def _shipper():
    client, ready = None, False
    while True:
        time.sleep(1)
        batch = []
        while not _queue.empty() and len(batch) < 100:
            batch.append(_queue.get())
        if not batch:
            continue
        try:
            if client is None:
                client = boto3.client("logs")
            if not ready:
                for fn, kwargs in (
                    (client.create_log_group, {"logGroupName": LOG_GROUP}),
                    (client.create_log_stream, {"logGroupName": LOG_GROUP, "logStreamName": LOG_STREAM}),
                ):
                    try:
                        fn(**kwargs)
                    except client.exceptions.ResourceAlreadyExistsException:
                        pass
                ready = True
            client.put_log_events(logGroupName=LOG_GROUP, logStreamName=LOG_STREAM, logEvents=batch)
        except Exception as exc:  # keep the API alive; retry the batch next second
            print(f"cloudwatch shipping failed: {exc}", file=sys.stderr, flush=True)
            for event in batch:
                _queue.put(event)
            time.sleep(4)


def start_shipper():
    threading.Thread(target=_shipper, daemon=True).start()