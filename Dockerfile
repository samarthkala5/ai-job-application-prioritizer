# Two images from one file:
#   docker build -t job-prioritizer .                          Streamlit UI (default)
#   docker build --target react -t job-prioritizer:react .     React UI, BFF and API

FROM python:3.11-slim AS base

WORKDIR /app

# CPU-only PyTorch keeps the image far smaller than the default CUDA build
RUN pip install --no-cache-dir torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Bake the embedding model into the image so the first request is not slow
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

# App code: backend (parsers, matching), jobfeed (live fetch + ranking),
# frontend (app.py, style.css, samples.py) and data (skill ontology and
# data/live/snapshot_latest.json, the offline fallback).
COPY backend ./backend
COPY jobfeed ./jobfeed
COPY frontend ./frontend
COPY data ./data
COPY .streamlit/config.toml ./.streamlit/config.toml


FROM node:22-slim AS web-build
WORKDIR /src
COPY package.json package-lock.json ./
COPY packages ./packages
COPY services/bff/package.json ./services/bff/
COPY frontend-react/package.json ./frontend-react/
RUN npm ci
COPY services ./services
COPY frontend-react ./frontend-react
RUN npm run build && npm prune --omit=dev


FROM base AS react
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY api ./api
COPY scripts ./scripts
COPY --from=web-build /usr/local/bin/node /usr/local/bin/node
COPY --from=web-build /src/node_modules ./node_modules
COPY --from=web-build /src/services/bff/package.json ./services/bff/
COPY --from=web-build /src/services/bff/dist ./services/bff/dist
COPY --from=web-build /src/frontend-react/dist ./frontend-react/dist
# The model is already in the image. Only the BFF port is published; the
# Python API stays on 127.0.0.1 inside the container.
ENV UI=react HOST=0.0.0.0 PORT=4100 HF_HUB_OFFLINE=1
EXPOSE 4100
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:4100/api/health', timeout=4)"
CMD ["sh", "scripts/linux/run.sh"]


# Last stage, so a plain `docker build .` still gives the Streamlit image.
FROM base AS streamlit
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health', timeout=4)"
CMD ["streamlit", "run", "frontend/app.py", "--server.port=8501", "--server.address=0.0.0.0"]
