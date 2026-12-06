# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e
#
# The grader recipe for the yyjson C-to-Rust migration.
#
# S0014 (two-stage judge format, trinity.judge-stages/v3). Harbor builds this recipe locally and
# publishes nothing: task.toml declares no [verifier.environment].docker_image, so no registry
# holds the grader bytes and the retired ccdac7ed verifier index is gone. The last FROM below
# equals the `runtime` tests/judge/stages.json pins, byte for byte, which is what binds stage 3's
# container to a public index while the grader stays private (ADR 0248).
#
# S0008 and S0013 (base half). Every stage starts FROM the published environment image, as an OCI
# index digest, and no ARG chooses a base. So every step this recipe shares with
# environment/Dockerfile -- Debian trixie, the pinned Rust 1.99.1 at /opt/rust, gcc, cmake, make,
# binutils, pkgconf, perl and Debian's python3 3.13.5 -- is inherited rather than repeated, and
# the toolchain stage that used to unpack Rust from static.rust-lang.org is gone with it. What is
# left are verifier-only steps: the patched Cargo, the State A freeze, Reward Kit, and the graders.
#
# Four stages. `observer` builds the one Cargo the image ships from the released source of the
# Cargo the base already carries. `freeze` builds State A with a real C compiler and records
# everything a submission is later compared against: its two install trees, its symbol table, its
# header digest, its consumer routes and ~150 MB of behavioural and differential record text,
# which it leaves xz-compressed. `tree` lays out /tests, the sealed declarations Reward Kit reads.
# `runtime` carries those frozen records, both corpora, the
# pre-compiled harness objects, the stage-3 corpus and its case-group map, the recorder, the
# graded pipeline and the stager under /opt/verifier. Keep the request inputs out of Reward Kit's
# discovery root. Stage 3's combine program runs separately, on the index above, against the
# bundle's own read-only tests/.
#
# Two clean builds of this recipe write the same image. Every file a step adds is dated
# SOURCE_DATE_EPOCH (the environment image's own). The last stage takes files from the other
# stages and from this directory through bind mounts, and its one COPY makes /tests, a new
# top-level directory, so that layer carries only the modes and dates the tree stage gave it.
ARG SOURCE_DATE_EPOCH=1788891432

FROM public.ecr.aws/d4u1d3p6/chiron@sha256:5b43703c750097eeaa991242979942bc630d5401a840f41e5d4af79477fca647 AS observer
# The one Cargo the image ships. Cargo 1.99.1 at its released commit 5f94df47, the same commit the
# base image's own cargo reports, built with its own lock and checksums and the static features of
# the released binary, plus one mechanical change (verifier/cargo-observer.patch): at each rustc
# dispatch it hands the recorder the manifest of the package it compiles, outside the command line
# Cargo prints, and only when the program it runs is the recorder. Resolver, scheduler, rustc
# arguments, output and status are stock.
USER 0:0
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
# S0008: gcc, libc6-dev, make, ca-certificates, perl and /opt/rust are inherited. `patch` is the
# only verifier-only tool this stage adds, pinned at the same dated snapshot the last stage uses.
RUN printf 'Types: deb\nURIs: http://snapshot.debian.org/archive/debian/20261201T000000Z\nSuites: trixie trixie-updates\nComponents: main\nCheck-Valid-Until: no\nSigned-By: /usr/share/keyrings/debian-archive-keyring.gpg\n\nTypes: deb\nURIs: http://snapshot.debian.org/archive/debian-security/20261201T000000Z\nSuites: trixie-security\nComponents: main\nCheck-Valid-Until: no\nSigned-By: /usr/share/keyrings/debian-archive-keyring.gpg\n' > /etc/apt/sources.list.d/debian.sources
RUN apt-get -o Acquire::Retries=3 update \
    && apt-get install -y --no-install-recommends \
        patch=2.8-2+deb13u1 \
    && rm -rf /var/lib/apt/lists/*
ADD --checksum=sha256:49a8bcfa0e88d97737c0bec19b8b6c1abfbfb551d5cb43ad8b592d9f601bee1c https://github.com/rust-lang/cargo/archive/5f94df4789f005f9a352888e8355ffc645b7ed0e.tar.gz /src/cargo.tar.gz
COPY verifier/cargo-observer.patch /src/cargo-observer.patch
# S0004: the archive carries its upstream owners and modes, and neither decides anything here, so
# extraction drops both rather than replaying them into the build.
# S0008: the inherited image sets CARGO_NET_OFFLINE=true for the agent it was built for. This stage
# is the one step that must reach the index, so it overrides that inherited value for the fetch
# alone. The `--offline` build that follows still resolves nothing beyond what the fetch locked, and
# the last stage keeps the inherited CARGO_NET_OFFLINE=true the grader runs under.
WORKDIR /src/cargo
RUN export SOURCE_DATE_EPOCH=1788891432 CARGO_HOME=/src/cargo-home PATH="/opt/rust/bin:$PATH" \
    CARGO_NET_OFFLINE=false \
    && tar -xzf /src/cargo.tar.gz -C /src/cargo --strip-components=1 \
        --no-same-owner --no-same-permissions \
    && patch -p1 --forward --fuzz=0 --no-backup-if-mismatch < /src/cargo-observer.patch \
    && printf '5f94df4789f005f9a352888e8355ffc645b7ed0e\n5f94df478\n2026-08-27\n' > git-commit-info \
    && cargo fetch --locked \
    && CFG_RELEASE=1.99.1 CFG_RELEASE_CHANNEL=stable \
        cargo build --release --locked --offline --features all-static --bin cargo -j 16 \
    && install -D -m 0755 target/release/cargo /out/cargo \
    && touch -d "@${SOURCE_DATE_EPOCH}" /out/cargo \
    && rm -rf /src/cargo /src/cargo-home
USER 1000:1000

FROM public.ecr.aws/d4u1d3p6/chiron@sha256:5b43703c750097eeaa991242979942bc630d5401a840f41e5d4af79477fca647 AS freeze
USER 0:0
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
# S0008: binutils, cmake, gcc, libc6-dev, make, pkgconf and python3 are inherited. `xz-utils` is
# the only verifier-only tool this stage adds; verifier/freeze.sh compresses its records with it.
# S0009: tests/ carries no private copy of State A. This stage takes State A's sources from the
# inherited image's own /opt/state-a archive, checked against its recorded digest, and the last
# stage drops that directory.
RUN printf 'Types: deb\nURIs: http://snapshot.debian.org/archive/debian/20261201T000000Z\nSuites: trixie trixie-updates\nComponents: main\nCheck-Valid-Until: no\nSigned-By: /usr/share/keyrings/debian-archive-keyring.gpg\n\nTypes: deb\nURIs: http://snapshot.debian.org/archive/debian-security/20261201T000000Z\nSuites: trixie-security\nComponents: main\nCheck-Valid-Until: no\nSigned-By: /usr/share/keyrings/debian-archive-keyring.gpg\n' > /etc/apt/sources.list.d/debian.sources
RUN apt-get -o Acquire::Retries=3 update \
    && apt-get install -y --no-install-recommends \
        xz-utils=5.8.1-1+deb13u2 \
    && rm -rf /var/lib/apt/lists/*
COPY verifier /ctx
WORKDIR /opt/state-a
RUN sha256sum --check --strict original.sha256 \
    && mkdir -p /ctx/statea \
    && tar -xzf original.tar.gz -C /ctx/statea --no-same-owner --no-same-permissions \
        CMakeLists.txt cmake/XcodeProperty.cmake src/yyjson.c src/yyjson.h yyjson.pc.in
WORKDIR /workspace/repo
RUN bash /ctx/freeze.sh /ctx
ARG SOURCE_DATE_EPOCH
RUN find /opt/verifier -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
USER 1000:1000

FROM public.ecr.aws/d4u1d3p6/chiron@sha256:5b43703c750097eeaa991242979942bc630d5401a840f41e5d4af79477fca647 AS tree
# /tests as Reward Kit reads it: root-owned, directories 0755, files with the mode bits git records
# (0644, or 0755 for test.sh) whatever umask the checkout used, every entry dated SOURCE_DATE_EPOCH.
USER 0:0
ARG SOURCE_DATE_EPOCH
COPY test.sh reward.toml test_output.py judge.toml cheat-checks.json /tests/
COPY .veto/veto.toml /tests/.veto/
COPY .gate/judge.toml .gate/zero.toml /tests/.gate/
RUN chmod -R u=rwX,go=rX /tests \
    && find /tests -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
USER 1000:1000

FROM public.ecr.aws/d4u1d3p6/chiron@sha256:5b43703c750097eeaa991242979942bc630d5401a840f41e5d4af79477fca647 AS runtime
LABEL org.opencontainers.image.title="yyjson C-to-Rust migration grader" \
      org.opencontainers.image.source="https://github.com/ibireme/yyjson" \
      org.opencontainers.image.revision="6447536015f3d600f3d65323b10976103b337ca7" \
      org.opencontainers.image.version="0.13.0" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.base.name="public.ecr.aws/d4u1d3p6/chiron" \
      org.opencontainers.image.base.digest="sha256:5b43703c750097eeaa991242979942bc630d5401a840f41e5d4af79477fca647"
USER 0:0
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG SOURCE_DATE_EPOCH
# S0008: binutils, ca-certificates, cmake, file, gcc, libc6-dev, make, pkgconf and python3 are
# inherited from the environment image. The verifier-only additions are `xz-utils`, which the
# pipeline needs to read the frozen records, `python3-venv`, which carries the ensurepip the
# base image's Debian python3 does not, and `valgrind` with the `libc6-dbg` it hard-depends on,
# which the stager runs the C-driven corpus under to observe memory faults the compiled criteria
# cannot see. All are pinned at the same dated snapshot the other two stages read.
# Valgrind is a reporter only: its findings reach the judge as FACTS in the stage-1 packet and
# never enter a compiled verdict, the veto or a gate.
RUN printf 'Types: deb\nURIs: http://snapshot.debian.org/archive/debian/20261201T000000Z\nSuites: trixie trixie-updates\nComponents: main\nCheck-Valid-Until: no\nSigned-By: /usr/share/keyrings/debian-archive-keyring.gpg\n\nTypes: deb\nURIs: http://snapshot.debian.org/archive/debian-security/20261201T000000Z\nSuites: trixie-security\nComponents: main\nCheck-Valid-Until: no\nSigned-By: /usr/share/keyrings/debian-archive-keyring.gpg\n' > /etc/apt/sources.list.d/debian.sources \
    && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts \
        -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
        -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
RUN apt-get -o Acquire::Retries=3 update \
    && apt-get install -y --no-install-recommends \
        libc6-dbg=2.41-12+deb13u5 \
        python3-venv=3.13.5-1 \
        valgrind=1:3.24.0-3 \
        xz-utils=5.8.1-1+deb13u2 \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /var/cache/ldconfig/aux-cache /var/log/alternatives.log \
        /var/log/apt/history.log /var/log/apt/term.log /var/log/dpkg.log \
    && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts \
        -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
        -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
# The venv is built with the image's own Debian python3, which is the Python every grader under
# tests/ then runs on, so the interpreter that scores is the interpreter the recipe pinned
# (phase-build item 2a.1, VERIFY_RUNTIME_MISMATCH). The install stays hash-locked and wheel-only.
RUN --mount=type=bind,source=verifier/rewardkit.lock,target=/mnt/rewardkit.lock \
    export PYTHONDONTWRITEBYTECODE=1 \
    && python3 -m venv /opt/rewardkit \
    && find /opt/rewardkit -type f -path '*/__pycache__/*.pyc' -delete \
    && /opt/rewardkit/bin/pip install --no-cache-dir --no-compile --disable-pip-version-check \
        --require-hashes --only-binary=:all: --index-url https://pypi.org/simple \
        -r /mnt/rewardkit.lock \
    && ln -s /opt/rewardkit/bin/rewardkit /usr/local/bin/rewardkit \
    && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts \
        -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
        -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
# S0014: the stage-1 request writer, the sealed packet it copies its pins and prompt from, and the
# known controls it attaches to each judged item. They live under /opt/verifier and not under
# /tests because Reward Kit imports every Python file at the tests root and reads every judge TOML
# beside them, and because the veto block grades the compiled criteria in a copy of /tests.
# S0002: the routed zero, and the closed set of codes one may carry. Reward Kit scores
# /opt/verifier/zero-route, never /tests, when tests/test.sh is itself the producer of a zero.
COPY --from=tree /tests /tests
RUN --mount=type=bind,from=observer,source=/out/cargo,target=/mnt/cargo \
    --mount=type=bind,from=freeze,source=/opt/verifier,target=/mnt/frozen \
    --mount=type=bind,target=/mnt/context \
    cp -a /mnt/cargo /opt/rust/bin/cargo \
    && cp -a /mnt/frozen /opt/verifier \
    && cp /mnt/context/verifier/stage_note.py /mnt/context/verifier/facts.py \
        /mnt/context/verifier/memcheck.py /mnt/context/verifier/stage3-groups.json \
        /mnt/context/verifier/request.py /mnt/context/verifier/controls.json \
        /mnt/context/verifier/zero-codes.json /opt/verifier/ \
    && mkdir -p /opt/verifier/judge /opt/verifier/zero-route /opt/verifier/stage1-route \
    && cp /mnt/context/judge/stages.json /mnt/context/judge/prompt.md /opt/verifier/judge/ \
    && cp -R /mnt/context/verifier/zero-route/. /opt/verifier/zero-route/ \
    && cp -R /mnt/context/verifier/stage1-route/. /opt/verifier/stage1-route/ \
    && find /opt/verifier -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} + \
    && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts \
        -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
        -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
# The compiler proper leaves every hierarchy the graded build is allowed to execute from.
# A PATH shim can only mediate a name, and two routes go around a name: a driver spelling
# the shim did not enumerate, and cc1 called by its own absolute path. Moving cc1 and lto1
# into /opt/gcc-private, which sandbox.py never grants, closes both at once: a driver
# stripped of cc1 still links, which is all the recorder needs when it passes a link
# through, and it can no longer turn C into assembly by any spelling or any path. The
# directory stays world-readable on purpose. Landlock does the denying, per process, so
# the verifier's own later stages reach the same compiler through `-B` as uid 1000 while
# the graded build cannot reach it at all.
RUN libexec="$(dirname "$(gcc -print-prog-name=cc1)")" \
    && test -x "$libexec/cc1" \
    && mkdir -p /opt/gcc-private \
    && mv "$libexec/cc1" /opt/gcc-private/cc1 \
    && if [ -x "$libexec/lto1" ]; then mv "$libexec/lto1" /opt/gcc-private/lto1; fi \
    && test ! -e "$libexec/cc1" \
    && test -x /opt/gcc-private/cc1 \
    && test -x "$libexec/collect2" \
    && chmod 0755 /opt/gcc-private \
    && printf '%s\n' "$libexec" > /opt/gcc-private/origin.txt \
    && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts \
        -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
        -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
# cargo and rustc sit on the canonical system PATH, so the pipeline finds the real tools in
# the same place whether or not the submission's build has the recorder in front of them.
#
# The environment image already owns uid 1000, as `agent` with /home/agent, so this renames that
# account instead of creating a second one; the numeric owner is what test.sh drops to.
#
# Harbor's separate verifier re-materializes /workspace/repo from the collected submission, and
# its uploader skips an artifact whose host-side directory is missing rather than emptying the
# target. The environment image ships /workspace/repo populated with State A, so the grader
# empties it here: otherwise a submission that deleted State A files would have them reappear
# from the inherited image and be graded as if the agent had left them. /opt/state-a and
# /opt/no-c-compiler go with it, because nothing under tests/ reads either and the freeze stage took
# State A from this context.
RUN ln -s /opt/rust/bin/cargo /usr/local/bin/cargo \
    && ln -s /opt/rust/bin/rustc /usr/local/bin/rustc \
    && chmod 0755 /tests/test.sh \
    && groupmod --new-name verifier agent \
    && usermod --login verifier --home /home/verifier --move-home --shell /bin/bash agent \
    && rm -rf /opt/state-a /opt/no-c-compiler /workspace/repo /workspace/.cargo \
    && mkdir -p /logs/verifier /workspace/repo \
    && chown -R 1000:1000 /logs /workspace \
    && test -z "$(ls -A /workspace/repo)" \
    && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts \
        -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
        -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
# S0004: the grader needs no set-user-id or set-group-id program of its own. test.sh drops to uid
# 1000 with setpriv, which needs no such bit, and every path the graded build may execute is
# mediated by Landlock rather than by a privileged helper. Clearing both bits in the last stage
# covers whatever the inherited layers and the package installs above left behind.
RUN find / -xdev -perm /6000 -type f -exec chmod ug-s {} + \
    && test -z "$(find / -xdev -perm /6000 -type f -print -quit)" \
    && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts \
        -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
        -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
# The image's environment. test.sh passes uid 1000 its toolchain part by name under `env -i`,
# with HOME, VERIFIER_LOG_DIR and PYTHONNOUSERSITE fixed there. CARGO_HOME is left as the
# environment image set it: it is not among the names test.sh passes through, and the pipeline
# sets its own per run (verifier/stages.py), so nothing graded reads the inherited value.
ENV HOME="/home/verifier" \
    PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
    VERIFIER_ROOT="/opt/verifier" \
    VERIFIER_SCRATCH="/tmp/verifier-run" \
    VERIFIER_LOG_DIR="/logs/verifier" \
    CARGO_NET_OFFLINE="true" \
    LC_ALL="C" \
    LANG="C" \
    TZ="UTC" \
    SOURCE_DATE_EPOCH="1788891432"
WORKDIR /tests
# S0013: Harbor explicitly runs the verifier as root in task.toml, independent of this default,
# and the owner kept it that way because the probes showed a non-root verifier cannot keep the
# ptrace loader observer and the compile recorder out of the graded build's reach. test.sh
# normalises the owner and mode of every path under /workspace/repo before it grades anything: a
# real agent's editor writes new files through NamedTemporaryFile at mode 0600, Harbor's separate
# verifier copies the tree in with `docker compose cp` preserving the numeric owner and mode, and
# uid 1000 then cannot read them, which failed every compiled item on a correct port. It then
# takes /logs/verifier for root and runs the graded pipeline, the sweep and the staging as uid
# 1000 under `env -i`. Only the compiled scoring and the request capture remain trusted root
# steps. S0014: the verifier invokes no judge and holds no provider route.
USER 1000:1000
CMD ["/bin/bash", "/tests/test.sh"]
