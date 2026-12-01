# Multi-stage Dockerfile for the NexGauge backend.
# Stage 1: install dependencies into a venv.
# Stage 2: copy the venv and application source; run as non-root.
#
# Build: docker build -f backend/Dockerfile -t nexgauge-api .
# Note: build context must be the repository root so content/ is accessible.

FROM python:3.12-slim AS builder

WORKDIR /build
COPY backend/pyproject.toml backend/
COPY backend/src backend/src
# Install into an isolated venv for clean layer separation.
RUN python -m venv /venv && \
    /venv/bin/pip install --upgrade pip --quiet && \
    /venv/bin/pip install ./backend --quiet

# Copy migrations and content for the runtime image.
COPY backend/alembic /build/alembic
COPY backend/alembic.ini /build/alembic.ini
COPY content /build/content

# ---------------------------------------------------------------------------
FROM python:3.12-slim AS runtime

RUN groupadd -r nexgauge && useradd -r -g nexgauge nexgauge

COPY --from=builder /venv /venv
COPY --from=builder /build/backend/src /app/src
COPY --from=builder /build/alembic /app/alembic
COPY --from=builder /build/alembic.ini /app/alembic.ini
COPY --from=builder /build/content /app/content

WORKDIR /app
USER nexgauge

ENV PYTHONPATH=/app/src
ENV PATH=/venv/bin:$PATH

HEALTHCHECK --interval=10s --timeout=5s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

EXPOSE 8000
CMD ["uvicorn", "nexgauge.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
