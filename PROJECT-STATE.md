# Project state — web app

- **Current phase:** 7 (deployment), next. Phases 0 to 4 approved on 2026-11-07, phase 5 on 2026-11-09, phase 6
  on 2026-11-10.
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
- **Phase 5, step 4 (patient pages, committed 2026-11-09):** the prototype engine in TypeScript with its
  tests, MediaPipe in the browser, P1–P9 with the live session, sessions kept on the device until saved,
  development-only `?simulate` person.
- **Phase 5, step 5 (physiotherapist pages, committed 2026-11-09):**
  - T1 dashboard (numbers, alerts needing attention, recent sessions, most mistakes, adherence);
  - T2 patients (status filter, sort, search, pages; phones get cards) and T3 add patient (invitation,
    then the plan builder);
  - T4 patient profile (overview with range-of-motion, accuracy and pain charts, sessions, plan, private
    notes, resend invitation) and T5 session report (peak angle per rep, mistakes, the patient's summary,
    a note about the session);
  - T6 plan builder (weeks, library, sets/reps/target/days/rest/progression, copy to later weeks, locked
    weeks, draft and publish, or save an active plan);
  - T7 alerts (open/resolved, rule filters, resolve with a note, the rules with their example thresholds);
  - charts shared by both portals, loaded only with the pages that need them;
  - 64 backend tests, 35 frontend tests.
- **Phase 6, production hardening (committed 2026-11-10):**
  - a fresh security review of the whole codebase (2 high, 6 medium, 8 low findings); every high and medium
    finding is fixed, the lows are fixed or listed as accepted in `TODO-PRODUCTION.md`;
  - settings fail safe (a missing `ENVIRONMENT` means production; production refuses the console e-mail client and
    plain http), an SMTP e-mail client, Sentry (off until `SENTRY_DSN` is set), logs on stdout without tokens or
    row values, API docs only in development and tests, a 1 MB body limit, CSP on every page;
  - auth: link tokens after `#`, invitation lookup as a POST, breached-password check, per-account and
    per-therapist limits, a row lock on refresh;
  - data: input bounds, sessions only for their own plan week, consent checked on the server, races answered 409;
  - grouped queries for the patient list, dashboard and plans (`TODO-PRODUCTION` 11);
  - frontend: crash page, the privacy notice and terms page (draft), its links, sign-out clears a waiting session;
  - ruff and GitHub Actions CI; 78 backend tests, 35 frontend tests.
- **Defaults taken in Phase 6 (approved by Fares with the phase, 2026-11-10):**
  - API docs off in production (kept in `backend/openapi.json`);
  - Sentry added, off until a DSN is set;
  - new passwords checked against Have I Been Pwned (`BREACHED_PASSWORD_CHECK=false` turns it off);
  - the privacy notice and terms drafted for the team, marked as a draft until a lawyer checks it.
- **Next step:** Phase 7, deployment: hosting choice, e-mail provider, Sentry project, the model file on our
  domain, proxy settings and backups (`TODO-PRODUCTION.md` items marked 7).

## Phases

| Phase | What | Status |
|-------|------------------------------------------------|-------------|
| 0 | Discovery: `SPEC.md` | approved 2026-11-07 |
| 1 | UI designs for every page | approved 2026-11-07 |
| 2 | Project setup | approved 2026-11-07 |
| 3 | Models and migrations | approved 2026-11-07 |
| 4 | API and auth | approved 2026-11-07 |
| 5 | Frontend | approved 2026-11-09 |
| 6 | Production hardening | approved 2026-11-10 |
| 7 | Deployment | next |
| 8 | Launch checks | |
