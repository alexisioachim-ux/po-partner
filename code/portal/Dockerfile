# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
# portal image (HLD-109, ARC-001): Node builds, nginx serves. Build context: code/portal.
# Both base images were already on the server (no pull). The build stage is the portal's test gate:
# type-check, lint and unit tests run before the build, so a failure stops the deploy before `up`.

FROM node:20-alpine AS build
WORKDIR /portal
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --no-audit --no-fund
COPY . .
RUN npm run check && npm run build

# Served by nginx as its unprivileged user (ARC-009): port 8080 inside, temp files and pid in /tmp.
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/nginx.conf
COPY --from=build /portal/dist /usr/share/nginx/html
USER nginx
EXPOSE 8080
# The image's entrypoint scripts rewrite the configuration as root; ours needs none of them.
ENTRYPOINT ["nginx", "-g", "daemon off;"]
