# Backend

FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL. How to run it: `../CONVENTIONS.md`.

## Using the API

- **Base URL:** `/api/v1` (same domain as the app). Interactive docs: `/api/v1/docs`; the description is also saved
  in `openapi.json` (`python scripts/export_openapi.py` refreshes it).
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
