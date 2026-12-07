from fastapi.testclient import TestClient

from app.main import app
from app.security import create_access_token

client = TestClient(app)


def auth(username: str, password: str = "password123") -> dict:
    r = client.post("/login", data={"username": username, "password": password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


alice, carol, bob = auth("alice"), auth("carol"), auth("bob")

# --- Expected Output line 1 ---
rows = client.get("/documents", headers=alice)
assert rows.status_code == 200 and len(rows.json()) == 3
tenant_b_doc_id = 4  # first Tenant B document
r = client.get(f"/documents/{tenant_b_doc_id}", headers=alice)
assert r.status_code == 404
print(f"Tenant A GET /documents -> {len(rows.json())} rows | Tenant B document id -> {r.status_code}")

# --- Expected Output line 2 ---
expired = create_access_token({"sub": "alice", "tenant_id": 1, "role": "admin"}, expires_minutes=-1)
r = client.get("/documents", headers={"Authorization": f"Bearer {expired}"})
assert r.status_code == 401
print(f"Expired token -> {r.status_code}")

# --- silent extra checks ---
assert len(client.get("/documents", headers=carol).json()) == 2          # tenant B sees 2
assert client.get("/documents").status_code == 401                        # missing token
good = alice["Authorization"].split()[1]
h, p, s = good.split(".")
tampered = ".".join([h, p, ("A" if s[0] != "A" else "B") + s[1:]])
assert client.get("/documents", headers={"Authorization": f"Bearer {tampered}"}).status_code == 401
assert client.delete("/documents/1", headers=bob).status_code == 403      # wrong role
assert client.delete("/documents/999", headers=alice).status_code == 404  # admin allowed