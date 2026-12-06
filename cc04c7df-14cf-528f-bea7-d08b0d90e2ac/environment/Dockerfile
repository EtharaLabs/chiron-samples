# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e
# The agent's environment: State A at /app on its own, offline. Two Maven sets: the target set
# (/opt/m2/target, the migrated application's dependencies) and the original set (/opt/m2/original,
# State A's own closure), Temurin 11 and 17, Maven 3.8.6, PostgreSQL 16, and State A runnable on
# WildFly 24.
#
# Reproducible: a plain `docker buildx build --no-cache --platform <one> --output type=oci,...` with
# no build argument gives the same manifest digest every time. Every base image is pinned by digest;
# every download is pinned by sha256 and fetched once, in parallel, with retries (fetch stage);
# every .deb comes from one dated snapshot by exact pool URL and installs offline; every file the
# image adds carries SOURCE_DATE_EPOCH or an older upstream time. The Maven sets are defined only by
# target.sha256 and original.sha256.

ARG SOURCE_DATE_EPOCH=1796256000

# ---- fetch: every pinned download for the target architecture, on the build platform
FROM --platform=$BUILDPLATFORM buildpack-deps:noble@sha256:170ecb1a2d2bfa99b2923a66d78218a26cfefd0e855a5dbb1829b59105f00ecd AS fetch
ARG SOURCE_DATE_EPOCH
ARG TARGETARCH
ARG BUILDARCH
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN --mount=type=bind,target=/ctx \
    bash /ctx/fetch.sh "${TARGETARCH}" "${BUILDARCH}" /fetch
USER 65534:65534

# ---- m2: the two offline Maven local repositories with their metadata
FROM --platform=$BUILDPLATFORM buildpack-deps:noble@sha256:170ecb1a2d2bfa99b2923a66d78218a26cfefd0e855a5dbb1829b59105f00ecd AS m2
ARG SOURCE_DATE_EPOCH
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN --mount=type=bind,target=/ctx \
    --mount=type=bind,from=fetch,source=/fetch/m2,target=/mnt/m2 \
    bash /ctx/build-m2.sh /mnt/m2 /ctx /m2
USER 65534:65534

# ---- statea: State A's two wars, built offline from the original set on the build platform
FROM --platform=$BUILDPLATFORM buildpack-deps:noble@sha256:170ecb1a2d2bfa99b2923a66d78218a26cfefd0e855a5dbb1829b59105f00ecd AS statea
ARG SOURCE_DATE_EPOCH
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN --mount=type=bind,target=/ctx \
    --mount=type=bind,from=fetch,source=/fetch/files,target=/mnt/files \
    --mount=type=bind,from=m2,source=/m2/original,target=/mnt/m2 \
    bash /ctx/build-state-a.sh /mnt/files /mnt/m2 /ctx /out
USER 65534:65534

# ---- faketime: libfaketime without FAKE_PTHREAD (the stock build spins a JVM), for the target
FROM buildpack-deps:noble@sha256:170ecb1a2d2bfa99b2923a66d78218a26cfefd0e855a5dbb1829b59105f00ecd AS faketime
ARG SOURCE_DATE_EPOCH
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
WORKDIR /src/libfaketime-0.9.10/src
RUN --mount=type=bind,from=fetch,source=/fetch/files/libfaketime.tar.gz,target=/mnt/libfaketime.tar.gz \
    tar -xzf /mnt/libfaketime.tar.gz -C /src --no-same-owner \
 && sed -i 's/ -DFAKE_PTHREAD//' Makefile && ! grep -q -- '-DFAKE_PTHREAD' Makefile \
 && make FAKETIME_COMPILE_CFLAGS=-Wno-error libfaketime.so.1 \
 && install -D -m 0644 libfaketime.so.1 /out/libfaketime-nopthread.so.1
USER 65534:65534

# ---- assemble: everything the runtime adds above its operating system, owned and dated
FROM --platform=$BUILDPLATFORM buildpack-deps:noble@sha256:170ecb1a2d2bfa99b2923a66d78218a26cfefd0e855a5dbb1829b59105f00ecd AS assemble
ARG SOURCE_DATE_EPOCH
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN --mount=type=bind,target=/ctx \
    --mount=type=bind,from=fetch,source=/fetch/files,target=/mnt/files \
    --mount=type=bind,from=m2,source=/m2,target=/mnt/m2 \
    --mount=type=bind,from=statea,source=/out,target=/mnt/wars \
    --mount=type=bind,from=faketime,source=/out,target=/mnt/faketime \
    bash /ctx/assemble.sh /mnt/files /mnt/m2 /mnt/wars /mnt/faketime /ctx /rootfs
USER 65534:65534

# ---- runtime
FROM ubuntu:24.04@sha256:fe81560990fae86dc4743202b2cb4d3df98d0bcf949173cecef15ce1127ef852 AS runtime
ARG SOURCE_DATE_EPOCH
LABEL org.opencontainers.image.title="folding-stats migration: agent environment" \
      org.opencontainers.image.source="https://github.com/zodac-personal/folding-stats" \
      org.opencontainers.image.revision="03b2650225ee8926b62ecffc4b01bed305c0bf5f" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.base.name="docker.io/library/ubuntu:24.04" \
      org.opencontainers.image.base.digest="sha256:fe81560990fae86dc4743202b2cb4d3df98d0bcf949173cecef15ce1127ef852"
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 TZ=UTC
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN --mount=type=bind,source=install-os.sh,target=/mnt/install-os.sh \
    --mount=type=bind,source=debs.lock,target=/mnt/debs.lock \
    --mount=type=bind,from=fetch,source=/fetch/debs,target=/mnt/debs \
    bash /mnt/install-os.sh /mnt/debs /mnt/debs.lock
RUN --mount=type=bind,from=assemble,source=/rootfs/tools,target=/mnt/rootfs \
    cp -a /mnt/rootfs/. / \
 && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
      -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
COPY --link --from=assemble /rootfs/m2/ /
RUN --mount=type=bind,from=assemble,source=/rootfs/app,target=/mnt/rootfs \
    cp -a /mnt/rootfs/. / \
 && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
      -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
USER 1000:1000
ENV JAVA_HOME=/opt/jdk-17 \
    PATH=/opt/jdk-17/bin:/opt/maven/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
WORKDIR /app
CMD ["sleep", "infinity"]
