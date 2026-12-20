# OpsPilot Phase 1 – Backend Architecture

## 1. Layered Architecture

OpsPilot separates HTTP handling, validation, business logic, and persistence into dedicated layers:

```mermaid
flowchart LR
    Client["Client / Swagger UI"] --> Router["API Layer (FastAPI Routes)"]
    Router --> Schema["Validation Layer (Pydantic v2)"]
    Schema --> Service["Service Layer (Business Logic)"]
    Service --> ORM["Data Access Layer (SQLAlchemy 2.0)"]
    ORM --> DB[("MySQL 8.0+")]

    Config["Core (config.py & database.py)"] -.-> Router
    Config -.-> Service
    Config -.-> ORM
```

### Layer Responsibilities

- **Core (`backend/app/core/`)**
  - `config.py`: Typed Pydantic Settings loading environment variables and `backend/.env`.
  - `database.py`: Reusable SQLAlchemy 2.0 engine (`pool_pre_ping`, `pool_recycle`), `SessionLocal`, `Base` with deterministic constraint naming conventions, and `get_db()` dependency.
- **Models (`backend/app/models/`)**
  - SQLAlchemy 2.0 ORM tables (`Application`, `Incident`) using `Mapped`/`mapped_column`, `Uuid(as_uuid=True)`, UTC-aware `DateTime` values, `CHECK` constraints, unique constraints, foreign keys with `ON DELETE CASCADE`, and targeted indexes.
- **Schemas (`backend/app/schemas/`)**
  - Pydantic v2 request/response contracts with `extra="forbid"` on write schemas (preventing mass assignment of server-managed fields) and `from_attributes=True` on response schemas.
- **Services (`backend/app/services/`)**
  - Framework-independent business logic, pagination, filtering, duplicate guards, status transition validation, and automatic `resolved_at` handling.
  - Raises domain exceptions (`ApplicationNotFoundError`, `DuplicateApplicationError`, `IncidentNotFoundError`, `InvalidStatusTransitionError`) so services can later be reused by background workers or ML jobs.
- **API Routes (`backend/app/api/routes/`)**
  - Thin HTTP interface translating requests into service calls and domain exceptions into appropriate status codes (`404`, `409`, `422`, `503`).

---

## 2. Data Model

```mermaid
erDiagram
    applications ||--o{ incidents : "has many (ON DELETE CASCADE)"
    applications {
        char_32 id PK
        varchar_150 name "indexed"
        text description "nullable"
        varchar_20 environment "indexed, CHECK"
        varchar_500 base_url "nullable"
        bool is_active "default true"
        datetime created_at "UTC"
        datetime updated_at "UTC"
    }
    incidents {
        char_32 id PK
        char_32 application_id FK "indexed"
        varchar_200 title
        text description
        varchar_20 severity "indexed, CHECK"
        varchar_20 status "indexed, CHECK"
        varchar_100 source "nullable"
        datetime created_at "UTC, indexed"
        datetime updated_at "UTC"
        datetime resolved_at "UTC, nullable"
    }
```

### Key Constraints & Indexes

- `uq_applications_name_environment`: Allows the same application name across different environments while preventing duplicates within an environment.
- `ck_applications_valid_environment`, `ck_incidents_valid_severity`, `ck_incidents_valid_status`: Database-level enforcement behind Pydantic validation (MySQL 8.0.16+).
- `fk_incidents_application_id_applications`: Foreign key with `ON DELETE CASCADE`.
- `ix_incidents_app_status_severity`: Composite index supporting combined filtering on `GET /api/v1/incidents`.

---

## 3. MySQL Implementation Notes

- UUID columns use SQLAlchemy `Uuid(as_uuid=True)`, stored as `CHAR(32)` in MySQL and mapped automatically to Python `uuid.UUID`.
- MySQL `DATETIME` does not store timezone offsets; OpsPilot enforces UTC timestamps in Python (`datetime.now(UTC)`) for all writes.
- Connection pooling uses `pool_pre_ping=True` and `pool_recycle=1800` to prevent stale-connection errors.
- Alembic migrations read `DATABASE_URL` dynamically from `settings` so credentials are never stored in `alembic.ini`.

---

## 4. Future Extension Points

Future phases can add sibling modules under `backend/app/` without restructuring Phase 1:

- `monitoring/` — Prometheus, Grafana, and Loki integrations
- `ml/` — Pandas, NumPy, Scikit-learn, MLflow anomaly detection pipelines
- `rag/` — LangChain, Sentence Transformers, vector search, OpenAI investigation agents
- `workers/` — Async task queues and scheduled jobs
- `analytics/` — Aggregations, dashboards, Langfuse, and RAGAS evaluation
