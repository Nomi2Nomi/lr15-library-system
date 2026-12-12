#!/usr/bin/env bash
# Откат backend на предыдущую (или указанную) версию образа без пересборки.
#   ./scripts/rollback.sh            — на версию, развернутую перед текущей
#   ./scripts/rollback.sh <тег>      — на конкретную версию
set -euo pipefail
cd "$(dirname "$0")/.."
TARGET=${1:-$(tail -2 .deploy_history 2>/dev/null | head -1)}
[ -n "$TARGET" ] || { echo "Нет истории развертываний" >&2; exit 1; }
docker image inspect "library-backend:$TARGET" >/dev/null 2>&1 \
  || { echo "Образ library-backend:$TARGET не найден" >&2; exit 1; }
echo "Откат backend на версию $TARGET"
IMAGE_TAG=$TARGET docker compose up -d --no-build --wait backend
echo "$TARGET" >> .deploy_history
curl -s "http://localhost:${HTTP_PORT:-8095}/api/health"; echo
