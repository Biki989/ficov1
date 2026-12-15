# FICO web image (Next.js standalone-ish production build)
FROM node:20-slim AS builder
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1

COPY apps/web/package.json apps/web/package.json
RUN npm install --no-audit --no-fund

COPY apps/web .
RUN npm run build

FROM node:20-slim
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1

COPY --from=builder /app /app

EXPOSE 3000
CMD ["npm", "run", "start"]
