FROM python:3.12-slim

WORKDIR /app

# Системные зависимости (corp CA bundle можно будет примонтировать при необходимости)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

# Python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Код
COPY server.py .

# Порт SSE
EXPOSE 8001

# Healthcheck через корневой SSE-эндпоинт
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD curl -sf http://localhost:8001/sse -m 2 >/dev/null || exit 1

CMD ["python", "-u", "server.py"]
