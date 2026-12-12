#!/usr/bin/env bash
# Мониторинг: состояние контейнеров, ресурсы, доступность, ошибки в журналах.
cd "$(dirname "$0")/.."
PORT=${HTTP_PORT:-8095}; SINCE=${1:-1h}
echo "=== Контейнеры ($(date '+%F %T')) ==="
docker compose ps --format 'table {{.Name}}\t{{.Status}}'
echo; echo "=== Ресурсы ==="
docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.PIDs}}' \
  library-nginx library-backend library-db
echo; echo "=== Доступность ==="
for p in /nginx-health /api/health /api/db-health; do
    r=$(curl -s -o /dev/null -w '%{http_code} %{time_total}' "http://localhost:$PORT$p")
    printf "  %-16s HTTP %s за %.0f мс\n" "$p" "${r% *}" "$(echo "${r#* } * 1000" | bc)"
done
echo; echo "=== Журналы за $SINCE ==="
for s in nginx backend db; do
    logs=$(docker compose logs --since "$SINCE" --no-log-prefix "$s" 2>&1)
    total=$(echo "$logs" | grep -c . ); err=$(echo "$logs" | grep -c -i -E 'error|fatal| 5[0-9][0-9] |-> 5')
    warn=$(echo "$logs" | grep -c -E 'WARNING| 4[0-9][0-9] ')
    printf "  %-8s строк: %-5s предупреждений/4xx: %-4s ошибок/5xx: %s\n" "$s" "$total" "$warn" "$err"
done
echo; echo "Последние ошибки:"
docker compose logs --since "$SINCE" 2>&1 | grep -i -E 'error|fatal' | tail -5 | sed 's/^/  /' || true
