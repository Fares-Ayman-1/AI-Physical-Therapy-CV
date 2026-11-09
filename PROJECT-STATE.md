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
- **Phase 5, step 2 (account pages, committed 2026-11-09):** S3 sign-up and e-mail confirmation, S4 accept
  invitation, S5/S6 forgot and reset password; a correct sign-in by an unconfirmed physiotherapist sends a
  fresh confirmation link.
- **Last session:** Phase 5, step 3 (S1 landing page, the start page at `/en` and `/ar`):
  - hero with a demo session on a phone screen: a still picture first, then, on capable devices, an
    interactive 3D skeleton doing a seated knee extension (drag to turn it; it leans toward the mouse);
  - the 3D scene is plain three.js in its own file (135 KB gzipped), loaded after the first paint and
    drawn only while on screen; reduced motion, no WebGL or data saver keep the still picture; phones and
    low-end devices get a lighter version;
  - the numbers and the coaching message are HTML over the scene; the demo follows the real knee rules
    (target 110°, two short repetitions get "Straighten your knee fully");
  - how it works, the two portals, privacy, footer; English and Arabic, phones down to 292px;
  - 64 backend tests, 28 frontend tests.
- **Next step:** Phase 5, step 4: the patient pages P1–P9 with the live session (MediaPipe in the
  browser), then step 5: the therapist pages T1–T7.

## Phases

| Phase | What | Status |
|-------|------------------------------------------------|-------------|
| 0 | Discovery: `SPEC.md` | approved 2026-11-07 |
| 1 | UI designs for every page | approved 2026-11-07 |
| 2 | Project setup | approved 2026-11-07 |
| 3 | Models and migrations | approved 2026-11-07 |
| 4 | API and auth | approved 2026-11-07 |
| 5 | Frontend | in progress (steps 1–3 of 5: app shell, account pages, landing page) |
| 6 | Production hardening | |
| 7 | Deployment | |
| 8 | Launch checks | |
