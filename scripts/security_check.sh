#!/usr/bin/env bash
# Базовый аудит безопасности развернутой системы.
cd "$(dirname "$0")/.."
pass=0; fail=0
ok()  { echo "  ✔ $1"; pass=$((pass+1)); }
bad() { echo "  ✘ $1"; fail=$((fail+1)); }
echo "Аудит безопасности"
git check-ignore -q .env && ok ".env исключён из Git" || bad ".env не в .gitignore"
git grep -q -I -E 'DB_PASSWORD=[A-Za-z0-9_]{8,}' $(git rev-list --all) 2>/dev/null \
  && bad "пароль найден в истории Git" || ok "в истории Git нет паролей (проверено коммитов: $(git rev-list --all | wc -l | tr -d ' '))"
[ "$(stat -f %Lp .env 2>/dev/null || stat -c %a .env)" = "600" ] && ok ".env доступен только владельцу (600)" || bad "права на .env шире 600"
u=$(docker exec library-backend id -un); [ "$u" != "root" ] && ok "backend работает от $u" || bad "backend работает от root"
[ "$(docker inspect library-backend --format '{{.HostConfig.ReadonlyRootfs}}')" = "true" ] && ok "ФС backend только для чтения" || bad "ФС backend доступна для записи"
[ "$(docker inspect library-backend --format '{{.HostConfig.CapDrop}}')" = "[ALL]" ] && ok "все capabilities backend сняты" || bad "capabilities не сняты"
[ "$(docker inspect library-db --format '{{json .HostConfig.PortBindings}}')" = "{}" ] && ok "порт СУБД не опубликован" || bad "порт СУБД опубликован"
nc -z -w 2 localhost 5432 2>/dev/null && bad "порт 5432 открыт на хосте" || ok "порт 5432 на хосте закрыт"
[ "$(docker network inspect library_backend --format '{{.Internal}}')" = "true" ] && ok "сеть backend внутренняя (internal)" || bad "сеть backend имеет выход наружу"
curl -sI "http://localhost:${HTTP_PORT:-8095}/" | grep -qi '^server: nginx/' && bad "nginx раскрывает версию" || ok "nginx не раскрывает версию"
curl -sI "http://localhost:${HTTP_PORT:-8095}/" | grep -qi 'x-frame-options: DENY' && ok "заголовки безопасности установлены" || bad "нет заголовков безопасности"
n=$(docker run --rm --user root library-backend:${IMAGE_TAG:-$(git rev-parse --short HEAD)} sh -c 'apt-get update -qq >/dev/null 2>&1; apt list --upgradable 2>/dev/null | grep -c upgradable')
[ "${n:-1}" = "0" ] && ok "в образе backend нет неустановленных обновлений" || bad "в образе backend $n неустановленных обновлений"
echo "Итого: пройдено $pass, не пройдено $fail"
[ "$fail" -eq 0 ]
