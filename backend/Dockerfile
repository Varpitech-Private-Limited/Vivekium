# Shared image for the backend: the api function (uvicorn behind the Lambda Web
# Adapter), the worker function (awslambdaric), the media task on Fargate and
# the migration job. One image, several entrypoints, so dependency drift between
# them is impossible. The role is chosen by the container args: see
# docker-entrypoint.sh, which also records the Celery roles this image used to
# carry until 2026-09-04. The release builds it for linux/arm64.

# ---------------------------------------------------------------------------
# builder: compiles wheels. build-essential and libpq-dev are ~300 MB of
# toolchain that production must never ship, so they stay in this stage and
# only the built wheels cross into the runtime.
# ---------------------------------------------------------------------------
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS builder

ENV PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip wheel --wheel-dir /wheels -r requirements.txt

# ---------------------------------------------------------------------------
# runtime
# ---------------------------------------------------------------------------
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# libpq5 is the runtime half of libpq-dev; curl is kept for container-level
# health probing. Neither pulls in a compiler. ffmpeg (which ships ffprobe) is
# the video-interview processing dependency (dual-mode spec section 6): audio
# extraction and the H.264/AAC compression both shell out to it, and
# `services/video/processing.py` reports an honest failure when the binary is
# missing rather than pretending the step ran. The upgrade takes security
# fixes the base image has not picked up yet; the release refuses a fixable
# HIGH finding. curl is also what lambda-adapter-gate.sh registers with.
RUN apt-get update && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends libpq5 curl ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY --from=builder /wheels /wheels
RUN pip install --no-index --find-links=/wheels /wheels/* \
    && rm -rf /wheels

# NO MODEL WEIGHTS ARE BAKED IN ANY MORE (spec-doc5 Part B).
#
# This step used to fetch `BAAI/bge-small-en-v1.5` at build time, because a
# runtime download made the first AI Reach request slow and failed outright on
# an egress-restricted revision. Both problems belonged to running a model
# locally; every embedding now goes to voyage-context-4 over HTTPS, so there is
# nothing to cache. The image is correspondingly smaller and the build no longer
# depends on a model host being reachable from CI.

# The Lambda Web Adapter turns a function invocation into an HTTP request to
# uvicorn. Lambda starts everything in /opt/extensions in every function that
# runs this image, and the worker's runtime client is awslambdaric, so the
# adapter sits outside that folder and lambda-adapter-gate.sh decides per
# function whether to start it.
COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:1.1.0@sha256:17cfd08eff1dfea3f6a9a1e9c65fdac80aa4919b6085e746615530f43f57d2f1 /lambda-adapter /opt/lambda-adapter/lambda-adapter

COPY . .

# Normalise the entrypoint's line endings before it is ever executed. The repo
# is developed on Windows, and a CRLF shebang fails as "/bin/sh\r: not found",
# which reads as a missing file rather than a line-ending problem. .gitattributes
# pins LF at checkout; this makes the image correct even from a stray context.
RUN sed -i 's/\r$//' /app/docker-entrypoint.sh /app/lambda-adapter-gate.sh \
    && chmod +x /app/docker-entrypoint.sh \
    && install -D -m 0755 /app/lambda-adapter-gate.sh /opt/extensions/lambda-adapter

# The base image ships Python's own library without its compiled files, and
# nothing here may write them later, so every process compiled all it imports.
# The file reader (services/projects/reading) starts one for each upload.
RUN PYTHONDONTWRITEBYTECODE= python -m compileall -q \
    -x '/(site-packages|test|lib2to3)/' /usr/local/lib/python3.12 /app/app

# A task that handles anything derived from a job description or an uploaded
# resume should not do it as uid 0. Neither ECS nor Lambda reads a compose file
# to select a user, so the image selects one itself.
RUN useradd --create-home --uid 10001 pickready \
    && chown -R pickready:pickready /app

USER pickready

# Documentation only. The real port is $PORT, honoured by the entrypoint; the
# api function points the adapter at it (AWS_LWA_PORT), compose publishes it.
EXPOSE 8000

ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["api"]
