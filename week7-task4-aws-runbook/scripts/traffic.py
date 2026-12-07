import time

import requests

BASE = "http://127.0.0.1:8000"
for ms in [0, 50, 120, 300, 800, 1500, 40, 2200]:
    r = requests.get(f"{BASE}/work", params={"ms": ms}, timeout=15)
    print(f"GET /work?ms={ms} -> {r.status_code}")
print(f"GET /health -> {requests.get(BASE + '/health', timeout=5).status_code}")
time.sleep(4)  # let the API ship its logs to CloudWatch
print("Traffic sent")