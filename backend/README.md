# Backend

FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL. How to run it: `../CONVENTIONS.md`.

## Using the API

- **Base URL:** `/api/v1` (same domain as the app). Interactive docs: `/api/v1/docs` in development and tests only
  (switched off in production); the description is also saved in `openapi.json`
  (`python scripts/export_openapi.py` refreshes it).
- **Login:** `POST /auth/login` returns an `access_token` (15 minutes) for the header
  `Authorization: Bearer <token>`, and sets the refresh token as an HttpOnly cookie. `POST /auth/refresh` returns a
  new access token; send it before the old one expires.
- **Errors** always look like `{"error": {"code": "not_found", "message": "...", "details": [...]}}`. The `code` is
  stable and meant for the app; the `message` is for people.
- **Lists** look like `{"data": [...], "pagination": {"limit": 20, "offset": 0, "total": 57}}`; `limit` is at most
  100. Unknown query parameters are refused (422).
- **Numbers:** angles and scores are JSON numbers; times are ISO-8601 in UTC (`...Z`); ids are UUID strings.
- **Language:** texts come in the user's language; `?lang=ar` or `?lang=en` overrides it.
- **Access:** a physiotherapist only ever sees their own patients; anything else answers 404.

## Running in production

- **Settings:** every variable in `.env.example`. A missing `ENVIRONMENT` means production, and production refuses to
  start without a real e-mail provider (`EMAIL_BACKEND=gmail` or `smtp`) and an `https://` `APP_URL`.
- **Behind the host's proxy:** `CLIENT_IP_HEADER=X-Real-IP` on Railway. The rate limits then use the address
  Railway's edge sets on every request, which a visitor cannot fake. `X-Forwarded-For` is not used: on Railway it
  ends in a changing internal hop (measured on the live site), so it would put all visitors in a few shared buckets.
- **One server for now:** rate-limit counters and the daily alert job live in the process (`TODO-PRODUCTION.md`).
- **Logs** go to stdout. They never hold passwords, tokens, e-mail bodies or database row values.
- **Lint and tests:** `ruff check .` and `pytest` (the same as `.github/workflows/ci.yml`).
- **AI session summaries:** set `ANTHROPIC_API_KEY` to let Claude write them (`app/services/llm_summary.py`);
  without it the template does. After any change to the prompt or the model, run
  `python -m scripts.summary_eval` (32 fixed sessions, a few cents) and keep every case passing.

## Deployment (Railway)

One project, `ai-physical-therapy`, one environment, `production` (Fares, 2026-11-10: no staging for the
graduation version). Services: `web` (this app) and `Postgres`.

- **Image:** the `Dockerfile` at the repository root builds the frontend, adds the pose model (served from
  `/models/`), and runs uvicorn as a non-root user. `.dockerignore` lets in only `backend/`, `frontend/`,
  `design/tokens/` and `prototype/exercises/`.
- **Settings of the service:** `.railway/railway.ts` (build, pre-deploy command, health check, replicas, the list of
  variables). Railway does not read it on deploy: after a change, from the repository root,
  `railway config plan`, then `railway config apply`. Secrets are marked `preserve()` there and set in Railway only.
  On Windows with the npm-installed CLI, run it as
  `$env:_ = "$env:APPDATA\npm\node_modules\@railway\cli\bin\railway.exe"; & $env:_ config plan` (PowerShell).
- **Each deploy:** a push to `web-app` that touches the app. Railway waits for the CI checks, builds the image, runs
  `python scripts/release.py` (migrations, then the reference data) and switches traffic only when
  `GET /api/v1/health` answers 200. A failed pre-deploy or health check leaves the running version serving.
- **Which version is live:** `curl https://web-production-bafc1422.up.railway.app/api/v1/health` shows the first 12
  characters of the git commit (`version`).
- **E-mail:** the Gmail API (`EMAIL_BACKEND=gmail`), as the Gmail account that ran `scripts/gmail_token.py`.

### Rollback

1. Railway, project `ai-physical-therapy`, service `web`, **Deployments**: on the last good deployment, **Redeploy**
   (CLI: `railway redeploy`). It takes about two minutes.
2. Check: `/api/v1/health` shows the old commit in `version`.
3. Do not downgrade the database for a normal rollback: migrations only add, so the previous version runs on the
   current schema. If a migration itself is the problem, `alembic downgrade -1` is allowed only for a migration whose
   downgrade loses no data; anything else is fixed forward, with Fares's decision.
4. Write the bad commit down in an issue; the fix goes through CI like every change.
