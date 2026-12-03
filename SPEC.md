# AI Physical Therapy — web app specification

The specification of the web app: what it must do, for whom, which pages it has, what it stores, which
API it exposes, and the decisions taken. The UI is designed in `design/` (`design/DESIGN.md`). The
database design comes from the DEPI submission (Part 3) and is adjusted here (section 5).

Status: **approved** on 7 November 2026 (Phase 0 of the build).

---

## 1. Summary

A web app that turns a phone or laptop camera into a home exercise coach for rehabilitation patients,
and gives their physiotherapist the numbers.

- **Patients**, at home on a phone or laptop:
  - follow the weekly plan their physiotherapist made;
  - exercise in front of the camera with live correction (skeleton, angle, rep counter, voice);
  - log their pain;
  - see their progress.
- **Physiotherapists**, at the clinic, desktop first:
  - add patients and build week-by-week plans;
  - follow adherence, angles, mistakes and pain;
  - act on alerts.
- **Privacy:** the pose is computed **in the browser** (MediaPipe). The video never leaves the device;
  only numbers reach the server.
- **Assistant, not a replacement:** the app never diagnoses and never changes a plan by itself.
  Every threshold is an example until a physiotherapist confirms it.

## 2. Roles

| Role | How the account is made | Can |
|----------------|------------------------------------|------------------------------------------------|
| **Physiotherapist** | signs up on the therapist sign-up page and confirms the e-mail | see and manage **only their own** patients, their plans, sessions, alerts and notes |
| **Patient** | invited by their physiotherapist (e-mail link); sets a password once | see and do **only their own** plan, sessions, pain logs, progress and settings |

There is no admin role in this version. The exercise library and the alert rules are seeded by the
team and read-only in the app.

## 3. Pages

Codes match `design/DESIGN.md`. Every page has a PNG design in `design/screens/`.

| # | Page | Who | Design |
|----|------------------------------|------------|------------------------------------------|
| S1 | Landing page | public | `shared/01-landing` (desktop, mobile) |
| S2 | Sign in (role switch) | public | `shared/02-sign-in` (desktop, mobile) |
| S3 | Physiotherapist sign-up | public | `shared/03-therapist-sign-up` (desktop) |
| S4 | Accept invitation / create password | invited patient | `shared/04-accept-invitation` (mobile) |
| S5 | Forgot password | public | `shared/05-forgot-password` (mobile) |
| S6 | Reset password | public (link) | `shared/06-reset-password` (mobile) |
| P1 | Welcome and consent (first use) | patient | `patient/01-welcome-consent` |
| P2 | Today | patient | `patient/02-today` (mobile, desktop, Arabic) |
| P3 | Exercise guide | patient | `patient/03-exercise-guide` |
| P4 | Camera setup check | patient | `patient/04-camera-setup` |
| P5 | Live session, and its rest-between-sets state | patient | `patient/05-live-session` (mobile, desktop, Arabic, `mobile-rest`) |
| P6 | Pain check | patient | `patient/06-pain-check` |
| P7 | Session summary | patient | `patient/07-session-summary` |
| P8 | My progress | patient | `patient/08-progress` (mobile, desktop) |
| P9 | Settings | patient | `patient/09-settings` |
| T1 | Dashboard | physiotherapist | `therapist/01-dashboard` (desktop, tablet, mobile) |
| T2 | Patients | physiotherapist | `therapist/02-patients` |
| T3 | Add patient (dialog) | physiotherapist | `therapist/03-add-patient` |
| T4 | Patient profile | physiotherapist | `therapist/04-patient-profile` (desktop, tablet) |
| T5 | Session report | physiotherapist | `therapist/05-session-report` |
| T6 | Plan builder | physiotherapist | `therapist/06-plan-builder` |
| T7 | Alerts | physiotherapist | `therapist/07-alerts` (desktop, mobile) |
| — | Privacy notice and terms (`/en/privacy`, `/ar/privacy`) | everyone | built from the design system (draft text) |
| — | Not found (404) and error pages | everyone | built from the design system (empty-state pattern) |

**States every data page builds** (not drawn as separate mockups):
- loading, empty (no plan, no sessions, no alerts) and error;
- camera states: permission denied, no camera, weak device / low frame rate;
- network lost while saving a session: the session is kept in the browser and sent again.

**Languages:** every page in English and Arabic.
- Arabic is right-to-left with IBM Plex Sans Arabic.
- The URL keeps the language (`/en/...`, `/ar/...`).
- Western digits are used in both languages.

## 4. Features

**Patient**

1. **Today.** The current week of the active plan:
   - each exercise with sets × reps, target and camera view;
   - done / start / not started;
   - week adherence;
   - the last session.
2. **Exercise guide:** purpose, muscles, steps, common mistakes, demo video (a placeholder until videos
   exist).
3. **Camera setup:** the checklist turns green when the exercise's required joints are visible. Start
   is enabled only then.
4. **Live session:**
   - runs in the browser with MediaPipe Pose and the rules of the exercise;
   - skeleton overlay, live angle, rep counter, progress to target;
   - one feedback message at a time, on screen and by voice (Web Speech);
   - sets with a rest countdown between them (skip, or start the next set now);
   - pause and finish.
5. **Pain check:** 0–10 after each exercise. At 7 or more, a stop message is shown and the
   high-pain rule is checked.
6. **Session summary:** score, reps correct / total, best angle vs target, mistakes, the rep strip, and
   a written summary in Arabic and English: written by a language model (Claude) when `ANTHROPIC_API_KEY` is set,
   from the session's numbers only, checked, and labelled "Written by AI"; otherwise, or when the check fails,
   from a template.
7. **Progress:** sessions done vs planned, best angle per week vs target, accuracy and pain trends,
   recent sessions.
8. **Settings:** language, voice on/off and speed, text size, reminder time (stored only; no reminders
   are sent in this version), privacy info, sign out.

**Physiotherapist**

1. **Dashboard:**
   - active patients, adherence this week, sessions today, open alerts;
   - needs your attention;
   - recent sessions;
   - exercises with the most mistakes.
2. **Patients:** a list with week, adherence, last session, recent accuracy, average pain and status;
   search and filters; pagination.
3. **Add patient:** name, e-mail, phone (optional), date of birth, condition, affected side, language.
   An invitation e-mail is sent, then the therapist goes to the plan builder.
4. **Patient profile:** range-of-motion chart vs target, accuracy and pain trends, current plan, sessions
   with their reports, and private notes.
5. **Session report:** every repetition (peak angle, duration, result, mistakes), the mistake counts,
   the summary sent to the patient, and "Add note".
6. **Plan builder:**
   - start date and number of weeks;
   - per week: exercises from the library with side, sets, reps, target angle, days per week, rest and
     a progression sentence;
   - save as draft, then publish (one active plan per patient);
   - weeks that already have sessions cannot be changed, only later weeks.
7. **Alerts:** open and resolved, with the rule that fired; mark resolved with a note. The rules are:
   - high pain;
   - performance drop;
   - missed sessions;
   - getting worse;
   - abnormal movement (active once the ML model exists).

**Everyone:** sign in, sign out, forgot / reset password, and language switch.

**Not in this version:**
- reminders sent by e-mail, push or WhatsApp (the reminder time is stored only);
- in-app messaging;
- PDF reports;
- dark mode;
- an admin role;
- an ML mistake-type model (the mistake codes still come from the rules; model C2 needed the team's own
  recordings, which were cancelled on 3 December 2026), and the abnormal-movement alert (model E's alert fired on 44 % of phone sessions in the final
  test, so it stays off).

## 5. Data model

PostgreSQL. The 18 tables of the DEPI database design (`submission/03_Database_Design/schema.sql`) are
kept, with these changes:

| Change | Why |
|------------------------------------------|----------------------------------------------------------|
| **UUID primary keys** instead of `bigint` | patient records must not be guessable by counting ids in the URL |
| `created_at` and `updated_at` on every table | standard columns for audit and sorting |
| an index on every foreign key | added on `alerts.rule_id` / `session_id` / `resolved_by`, `therapist_notes.author_id` / `session_id`, `plans.created_by` and `auth_tokens.created_by` |
| `users.email_verified_at` | physiotherapist e-mail confirmation |
| `auth_tokens.purpose` gains `email_verification` | the same one-time-link table serves sign-up confirmation |
| new table **`refresh_tokens`** (`user_id`, `token_hash`, `family_id`, `expires_at`, `revoked_at`, `replaced_by_id`) | refresh-token rotation and stolen-token detection |
| `sessions.client_id` (unique, made by the browser) | a session sent again after a network drop is saved only once |

Unchanged:
- every CHECK rule (angles 0–180, pain 0–10, scores 0–100, …);
- the role-guard foreign keys (a patient's therapist must have the therapist role);
- one active plan per patient;
- one open alert per patient and rule;
- the computed `rom` column;
- one row per language for bilingual text.

**Tables:**
- people and access: `users`, `patient_profiles`, `auth_tokens`, `refresh_tokens`, `consents`;
- exercise library: `exercises`, `exercise_translations`, `exercise_errors`,
  `exercise_error_translations`;
- plans: `plans`, `plan_exercises`;
- results: `sessions`, `rep_results`, `rep_errors`, `pain_logs`, `session_summaries`;
- monitoring: `alert_rules`, `alerts`, `therapist_notes`.

**Seed data:**
- the exercise library from `prototype/exercises/*.json` (squat, shoulder abduction, elbow flexion),
  plus knee extension and sit-to-stand;
- the five example alert rules;
- for development only, the fictional sample people of the designs.

## 6. API

REST under `/api/v1`. JSON in and out, one error format (`{"error": {"code", "message", "details"}}`),
and paginated lists (`limit`, `offset`, `total`). OpenAPI docs are at `/api/v1/docs` in development and tests
(off in production; the description is kept in `backend/openapi.json`). Request bodies are limited to 1 MB.

**Access rules:**
- every endpoint requires login unless marked **public**;
- every patient-scoped endpoint checks that the patient belongs to the calling physiotherapist, or *is*
  the calling patient.

| Area | Endpoints | Screens |
|-----------|------------------------------------------------------------------|-----------|
| Auth | `POST /auth/therapist-signup` (public) · `POST /auth/verify-email` (public) · `POST /auth/login` (public) · `POST /auth/refresh` (cookie) · `POST /auth/logout` · `POST /auth/forgot-password` (public) · `POST /auth/reset-password` (public) · `POST /auth/invitations/lookup` (public, token in the body) · `POST /auth/accept-invitation` (public) · `GET /me` | S2–S6 |
| Patient: self | `GET /me/today` · `GET /me/plan` · `GET /me/progress` · `GET /me/sessions` · `GET /me/settings` · `PATCH /me/settings` · `POST /me/consents` | P1, P2, P8, P9 |
| Exercises | `GET /exercises` · `GET /exercises/{id}` (texts, rules, mistakes, in the user's language) | P3, P4, P5, T6 |
| Sessions | `POST /sessions` (session + reps + mistakes in one transaction) · `POST /sessions/{id}/pain` · `GET /sessions/{id}` (report and summary) | P5–P7, T5 |
| Patients | `GET /patients` · `POST /patients` (creates the patient and sends the invitation) · `GET /patients/{id}` · `PATCH /patients/{id}` · `POST /patients/{id}/invitation` (send again) · `GET /patients/{id}/progress` · `GET /patients/{id}/sessions` | T2–T5 |
| Plans | `GET /patients/{id}/plans` · `POST /patients/{id}/plans` · `GET /plans/{id}` · `PUT /plans/{id}` (draft) · `POST /plans/{id}/publish` | T6, P2 |
| Monitoring | `GET /dashboard` · `GET /alerts` · `POST /alerts/{id}/resolve` · `GET /alert-rules` · `GET /patients/{id}/notes` · `POST /patients/{id}/notes` | T1, T4, T5, T7 |
| System | `GET /health` (public) | — |

**Background jobs:**
- **Rules checked after each session and pain score:** high pain, performance drop, getting worse.
- **Daily, in-process scheduler:** missed sessions. It moves to a Redis worker when there are several
  servers.

## 7. Authentication and security

- **Passwords:** argon2id, at least 8 characters, and known-breached passwords are blocked (a short offline list,
  then Have I Been Pwned's k-anonymity range API: only the first 5 characters of the SHA-1 hash leave the server;
  if the service does not answer, the check is skipped).
- **Tokens:**
  - **access token:** a JWT valid for 15 minutes, held in memory by the app;
  - **refresh token:** valid for 14 days, in an `HttpOnly; Secure; SameSite=Strict` cookie scoped to
    `/api/v1/auth`, rotated on every use, and stored only as a hash;
  - reusing an old refresh token ends the whole session family.
- **One-time e-mail links:**
  - the token is after `#` in the link, so it never reaches the server's access logs;
  - stored hashed;
  - invitation valid 7 days, password reset 1 hour, e-mail confirmation 24 hours;
  - each works once.
- **Uniform answers:** no user enumeration. Login uses the same error for wrong e-mail or wrong
  password, and forgot-password always answers "if this e-mail exists, we sent a link".
- **Rate limits:** on login, sign-up, forgot-password and refresh (per IP); 10 wrong passwords for one account in
  15 minutes pause that account's sign-in; 30 new patients per physiotherapist per hour.
- **Same origin:** the app and the API are served from the same domain, so the cookie stays
  first-party. CORS allows only the app's own origin.
- **HTTPS and headers:** HTTPS in production, plus security headers (HSTS, CSP, nosniff, frame-ancestors
  none). The CSP allows only our own files, Google Fonts, WebAssembly for the pose model and the model file's
  origin; it also blocks MediaPipe's usage reports to Google.
- **Fails safe:** a missing `ENVIRONMENT` means production, and production refuses to start with the console
  e-mail client or a plain-http `APP_URL`.
- **Secrets:** environment variables only, with `.env.example` in Git.
- **Logs:** auth events are logged without passwords or tokens; database errors without row values. Errors go to
  Sentry (when `SENTRY_DSN` is set) without request bodies, cookies or local variables.
- **Health data:** consent is saved with its version, and sessions and pain scores are refused (403) until it is
  given. Each physiotherapist sees only their own patients. No pictures are stored.

## 8. Technology

| Part | Choice |
|-------------|------------------------------------------------------------|
| Backend | Python 3.13, FastAPI, SQLAlchemy 2.0, Alembic, pydantic-settings, argon2-cffi, PyJWT, slowapi, APScheduler |
| Database | PostgreSQL 16 (local through Docker Compose) |
| Frontend | React + Vite + TypeScript, React Router, TanStack Query, i18next (English / Arabic, RTL), Recharts, `@mediapipe/tasks-vision`, Web Speech API, three.js (landing-page hero only, loaded on its own), lucide-react icons |
| Styling | CSS variables from `design/tokens/tokens.css`; the fonts Plus Jakarta Sans and IBM Plex Sans Arabic |
| Tests | pytest with a real PostgreSQL test database; vitest for the frontend and the ported live-session engine |
| Serving | FastAPI serves the built frontend (`frontend/dist`) and the API from one domain |
| Deployment | Railway (one Docker image, production environment only), GitHub Actions CI; settings in `.railway/railway.ts` |

## 9. Integrations

| Integration | Now | Later |
|------------------|--------------------------------------------|------------------------------------------|
| MediaPipe Pose (Google, Apache 2.0) | in the browser, model file served by the app | the lite model on weak phones |
| E-mail (invitation, reset, confirmation) | printed in the server log | the Gmail API over HTTPS (Railway's Hobby plan blocks SMTP) |
| Language model (session summaries) | Claude (`claude-haiku-5-5`, Anthropic API), after the session only, when `ANTHROPIC_API_KEY` is set: numbers and the exercise's texts in, both languages out; every number checked against the facts, else the template (`app/services/llm_summary.py`, `scripts/summary_eval.py`) | a physiotherapist reads a sample before patients use it |
| ML models (`models/`, bundle `models-2026-11-28`) | ONNX in the browser (onnxruntime-web), once per finished rep: model A's form score (patient and physiotherapist); model B's recognised exercise and model E's movement confidence (physiotherapist only, a trial). Final test (`models/reports/phase10_final.md`): A F1 0.76 for incorrect reps (target 0.85 per exercise not met), B macro F1 0.94 on the test people but 66 % of phone abductions recognised | none: the phone tests and model C2 were cancelled (3 Dec 2026) |

## 10. Decisions and assumptions

| # | Decision | Status |
|-----|---------------------------------------------------|-------------|
| 1 | Physiotherapists sign up themselves; patients are invited | decided |
| 2 | No admin role; the library and alert rules are seeded | decided |
| 3 | E-mail to the server log until deployment | decided |
| 4 | UUID ids | proposed |
| 5 | The language is chosen by the therapist when adding the patient, and again on the welcome screen | proposed |
| 6 | Western digits in Arabic | proposed |
| 7 | Rest between sets: automatic countdown with "Skip rest" and "Start set now" | proposed (design S5-rest) |
| 8 | No reminders, messaging, PDF, dark mode or admin in this version | proposed |
| 9 | Placeholder logo, consent text and demo videos until the real ones exist | proposed (in `TODO-PRODUCTION.md`) |
| 10 | Plan weeks that already have sessions are read-only | proposed |
