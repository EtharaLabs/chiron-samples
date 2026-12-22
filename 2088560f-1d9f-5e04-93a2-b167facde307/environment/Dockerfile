# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e
# Agent image: the Flask microblog-api to port in /app, the original kept
# runnable in /opt/oracle, and an offline wheelhouse in /opt/wheels.
ARG UPSTREAM_URL=https://github.com/miguelgrinberg/microblog-api.git
ARG UPSTREAM_COMMIT=e250d7115b47010ff0e7051d5868485fff4e32fb

FROM python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df AS base
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
COPY build/retry build/fetch-upstream /usr/local/bin/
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
    && retry python -m pip install --no-cache-dir --disable-pip-version-check \
        --only-binary=:all: --no-deps --require-hashes --root /tools \
        -r /lock/tools.lock

FROM base
ARG UPSTREAM_COMMIT
LABEL org.opencontainers.image.source="https://github.com/miguelgrinberg/microblog-api" \
      org.opencontainers.image.revision="e250d7115b47010ff0e7051d5868485fff4e32fb" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.base.digest="sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df"
COPY --from=wheels /tools/usr/local/ /usr/local/
COPY --from=wheels /opt/wheels/ /opt/wheels/
COPY --from=wheels /opt/oracle/venv/ /opt/oracle/venv/
COPY --from=upstream /src/ /opt/oracle/app/
COPY oracle/oracle_tool.py /opt/oracle/bin/oracle_tool.py
COPY oracle/oracle-serve oracle/oracle-seed /usr/local/bin/
COPY config/uv.toml /etc/uv/uv.toml
COPY config/pip.conf /etc/pip.conf
RUN rm /usr/local/bin/fetch-upstream /usr/local/bin/retry \
    && chmod -R a+rX,go-w /opt/oracle /opt/wheels \
    && groupadd --gid 1000 agent \
    && useradd --uid 1000 --gid 1000 --create-home --shell /bin/bash agent \
    && install -d -o 1000 -g 1000 /app
COPY --from=upstream --chown=1000:1000 /src/ /app/
USER 1000:1000
WORKDIR /app
RUN git init -q -b main \
    && git add -A \
    && GIT_AUTHOR_NAME=microblog-api GIT_AUTHOR_EMAIL=microblog-api@localhost \
       GIT_COMMITTER_NAME=microblog-api GIT_COMMITTER_EMAIL=microblog-api@localhost \
       GIT_AUTHOR_DATE="2024-07-07T12:46:39+01:00" \
       GIT_COMMITTER_DATE="2024-07-07T12:46:39+01:00" \
       git commit -q -m "microblog-api (Flask)" \
    && git config --global user.name agent \
    && git config --global user.email agent@localhost
CMD ["bash"]
