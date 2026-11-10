# Before going live

Shortcuts and placeholders taken during the build. Every line must be done, or accepted by the team,
before launch (Phase 8).

| # | Item | Why it is open | Phase |
|----|------------------------------------------------|------------------------------------------|-------|
| 1 | Choose an e-mail provider and set `EMAIL_BACKEND=smtp` and the `SMTP_*` variables | the SMTP client is built (sent on a background thread, bodies never logged); production refuses to start without it | 7 |
| 2 | A physiotherapist reviews every threshold, feedback message, the pain rule and the five alert rules | all of them are examples today | before any real patient |
| 3 | Have the privacy notice and terms checked by a lawyer (Egypt Law 151/2020) and fill in its placeholders: who is responsible for the data and how to reach them, how long data is kept, how to withdraw consent | a draft is published at `/en/privacy` and `/ar/privacy` and linked from S3, P1, P9 and the landing footer; it says it is a draft. A changed text needs a new `CONSENT_VERSION` (backend) and `NOTICE_VERSION` (frontend) so patients agree again | before any real patient |
| 4 | Real logo and final product name | placeholder brand mark | 5 |
| 5 | Demo videos and exercise illustrations | placeholders in the exercise guide | 5 |
| 6 | Check the Arabic text with native speakers | first-draft Arabic (now including the privacy notice) | 5 |
| 7 | Move the daily missed-sessions job to a Redis worker if more than one server runs | in-process scheduler for now | 7 |
| 8 | Hosting: choose Railway or Azure; HTTPS, domain, backups (snapshots on, one `pg_dump` restore tried) | decided in Phase 7 | 7 |
| 9 | Reminders, PDF reports, language-model summaries | out of this version | later |
| 13 | Rate limits and the wrong-password counter are kept in memory; move them to Redis when more than one server runs | one server for now | 7 |
| 14 | Serve the pose model file from our own domain (copy it to the host, set `VITE_POSE_MODEL_URL`, then empty `CSP_CONNECT_EXTRA`) | the WebAssembly runtime is already ours; the 5 MB model still comes from Google's model storage, which the CSP allows | 7 |
| 15 | Try the live session with real patients on a few phones (lighting, distance, older Android) and tune the camera check | checked with the engine tests, a simulated person, and the model loading under the CSP; the browser pane used for checks has no camera | before any real patient |
| 16 | Alert rules and their thresholds are read-only in the app (changed in `backend/app/seed/library.py`); add a settings screen if physiotherapists must tune them | read-only list on the Alerts page (T7) | later |
| 17 | Let a patient withdraw consent, and let a physiotherapist end a patient's access and delete their data on request (Law 151/2020 rights) | consent is enforced on the server (no session or pain score without it), but there is no way to withdraw it or to switch an account off (`is_active` is never set to false) | before any real patient |
| 18 | Decide how physiotherapist accounts are vetted (licence check, or approval by the clinic) | anyone with an e-mail address can sign up as a physiotherapist. Such an account can learn whether an e-mail already has an account (`email_in_use` when adding a patient) and can send invitation e-mails; both are capped at 30 new patients per hour | before launch |
| 19 | Create the Sentry project, set `SENTRY_DSN` and `RELEASE`, and check that one deliberate error arrives | the SDK is set up and scrubbed (no bodies, cookies or local variables); off while `SENTRY_DSN` is empty | 7 |
| 20 | Start uvicorn with `--proxy-headers --forwarded-allow-ips=<the host's proxy>` | otherwise every visitor shares the proxy's IP in the rate limits | 7 |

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

## Accepted for now (security review, low)

- "Forgot password" does one more database write when the e-mail exists; the time difference is small next to
  network noise, and the answer is the same.
- Someone who knows a person's e-mail can pause that account's sign-in for 15 minutes by typing wrong passwords.
  "Forgot password" still works and clears the pause. This is the usual trade-off against password guessing.
