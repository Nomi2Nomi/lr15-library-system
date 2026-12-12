#!/usr/bin/env bash
# Сверка рабочей и восстановленной базы: число строк и MD5 содержимого каждой таблицы.
set -uo pipefail
cd "$(dirname "$0")/.."
set -a; source .env; set +a
q() { docker compose exec -T db psql -U "$DB_USER" -d "$1" -tAc "$2"; }
ok=1
printf "%-10s %-34s %-34s\n" "таблица" "$DB_NAME" "${DB_NAME}_restore"
for t in books readers loans; do
    sql="SELECT COUNT(*) || ' ' || COALESCE(md5(string_agg(t::text, '|' ORDER BY id)), '-') FROM $t t;"
    a=$(q "$DB_NAME" "$sql"); b=$(q "${DB_NAME}_restore" "$sql")
    printf "%-10s %-34s %-34s\n" "$t" "${a:0:30}" "${b:0:30}"
    [ "$a" = "$b" ] || ok=0
done
[ $ok -eq 1 ] && echo "СОВПАДАЕТ: данные восстановлены без потерь" \
              || { echo "РАЗЛИЧАЮТСЯ: рабочая база изменилась после создания копии"; exit 1; }
