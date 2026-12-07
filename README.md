# Week 7 Assessment: Full-Stack AI + Production

This repository holds the four tasks of the Week 7 assessment. Each task lives in its own standalone folder with its own code, `requirements.txt` and run instructions.

| # | Task | Folder | Main topics |
|---|------|--------|-------------|
| 1 | Authentication and Multi-Tenancy | `week7-task1-auth-multitenancy` | JWT, bcrypt, OAuth2, roles, tenant filter, PostgreSQL Row Level Security |
| 2 | Async, Background Jobs and Observability | `week7-task2-async-observability` | asyncpg, AsyncSession, BackgroundTasks, Celery, JSON logging, `/health` |
| 3 | Docker and Docker Compose | `week7-task3-docker-compose` | multi-stage Dockerfile, non-root user, Compose, healthchecks, volumes |
| 4 | AWS Deployment and Runbook | `week7-task4-aws-runbook` | IAM, S3 presigned URL, EC2 security group, CloudWatch, billing alarm, runbook |

## Repository structure

```
Week7_Assessment_Fullstack AI/
├── README.md
├── week7-task1-auth-multitenancy/
│   ├── app/ (config, database, models, security, deps, main)
│   ├── setup_db.py
│   ├── test_tenancy.py
│   ├── test_rls.py
│   └── requirements.txt
├── week7-task2-async-observability/
│   ├── app/ (config, models, database, logging_config, middleware, background, tasks, main)
│   ├── setup_db.py
│   ├── demo.py
│   └── requirements.txt
├── week7-task3-docker-compose/
│   ├── app/ (main, worker)
│   ├── Dockerfile
│   ├── Dockerfile.single
│   ├── docker-compose.yml
│   ├── .dockerignore
│   ├── .env.example
│   └── requirements.txt
└── week7-task4-aws-runbook/
    ├── app/ (cw_logging, main)
    ├── scripts/ (common, 01_iam, 02_s3, 03_cloudwatch, traffic, verify_health)
    ├── docs/ (runbook.md, iam-policy.json, screenshots/)
    ├── sample_docs/report.txt
    ├── Dockerfile
    ├── docker-compose.yml
    └── .env.example
```

## Prerequisites

- Windows with PowerShell, VS Code and Git
- Python 3.11 or newer
- PostgreSQL running locally (Tasks 1 and 2)
- Docker Desktop (Tasks 2, 3 and 4; Task 2 uses it for Redis)
- No AWS account is needed, because Task 4 uses LocalStack (a free local AWS emulator)


> **Port note:** Tasks 2, 3 and 4 all use port **8000**. Run one task at a time and stop the previous one first (`Ctrl+C`, or `docker compose down`).

> **Secrets:** `.env` files are never committed. Each task is committed with a `.gitignore` that excludes `.env`, and Tasks 3 and 4 ship a `.env.example` to copy.

General setup pattern for each Python task:

```powershell
cd "week7-task1-auth-multitenancy"
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## Task 1: Authentication and Multi-Tenancy

**Folder:** `week7-task1-auth-multitenancy`

### What it does
- `POST /login` returns a JWT containing `sub`, `tenant_id` and `role`. Passwords are hashed with bcrypt and the secret key lives in `.env`.
- `OAuth2PasswordBearer` protects the API. It returns **401** for a missing, expired or tampered token and **403** for the wrong role.
- `tenant_id` is on the main tables, and every query filters by the token's tenant.
- PostgreSQL **Row Level Security** runs on `documents` with a policy on `current_setting('app.tenant_id')`.
- The app connects as `app_user`, a non-superuser, because superusers bypass RLS.
- A test proves tenant A can never read tenant B's data, even when the filter is forgotten.

### Run
1. Put your PostgreSQL password into `ADMIN_DATABASE_URL` in `.env`.
2. Set up the database, tables, seed data and RLS policy:
   ```powershell
   python setup_db.py
   ```
3. Run the tests:
   ```powershell
   python test_tenancy.py
   python test_rls.py
   ```
4. Optional manual check: `uvicorn app.main:app --reload`, then open http://127.0.0.1:8000/docs.

### Expected output
```
Tenant A GET /documents -> 3 rows | Tenant B document id -> 404
Expired token -> 401
```

Test users, all with password `password123`:

| User | Tenant | Role |
|------|--------|------|
| alice | A | admin |
| bob | A | user |
| carol | B | admin |
| dave | B | user |

---

## Task 2: Async, Background Jobs and Observability

**Folder:** `week7-task2-async-observability`

### What it does
- `GET /documents` and `POST /chat` are async and use asyncpg with `AsyncSession`.
- `BackgroundTasks` sends a welcome email after `POST /users`.
- A Celery job (`reindex_tenant`) re-indexes a tenant's documents, triggered by `POST /reindex`.
- JSON logging middleware records `request_id`, `user_id`, `tenant_id`, `path`, `status` and `duration_ms`, and returns the id in the `X-Request-ID` header.
- `GET /health` returns `{"status":"ok","db":"ok","llm":"ok"}`, or **503** when something is down.

### Run
1. Start Redis (the Celery broker):
   ```powershell
   docker run -d --name redis-week7 -p 6379:6379 redis:7
   ```
2. Put your PostgreSQL password into `DATABASE_URL` in `.env`, then run `python setup_db.py`.
3. Start three terminals in the project folder, each with the venv active:
   ```powershell
   uvicorn app.main:app --no-access-log                                   # terminal 1: API
   celery -A app.tasks.celery_app worker --loglevel=info -P solo           # terminal 2: worker
   python demo.py                                                          # terminal 3: demo
   ```
4. Health check with the database stopped:
   ```powershell
   Stop-Service <postgres-service-name>     # Administrator PowerShell
   curl.exe -i http://127.0.0.1:8000/health
   ```

### Expected output
```
{"request_id": "a1b2", "tenant_id": 1, "path": "/chat", "status": 200, "duration_ms": 640}
```
Your `request_id` and `duration_ms` values will differ. With the database stopped, `/health` returns 503 with `"db":"down"`.

---

## Task 3: Docker and Docker Compose

**Folder:** `week7-task3-docker-compose`

### What it does
- A multi-stage `Dockerfile` on `python:3.11-slim` runs as the non-root user `appuser`, with a `.dockerignore`.
- `Dockerfile.single` is the "before" build, used only for the image size comparison.
- `docker-compose.yml` defines `api`, `db`, `redis`, `qdrant` and a Celery `worker`, with named volumes, a network and `env_file`.
- `db` has a healthcheck, and `api` and `worker` wait with `depends_on: condition: service_healthy`.

### Run
```powershell
copy .env.example .env

# image size before and after
docker build -f Dockerfile.single -t week7-api:single .
docker build -t week7-api:multi .
$user   = docker run --rm week7-api:multi whoami
$before = docker image inspect week7-api:single --format '{{.Size}}'
$after  = docker image inspect week7-api:multi  --format '{{.Size}}'
"whoami -> $user | Image: $([math]::Round($before/1e9,1)) GB -> $([math]::Round($after/1e6)) MB"

# start from a clean state
docker compose down -v
docker compose up -d
docker compose ps --format "table {{.Service}}\t{{.Status}}"
```

Prove data survives a restart:
```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/notes -ContentType "application/json" -Body '{"text":"survive restart"}'
docker compose down        # no -v, so volumes are kept
docker compose up -d
Invoke-RestMethod http://localhost:8000/notes     # the note is still there
```

### Expected output
```
whoami -> appuser | Image: 1.1 GB -> 420 MB
api (healthy) | db (healthy) | redis | qdrant | worker
```
`whoami -> appuser` and the service list match exactly. The image sizes depend on your machine, so the submitted numbers are the ones measured locally (the multi-stage image was 474 MB in this run).

---

## Task 4: AWS Deployment and Runbook

**Folder:** `week7-task4-aws-runbook`

No AWS account was available, so this task is a **local simulation** using LocalStack, as the task allows. The scripts use boto3 and run unchanged on real AWS once `AWS_ENDPOINT_URL` is removed from `.env`.

| Requirement | Local simulation |
|-------------|------------------|
| IAM least-privilege user (one bucket) | LocalStack IAM, policy saved in `docs/iam-policy.json` |
| Private S3 bucket and 10-minute presigned URL | LocalStack S3 with boto3 (`ExpiresIn=600`) |
| EC2 and security group | Docker Compose publishing only port 8000 |
| `/health` from outside | Called through the PC's LAN IP, which stands in for the EC2 public IP |
| CloudWatch logs, Insights query, billing alarm | LocalStack CloudWatch |
| `llm: ok` | Mock by default, or a real Ollama check with `LLM_MODE=ollama` |

### Run
```powershell
copy .env.example .env
docker compose up -d --build
Start-Sleep 30

python scripts\01_iam_least_privilege.py
python scripts\02_s3_upload_presign.py
python scripts\verify_health.py <your-lan-ip>      
python scripts\traffic.py
python scripts\03_cloudwatch_setup.py
```

If the CloudWatch script errors with "Missing Action", pin the AWS libraries to match LocalStack:
```powershell
pip install "boto3==1.35.90" "botocore==1.35.90"
```

### Expected output
```
http://<ec2-public-ip>:8000/health -> {"status":"ok","db":"ok","llm":"ok"}
```
In the simulation the host shows the PC's LAN IP. The JSON part is identical.

The runbook is in `docs/runbook.md`. It covers git push to live URL, rollback, the top 5 failures with fixes, and the exact commands for a real AWS deployment.

---

## Requirement checklist

| Task | Requirement | Where |
|------|-------------|-------|
| 1 | Login with JWT, bcrypt, `.env` secret | `app/security.py`, `app/main.py` |
| 1 | 401 and 403 handling | `app/deps.py`, `app/security.py` |
| 1 | Tenant filter and RLS | `app/main.py`, `setup_db.py` |
| 1 | Proof tenant A can't read tenant B | `test_tenancy.py`, `test_rls.py` |
| 2 | Two async endpoints (asyncpg) | `app/main.py`, `app/database.py` |
| 2 | BackgroundTasks and Celery jobs | `app/background.py`, `app/tasks.py` |
| 2 | JSON logging and `X-Request-ID` | `app/middleware.py`, `app/logging_config.py` |
| 2 | `/health` with 503 | `app/main.py` |
| 3 | Multi-stage, non-root, `.dockerignore` | `Dockerfile`, `.dockerignore` |
| 3 | Compose with 5 services, volumes, network, `env_file` | `docker-compose.yml` |
| 3 | db healthcheck and `service_healthy` | `docker-compose.yml` |
| 3 | Data survives restart | `docker compose down` then `up -d` |
| 4 | IAM, S3 presigned URL | `scripts/01_*.py`, `scripts/02_*.py` |
| 4 | EC2 and security group, `/health` | `docker-compose.yml`, `docs/runbook.md` section 7 |
| 4 | CloudWatch logs, Insights, billing alarm | `app/cw_logging.py`, `scripts/03_*.py` |
| 4 | Runbook | `docs/runbook.md` |

## Git workflow

Each file is committed separately with a single-line message in the form `type(taskN): description`, for example:

```
feat(task1): add POST /login and tenant-filtered /documents endpoints
test(task3): add ...
docs(task4): add runbook with deploy, rollback, top 5 failures and AWS commands
```

Before pushing, check that no secrets are tracked:
```powershell
git status          # .env must NOT appear as tracked
git log --oneline
git push
```

## Troubleshooting quick reference

| Problem | Fix |
|---------|-----|
| `password authentication failed` | Fix the PostgreSQL password in `.env`. URL-encode special characters, e.g. `@` becomes `%40`. |
| `port 8000 already in use` | Stop the previous task, or run `docker compose down`. |
| `ModuleNotFoundError: app` | Run commands from the task's root folder with the venv active. |
| RLS test shows all rows (Task 1) | The app is connected as a superuser. Check that `APP_DATABASE_URL` uses `app_user`. |
| Celery worker crashes on Windows (Task 2) | Use `-P solo`. |
| Worker error `No module named 'packaging'` (Task 3) | Make sure `packaging==24.2` is in `requirements.txt`, then `docker compose up -d --build`. |
| `Dockerfile.single: no such file` (Task 3) | The file is missing or hidden by `.dockerignore`. Recreate it and remove it from `.dockerignore`. |
| `docker: error during connect` | Start Docker Desktop. |
| CloudWatch alarm error "Missing Action" (Task 4) | Pin `boto3==1.35.90` and `botocore==1.35.90`. |
| `verify_health.py` times out on the LAN IP | Windows Firewall blocks port 8000. Run it without an argument to use 127.0.0.1. |