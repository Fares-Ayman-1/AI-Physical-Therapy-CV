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
- **Last session:** Phase 5, step 1 (app shell):
  - English / Arabic: every page under `/en` or `/ar`; `/` redirects by saved choice, then browser
    language, then English (FastAPI in production, the client in development); Arabic pages are served
    with `lang="ar" dir="rtl"`; per-language message files with Arabic plural forms; Western digits;
  - login handling: access token in memory, restored from the refresh cookie on reload, renewed once on
    401 (one refresh at a time, also across tabs), role-based routing;
  - shared components from the design tokens, motion tokens, reduced-motion rule;
  - S2 sign-in, the patient frame (top bar / bottom tabs) and the physiotherapist frame (sidebar /
    icon rail / phone menu and tabs); the pages inside the frames are stand-ins until their step.
  - 63 backend tests, 18 frontend tests.
- **Next step:** Phase 5, step 2: S3–S6 (sign-up, accept invitation, forgot and reset password), then
  S1 landing (3D hero), the patient pages P1–P9 with the live session, the therapist pages T1–T7.

## Phases

| Phase | What | Status |
|-------|------------------------------------------------|-------------|
| 0 | Discovery: `SPEC.md` | approved 2026-11-07 |
| 1 | UI designs for every page | approved 2026-11-07 |
| 2 | Project setup | approved 2026-11-07 |
| 3 | Models and migrations | approved 2026-11-07 |
| 4 | API and auth | approved 2026-11-07 |
| 5 | Frontend | in progress (step 1 of 5: app shell) |
| 6 | Production hardening | |
| 7 | Deployment | |
| 8 | Launch checks | |
