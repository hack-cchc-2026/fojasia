FROM node:24-bookworm-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8 AS gateway
WORKDIR /gateway
COPY blockchain/package*.json ./
RUN npm ci --omit=dev --ignore-scripts

FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
COPY --from=gateway /usr/local/bin/node /usr/local/bin/node
COPY --from=gateway /gateway/node_modules /opt/app/blockchain/node_modules
COPY components/ /opt/components/
COPY platform/runtime/requirements-graph.txt /tmp/graph-lock.txt
# The RAG lock provides the newer idna pin for this joint environment.
RUN awk '/^idna==3\.20 / { skip=1; next } skip && /^[[:space:]]/ { next } { skip=0; print }' \
      /opt/components/platform/requirements-api.txt > /tmp/platform-lock.txt \
    && python -m pip install --no-cache-dir --require-hashes --only-binary=:all: \
      -r /tmp/platform-lock.txt -r /opt/components/rag/requirements-rag.txt -r /tmp/graph-lock.txt \
    && python -m pip check && rm /tmp/platform-lock.txt /tmp/graph-lock.txt
WORKDIR /opt/app
COPY platform/runtime/ platform/runtime/
COPY property_tracking/ property_tracking/
COPY platform/public/copia-sintetica.pdf platform/public/copia-sintetica.pdf
COPY blockchain/src/ blockchain/src/
COPY blockchain/config/ blockchain/config/
COPY blockchain/artifacts/ blockchain/artifacts/
COPY blockchain/deployments/ blockchain/deployments/
COPY agent/expediente_rag.py agent/expediente_rag.py
ENV PYTHONPATH=/opt/app/platform:/opt/app:/opt/components/platform:/opt/components/rag \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001:10001
CMD ["python", "-m", "uvicorn", "runtime.server:create_demo_app", "--factory", "--host", "0.0.0.0", "--port", "8080", "--no-access-log", "--no-proxy-headers", "--limit-concurrency", "16"]
