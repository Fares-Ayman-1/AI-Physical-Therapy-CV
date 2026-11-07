# Project state — web app

- **Current phase:** 5 (frontend), next. Phases 0 to 4 approved on 2026-11-07.
- **Completed:**
  - UI/UX design of 18 screens (`design/`);
  - database design (DEPI submission, Part 3);
  - `SPEC.md` (approved);
  - designs of the 5 missing pages (`design/screens/shared/03`–`06`, `patient/05-live-session/mobile-rest`).
- **Stack:** FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL 16; React + Vite + TypeScript; one domain.
- **Branch:** `web-app`.
- **Last session:** Phase 4: authentication (therapist sign-up and e-mail check, login, refresh-token rotation
  with reuse detection, logout, forgot / reset password, invitations, consent, rate limits) and the API of
  `SPEC.md` section 6 (35 endpoints: today, exercises, patients, plans, sessions, pain, progress, dashboard, alerts,
  notes), alert rules after each session and pain score plus a daily missed-sessions job, security headers,
  `backend/openapi.json`. 53 backend tests, including cross-therapist and cross-patient access.
- **Next step:** Phase 5: the frontend, page by page against the designs and the real API.

## Phases

| Phase | What | Status |
|-------|------------------------------------------------|-------------|
| 0 | Discovery: `SPEC.md` | approved 2026-11-07 |
| 1 | UI designs for every page | approved 2026-11-07 |
| 2 | Project setup | approved 2026-11-07 |
| 3 | Models and migrations | approved 2026-11-07 |
| 4 | API and auth | approved 2026-11-07 |
| 5 | Frontend | next |
| 6 | Production hardening | |
| 7 | Deployment | |
| 8 | Launch checks | |
