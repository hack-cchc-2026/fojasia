FROM python:3.12-slim-bookworm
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
