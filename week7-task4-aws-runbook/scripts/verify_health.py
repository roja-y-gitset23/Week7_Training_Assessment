import json
import sys

import requests

host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
url = f"http://{host}:8000/health"
resp = requests.get(url, timeout=5)
print(f"{url} -> {json.dumps(resp.json(), separators=(',', ':'))}")