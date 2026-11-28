# Project state — web app

- **Current phase:** 8 (launch checks), next. Phases 0 to 4 approved on 2026-11-07, phase 5 on 2026-11-09, phase 6
  on 2026-11-10, phase 7 on 2026-11-12.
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
- **Decisions for Phase 7 (Fares, 2026-11-10):** Railway; e-mail from his Gmail address through the Gmail API
  (Railway's Hobby plan blocks SMTP); production only, no staging; push `web-app` to GitHub and deploy from it.
- **Phase 7, live since 2026-11-12:** https://web-production-bafc1422.up.railway.app (Railway, deployed from
  `web-app` after CI). Checked live: health, pages in both languages, security headers, https, the self-hosted
  pose model, the release step, auto-deploy on push, and the per-IP sign-in limit (now read from `X-Real-IP`;
  `X-Forwarded-For` ends in a changing Railway hop), and a real confirmation e-mail sent from Fares's Gmail
  (he signed up as the first physiotherapist). Still open: backups, Sentry, a rollback rehearsal
  (`TODO-PRODUCTION.md` 8, 19, 21).
- **Phase 7, the setup (committed 2026-11-10 and 2026-11-12, pushed to GitHub):**
  - one Docker image (frontend build, pose model on our domain, non-root uvicorn), checked locally against an empty
    database in production mode: migrations from zero, reference data, health, pages, CSP, model loading;
  - `.railway/railway.ts` (Infrastructure as Code; `railway.json` stops being read on 2026-12-01): Dockerfile build,
    watch paths, `scripts/release.py` as pre-deploy, health check, one replica, the variable list;
  - Railway project `ai-physical-therapy` with Postgres and the `web` service, its variables (secrets only in
    Railway) and the address https://web-production-bafc1422.up.railway.app;
  - the Gmail API sender and `scripts/gmail_token.py`; the client IP from Railway's proxy entry; `/health` shows the
    version; CI also builds the image; 83 backend tests.
- **Work happens in the worktree `.worktrees/web-app`**, because the main folder is on the `models` branch (model
  building plan session).
- **Next step:** Phase 8, the launch checks on the live site, written up in `LAUNCH-REPORT.md`.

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
| 7 | Deployment | approved 2026-11-12 |
| 8 | Launch checks | next |
