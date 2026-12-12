#!/usr/bin/env bash
# Дымовой тест работающей системы через nginx (используется в CI и вручную).
set -euo pipefail
BASE="http://localhost:${HTTP_PORT:-8095}"
pass=0; fail=0
check() {   # check "описание" ожидаемый_код метод путь [json]
    local desc=$1 want=$2 method=$3 path=$4 data=${5:-}
    local code
    if [ -n "$data" ]; then
        code=$(curl -s -o /dev/null -w '%{http_code}' -X "$method" "$BASE$path" \
               -H 'Content-Type: application/json' -d "$data")
    else
        code=$(curl -s -o /dev/null -w '%{http_code}' -X "$method" "$BASE$path")
    fi
    if [ "$code" = "$want" ]; then echo "  OK    $desc ($code)"; pass=$((pass+1))
    else echo "  FAIL  $desc (ожидали $want, получили $code)"; fail=$((fail+1)); fi
}
echo "Дымовой тест $BASE"
check "фронтенд отдаётся"              200 GET  /
check "nginx жив"                      200 GET  /nginx-health
check "backend жив"                    200 GET  /api/health
check "база доступна"                  200 GET  /api/db-health
check "каталог книг"                   200 GET  /api/books
check "статистика"                     200 GET  /api/stats
ISBN="978-smoke-$RANDOM$RANDOM"
check "добавление книги"               201 POST /api/books "{\"isbn\":\"$ISBN\",\"title\":\"Smoke\",\"author\":\"CI\"}"
check "повтор ISBN отклонён"           400 POST /api/books "{\"isbn\":\"$ISBN\",\"title\":\"Smoke\",\"author\":\"CI\"}"
check "несуществующая книга"           404 GET  /api/books/999999
check "некорректный запрос"            422 POST /api/loans '{"book_id":"abc"}'
echo "Итого: успешно $pass, ошибок $fail"
[ "$fail" -eq 0 ]
