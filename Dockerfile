FROM python:3.11-slim

WORKDIR /app

# System packages needed by some Python deps (cryptography, pymysql)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Source code is mounted at runtime via docker-compose, so we don't COPY it here.
# Container stays alive so we can `docker compose exec app ...` for tests/REPL.
CMD ["tail", "-f", "/dev/null"]
