# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e
# Verifier image: the original application and its environment, the offline
# wheelhouse the submission is built from, Reward Kit, the scoring files in
# /tests and the grader in /opt/grader.
ARG UPSTREAM_URL=https://github.com/miguelgrinberg/microblog-api.git
ARG UPSTREAM_COMMIT=e250d7115b47010ff0e7051d5868485fff4e32fb

FROM python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df AS base
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
COPY --chmod=0755 <<'RETRY' /usr/local/bin/retry
#!/bin/bash
# retry COMMAND...: run COMMAND up to five times, waiting longer after each
# failure, and fail when every attempt failed.
set -u
for attempt in 1 2 3 4 5; do
    "$@" && exit 0
    echo "attempt $attempt of 5 failed: $*" >&2
    [ "$attempt" -lt 5 ] && sleep $((attempt * 10))
done
exit 1
RETRY
COPY --chmod=0755 <<'FETCH' /usr/local/bin/fetch-upstream
#!/bin/bash
# fetch-upstream URL COMMIT DEST: check out exactly COMMIT of URL into DEST
# without its history.
set -euo pipefail
url=$1 commit=$2 dest=$3
git init -q "$dest"
retry git -C "$dest" fetch -q --depth 1 "$url" "$commit"
git -C "$dest" checkout -q FETCH_HEAD
test "$(git -C "$dest" rev-parse HEAD)" = "$commit"
rm -rf "$dest/.git"
FETCH
RUN retry apt-get update \
    && retry apt-get install -y --no-install-recommends "git=1:2.39.5*" \
    && rm -rf /var/lib/apt/lists/*

FROM base AS upstream
ARG UPSTREAM_URL
ARG UPSTREAM_COMMIT
RUN fetch-upstream "$UPSTREAM_URL" "$UPSTREAM_COMMIT" /src

FROM base AS wheels
COPY lock/ /lock/
RUN retry python -m pip download --no-cache-dir --disable-pip-version-check \
        --only-binary=:all: --no-deps --require-hashes \
        --dest /opt/wheels -r /lock/requirements-wheels.txt \
    && python -m venv /opt/oracle/venv \
    && retry /opt/oracle/venv/bin/pip install --no-cache-dir \
        --disable-pip-version-check --only-binary=:all: --no-deps \
        --require-hashes -r /lock/requirements-oracle.txt \
    && python -m venv /opt/rewardkit \
    && retry /opt/rewardkit/bin/pip install --no-cache-dir \
        --disable-pip-version-check --only-binary=:all: --no-deps \
        --require-hashes -r /lock/rewardkit.lock

FROM python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
LABEL org.opencontainers.image.source="https://github.com/miguelgrinberg/microblog-api" \
      org.opencontainers.image.revision="e250d7115b47010ff0e7051d5868485fff4e32fb" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.base.digest="sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df"
COPY --from=base /usr/local/bin/retry /usr/local/bin/retry
RUN retry apt-get update \
    && retry apt-get install -y --no-install-recommends "sudo=1.9.13p3*" \
    && rm -rf /var/lib/apt/lists/*
COPY --from=wheels /opt/wheels/ /opt/wheels/
COPY --from=wheels /opt/oracle/venv/ /opt/oracle/venv/
COPY --from=wheels /opt/rewardkit/ /opt/rewardkit/
COPY --from=upstream /src/ /opt/oracle/app/
# Every shell script beside test.sh comes along, so a runner that wraps
# test.sh finds the script it wrapped.
COPY *.sh reward.toml test_output.py judge.toml judge_tests.toml /tests/
COPY .grader/ /opt/grader/
RUN groupadd --gid 2000 submission \
    && useradd --uid 2000 --gid 2000 --no-create-home --home-dir /nonexistent \
        --shell /usr/sbin/nologin submission \
    && groupadd --gid 2001 oracle \
    && useradd --uid 2001 --gid 2001 --no-create-home --home-dir /nonexistent \
        --shell /usr/sbin/nologin oracle \
    && groupadd --gid 2002 grader \
    && useradd --uid 2002 --gid 2002 --no-create-home --home-dir /nonexistent \
        --shell /usr/sbin/nologin grader \
    && printf '%s\n' \
        'Defaults:grader env_keep += "OPENAI_API_KEY OPENAI_BASE_URL LITELLM_LOCAL_MODEL_COST_MAP"' \
        'grader ALL=(root) NOPASSWD: /tests/test.sh' > /etc/sudoers.d/grader \
    && chmod 0440 /etc/sudoers.d/grader \
    && visudo -cf /etc/sudoers.d/grader \
    && chmod -R a+rX,go-w /opt/wheels \
    && chown -R root:oracle /opt/oracle \
    && chmod -R u=rwX,g=rX,o= /opt/oracle \
    && chown -R root:root /tests /opt/grader /opt/rewardkit \
    && chmod -R u=rwX,go= /tests /opt/grader \
    && chgrp grader /tests \
    && chmod 0750 /tests \
    && find /tests -maxdepth 1 -type f -name '*.sh' -exec chgrp grader {} + -exec chmod 0750 {} +
WORKDIR /tests
# The image runs as grader, which may run only /tests/test.sh, as root: the
# harness needs root to serve each side under its own uid and to take
# /logs/verifier.
USER 2002:2002
