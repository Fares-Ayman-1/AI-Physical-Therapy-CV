# Before going live

Shortcuts and placeholders taken during the build. Every line must be done, or accepted by the team,
before launch (Phase 8).

| # | Item | Why it is open | Phase |
|----|------------------------------------------------|------------------------------------------|-------|
| 2 | A physiotherapist reviews every threshold, feedback message, the pain rule and the five alert rules | all of them are examples today | before any real patient |
| 3 | Have the privacy notice and terms checked by a lawyer (Egypt Law 151/2020) and fill in its placeholders: who is responsible for the data and how to reach them, how long data is kept, how to withdraw consent | a draft is published at `/en/privacy` and `/ar/privacy` and linked from S3, P1, P9 and the landing footer; it says it is a draft. A changed text needs a new `CONSENT_VERSION` (backend) and `NOTICE_VERSION` (frontend) so patients agree again | before any real patient |
| 4 | Real logo and final product name | placeholder brand mark | 5 |
| 5 | Demo videos and exercise illustrations | placeholders in the exercise guide | 5 |
| 6 | Check the Arabic text with native speakers | first-draft Arabic (now including the privacy notice) | 5 |
| 7 | Move the daily missed-sessions job to a Redis worker if more than one server runs | in-process scheduler for now | 7 |
| 8 | Database backups: turn on what the Railway plan offers, and try one `pg_dump` and restore | Railway chosen (Fares, 2026-11-10); project, database, HTTPS address and settings are in place | 7 |
| 9 | Reminders, PDF reports, language-model summaries | out of this version | later |
| 13 | Rate limits and the wrong-password counter are kept in memory; move them to Redis when more than one server runs | one server for now | 7 |
| 15 | Try the live session with real patients on a few phones (lighting, distance, older Android) and tune the camera check | checked with the engine tests, a simulated person, and the model loading under the CSP; the browser pane used for checks has no camera | before any real patient |
| 16 | Alert rules and their thresholds are read-only in the app (changed in `backend/app/seed/library.py`); add a settings screen if physiotherapists must tune them | read-only list on the Alerts page (T7) | later |
| 17 | Let a patient withdraw consent, and let a physiotherapist end a patient's access and delete their data on request (Law 151/2020 rights) | consent is enforced on the server (no session or pain score without it), but there is no way to withdraw it or to switch an account off (`is_active` is never set to false) | before any real patient |
| 18 | Decide how physiotherapist accounts are vetted (licence check, or approval by the clinic) | anyone with an e-mail address can sign up as a physiotherapist. Such an account can learn whether an e-mail already has an account (`email_in_use` when adding a patient) and can send invitation e-mails; both are capped at 30 new patients per hour | before launch |
| 19 | Create the Sentry project, set `SENTRY_DSN` and `RELEASE`, and check that one deliberate error arrives | the SDK is set up and scrubbed (no bodies, cookies or local variables); off while `SENTRY_DSN` is empty | 7 |
| 21 | Rehearse a rollback once: Railway, service web, Deployments, Redeploy the previous one; check the version in `/api/v1/health`; then redeploy the current one | there is no staging, so it runs on the live site, at a quiet time and with Fares's OK | 8 |

## Done in Phase 6 (production hardening)

- **10:** new passwords are checked against Have I Been Pwned (k-anonymity range API); the short offline list is
  still checked first.
- **11:** the patient list, the dashboard and the plan list now run a fixed number of grouped queries, whatever
  the number of patients (a test counts the statements).
- **12:** Content-Security-Policy on every page (checked in the browser: landing with the 3D hero, sign-in,
  dashboard, charts, privacy page, and the pose model loading and running).
- The security review's findings: fail-safe settings, e-mail links with the token after `#`, the invitation
  lookup as a POST, a row lock on refresh, the same work on sign-up for new and taken e-mails, a per-account
  wrong-password limit, SQL parameters and row values kept out of logs, API docs off in production, a 1 MB body
  limit, input bounds, sessions only for their own plan week, races on unique keys answered 409 (alerts and
  resent sessions do not fail at all), consent checked on the server, the daily job tolerant of a busy or failing
  run, and a waiting session cleared from the device on sign-out.
- Crash page for the frontend, Sentry for the backend, logging to stdout, ruff and GitHub Actions CI.

## Done in Phase 7 (deployment)

- **1:** e-mail goes out through the Gmail API from Fares's Gmail address (Railway's Hobby plan blocks SMTP).
  Checked live on 2026-11-12: Fares signed up as a physiotherapist, the confirmation e-mail arrived, and the log
  shows "e-mail sent" and the sign-in by user id only.

- **14:** the Docker image serves the pose model from `/models/`; the CSP allows no outside origin any more
  (checked in the browser on the built image: the model loads and runs).
- **20:** measured on the live site (2026-11-12): the per-IP sign-in limit stops the 11th attempt, from a plain
  client and from one that fakes `X-Real-IP` and `X-Forwarded-For` on every request. The first deploy keyed it on
  `X-Forwarded-For`, which ends in a changing Railway hop; it now reads `X-Real-IP` (`CLIENT_IP_HEADER`).
- Live at https://web-production-bafc1422.up.railway.app: health and database OK, API docs off, `/` picks the
  language, `/ar` arrives right-to-left, every security header present, http redirected to https, the release
  step runs the migrations and loads the reference data, and a push to `web-app` deploys by itself once CI passes
  (`2a4c4b6`).

## Accepted

- One environment (production), no staging (Fares, 2026-11-10): changes are checked locally and in CI first.

## Accepted for now (security review, low)

- "Forgot password" does one more database write when the e-mail exists; the time difference is small next to
  network noise, and the answer is the same.
- Someone who knows a person's e-mail can pause that account's sign-in for 15 minutes by typing wrong passwords.
  "Forgot password" still works and clears the pause. This is the usual trade-off against password guessing.
