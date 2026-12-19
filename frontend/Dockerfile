# Next.js standalone build. One image, valid in every environment: nothing
# about the backend's address is baked in (see next.config.js rewrites and the
# API_BASE comment in lib/api.ts), so the same digest can be promoted from
# staging to production without a rebuild.
FROM node:24-alpine@sha256:0b019592717d952c939500c73f855a8441f7b6d0b9ad4b4cdcaf086c7de477c4 AS deps
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm ci --no-audit --no-fund

FROM node:24-alpine@sha256:0b019592717d952c939500c73f855a8441f7b6d0b9ad4b4cdcaf086c7de477c4 AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
# NODE_ENV=production selects the `.next` distDir (next.config.js switches on
# it), which is where the standalone output below is copied from.
ENV NODE_ENV=production

# Firebase web config. These MUST be present at build time, not deploy time:
# NEXT_PUBLIC_ values are inlined into the bundle by the compiler, and
# lib/firebase.ts calls initializeApp() at module scope, so a missing key both
# fails the prerender pass here and would ship a bundle whose auth can never
# initialise.
#
# Unlike RAZORPAY_KEY_SECRET these are NOT secrets. Firebase web config is
# delivered to every browser that loads the app by design; access is controlled
# by Firebase Auth rules and the authorised-domains list, not by hiding the key.
# Baking them in does pin an image to one Firebase project, so staging and
# production need separate builds.
ARG NEXT_PUBLIC_FIREBASE_API_KEY
ARG NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN
ARG NEXT_PUBLIC_FIREBASE_PROJECT_ID
ARG NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET
ARG NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID
ARG NEXT_PUBLIC_FIREBASE_APP_ID
ENV NEXT_PUBLIC_FIREBASE_API_KEY=$NEXT_PUBLIC_FIREBASE_API_KEY \
    NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN=$NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN \
    NEXT_PUBLIC_FIREBASE_PROJECT_ID=$NEXT_PUBLIC_FIREBASE_PROJECT_ID \
    NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET=$NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET \
    NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID=$NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID \
    NEXT_PUBLIC_FIREBASE_APP_ID=$NEXT_PUBLIC_FIREBASE_APP_ID

# Fail here rather than shipping an image whose login is dead. Without this the
# build succeeds, the container starts, every page renders, and the only symptom
# is that nobody can sign in, which is expensive to diagnose in production.
# Shell-form RUN expands these variables inside the build container. The
# values do not appear in the build log, and a missing build arg fails here.
RUN if [ -z "$NEXT_PUBLIC_FIREBASE_API_KEY" ] || [ -z "$NEXT_PUBLIC_FIREBASE_PROJECT_ID" ]; then \
      echo "ERROR: Firebase web config missing. Pass --build-arg NEXT_PUBLIC_FIREBASE_API_KEY=... (see docs/DEPLOY_GCP.md)." >&2; \
      exit 1; \
    fi

# Public demo UI. Default off. Next inlines NEXT_PUBLIC_ values at build
# time, so a task environment variable cannot turn this on later. A public
# demo image passes --build-arg NEXT_PUBLIC_DEMO_MODE=true. An empty value
# is off. The backend still refuses every demo route unless DEMO_MODE is set
# and the developer-set internal demo secret matches its hash (V-50).
ARG NEXT_PUBLIC_DEMO_MODE=false
ENV NEXT_PUBLIC_DEMO_MODE=$NEXT_PUBLIC_DEMO_MODE

RUN npm run build

FROM node:24-alpine@sha256:0b019592717d952c939500c73f855a8441f7b6d0b9ad4b4cdcaf086c7de477c4 AS runner
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1

# The ECS container health check is `curl -fsS http://localhost:3000/`
# (modules/ecs via each environment root), and node:24-alpine does not ship
# curl -- busybox wget only. Without this line the container starts, serves,
# and is killed unhealthy three checks later; the 2026-09-06 pilot deploy
# failed exactly that way, with "Ready in 0ms" in the logs of every task ECS
# then stopped. The image and the health check are two halves of one
# contract, so the dependency is installed where the contract is consumed.
#
# The upgrade takes security fixes the base image has not picked up yet, and
# the package managers the base image ships (npm, corepack, yarn) are removed:
# the server never runs them, and their bundled dependencies carry most of the
# findings the release's image scan refuses.
# The busybox floor (CVE-2026-124747) also keeps a cached layer from skipping it.
RUN apk upgrade --no-cache && apk add --no-cache curl 'busybox>=1.38.0-r12' \
    && rm -rf /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/corepack /opt/yarn-* \
       /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack /usr/local/bin/yarn /usr/local/bin/yarnpkg

# Next's standalone server and the Lambda Web Adapter both read PORT. Next
# also defaults HOSTNAME to localhost, which on ECS would accept only loopback
# traffic and fail every health check. Binding 0.0.0.0 is what makes it reachable.
ENV PORT=8080 HOSTNAME=0.0.0.0

# Run unprivileged. There is no compose file in the cloud to select a user, so
# the image has to pick one itself or it runs as root.
RUN addgroup -g 10001 -S nodejs && adduser -u 10001 -S nextjs -G nodejs

# The standalone bundle carries its own minimal node_modules; static/ and
# public/ are not included in it and must be copied alongside.
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static
COPY --from=builder --chown=nextjs:nodejs /app/public ./public

# On Lambda the web function runs this image: the Lambda Web Adapter (an
# extension, pinned by digest) turns each invocation into a request to the
# server on $PORT and waits for `/` to answer before the first one. Lambda
# mounts the root filesystem read-only, so Next's cache (fetch and image
# optimisation) is pointed at /tmp, the only writable path there.
COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:1.1.0@sha256:17cfd08eff1dfea3f6a9a1e9c65fdac80aa4919b6085e746615530f43f57d2f1 /lambda-adapter /opt/extensions/lambda-adapter
RUN rm -rf .next/cache && ln -s /tmp .next/cache

USER nextjs
EXPOSE 8080
# Shell form ON PURPOSE, to re-assert HOSTNAME at exec time. The ENV above is
# not enough on ECS: the container runtime injects HOSTNAME=<task hostname>
# (ip-10-0-x-x under awsvpc), which overrides the Dockerfile value, so Next's
# standalone server binds the ENI address only and `curl localhost:3000`
# (the ECS container health check) is refused. The 2026-09-06 pilot rollout
# failed exactly that way: every task logged "Ready", listening on
# ip-10-0-*, and was killed unhealthy. Exec-time assignment wins over any
# injected environment.
CMD HOSTNAME=0.0.0.0 exec node server.js
