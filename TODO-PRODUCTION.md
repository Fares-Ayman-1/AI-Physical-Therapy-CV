# Before going live

Shortcuts and placeholders taken during the build. Every line must be done, or accepted by the team,
before launch (Phase 8).

| # | Item | Why it is open | Phase |
|----|------------------------------------------------|------------------------------------------|-------|
| 1 | Choose an e-mail provider and send real invitation, reset and confirmation e-mails | in development, e-mails are printed in the server log | 7 |
| 2 | A physiotherapist reviews every threshold, feedback message, the pain rule and the five alert rules | all of them are examples today | before any real patient |
| 3 | Write the consent, terms and privacy notice text (Egypt Law 151/2020), have it checked, and publish it on a page that sign-up (S3) links to | placeholder wording on P1 and P9; S3's "I agree to the terms and the privacy notice" has no link yet | 6 |
| 4 | Real logo and final product name | placeholder brand mark | 5 |
| 5 | Demo videos and exercise illustrations | placeholders in the exercise guide | 5 |
| 6 | Check the Arabic text with native speakers | first-draft Arabic | 5 |
| 7 | Move the daily missed-sessions job to a Redis worker if more than one server runs | in-process scheduler for now | 7 |
| 8 | Hosting: choose Railway or Azure; HTTPS, domain, backups | decided in Phase 7 | 7 |
| 9 | Reminders, PDF reports, language-model summaries | out of this version | later |
| 10 | Check new passwords against a full breached-password list (e.g. the k-anonymity range API of Have I Been Pwned) | only a short common-password list today | 6 |
| 11 | Patient list: about 6 database queries per patient; fold them into a few grouped queries | fine for a dozen patients, slow for hundreds | 6 |
| 12 | Content-Security-Policy header (allow MediaPipe's model and WebAssembly files, Google Fonts) | other security headers are on; CSP needs the final frontend | 6 |
| 13 | Rate limits are counted in memory; move the counters to Redis when more than one server runs | one server for now | 7 |
| 14 | Serve the pose model file from our own domain (set `VITE_POSE_MODEL_URL`) | the WebAssembly runtime is already ours; the 5 MB model still comes from Google's model storage | 6 |
| 15 | Try the live session with real patients on a few phones (lighting, distance, older Android) and tune the camera check | checked with the engine tests and a simulated person; the browser pane used for checks has no camera | 6 |
| 16 | Alert rules and their thresholds are read-only in the app (changed in `backend/app/seed/library.py`); add a settings screen if physiotherapists must tune them | read-only list on the Alerts page (T7) | later |
