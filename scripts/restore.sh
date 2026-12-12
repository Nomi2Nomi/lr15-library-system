#!/usr/bin/env bash
# Восстановление в отдельную базу <DB_NAME>_restore (рабочая не затрагивается).
#   ./scripts/restore.sh [файл]        — без аргумента берётся самая свежая копия
#   ./scripts/restore.sh --to-prod [файл] — восстановить поверх рабочей базы (авария)
set -uo pipefail
cd "$(dirname "$0")/.."
set -a; source .env; set +a
TARGET="${DB_NAME}_restore"
if [ "${1:-}" = "--to-prod" ]; then TARGET="$DB_NAME"; shift; fi
DUMP=${1:-$(ls -1t ./backups/${DB_NAME}_*.sql.gz 2>/dev/null | head -1)}
[ -f "${DUMP:-}" ] || { echo "Копия не найдена — сначала ./scripts/backup.sh" >&2; exit 1; }

echo "Копия: $(basename "$DUMP")"
(cd "$(dirname "$DUMP")" && shasum -a 256 -c "$(basename "$DUMP").sha256" >/dev/null) \
  && echo "Контрольная сумма SHA-256: совпадает" || { echo "Копия повреждена (SHA-256)!" >&2; exit 1; }

q() { docker compose exec -T db psql -U "$DB_USER" -d "$1" -tAc "$2"; }
START=$(date +%s)
if [ "$TARGET" = "$DB_NAME" ]; then
    docker compose stop backend >/dev/null 2>&1
    q postgres "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='$DB_NAME';" >/dev/null
fi
q postgres "DROP DATABASE IF EXISTS \"$TARGET\";" >/dev/null
q postgres "CREATE DATABASE \"$TARGET\" OWNER \"$DB_USER\";" >/dev/null
gunzip -c "$DUMP" | docker compose exec -T db psql -q -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$TARGET" >/dev/null \
  || { echo "Ошибка при восстановлении" >&2; exit 1; }
[ "$TARGET" = "$DB_NAME" ] && docker compose start backend >/dev/null 2>&1

echo "Восстановлено в базу $TARGET за $(( $(date +%s) - START )) с:"
for t in books readers loans; do echo "   $t: $(q "$TARGET" "SELECT COUNT(*) FROM $t;")"; done
