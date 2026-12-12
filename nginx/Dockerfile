# Образ nginx с фронтендом внутри: статические файлы версионируются вместе с образом,
# а не монтируются с хоста (так ведёт себя production-окружение).
FROM nginx:1.27-alpine
COPY nginx/default.conf /etc/nginx/conf.d/default.conf
COPY frontend/ /usr/share/nginx/html/
