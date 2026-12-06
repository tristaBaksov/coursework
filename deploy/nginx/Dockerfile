# Статика берётся из уже собранного образа backend (контекст «backend» задан в docker-compose.yml),
# поэтому frontend собирается один раз.
FROM nginx:1.27-alpine
COPY deploy/nginx/docker.conf /etc/nginx/conf.d/default.conf
COPY --from=backend /app/frontend/dist /usr/share/nginx/html
