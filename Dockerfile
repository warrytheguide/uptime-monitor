FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# Pick up fixed Debian packages that the base image has not been rebuilt with yet.
RUN apt-get update && apt-get upgrade -y --no-install-recommends && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Test image: same dependencies as production, plus dev tools.
FROM base AS test
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY . .
CMD ["sh", "-c", "ruff check . && pytest -v -p no:cacheprovider"]

FROM base AS runtime
ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION
COPY monitor ./monitor
COPY tools ./tools
# The running application does not need pip (smaller attack surface, no vendored copies to patch).
RUN python -m pip uninstall -y pip
USER 10001
EXPOSE 8000
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-", "monitor.api:create_production_app()"]
