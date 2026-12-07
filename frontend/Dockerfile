# AI Book Summary Vault web: the built React app served by Caddy, which also proxies /api
# to the API container and gets HTTPS certificates automatically.

FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM caddy:2-alpine
COPY --from=build /app/dist /srv
# The Caddyfile is mounted from deploy/Caddyfile (see docker-compose.yml), so it
# can be edited without rebuilding.
EXPOSE 80 443 443/udp
