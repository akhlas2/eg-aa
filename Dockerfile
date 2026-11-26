# syntax=docker/dockerfile:1
# One image for everything: the app (API + dashboard), the CronJobs and the migration Job.
#   app:        node dist/main.js
#   job:        node dist/job.js <job-name>
#   migrations: node_modules/.bin/prisma migrate deploy

ARG NODE_VERSION=26

# ---- build: install everything, build the dashboard and the API ----------------
FROM node:${NODE_VERSION}-alpine AS build
RUN npm install --global pnpm@11.5.2
WORKDIR /repo

# Dependency manifests first: this layer stays cached until dependencies change.
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/api/package.json apps/api/
COPY apps/web/package.json apps/web/
COPY packages/contracts/package.json packages/contracts/
RUN pnpm install --frozen-lockfile

COPY . .
RUN pnpm --filter @eg-aa/web build \
 && pnpm --filter @eg-aa/api build \
 && pnpm --filter @eg-aa/api deploy --prod --legacy /out

# ---- runtime: production dependencies, compiled API, dashboard build ----------------
FROM node:${NODE_VERSION}-alpine AS runtime
ENV NODE_ENV=production \
    # Prisma CLI: no update checks or telemetry calls from the cluster
    CHECKPOINT_DISABLE=1 \
    HOME=/tmp
WORKDIR /app
COPY --from=build /out ./
COPY --from=build /repo/apps/web/dist ./public
# Numeric UID, so Kubernetes can verify runAsNonRoot.
USER 1000
EXPOSE 3000
CMD ["node", "dist/main.js"]
