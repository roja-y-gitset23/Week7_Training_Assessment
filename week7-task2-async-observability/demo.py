import time

import httpx

with httpx.Client(base_url="http://127.0.0.1:8000", timeout=15,
                  headers={"X-User-Id": "1", "X-Tenant-Id": "1"}) as c:
    r = c.get("/documents")
    print("GET  /documents ->", r.status_code, f"{len(r.json())} rows", "X-Request-ID:", r.headers["X-Request-ID"])

    r = c.post("/chat", json={"message": "Hello"})
    print("POST /chat      ->", r.status_code, r.json(), "X-Request-ID:", r.headers["X-Request-ID"])

    r = c.post("/users", json={"email": f"user{int(time.time())}@example.com", "name": "New User"})
    print("POST /users     ->", r.status_code, r.json())

    r = c.post("/reindex")
    print("POST /reindex   ->", r.status_code, r.json())

    time.sleep(3)
    r = c.get("/documents")
    print("After reindex   ->", [d["indexed_at"] is not None for d in r.json()])

    r = c.get("/health")
    print("GET  /health    ->", r.status_code, r.json())