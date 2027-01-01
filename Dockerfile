# ============================================================
# StockAgent — Python FastAPI (serves the prototype PWA at root)
# Two stages: Node compiles the browser client (SA-028); the running
# image is Python only and holds the compiled files.
# ============================================================
# The client build, pinned by digest like the base below. Its libraries are package-lock.json's
# `dependencies`; the browser tests' tools are left out.
FROM node:24-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 AS client
WORKDIR /client
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts
COPY scripts/frontend/build.mjs ./scripts/frontend/
COPY src/frontend/prototypes/ ./src/frontend/prototypes/
RUN node scripts/frontend/build.mjs src/frontend/prototypes /client/dist

# Pinned by digest (SA-033): the tag moves on Docker Hub, and a moved base rebuilds every
# layer. This is the image production was built from on 11 Dec 2026. Changing it is a diff.
FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies, each at the version requirements.lock names (SA-033)
COPY requirements.txt requirements.lock ./
RUN pip install --no-cache-dir -r requirements.txt -c requirements.lock

# Copy application source
COPY core/       ./core/
COPY services/   ./services/
COPY src/backend/ ./backend/
COPY scripts/    ./scripts/
COPY config.yaml ./config.yaml
# Sector toggles (AUD-040): SectorRegistry reads config/sector_toggles.json
# CWD-relative; without this COPY the prod image silently used defaults.
COPY config/     ./config/

# Frontend: the compiled app + PWA assets (manifest.json, sw.js, icons).
# Served by services/api/server.py at "/".
COPY --from=client /client/dist/ ./frontend/prototypes/

# Create data directories — volumes mount here at runtime
RUN mkdir -p \
    data/predictions \
    data/logs \
    logs \
    outputs

EXPOSE 8000

# Railway injects $PORT — use shell form so the variable is expanded. `exec` makes the server the
# container's first process: a shell there keeps the stop signal to itself (SA-029).
CMD exec uvicorn services.api.server:app --host 0.0.0.0 --port ${PORT:-8000} --workers 2 --log-level info
