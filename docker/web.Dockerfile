# Build the Mini App and serve it with Caddy (API proxy + SPA fallback).
FROM public.ecr.aws/docker/library/node:24-slim AS build
WORKDIR /app
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci
COPY apps/web .
RUN npm run build

FROM public.ecr.aws/docker/library/caddy:2.8-alpine
COPY --from=build /app/dist /srv
COPY deploy/Caddyfile /etc/caddy/Caddyfile
EXPOSE 80
