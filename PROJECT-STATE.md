# Project state — web app

- **Current phase:** 4 (API and auth), next. Phases 0 to 3 approved on 2026-11-07.
- **Completed:**
  - UI/UX design of 18 screens (`design/`);
  - database design (DEPI submission, Part 3);
  - `SPEC.md` (approved);
  - designs of the 5 missing pages (`design/screens/shared/03`–`06`, `patient/05-live-session/mobile-rest`).
- **Stack:** FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL 16; React + Vite + TypeScript; one domain.
- **Branch:** `web-app`.
- **Last session:** Phase 3: SQLAlchemy models for the 19 tables (`backend/app/models/`), 6 Alembic migrations
  (5 areas + 2 dashboard views), reference seed (6 exercises, 5 alert rules) and development seed (the fictional
  people of the designs, dates moved to today), 26 backend tests (migrations up and down, 15 database rules,
  seeds against the designs' numbers).
- **Next step:** Phase 4: authentication and the API (`SPEC.md` sections 6 and 7).

## Phases

| Phase | What | Status |
|-------|------------------------------------------------|-------------|
| 0 | Discovery: `SPEC.md` | approved 2026-11-07 |
| 1 | UI designs for every page | approved 2026-11-07 |
| 2 | Project setup | approved 2026-11-07 |
| 3 | Models and migrations | approved 2026-11-07 |
| 4 | API and auth | next |
| 5 | Frontend | |
| 6 | Production hardening | |
| 7 | Deployment | |
| 8 | Launch checks | |
