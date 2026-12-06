# syntax=docker/dockerfile:1.28@sha256:bb22d9815c728170f72750f4e5b0d672e06176142e1d602c7e66c050100b7e5b

FROM node:22.22.0-bullseye@sha256:30abf318b514315981eadbfe3af859b094e0ef6ff99cfefcc0d23f24ca43c84f AS frontend-tools
FROM ghcr.io/astral-sh/uv:0.9.5@sha256:f459f6f73a8c4ef5d69f4e6fbbdb8af751d6fa40ec34b39a1ab469acd6e289b7 AS uv-tools

FROM python:3.10.4-bullseye@sha256:86862fd2ad17902cc3a95b7effd257dfd043151f05d280170bdd6ff34f7bc78b AS runtime-base
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ENV ROLLUP_ENV=production
ENV FLASK_ENV=production
ENV CQLENG_ALLOW_SCHEMA_MANAGEMENT=1
ENV ARGUS_USER=argus
ENV PATH="$PATH:/home/${ARGUS_USER}/.local/bin"
RUN printf '%s\n' 'deb [check-valid-until=no] https://snapshot.debian.org/archive/debian/20261001T000000Z/ bullseye main' > /etc/apt/sources.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends apt-utils=2.2.4 nginx-full=1.18.0-6.1+deb11u3 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 1000 "$ARGUS_USER" \
    && useradd -u 1000 -g 1000 -s /bin/bash -c "Argus User" -m "$ARGUS_USER" \
    && chown -R "$ARGUS_USER:$ARGUS_USER" /var/log/nginx /var/lib/nginx
COPY --from=uv-tools /uv /usr/local/bin/uv

FROM runtime-base AS build
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential=12.9 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=frontend-tools /usr/local/bin/node /usr/local/bin/node
COPY --from=frontend-tools /opt/yarn-v1.22.22 /opt/yarn-v1.22.22
COPY --chown=1000:1000 --exclude=.git --exclude=**/.git . /app
WORKDIR /app
USER 1000:1000
ENV PYTHONDONTWRITEBYTECODE=1
RUN SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 uv sync --locked --extra web-backend --extra docker-image \
    && /opt/yarn-v1.22.22/bin/yarn install --frozen-lockfile \
    && /opt/yarn-v1.22.22/bin/yarn build \
    && rm -rf /app/node_modules \
    && mkdir -p /app/nginx

FROM runtime-base AS runtime
COPY --from=build --chown=1000:1000 /app /app
WORKDIR /app
VOLUME [ "/app/storage", "/app/config" ]
EXPOSE 8000/tcp
ENTRYPOINT [ "./docker-entrypoint.sh" ]
USER 1000:1000
