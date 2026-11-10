# Conventions — web app

Read `SPEC.md` (what we build) and `PROJECT-STATE.md` (where we are) before working on the web app.

## Layout

```
backend/    FastAPI app (Python 3.13)
  app/
    main.py          create_app(): API under /api/v1, serves frontend/dist in production
    core/            config (env settings), database (engine, one session per request), errors (one error format)
    models/          SQLAlchemy 2.0 tables, one file per area
    schemas/         Pydantic input/output models (Create / Update / Out)
    services/        ALL business logic; takes a session + validated data
    routers/         thin HTTP layer: parse, call one service, shape the response
    integrations/    one client per external service (e-mail, later others), easy to mock
  alembic/          migrations (from Phase 3)
  tests/            pytest, against the separate test database
frontend/   React + Vite + TypeScript
  src/api/          fetch wrapper and API calls
  src/pages/        one folder per area: shared/, patient/, therapist/
  src/components/   shared UI pieces
  src/i18n/         English and Arabic texts
  src/live/         the live-session engine (pose → angles → reps → mistakes → feedback)
design/     the UI designs; every page is built to match its PNG
```

## Run it locally

```bash
docker compose up -d db                                   # PostgreSQL 16 on port 5433
cd backend && python -m venv .venv && .venv/Scripts/pip install -r requirements-dev.txt
cp .env.example .env                                      # local values only
.venv/Scripts/alembic upgrade head                        # build the tables (migrations in alembic/versions)
.venv/Scripts/python scripts/seed_dev.py                  # exercise library + fictional sample people
.venv/Scripts/uvicorn app.main:app --reload --port 8000   # API: http://localhost:8000/api/v1/docs
cd frontend && npm install && npm run dev                 # app: http://localhost:5173
```

Tests: `cd backend && .venv/Scripts/pytest` (rebuilds the test database from the migrations), then
`cd frontend && npm test`. Lint: `cd backend && .venv/Scripts/ruff check .` and `cd frontend && npm run lint`.
GitHub Actions (`.github/workflows/ci.yml`) runs all of them, plus the frontend build, on every push.

Without a camera: in development, add `?simulate` to a session page
(`/en/patient/exercise/<plan row id>/session?simulate`). A made-up person then does the exercise through the
real engine, so the live screens, the rest between sets, saving, the pain check and the summary can be tried.
It is not part of the production build.

The sample accounts (all fictional, development only) use the password `DEV_PASSWORD` in
`backend/app/seed/dev.py`: physiotherapists `salma.adel@example.com` and `karim.nabil@example.com`, patients such
as `ahmed.mahmoud@example.com`. In production only `scripts/seed_reference.py` runs (exercise library and alert
rules).

## Rules

**Backend**
- Routes stay thin, about 30 lines at most. Business rules live in `services/`, never in routes.
- Every change to the database is an Alembic migration. Applied migrations are never edited.
- Every list endpoint is paginated (`limit`, `offset`).
- Writes that touch several tables run in one transaction. E-mails are sent after the commit.
- Every endpoint needs login unless it is marked public in `SPEC.md`.
- Anything loaded by id is checked to belong to the caller: a physiotherapist's own patient, or the
  patient themself.
- Errors use one format: `{"error": {"code", "message", "details"}}`. No stack traces reach the client.
- Secrets come only from environment variables. `.env` is never committed; `.env.example` lists every
  variable.

**Frontend**
- Pages call the real API, never made-up data.
- Every data view has loading, empty and error states.
- Colours, fonts, spacing and radii come from `design/tokens/tokens.css`. No raw hex values in
  components.
- English and Arabic are equal: every text goes through i18n, every page is checked right-to-left, and
  the URL keeps the language (`/en/...`, `/ar/...`).
- Status is always shown as icon + word + colour, never colour alone. Touch targets are at least 48 px.

**Clinical content and privacy**
- No video or image of a patient is stored or sent; only numbers.
- Thresholds, messages and alert rules are examples until a physiotherapist confirms them. The app
  never diagnoses and never changes a plan by itself.

**Git**
- Work on a branch; `main` gets merged work only.
- Commits are written in plain English, describing what changed and why.
- Commits carry no co-author or tool attribution lines.
