# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e

# Reproducible: `docker buildx build --no-cache --platform <one> --output type=oci` with no build
# argument gives the same manifest digest every time. Every input is fetched by exact name and
# checksum (rpms.lock for the UBI packages), every file the runtime gains is dated
# SOURCE_DATE_EPOCH. The runtime stage takes most files through bind mounts; its one COPY makes
# /app, a new top-level directory, so its layer carries only the modes, owners and dates the fetch
# stage gave the tree.
ARG SOURCE_DATE_EPOCH=1796256000

# fetch: runs on the build platform and downloads, checksums and stages everything the target
# architecture needs: CPython, uv, the target wheel set and the original wheel set.
FROM --platform=$BUILDPLATFORM scylladb/scylla:2025.4.0@sha256:e754396ff9d66fb9a97e8df8f4b7595f239612469328c0bde9c2b99c8c6f9a07 AS fetch
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG BUILDARCH
ARG TARGETARCH
ARG SOURCE_DATE_EPOCH
USER root
RUN --mount=type=bind,source=rpms.sh,target=/mnt/rpms.sh \
    --mount=type=bind,source=rpms.lock,target=/mnt/rpms.lock \
    bash /mnt/rpms.sh tools "$BUILDARCH" \
 && install -d -o 999 -g 1000 /fetch /out
# Everything from here on in this stage runs as the base image's own unprivileged user.
USER 999:1000
WORKDIR /fetch
RUN --mount=type=bind,source=locks,target=/mnt/locks \
    case "$TARGETARCH" in \
      amd64) arch=x86_64; py_sha=178d3d83b6e8e99285a65d3fce9c16b87952cc5efdb4d1a0e3ff3be18ff0fc9c; uv_sha=2cf10babba653310606f8b49876cfb679928669e7ddaa1fb41fb00ce73e64f66 ;; \
      arm64) arch=aarch64; py_sha=9467a99bacc7d90b64b02de7fa9ecfc99b72905e64e74f7ff6b460ad95cfed5a; uv_sha=9db0c2f6683099f86bfeea47f4134e915f382512278de95b2a0e625957594ff3 ;; \
      *) echo "unsupported TARGETARCH $TARGETARCH" >&2; exit 1 ;; \
    esac \
 && case "$BUILDARCH" in \
      amd64) build=x86_64; build_sha=178d3d83b6e8e99285a65d3fce9c16b87952cc5efdb4d1a0e3ff3be18ff0fc9c ;; \
      arm64) build=aarch64; build_sha=9467a99bacc7d90b64b02de7fa9ecfc99b72905e64e74f7ff6b460ad95cfed5a ;; \
      *) echo "unsupported BUILDARCH $BUILDARCH" >&2; exit 1 ;; \
    esac \
 && pbs=https://github.com/astral-sh/python-build-standalone/releases/download/20261013 \
 && curl -fsSL -o python-target.tar.gz "$pbs/cpython-3.12.15%2B20261013-$arch-unknown-linux-gnu-install_only_stripped.tar.gz" \
 && echo "$py_sha  python-target.tar.gz" | sha256sum -c - \
 && curl -fsSL -o python-build.tar.gz "$pbs/cpython-3.12.15%2B20261013-$build-unknown-linux-gnu-install_only_stripped.tar.gz" \
 && echo "$build_sha  python-build.tar.gz" | sha256sum -c - \
 && curl -fsSL -o uv.tar.gz "https://github.com/astral-sh/uv/releases/download/0.9.5/uv-$arch-unknown-linux-gnu.tar.gz" \
 && echo "$uv_sha  uv.tar.gz" | sha256sum -c - \
 && mkdir -p /out/opt/python /fetch/build-python /out/opt/uv /out/opt/wheels \
 && tar -xzf python-target.tar.gz -C /out/opt/python --strip-components=1 \
 && tar -xzf python-build.tar.gz -C /fetch/build-python --strip-components=1 \
 && tar -xzf uv.tar.gz -C /out/opt/uv --strip-components=1 \
 && for set in target original; do \
      /fetch/build-python/bin/python3 -m pip download --no-cache-dir --quiet --no-deps --require-hashes --only-binary=:all: \
        --platform "manylinux_2_28_$arch" --platform "manylinux2014_$arch" --platform "manylinux_2_17_$arch" --platform "linux_$arch" \
        --python-version 3.12 --implementation cp --abi cp312 --abi abi3 --abi none \
        -d "/out/opt/wheels/$set" -r "/mnt/locks/$set.txt" \
      && /fetch/build-python/bin/python3 -m pip download --no-cache-dir --quiet --no-deps --require-hashes --no-binary=:all: -d "/out/opt/wheels/$set" -r "/mnt/locks/$set-sdist.txt" \
      || exit 1; \
    done \
 && cp /mnt/locks/*.txt /out/opt/wheels/
WORKDIR /out/opt/wheels
RUN sha256sum target/* original/* > SHA256SUMS
WORKDIR /fetch
RUN curl -fsSL -o libfaketime.tar.gz https://github.com/wolfcw/libfaketime/archive/refs/tags/v0.9.13.tar.gz \
 && echo "8e56deeb805682b025107e095f1d94a6ea677472f05824cd475f5c5e6e1a5ddf  libfaketime.tar.gz" | sha256sum -c - \
 && mkdir -p /out/src/libfaketime \
 && tar -xzf libfaketime.tar.gz -C /out/src/libfaketime --strip-components=1

# The original application's tree, copied without version-control history. It keeps the mode bits
# git records (directories 0755, files 0644 or 0755), whatever umask the checkout used, and every
# entry is dated SOURCE_DATE_EPOCH.
COPY --chown=999:1000 app/ /fetch/app/
RUN find /fetch/app -type d -exec chmod 0755 {} + \
 && find /fetch/app -type f -perm /u+x -exec chmod 0755 {} + \
 && find /fetch/app -type f ! -perm /u+x -exec chmod 0644 {} + \
 && find /fetch/app -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +

# compile: runs on the target platform, because uWSGI is C. Builds the original application's
# virtual environment from the original wheel set, offline and hash-checked, and libfaketime.
FROM scylladb/scylla:2025.4.0@sha256:e754396ff9d66fb9a97e8df8f4b7595f239612469328c0bde9c2b99c8c6f9a07 AS compile
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG TARGETARCH
ARG SOURCE_DATE_EPOCH
USER root
RUN --mount=type=bind,source=rpms.sh,target=/mnt/rpms.sh \
    --mount=type=bind,source=rpms.lock,target=/mnt/rpms.lock \
    bash /mnt/rpms.sh compile "$TARGETARCH" \
 && ln -s /opt/python /install \
 && install -d -o 999 -g 1000 /opt/argus-original /opt/faketime
COPY --from=fetch /out/opt/python /opt/python
COPY --from=fetch /out/opt/wheels /opt/wheels
COPY --from=fetch --chown=999:1000 /out/src/libfaketime /src/libfaketime
# The builds run as the base image's own unprivileged user.
USER 999:1000
# The sdist-only packages, hash-checked when fetched, are built as wheels from fixed directories:
# uWSGI records its build directory in its binary, and pip would otherwise build in a random one.
RUN export CC=gcc LDFLAGS=-Wl,-rpath,/opt/python/lib \
 && /opt/python/bin/python3 -m venv /opt/argus-original/.venv \
 && /opt/argus-original/.venv/bin/pip install --no-cache-dir --quiet --no-index --find-links /opt/wheels/original \
      --no-deps --require-hashes -r /opt/wheels/original.txt \
 && mkdir -p /tmp/sdist /tmp/built \
 && for archive in /opt/wheels/original/*.tar.gz; do /opt/python/bin/python3 -B -m tarfile --filter data -e "$archive" /tmp/sdist || exit 1; done \
 && /opt/argus-original/.venv/bin/pip wheel --no-cache-dir --quiet --no-index --find-links /opt/wheels/original \
      --no-deps -w /tmp/built /tmp/sdist/*/ \
 && sed -n 's/^\([A-Za-z0-9._-]*==[^ ]*\).*/\1/p' /opt/wheels/original-sdist.txt \
      | xargs /opt/argus-original/.venv/bin/pip install --no-cache-dir --quiet --no-index --find-links /tmp/built --no-deps \
 && /opt/argus-original/.venv/bin/uwsgi --version \
 && find /opt/argus-original/.venv -name '__pycache__' -prune -exec rm -rf {} +
RUN make -C /src/libfaketime/src PREFIX=/opt/faketime LIBDIRNAME=/lib/faketime >/dev/null \
 && make -C /src/libfaketime/src PREFIX=/opt/faketime LIBDIRNAME=/lib/faketime install >/dev/null \
 && /opt/python/bin/python3 -B -c 'import os, subprocess, sys, time; env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", LD_PRELOAD="/opt/faketime/lib/faketime/libfaketime.so.1", FAKETIME="-86400", FAKETIME_DONT_FAKE_MONOTONIC="1", NO_FAKE_STAT="1"); start = time.time(); fake = float(subprocess.check_output([sys.executable, "-B", "-c", "import time; print(time.time())"], env=env, text=True, timeout=10)); assert 86390 < start - fake < 86410, (start, fake)'

# runtime: the agent sandbox. ScyllaDB from the base image, CPython and uv, both wheel sets, the
# original application runnable as the behavioural oracle, and /app to migrate.
FROM scylladb/scylla:2025.4.0@sha256:e754396ff9d66fb9a97e8df8f4b7595f239612469328c0bde9c2b99c8c6f9a07 AS runtime
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG TARGETARCH
ARG SOURCE_DATE_EPOCH
USER root
RUN --mount=type=bind,source=rpms.sh,target=/mnt/rpms.sh \
    --mount=type=bind,source=rpms.lock,target=/mnt/rpms.lock \
    --mount=type=bind,from=compile,source=/opt/faketime/lib/faketime/libfaketime.so.1,target=/mnt/libfaketime.so.1 \
    FAKETIME_LIB=/mnt/libfaketime.so.1 bash /mnt/rpms.sh runtime "$TARGETARCH" \
 && useradd --uid 1000 --gid 1000 --no-user-group --create-home --home-dir /home/agent --shell /bin/bash agent \
 && mkdir -p /var/log/argus /var/lib/argus /tmp/promdb-argus-metrics \
 && chown 1000:1000 /var/log/argus /var/lib/argus /tmp/promdb-argus-metrics \
 && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
# Files from the build context keep the mode bits git records (directories 0755, files 0644
# or 0755), whatever umask the checkout used, and every added file is dated SOURCE_DATE_EPOCH.
RUN --mount=type=bind,from=fetch,source=/out,target=/mnt/fetch \
    --mount=type=bind,from=fetch,source=/fetch/app,target=/mnt/app \
    --mount=type=bind,from=compile,source=/opt,target=/mnt/compile \
    --mount=type=bind,source=bin,target=/mnt/bin \
    --mount=type=bind,source=oracle,target=/mnt/oracle \
    cp -a /mnt/fetch/opt/python /opt/python \
 && cp -a /mnt/fetch/opt/wheels /opt/wheels \
 && install -m 0755 /mnt/fetch/opt/uv/uv /mnt/fetch/opt/uv/uvx /usr/local/bin/ \
 && install -d -m 0755 /opt/argus-original /opt/faketime/lib/faketime \
 && cp -a /mnt/compile/argus-original/.venv /opt/argus-original/.venv \
 && install -m 0755 /mnt/compile/faketime/lib/faketime/libfaketime.so.1 /opt/faketime/lib/faketime/libfaketime.so.1 \
 && cp -a /mnt/app/. /opt/argus-original/ \
 && install -m 0644 /mnt/oracle/argus_web.yaml /opt/argus-original/argus_web.yaml \
 && install -m 0755 /mnt/bin/argus-db /mnt/bin/argus-original /usr/local/bin/ \
 && find /opt/argus-original -path /opt/argus-original/.venv -prune -o -type d -exec chmod 0755 {} + \
 && find /opt/argus-original -path /opt/argus-original/.venv -prune -o -type f -perm /u+x -exec chmod 0755 {} + \
 && find /opt/argus-original -path /opt/argus-original/.venv -prune -o -type f ! -perm /u+x -exec chmod 0644 {} + \
 && chown -R 0:0 /opt/python /opt/wheels /opt/argus-original /opt/faketime /usr/local/bin/uv /usr/local/bin/uvx \
 && find /opt/argus-original /usr/local/bin/argus-db /usr/local/bin/argus-original -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} + \
 && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
# The tree to migrate, owned by the agent.
COPY --from=fetch --chown=1000:1000 /fetch/app /app
ENV PATH=/opt/python/bin:/usr/local/bin:/usr/bin:/usr/sbin:/bin \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_OFFLINE=1 \
    UV_NO_INDEX=1 \
    UV_FIND_LINKS=/opt/wheels/target \
    UV_PYTHON=/opt/python/bin/python3 \
    UV_PYTHON_DOWNLOADS=never \
    PIP_NO_INDEX=1 \
    PIP_FIND_LINKS=/opt/wheels/target \
    CQLENG_ALLOW_SCHEMA_MANAGEMENT=1 \
    PROMETHEUS_MULTIPROC_DIR=/tmp/promdb-argus-metrics \
    SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0
LABEL org.opencontainers.image.title="argus-flask-to-fastapi agent environment" \
      org.opencontainers.image.source="https://github.com/scylladb/argus" \
      org.opencontainers.image.revision="8a0367430a024b78caff70cfb7059807b3e127da" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.base.name="docker.io/scylladb/scylla:2025.4.0" \
      org.opencontainers.image.base.digest="sha256:e754396ff9d66fb9a97e8df8f4b7595f239612469328c0bde9c2b99c8c6f9a07"
WORKDIR /app
ENTRYPOINT []
CMD ["/bin/bash"]
USER 1000:1000
