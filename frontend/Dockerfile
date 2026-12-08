FROM node:22-bookworm-slim AS build
ARG NEXT_PUBLIC_REPOSITORY_URL
ARG NEXT_PUBLIC_CONTACT_URL
ENV NEXT_TELEMETRY_DISABLED=1 LEDGERGUARD_STANDALONE=1
WORKDIR /app
COPY frontend/ ./
RUN npm ci --cache /tmp/npm-cache \
    && NEXT_PUBLIC_REPOSITORY_URL="$NEXT_PUBLIC_REPOSITORY_URL" NEXT_PUBLIC_CONTACT_URL="$NEXT_PUBLIC_CONTACT_URL" npm run build \
    && mkdir -p public .next/standalone/public .next/standalone/.next/static \
    && cp -a .next/static/. .next/standalone/.next/static/ \
    && cp -a public/. .next/standalone/public/ \
    && rm -rf node_modules .next/cache /tmp/npm-cache

FROM node:22-bookworm-slim AS runtime
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
WORKDIR /app
COPY --from=build --chown=node:node /app/.next/standalone ./
USER node
EXPOSE 3000
CMD ["node", "server.js"]
