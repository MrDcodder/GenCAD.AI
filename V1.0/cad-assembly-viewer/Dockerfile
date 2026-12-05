FROM node:22-bookworm-slim AS dependencies
WORKDIR /app
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN corepack enable && pnpm install --frozen-lockfile --ignore-scripts

FROM dependencies AS builder
WORKDIR /app
COPY . .
ARG NEXT_PUBLIC_CAD_SERVICE_URL=http://127.0.0.1:8730
ENV NEXT_TELEMETRY_DISABLED=1
ENV NEXT_PUBLIC_CAD_SERVICE_URL=${NEXT_PUBLIC_CAD_SERVICE_URL}
RUN pnpm build

FROM node:22-bookworm-slim AS runner
WORKDIR /app
ENV NODE_ENV=production
ENV HOSTNAME=0.0.0.0
ENV PORT=3000
ENV NEXT_TELEMETRY_DISABLED=1
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public
EXPOSE 3000
CMD ["node", "server.js"]