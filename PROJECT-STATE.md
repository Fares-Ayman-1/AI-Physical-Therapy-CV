# Project state — web app

- **Current phase:** 3 (models and migrations), next. Phases 0, 1 and 2 approved on 2026-11-07.
- **Completed:**
  - UI/UX design of 18 screens (`design/`);
  - database design (DEPI submission, Part 3);
  - `SPEC.md` (approved);
  - designs of the 5 missing pages (`design/screens/shared/03`–`06`, `patient/05-live-session/mobile-rest`).
- **Stack:** FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL 16; React + Vite + TypeScript; one domain.
- **Branch:** `web-app`.
- **Last session:** Phase 2: `backend/` (FastAPI, settings, database session, one error format,
  `/api/v1/health`, 3 pytest tests), `frontend/` (React + Vite + TypeScript, design tokens, API client,
  3 vitest tests), `docker-compose.yml` (PostgreSQL 16 on port 5433 + test database), `CONVENTIONS.md`.
- **Next step:** Phase 3: SQLAlchemy models and Alembic migrations, after Fares approves the model summary.

## Phases

| Phase | What | Status |
|-------|------------------------------------------------|-------------|
| 0 | Discovery: `SPEC.md` | approved 2026-11-07 |
| 1 | UI designs for every page | approved 2026-11-07 |
| 2 | Project setup | approved 2026-11-07 |
| 3 | Models and migrations | next |
| 4 | API and auth | |
| 5 | Frontend | |
| 6 | Production hardening | |
| 7 | Deployment | |
| 8 | Launch checks | |
