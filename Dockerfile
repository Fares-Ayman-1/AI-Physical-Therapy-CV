# syntax=docker/dockerfile:1
# One image for the whole app: the React frontend is built, then FastAPI serves it next to the API (one domain,
# SPEC.md). The same image runs everywhere; only the environment variables change.
#   docker build -t ai-physical-therapy .
#   docker run --rm -p 8000:8000 --env-file <a production-like env file> ai-physical-therapy

# ---- 1. the frontend --------------------------------------------------------------------------------------------
FROM node:22.17.0-slim AS frontend
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY design/tokens /src/design/tokens
COPY prototype/exercises /src/prototype/exercises
COPY frontend/ ./
# The pose model is served from our own domain (below), so patients' phones never fetch it from Google.
ENV VITE_POSE_MODEL_URL=/models/pose_landmarker_lite.task
RUN npm run build

# ---- 2. the server ----------------------------------------------------------------------------------------------
FROM python:3.13.7-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt
COPY backend/ ./
COPY --from=frontend /src/frontend/dist /app/frontend/dist
# MediaPipe's pose landmarker (lite, float16), the model the browser engine runs (frontend/src/live/pose.ts).
# (Downloaded to /tmp first: ADD --chmod would also give the folder it creates mode 644, which nobody can enter.)
ADD --chmod=644 https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task \
    /tmp/pose_landmarker_lite.task
RUN mkdir -p /app/frontend/dist/models && mv /tmp/pose_landmarker_lite.task /app/frontend/dist/models/
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app
USER app
EXPOSE 8000
# One process: the daily alert job and the rate-limit counters live in it (TODO-PRODUCTION.md). The client IP is
# read by the app itself from the proxy's header (CLIENT_IP_HEADER), so uvicorn's own proxy handling is off.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-proxy-headers --no-server-header --timeout-graceful-shutdown 20"]
