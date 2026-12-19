FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY institutional_lookup/requirements.txt institutional_lookup/
RUN pip install --no-cache-dir -r institutional_lookup/requirements.txt \
    && playwright install --with-deps chromium \
    && chmod -R a+rX /ms-playwright \
    && useradd --create-home --uid 10001 lookup
COPY institutional_lookup/ institutional_lookup/
USER lookup
EXPOSE 8080
CMD ["uvicorn", "institutional_lookup.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]
