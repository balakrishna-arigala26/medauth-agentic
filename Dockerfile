FROM python:3.12-slim AS builder
WORKDIR /app
RUN pip install --no-cache-dir uv==0.13.1
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY src/ src/
RUN uv sync --locked --no-dev --no-editable

FROM python:3.12-slim
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    MEDAUTH_DB_PATH=/var/lib/medauth/medauth.sqlite3
RUN mkdir -p /var/lib/medauth && chown 10001:10001 /var/lib/medauth
COPY --from=builder /app/.venv .venv/
COPY knee_mri_policy.json hearing_test_policy.json ./
COPY data/synthetic_fhir/ data/synthetic_fhir/
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=2).close()"]
CMD ["uvicorn", "medauth.api:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
