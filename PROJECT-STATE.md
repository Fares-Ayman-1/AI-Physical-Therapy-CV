# Project state — web app

- **Current phase:** 2 (project setup), next. Phases 0 and 1 approved on 2026-11-07.
- **Completed:**
  - UI/UX design of 18 screens (`design/`);
  - database design (DEPI submission, Part 3);
  - `SPEC.md` (approved);
  - designs of the 5 missing pages (`design/screens/shared/03`–`06`, `patient/05-live-session/mobile-rest`).
- **Stack:** FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL 16; React + Vite + TypeScript; one domain.
- **Branch:** `web-app`.
- **Next step:** Phase 2: scaffold `backend/` and `frontend/`, Docker Compose for
  PostgreSQL, `/api/v1/health`.

## Phases

| Phase | What | Status |
|-------|------------------------------------------------|-------------|
| 0 | Discovery: `SPEC.md` | approved 2026-11-07 |
| 1 | UI designs for every page | approved 2026-11-07 |
| 2 | Project setup | next |
| 3 | Models and migrations | |
| 4 | API and auth | |
| 5 | Frontend | |
| 6 | Production hardening | |
| 7 | Deployment | |
| 8 | Launch checks | |
