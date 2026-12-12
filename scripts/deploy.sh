#!/usr/bin/env bash
# Развертывание текущей версии из Git. Образ помечается коротким хешем коммита,
# поэтому предыдущие версии остаются локально и на них можно откатиться (rollback.sh).
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "Нет .env — выполните: cp .env.example .env" >&2; exit 1; }
export IMAGE_TAG=$(git rev-parse --short HEAD)
echo "Развертывание версии $IMAGE_TAG ($(git log -1 --format=%s))"
docker compose config --quiet
docker compose up -d --build --wait
echo "$IMAGE_TAG" >> .deploy_history
docker compose ps --format 'table {{.Name}}\t{{.Image}}\t{{.Status}}'
./scripts/smoke_test.sh
