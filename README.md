# OpsPilot – AI-Powered DevOps Intelligence Platform

**Phase 1: Project Foundation and Backend Development**

OpsPilot is an intelligent infrastructure monitoring and incident management platform designed to evolve through multiple phases—from a clean FastAPI + MySQL backend foundation to metrics collection, ML anomaly detection, RAG runbook retrieval, and LLM-assisted incident investigation.

This repository currently implements **Phase 1 only**: the modular backend API, database layer, migrations, validation, error handling, tests, and documentation.

---

## Tech Stack (Phase 1)

| Layer | Technology |
|---|---|
| Language | Python 3.12+ |
| Web Framework | FastAPI + Uvicorn |
| Database | MySQL 8.0+ |
| ORM | SQLAlchemy 2.0 |
| Database Driver | PyMySQL (+ `cryptography` for MySQL 8 auth) |
| Migrations | Alembic |
| Validation | Pydantic v2 |
| Configuration | Pydantic Settings + `python-dotenv` |
| API Docs | OpenAPI / Swagger UI (`/docs`) |
| Testing | Pytest + HTTPX (`TestClient`) |
| Version Control | Git |

---

## Project Structure

```text
OpsPilot/
├── backend/
│   ├── app/
│   │   ├── main.py                    # FastAPI app factory, OpenAPI metadata, routers, error handlers
│   │   ├── core/
│   │   │   ├── config.py              # Pydantic Settings loading backend/.env
│   │   │   └── database.py            # SQLAlchemy 2.0 engine, SessionLocal, Base, get_db dependency
│   │   ├── models/
│   │   │   ├── application.py         # Application model & Environment enum
│   │   │   └── incident.py            # Incident model, Severity & Status enums
│   │   ├── schemas/
│   │   │   ├── application.py         # Application Create/Update/Response/List schemas
│   │   │   └── incident.py            # Incident Create/Update/Response/List schemas
│   │   ├── services/
│   │   │   ├── application_service.py # Application business logic & DB operations
│   │   │   └── incident_service.py    # Incident business logic, filtering & lifecycle rules
│   │   └── api/
│   │       └── routes/
│   │           ├── health.py          # GET /health, GET /health/db
│   │           ├── applications.py    # /api/v1/applications endpoints
│   │           └── incidents.py       # /api/v1/incidents endpoints
│   ├── tests/
│   │   ├── conftest.py                # Isolated test DB & TestClient fixtures
│   │   ├── test_health.py
│   │   ├── test_applications.py
│   │   └── test_incidents.py
│   ├── alembic/
│   │   ├── env.py                     # Reads DATABASE_URL dynamically from settings
│   │   ├── script.py.mako
│   │   └── versions/
│   │       └── 0001_initial_applications_and_incidents.py
│   ├── alembic.ini
│   ├── requirements.txt
│   ├── .env.example
│   └── .gitignore
├── docs/
│   └── architecture/
│       └── phase1-architecture.md     # Layered design, data model & future extensibility
└── README.md
```

---

## Getting Started (Windows PowerShell)

### 1. Create / verify the virtual environment and install dependencies

If you already have `.venv` (created with `uv`):

```powershell
uv pip install --python .\.venv\Scripts\python.exe -r backend\requirements.txt
```

Or with standard `pip`:

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r backend\requirements.txt
```

### 2. Create the MySQL database

In MySQL 8.0+ (CLI or MySQL Workbench):

```sql
CREATE DATABASE IF NOT EXISTS opspilot
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

### 3. Configure environment variables

Copy the template and replace placeholders with your local MySQL credentials:

```powershell
Copy-Item backend\.env.example backend\.env
```

Edit `backend/.env`:

```dotenv
APP_NAME=OpsPilot
APP_VERSION=0.1.0
DEBUG=true
DATABASE_URL=mysql+pymysql://YOUR_USER:YOUR_PASSWORD@localhost:3306/opspilot
```

> **Never commit `backend/.env`.** It is excluded in both root `.gitignore` and `backend/.gitignore`.

### 4. Run database migrations

```powershell
cd backend
..\.venv\Scripts\alembic.exe upgrade head
```

Useful Alembic commands:

```powershell
# Preview SQL without connecting to MySQL
..\.venv\Scripts\alembic.exe upgrade head --sql

# Check current applied revision
..\.venv\Scripts\alembic.exe current

# Generate a new migration after editing SQLAlchemy models
..\.venv\Scripts\alembic.exe revision --autogenerate -m "describe change"
```

### 5. Start the API server

```powershell
cd backend
..\.venv\Scripts\uvicorn.exe app.main:app --reload
```

Open:
- API Root: http://127.0.0.1:8000/
- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI Schema: http://127.0.0.1:8000/openapi.json

---

## API Reference

### Health

| Method | Endpoint | Description | Responses |
|---|---|---|---|
| `GET` | `/` | API metadata and docs URL | `200` |
| `GET` | `/health` | Application liveness check | `200` |
| `GET` | `/health/db` | MySQL connectivity check (`SELECT 1`) | `200`, `503` |

### Applications (`/api/v1/applications`)

| Method | Endpoint | Description | Responses |
|---|---|---|---|
| `POST` | `/api/v1/applications` | Register a monitored application | `201`, `409`, `422` |
| `GET` | `/api/v1/applications` | List applications (`skip`, `limit`) | `200`, `422` |
| `GET` | `/api/v1/applications/{application_id}` | Get application by UUID | `200`, `404`, `422` |
| `PUT` | `/api/v1/applications/{application_id}` | Update application fields | `200`, `404`, `409`, `422` |
| `DELETE` | `/api/v1/applications/{application_id}` | Delete application (cascades incidents) | `204`, `404`, `422` |

Example request (`POST /api/v1/applications`):

```json
{
  "name": "payments-api",
  "description": "Handles checkout and billing transactions.",
  "environment": "production",
  "base_url": "https://payments.example.com"
}
```

### Incidents (`/api/v1/incidents`)

| Method | Endpoint | Description | Responses |
|---|---|---|---|
| `POST` | `/api/v1/incidents` | Create an incident for an existing app | `201`, `404`, `422` |
| `GET` | `/api/v1/incidents` | List incidents (filters: `application_id`, `severity`, `status`; pagination: `skip`, `limit`) | `200`, `422` |
| `GET` | `/api/v1/incidents/{incident_id}` | Get incident by UUID | `200`, `404`, `422` |
| `PUT` | `/api/v1/incidents/{incident_id}` | Update incident & manage `resolved_at` | `200`, `404`, `409`, `422` |
| `DELETE` | `/api/v1/incidents/{incident_id}` | Delete incident | `204`, `404`, `422` |

Example request (`POST /api/v1/incidents`):

```json
{
  "application_id": "00000000-0000-0000-0000-000000000000",
  "title": "High API latency",
  "description": "p99 response time exceeded 2s on checkout endpoint.",
  "severity": "high",
  "source": "manual"
}
```

#### Incident Status Lifecycle

- Allowed transitions:
  - `open` → `open`, `investigating`, `resolved`
  - `investigating` → `open`, `investigating`, `resolved`
  - `resolved` → `resolved`, `investigating` (reopen)
- Disallowed transition:
  - `resolved` → `open` returns `409 Conflict`
- `resolved_at` is strictly server-managed:
  - Set to current UTC time when entering `resolved`
  - Preserved when remaining `resolved`
  - Cleared to `null` when reopened to `investigating`

---

## Running Tests

Tests run against an **isolated in-memory SQLite database** with foreign keys enabled, so they never touch your development MySQL database.

```powershell
cd backend
..\.venv\Scripts\pytest.exe -v
```

To run the same test suite against a dedicated MySQL test database:

```powershell
$env:TEST_DATABASE_URL = "mysql+pymysql://YOUR_USER:YOUR_PASSWORD@localhost:3306/opspilot_test"
..\.venv\Scripts\pytest.exe -v
```

---

## Architecture Documentation

See [docs/architecture/phase1-architecture.md](docs/architecture/phase1-architecture.md) for the layered architecture diagram, ER diagram, design decisions, and extension points for future phases (`monitoring/`, `ml/`, `rag/`, `workers/`, `analytics/`).
