#!/usr/bin/env bash
# Локальный прогон тех же этапов, что в .github/workflows/ci.yml:
# Checkout → Dependencies → Linting → Pytest → Docker Build.
# Тесты выполняются в контейнере python:3.12 рядом с временным PostgreSQL — как в GitHub Actions.
set -euo pipefail
cd "$(dirname "$0")/.."
NET=library-ci-$$; DB=library-ci-db-$$
TAG=$(git rev-parse --short HEAD)
cleanup() { docker rm -f "$DB" >/dev/null 2>&1 || true; docker network rm "$NET" >/dev/null 2>&1 || true; }
trap cleanup EXIT
step() { echo; echo "▶ $1"; }
T0=$(date +%s)

step "Checkout: $(git rev-parse --abbrev-ref HEAD) @ $TAG ($(git log -1 --format=%s))"
git diff --quiet && git diff --cached --quiet && echo "  рабочая копия чистая" \
  || echo "  ВНИМАНИЕ: есть незакоммиченные изменения"

step "Сервис PostgreSQL для тестов"
docker network create "$NET" >/dev/null
docker run -d --name "$DB" --network "$NET" -e POSTGRES_DB=library_test \
  -e POSTGRES_USER=ci -e POSTGRES_PASSWORD=ci_password postgres:16-alpine >/dev/null
until docker exec "$DB" pg_isready -U ci -d library_test >/dev/null 2>&1; do sleep 1; done
echo "  postgres:16-alpine готов"

step "Dependencies → Linting → Pytest"
docker run --rm --network "$NET" -v "$PWD:/src:ro" -w /tmp/src \
  -e DATABASE_URL="postgresql://ci:ci_password@$DB:5432/library_test" python:3.12-slim sh -ec '
    cp -r /src/. /tmp/src/ 2>/dev/null || { mkdir -p /tmp/src && cp -r /src/. /tmp/src/; }
    echo "  [Dependencies]"; pip install -q --disable-pip-version-check --root-user-action=ignore -r requirements-dev.txt
    pip list 2>/dev/null | grep -i -E "^(fastapi|psycopg|pytest|ruff) " | sed "s/^/    /"
    echo "  [Linting]"; ruff check app tests
    echo "  [Pytest]";  python -m pytest -q -p no:cacheprovider
  '

step "Docker Build"
docker build -q --build-arg APP_VERSION="$TAG" -t "library-backend:$TAG" . | sed 's/^/  образ: /'
USER_IN=$(docker run --rm "library-backend:$TAG" id -un)
echo "  пользователь в образе: $USER_IN"; test "$USER_IN" = "appuser"
docker image ls "library-backend:$TAG" --format '  размер: {{.Size}}'

echo; echo "✔ Все этапы конвейера пройдены за $(( $(date +%s) - T0 )) с"
