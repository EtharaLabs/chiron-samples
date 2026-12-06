# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e
# A plain `docker buildx build` of this recipe repeats its per-platform manifest: the fixed epoch
# below pins the image's created time, and every step that writes files ends by setting the
# modification time of everything it wrote or changed to that epoch. Context files and downloads
# come in through a build stage that fixes their times and are copied across from there.
ARG SOURCE_DATE_EPOCH=1788891432

FROM --platform=$BUILDPLATFORM debian:trixie-slim@sha256:89c1ea91e897f0fe0a3731595330bc45b8bdef4047464a07116f891a94054b31 AS inputs
ARG SOURCE_DATE_EPOCH=1788891432
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
COPY snapshot.sources no-c-compiler.py original.tar.gz original.sha256 /in/
RUN install -D -m 0644 /in/snapshot.sources /tree/etc/apt/sources.list.d/debian.sources \
    && install -D -m 0755 /in/no-c-compiler.py /tree/opt/no-c-compiler/bin/no-c-compiler.py \
    && for tool in cc gcc c++ g++ cpp as; do \
         ln -s /opt/no-c-compiler/bin/no-c-compiler.py "/tree/opt/no-c-compiler/bin/$tool"; \
       done \
    && install -D -m 0644 /in/original.tar.gz /tree/opt/state-a/original.tar.gz \
    && install -D -m 0644 /in/original.sha256 /tree/opt/state-a/original.sha256 \
    && find /tree -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +

FROM --platform=$BUILDPLATFORM debian:trixie-slim@sha256:89c1ea91e897f0fe0a3731595330bc45b8bdef4047464a07116f891a94054b31 AS toolchain
ARG SOURCE_DATE_EPOCH=1788891432
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
COPY --from=inputs /tree/etc/apt/sources.list.d/debian.sources /etc/apt/sources.list.d/debian.sources
RUN apt-get -o Acquire::Retries=3 update \
    && apt-get install -y --no-install-recommends \
        xz-utils=5.8.1-1+deb13u2 \
    && rm -rf /var/lib/apt/lists/*
ADD --checksum=sha256:acdcdfe09ae1f103aa9a2b7f88903a9588bc2e99288af10e6fbf5514e2e49f25 https://static.rust-lang.org/dist/rustc-1.99.1-aarch64-unknown-linux-gnu.tar.xz /dist/
ADD --checksum=sha256:2ff05ff9c08a90861e7f6e4065b40a8b87463b4576186fd613871c3e37f2091f https://static.rust-lang.org/dist/rustc-1.99.1-x86_64-unknown-linux-gnu.tar.xz /dist/
ADD --checksum=sha256:5156832e0c1254e9b49a79edabdc6d4c35f32f8fc1cf3ca700f268ff96087ab0 https://static.rust-lang.org/dist/cargo-1.99.1-aarch64-unknown-linux-gnu.tar.xz /dist/
ADD --checksum=sha256:53f3521949404d595efb06a55c12c5658d4ed1c75566f33d3d514eaebe70bd8a https://static.rust-lang.org/dist/cargo-1.99.1-x86_64-unknown-linux-gnu.tar.xz /dist/
ADD --checksum=sha256:e25668477083d6a9ddb87b9beb9c00742225f38233ccb4bfba3afa7a07427f52 https://static.rust-lang.org/dist/rust-std-1.99.1-aarch64-unknown-linux-gnu.tar.xz /dist/
ADD --checksum=sha256:109b074225bf5b9ea3820890876bfdf4ed161adbfaf94b2b4b5984c85ee5d958 https://static.rust-lang.org/dist/rust-std-1.99.1-x86_64-unknown-linux-gnu.tar.xz /dist/
ARG TARGETARCH
RUN case "$TARGETARCH" in \
         amd64) triple=x86_64-unknown-linux-gnu ;; \
         arm64) triple=aarch64-unknown-linux-gnu ;; \
         *) echo "unsupported TARGETARCH: $TARGETARCH" >&2; exit 1 ;; \
       esac \
    && for component in rustc cargo rust-std; do \
         tar -xJf "/dist/$component-1.99.1-$triple.tar.xz" -C /dist; \
         "/dist/$component-1.99.1-$triple/install.sh" --prefix=/opt/rust --disable-ldconfig >/dev/null; \
       done \
    && rm -rf /dist \
    && find /opt/rust -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +

FROM --platform=$BUILDPLATFORM debian:trixie-slim@sha256:89c1ea91e897f0fe0a3731595330bc45b8bdef4047464a07116f891a94054b31 AS assembly
ARG SOURCE_DATE_EPOCH=1788891432
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
COPY --from=inputs /tree /tree
COPY --from=toolchain /opt/rust /tree/opt/rust
RUN find /tree -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +

FROM debian:trixie-slim@sha256:89c1ea91e897f0fe0a3731595330bc45b8bdef4047464a07116f891a94054b31 AS runtime
ARG SOURCE_DATE_EPOCH=1788891432
LABEL org.opencontainers.image.title="yyjson C-to-Rust migration workspace" \
      org.opencontainers.image.source="https://github.com/ibireme/yyjson" \
      org.opencontainers.image.revision="6447536015f3d600f3d65323b10976103b337ca7" \
      org.opencontainers.image.version="0.13.0" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.base.name="docker.io/library/debian:trixie-slim" \
      org.opencontainers.image.base.digest="sha256:89c1ea91e897f0fe0a3731595330bc45b8bdef4047464a07116f891a94054b31"
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
# The toolchain, the drivers and the State A archive are copied across in one step from the stage
# that fixed their times, /opt included. Every RUN below opens a marker, and closes by setting the modification time of
# everything newer than it to the epoch, so no layer records the clock of the build that wrote it. The package
# manager's logs and the loader's aux cache are removed and /etc/ld.so.cache is rebuilt without
# that cache. The package install runs without the epoch in its environment, so Debian's python3
# compiles its bytecode in the same timestamp form, from the packages' own fixed source times, as it
# always has.
# S0010: libc6-dev 2.41-12+deb13u5 is the fixed release of 14 published Debian 13 glibc
# advisories. apt, zlib1g, libzstd1, passwd and login.defs are no build dependencies: they arrive
# in the pinned base image and are named here only to move each to its fixed release
# (DSA-6607-1, DSA-6613-1, DSA-6657-1, DSA-6661-1). The remaining advisories of the other pins
# (binutils 2.44-3, cmake 3.31.6-2, git 1:2.47.3-0+deb13u1, glibc) have no fixed Debian 13 release.
RUN --mount=type=bind,from=inputs,source=/tree,target=/run/context \
    : > /tmp/.epoch-marker \
    && cp -a /run/context/etc/apt/sources.list.d/debian.sources /etc/apt/sources.list.d/debian.sources \
    && apt-get -o Acquire::Retries=3 update \
    && env -u SOURCE_DATE_EPOCH apt-get install -y --no-install-recommends \
        apt=3.0.4 \
        binutils=2.44-3 \
        ca-certificates=20250419+deb13u1 \
        cmake=3.31.6-2 \
        file=1:5.46-5 \
        gcc=4:14.2.0-1 \
        git=1:2.47.3-0+deb13u1 \
        libc6-dev=2.41-12+deb13u5 \
        libzstd1=1.5.7+dfsg-1+deb13u1 \
        login.defs=1:4.17.4-2+deb13u1 \
        make=4.4.1-2 \
        passwd=1:4.17.4-2+deb13u1 \
        pkgconf=1.8.1-4 \
        python3=3.13.5-1 \
        zlib1g=1:1.3.dfsg+really1.3.1-1+deb13u1 \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /var/log/alternatives.log /var/log/dpkg.log /var/log/apt/history.log \
        /var/log/apt/term.log /var/log/apt/eipp.log.xz /var/cache/ldconfig/aux-cache \
    && ldconfig -i \
    && rm -f /var/cache/ldconfig/aux-cache \
    && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /run \) -prune \
        -o -newer /tmp/.epoch-marker -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} + \
    && rm /tmp/.epoch-marker \
    && touch -h -d "@${SOURCE_DATE_EPOCH}" /tmp
COPY --from=assembly /tree/opt/ /opt/
# The starting repository's index is written from its commit, so it holds no inode, device, change
# time or size of the build that made it; git compares the content on first use and reports the
# tree clean.
RUN : > /tmp/.epoch-marker \
    && groupadd --gid 1000 agent \
    && useradd --uid 1000 --gid 1000 --create-home --shell /bin/bash agent \
    && printf "PATH=/opt/rust/bin:\$PATH\nexport PATH\n" > /etc/profile.d/10-rust.sh \
    && sed 's#  #  /opt/state-a/#' /opt/state-a/original.sha256 | sha256sum --check - \
    && mkdir -p /workspace/repo \
    && tar -xzf /opt/state-a/original.tar.gz -C /workspace/repo \
    && git -C /workspace/repo -c init.defaultBranch=main -c core.logAllRefUpdates=false init --template= -q . \
    && git -C /workspace/repo config --local core.logAllRefUpdates false \
    && git -C /workspace/repo -c user.name=yyjson -c user.email=yyjson@localhost add -A \
    && GIT_AUTHOR_DATE="2026-09-08T18:17:12Z" GIT_COMMITTER_DATE="2026-09-08T18:17:12Z" \
       git -C /workspace/repo -c user.name=yyjson-state-a -c user.email=yyjson-state-a@forge.invalid -c commit.gpgsign=false \
       commit -q -m "yyjson-0.13.0" \
    && rm /workspace/repo/.git/index \
    && git -C /workspace/repo read-tree HEAD \
    && chown -R 1000:1000 /workspace \
    && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /run \) -prune \
        -o -newer /tmp/.epoch-marker -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} + \
    && rm /tmp/.epoch-marker \
    && touch -h -d "@${SOURCE_DATE_EPOCH}" /tmp
ENV PATH="/opt/rust/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
    CARGO_HOME="/workspace/.cargo" \
    CARGO_NET_OFFLINE="true" \
    SOURCE_DATE_EPOCH="1788891432"
WORKDIR /workspace/repo
USER 1000:1000
CMD ["/bin/bash", "-l"]
