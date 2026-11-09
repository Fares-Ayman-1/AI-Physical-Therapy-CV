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
- **Phase 5, step 3 (landing page, committed 2026-11-09):** S1 with the interactive 3D demo in the hero
  (plain three.js, own file, still-picture fallback).
- **Decision (Fares, 2026-11-09):** knee extension keeps the seated exercise and uses the real inner
  hip-knee-ankle angle: rest 90°, target 170°, a rep counts from 160° (rules version 2). Sample data,
  tests and the landing demo moved to this scale (105 of 110 became 165 of 170).
- **Last session:** Phase 5, step 4 (patient pages):
  - the prototype engine ported to TypeScript (`frontend/src/live/engine`: angles, One-Euro filter, rep
    counter, mistake rules, feedback, score, tracker) with the prototype's 6 tests plus a knee test;
  - MediaPipe pose tracking in the browser (runtime served by the app, model from Google's storage),
    camera, voice (Web Speech), skeleton overlay;
  - P1 welcome and consent (required before any patient page), P2 Today, P3 guide, P4 camera check,
    P5 live session with rest between sets, P6 pain check (stop message at 7+), P7 summary (both
    languages), P8 progress charts, P9 settings (language, voice, speed, text size);
  - finished sessions wait on the device until the server has them (sent once, by `client_id`);
  - development-only `?simulate` person for trying the live screens without a camera;
  - 64 backend tests, 35 frontend tests.
- **Next step:** Phase 5, step 5: the therapist pages T1–T7.

## Phases

| Phase | What | Status |
|-------|------------------------------------------------|-------------|
| 0 | Discovery: `SPEC.md` | approved 2026-11-07 |
| 1 | UI designs for every page | approved 2026-11-07 |
| 2 | Project setup | approved 2026-11-07 |
| 3 | Models and migrations | approved 2026-11-07 |
| 4 | API and auth | approved 2026-11-07 |
| 5 | Frontend | in progress (steps 1–4 of 5: app shell, account pages, landing page, patient pages) |
| 6 | Production hardening | |
| 7 | Deployment | |
| 8 | Launch checks | |
