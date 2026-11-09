# Project state — web app

- **Current phase:** 5 (frontend), in progress. Phases 0 to 4 approved on 2026-11-07.
- **Completed:**
  - UI/UX design of 18 screens (`design/`);
  - database design (DEPI submission, Part 3);
  - `SPEC.md` (approved);
  - designs of the 5 missing pages (`design/screens/shared/03`–`06`, `patient/05-live-session/mobile-rest`).
- **Stack:** FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL 16; React + Vite + TypeScript; one domain.
- **Branch:** `web-app`.
- **Decisions for the frontend:** 3D: yes, an interactive 3D figure in the landing-page hero only (Fares,
  2026-11-07); first-time visitors with no language hint get English.
- **Phase 5, step 1 (app shell, committed 2026-11-07):** `/en` and `/ar` routing with server-side
  right-to-left, per-language messages with Arabic plurals, login handling (token in memory, restored
  from the refresh cookie, renewed once on 401), shared components, S2 sign-in, the patient and
  physiotherapist frames.
- **Last session:** Phase 5, step 2 (account pages):
  - S3 physiotherapist sign-up and the e-mail confirmation page (`/verify-email`);
  - S4 accept invitation (the patient is signed in and sent to the welcome page);
  - S5 forgot password and S6 reset password (signs this browser out, ends at sign-in);
  - e-mail link tokens leave the address bar at once and are kept in the page's history state;
  - backend fix: a correct sign-in by an unconfirmed physiotherapist sends a fresh confirmation link
    (at most one every 5 minutes), so an expired link is no longer a dead end;
  - 64 backend tests, 23 frontend tests.
- **Next step:** Phase 5, step 3: S1 landing page with the 3D hero, then the patient pages P1–P9 with the
  live session, then the therapist pages T1–T7.

## Phases

| Phase | What | Status |
|-------|------------------------------------------------|-------------|
| 0 | Discovery: `SPEC.md` | approved 2026-11-07 |
| 1 | UI designs for every page | approved 2026-11-07 |
| 2 | Project setup | approved 2026-11-07 |
| 3 | Models and migrations | approved 2026-11-07 |
| 4 | API and auth | approved 2026-11-07 |
| 5 | Frontend | in progress (steps 1–2 of 5: app shell, account pages) |
| 6 | Production hardening | |
| 7 | Deployment | |
| 8 | Launch checks | |
