# Библиотечная система — production-образ backend.
# Двухэтапная сборка: зависимости собираются в builder, в итоговый образ попадают
# только готовые пакеты и код — без кэша pip и инструментов сборки.

# ---------- этап 1: зависимости
FROM python:3.12-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---------- этап 2: итоговый образ
FROM python:3.12-slim
LABEL org.opencontainers.image.title="library-backend" \
      org.opencontainers.image.description="Библиотечная система: Backend API"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Обновления безопасности базового дистрибутива
RUN apt-get update && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /install /usr/local
WORKDIR /code
COPY app/ ./app/

# Непривилегированный пользователь
RUN useradd --create-home --uid 10001 appuser
USER appuser

ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION}

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--no-server-header"]
