# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e
# Reproducible: a plain `docker buildx build --no-cache --platform <one> --output type=oci,...` with
# no build argument gives the same manifest digest every time. Every base image is pinned by digest
# and every download by sha256. Every file the image adds carries SOURCE_DATE_EPOCH or an older
# upstream time. The agent stage's one COPY makes /app, a new top-level directory, so its layer
# carries only the dates and owners the source stage gave the tree.

ARG SOURCE_DATE_EPOCH=1796256000

# The trust bundle used only to reach the dated package snapshot over HTTPS before the
# snapshot's own ca-certificates package is installed. It is bind-mounted, never copied.
FROM --platform=$BUILDPLATFORM alpine:3@sha256:be2656061b536c1883c4034790e21d0a09c5aaaf51968b89368a3c0371ea2c9a AS bootstrap-ca

# The project tree, exported the way the project's own source-vendor workflow exports it:
# git archive of the pinned commit and of each submodule at its pinned commit, no history.
FROM --platform=$BUILDPLATFORM ubuntu:24.04@sha256:fe81560990fae86dc4743202b2cb4d3df98d0bcf949173cecef15ce1127ef852 AS source
ARG SNAPSHOT=20261101T000000Z
ARG SOURCE_DATE_EPOCH
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN --mount=type=bind,from=bootstrap-ca,source=/etc/ssl/certs/ca-certificates.crt,target=/run/bootstrap-ca.crt \
    rm -f /etc/apt/sources.list.d/ubuntu.sources \
 && printf 'Types: deb\nURIs: https://snapshot.ubuntu.com/ubuntu/%s\nSuites: noble noble-updates noble-security\nComponents: main universe\nSigned-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg\n' "$SNAPSHOT" \
      > /etc/apt/sources.list.d/snapshot.sources \
 && apt-get -o Acquire::https::CaInfo=/run/bootstrap-ca.crt -o Acquire::Retries=20 update \
 && DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::https::CaInfo=/run/bootstrap-ca.crt -o Acquire::Retries=20 install -y --no-install-recommends \
      ca-certificates=20260816ubuntu0.24.04.1 \
      git=1:2.43.0-1ubuntu7.4 \
 && rm -rf /var/lib/apt/lists/*
RUN export_tree() { \
      local url="$1" rev="$2" dest="$3" work; \
      work="$(mktemp -d)"; \
      git -C "$work" init -q \
      && git -C "$work" fetch -q --depth 1 "$url" "$rev" \
      && test "$(git -C "$work" rev-parse FETCH_HEAD)" = "$rev" \
      && mkdir -p "$dest" \
      && git -C "$work" archive --format=tar "$rev" | tar -x -C "$dest" \
      && rm -rf "$work"; \
    } \
 && export_tree https://github.com/YosysHQ/yosys 8125af88d61c61dc47c23537abb32e87bd1206e8 /out/app \
 && export_tree https://github.com/YosysHQ/abc 5d51a5e420f5de493d07bf61109a977248c86ffb /out/app/abc \
 && export_tree https://github.com/jarro2783/cxxopts 4bf61f08697b110d9e3991864650a405b3dd515d /out/app/libs/cxxopts \
 && chown -R 10001:10001 /out/app \
 && find /out -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +

# Python wheels and the WASI SDK, each downloaded in this stage and checked against its pinned digest.
FROM --platform=$BUILDPLATFORM ubuntu:24.04@sha256:fe81560990fae86dc4743202b2cb4d3df98d0bcf949173cecef15ce1127ef852 AS downloads
ARG SNAPSHOT=20261101T000000Z
ARG SOURCE_DATE_EPOCH
ARG TARGETARCH
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN --mount=type=bind,from=bootstrap-ca,source=/etc/ssl/certs/ca-certificates.crt,target=/run/bootstrap-ca.crt \
    rm -f /etc/apt/sources.list.d/ubuntu.sources \
 && printf 'Types: deb\nURIs: https://snapshot.ubuntu.com/ubuntu/%s\nSuites: noble noble-updates noble-security\nComponents: main universe\nSigned-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg\n' "$SNAPSHOT" \
      > /etc/apt/sources.list.d/snapshot.sources \
 && apt-get -o Acquire::https::CaInfo=/run/bootstrap-ca.crt -o Acquire::Retries=20 update \
 && DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::https::CaInfo=/run/bootstrap-ca.crt -o Acquire::Retries=20 install -y --no-install-recommends \
      ca-certificates=20260816ubuntu0.24.04.1 \
      curl=8.5.0-2ubuntu10.16 \
 && rm -rf /var/lib/apt/lists/*
RUN --mount=type=bind,source=wheels.txt,target=/mnt/wheels.txt \
    mkdir -p /out/wheelhouse \
 && while read -r name sha url; do \
      curl -fsSL --retry 3 -o "/out/wheelhouse/$name" "$url" \
      && echo "$sha  /out/wheelhouse/$name" | sha256sum -c - || exit 1; \
    done < /mnt/wheels.txt
RUN case "$TARGETARCH" in \
      amd64) name=wasi-sdk-33.0-x86_64-linux; sha=0ba8b5bfaeb2adf3f29bab5841d76cf5318ab8e1642ea195f88baba1abd47bce ;; \
      arm64) name=wasi-sdk-33.0-arm64-linux; sha=4f98ee738c7abb45c81a94d1461fc53cc569d1cd01498951c8184d841a027844 ;; \
      *) echo "no WASI SDK for $TARGETARCH" >&2; exit 1 ;; \
    esac \
 && curl -fsSL --retry 3 -o /tmp/wasi-sdk.tar.gz "https://github.com/WebAssembly/wasi-sdk/releases/download/wasi-sdk-33/$name.tar.gz" \
 && echo "$sha  /tmp/wasi-sdk.tar.gz" | sha256sum -c - \
 && mkdir -p /out/wasi-sdk \
 && tar -xzf /tmp/wasi-sdk.tar.gz -C /out/wasi-sdk --strip-components=1 \
 && rm /tmp/wasi-sdk.tar.gz \
 && find /out -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +

FROM ubuntu:24.04@sha256:fe81560990fae86dc4743202b2cb4d3df98d0bcf949173cecef15ce1127ef852 AS agent
ARG SNAPSHOT=20261101T000000Z
ARG SOURCE_DATE_EPOCH
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
LABEL org.opencontainers.image.source="https://github.com/YosysHQ/yosys" \
      org.opencontainers.image.revision="8125af88d61c61dc47c23537abb32e87bd1206e8" \
      org.opencontainers.image.licenses="ISC" \
      org.opencontainers.image.base.name="docker.io/library/ubuntu:24.04" \
      org.opencontainers.image.base.digest="sha256:fe81560990fae86dc4743202b2cb4d3df98d0bcf949173cecef15ce1127ef852"
# Packages come from the dated snapshot. They are fetched in parallel into a build cache, each
# checked against the hash the snapshot's signed index gives it, then installed by apt. A fetch
# that still fails after its retries, minutes of growing delays, fails the build. Nothing of the
# cache stays in the image.
RUN --mount=type=bind,from=bootstrap-ca,source=/etc/ssl/certs/ca-certificates.crt,target=/run/bootstrap-ca.crt \
    --mount=type=cache,id=apt-archives,target=/var/cache/apt/archives,sharing=locked \
    --mount=type=bind,source=install-agent.sh,target=/mnt/install-agent.sh \
    bash -euo pipefail /mnt/install-agent.sh
# The make package stays installed for the packages that depend on it; its programs are removed.
RUN --mount=type=bind,from=downloads,source=/out,target=/mnt/downloads \
    rm -f /usr/bin/make /usr/bin/gmake /usr/bin/make-first-existing-target \
 && groupadd --gid 10001 agent \
 && useradd --uid 10001 --gid 10001 --create-home --home-dir /home/agent --shell /bin/bash agent \
 && cp -a /mnt/downloads/wheelhouse /opt/wheelhouse \
 && cp -a /mnt/downloads/wasi-sdk /opt/wasi-sdk \
 && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
      -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
# The tree to migrate, owned by the agent, as the source stage exported it. Copying /out/ keeps the
# app directory's own owner; copying /out/app would create /app owned by root.
COPY --from=source /out/ /
WORKDIR /app
USER 10001:10001
CMD ["/bin/bash"]
