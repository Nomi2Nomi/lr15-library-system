#!/usr/bin/env bash
# Резервное копирование БД: сжатый дамп + контрольная сумма + ротация.
# Ротация: хранятся копии за RETENTION_DAYS дней, но не меньше KEEP_MIN последних
# (если копирование давно не выполнялось, старые копии не удалятся все разом).
set -uo pipefail
cd "$(dirname "$0")/.."
set -a; source .env; set +a

BACKUP_DIR=${BACKUP_DIR:-./backups}
RETENTION_DAYS=${RETENTION_DAYS:-30}
KEEP_MIN=${KEEP_MIN:-7}
FILE="$BACKUP_DIR/${DB_NAME}_$(date +%Y-%m-%d_%H-%M-%S).sql.gz"
LOG="$BACKUP_DIR/backup.log"
mkdir -p "$BACKUP_DIR"

START=$(date +%s)
# pipefail: если pg_dump упадёт, ошибкой завершится весь конвейер, а не только gzip
if docker compose exec -T db pg_dump -U "$DB_USER" -d "$DB_NAME" --no-owner | gzip -9 > "$FILE" \
   && gzip -t "$FILE"; then
    (cd "$BACKUP_DIR" && shasum -a 256 "$(basename "$FILE")" > "$(basename "$FILE").sha256")
    echo "$(date '+%F %T') УСПЕХ $(basename "$FILE") $(wc -c < "$FILE" | tr -d ' ') байт за $(( $(date +%s) - START )) с" | tee -a "$LOG"
else
    echo "$(date '+%F %T') ОШИБКА дамп не создан" | tee -a "$LOG" >&2
    rm -f "$FILE"; exit 1
fi

# Ротация
DELETED=0
# Копии от новых к старым; первые KEEP_MIN не трогаем никогда
for f in $(ls -1t "$BACKUP_DIR"/${DB_NAME}_*.sql.gz 2>/dev/null | tail -n +$((KEEP_MIN + 1))); do
    if [ -n "$(find "$f" -mtime +"$RETENTION_DAYS" 2>/dev/null)" ]; then
        rm -f "$f" "$f.sha256"; DELETED=$((DELETED+1))
    fi
done
[ "$DELETED" -gt 0 ] && echo "$(date '+%F %T') РОТАЦИЯ удалено копий старше $RETENTION_DAYS дн.: $DELETED" | tee -a "$LOG"
echo "Копий в хранилище: $(ls -1 "$BACKUP_DIR"/${DB_NAME}_*.sql.gz 2>/dev/null | wc -l | tr -d ' ')"
