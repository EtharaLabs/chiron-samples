# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e
# Grader image, built locally and never published. Every stage starts from the public environment
# image, which already carries JDK 17, Maven, the offline target set, libfaketime, PostgreSQL 16 and
# python3; the stages add only what grading needs and the private tests.
ARG SOURCE_DATE_EPOCH=1796256000

FROM public.ecr.aws/d4u1d3p6/chiron@sha256:33b1257b1c9437b84aa2f9779f581d688a58bc14c9e76851f6a772c08a704268 AS fetch
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG SOURCE_DATE_EPOCH
ARG TARGETARCH
USER 1000:1000
RUN --mount=type=bind,source=.build,target=/ctx \
    python3 /ctx/fetch.py /ctx/downloads.lock "${TARGETARCH}" /tmp/fetched \
 && find /tmp/fetched -exec touch --no-dereference --date="@${SOURCE_DATE_EPOCH}" {} +

FROM public.ecr.aws/d4u1d3p6/chiron@sha256:33b1257b1c9437b84aa2f9779f581d688a58bc14c9e76851f6a772c08a704268 AS probe
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG SOURCE_DATE_EPOCH
USER 1000:1000
# jar --date accepts 1980-01-01T00:00:02Z to 2099 only; an earlier epoch (a build that sets 0) is raised to that floor.
RUN --mount=type=bind,source=.verifier/probe,target=/ctx \
    mkdir -p /tmp/probe/classes \
 && /opt/jdk-17/bin/javac -source 17 -target 17 \
      --add-exports java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED \
      -d /tmp/probe/classes /ctx/Agent.java /ctx/Scan.java \
 && /opt/jdk-17/bin/jar --create --file /tmp/probe/probe.jar --manifest /ctx/MANIFEST.MF \
      --date "$(date -u -d "@$(( SOURCE_DATE_EPOCH < 315532802 ? 315532802 : SOURCE_DATE_EPOCH ))" +%Y-%m-%dT%H:%M:%SZ)" -C /tmp/probe/classes . \
 && rm -rf /tmp/probe/classes \
 && find /tmp/probe -exec touch --no-dereference --date="@${SOURCE_DATE_EPOCH}" {} +

FROM public.ecr.aws/d4u1d3p6/chiron@sha256:33b1257b1c9437b84aa2f9779f581d688a58bc14c9e76851f6a772c08a704268 AS rewardkit
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG SOURCE_DATE_EPOCH
ENV PYTHONDONTWRITEBYTECODE=1
USER 0:0
# The pip used here runs from its locked, hash-checked wheel (downloads.lock) and stays out of the
# grader venv.
RUN --mount=type=bind,from=fetch,source=/tmp/fetched,target=/fetched \
    --mount=type=bind,source=.build/rk.lock,target=/ctx/rk.lock \
    python3 -m venv --without-pip /opt/rewardkit \
 && /opt/rewardkit/bin/python /fetched/pip-26.3-py3-none-any.whl/pip \
      install --no-cache-dir --no-compile --disable-pip-version-check --retries 10 --timeout 60 \
      --require-hashes --only-binary=:all: --no-deps -r /ctx/rk.lock \
 && /opt/rewardkit/bin/rewardkit --help > /dev/null \
 && rm -rf /root/.cache \
 && find /opt/rewardkit -name __pycache__ -prune -exec rm -rf {} + \
 && find /opt/rewardkit -exec touch --no-dereference --date="@${SOURCE_DATE_EPOCH}" {} +
USER 1000:1000

FROM public.ecr.aws/d4u1d3p6/chiron@sha256:33b1257b1c9437b84aa2f9779f581d688a58bc14c9e76851f6a772c08a704268 AS tree
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG SOURCE_DATE_EPOCH
USER 0:0
COPY *.sh /tests/
# Private tests become grader-only (uid 2002): the submission uid 2000 can read none of them. Every
# *.sh stays executable for its owner 2002, the user the verifier runs as: a trial runner may rename
# test.sh or add scripts beside it.
RUN --mount=type=bind,target=/ctx \
    cp -R /ctx/. /tests/ \
 && rm -rf /tests/.build \
 && chown -R 2002:2002 /tests \
 && find /tests -type d -exec chmod 0700 {} + \
 && find /tests -type f -exec chmod 0600 {} + \
 && find /tests -maxdepth 1 -type f -name '*.sh' -exec chmod 0700 {} + \
 && find /tests -exec touch --no-dereference --date="@${SOURCE_DATE_EPOCH}" {} +
USER 2002:2002

FROM public.ecr.aws/d4u1d3p6/chiron@sha256:33b1257b1c9437b84aa2f9779f581d688a58bc14c9e76851f6a772c08a704268
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG SOURCE_DATE_EPOCH
ARG TARGETARCH
ENV PYTHONDONTWRITEBYTECODE=1
USER 0:0
COPY --from=tree /tests /tests
# The original stack, the original dependency set and State A leave the image; the grader sees only
# the handed-in tree at /app. The original init scripts stay for the database the grader seeds, and a
# grader-only copy of the handed-out files (checked against statea-tree.sha256) for diffs and the stub.
# Users: app 2000 runs the submission, grader 2002 runs the verifier. Three grader-only helpers carry
# one file capability each (v2 xattr, effective bit set): setuid/setgid to drop into uid 2000, chown
# to claim the log tree, and dac_override to read the handed-in tree.
RUN --mount=type=bind,from=fetch,source=/tmp/fetched,target=/mnt/fetched \
    --mount=type=bind,from=rewardkit,source=/opt/rewardkit,target=/mnt/rewardkit \
    --mount=type=bind,from=probe,source=/tmp/probe,target=/mnt/probe \
    dpkg -i /mnt/fetched/*_"${TARGETARCH}".deb \
 && [ "$(dpkg-query -W -f='${Version}' strace)" = 6.8-0ubuntu2 ] \
 && install -d -o root -g root -m 0755 /opt/grader /opt/grader/init /opt/grader-corpus /opt/grader-probe \
 && install -o root -g root -m 0644 /opt/original/init/*.sql /opt/grader/init/ \
 && install -o root -g root -m 0644 /mnt/fetched/*-sources.jar /opt/grader-corpus/ \
 && install -o root -g root -m 0644 /mnt/probe/probe.jar /opt/grader-probe/probe.jar \
 && cp -a /mnt/rewardkit /opt/rewardkit \
 && chown -R root:root /opt/rewardkit \
 && rm -rf /opt/wildfly-24 /opt/jdk-11 /opt/m2/original /opt/original /home/agent/.m2 \
 && sed 's|  |  /app/|' /tests/.data/statea-tree.sha256 | sha256sum --quiet --strict -c - \
 && install -d -m 0750 /opt/grader/statea \
 && cut -d' ' -f3- /tests/.data/statea-tree.sha256 \
      | tar -C /app --verbatim-files-from -T - -cf - \
      | tar -C /opt/grader/statea --no-same-owner --no-same-permissions -xf - \
 && find /app -mindepth 1 -delete \
 && groupadd -r -g 2000 app \
 && useradd -r -l -M -d /nonexistent -u 2000 -g 2000 -s /usr/sbin/nologin app \
 && groupadd -r -g 2002 grader \
 && useradd -r -l -M -d /nonexistent -u 2002 -g 2002 -s /usr/sbin/nologin grader \
 && install -d -o root -g grader -m 0750 /opt/grader/bin \
 && chown -R root:grader /opt/grader/statea \
 && find /opt/grader/statea -type d -exec chmod 0750 {} + \
 && find /opt/grader/statea -type f -exec chmod 0640 {} + \
 && install -o root -g grader -m 0750 /usr/bin/setpriv /opt/grader/bin/setpriv-app \
 && install -o root -g grader -m 0750 /usr/bin/tar /opt/grader/bin/tar-read \
 && install -o root -g grader -m 0750 /usr/bin/chown /opt/grader/bin/claim \
 && python3 -c 'import os, struct, sys; [os.setxattr(path, "security.capability", struct.pack("<5I", 0x02000001, int(bits, 0), 0, 0, 0)) for path, bits in zip(sys.argv[1::2], sys.argv[2::2])]' \
      /opt/grader/bin/setpriv-app 0xc0 /opt/grader/bin/tar-read 0x2 /opt/grader/bin/claim 0x1 \
 && printf '%s\n' '#!/bin/sh' \
      'exec /opt/grader/bin/setpriv-app --reuid=2000 --regid=2000 --clear-groups --inh-caps=-all --no-new-privs -- "$@"' \
      > /opt/grader/bin/as-app \
 && chown root:grader /opt/grader/bin/as-app \
 && chmod 0750 /opt/grader/bin/as-app \
 && install -d -o grader -g grader -m 0700 /var/lib/grader /var/lib/grader-pg /logs /logs/verifier \
 && install -d -o app -g app -m 0700 /grade \
 && chown 2002:2002 /tests && chmod 0700 /tests \
 && rm -rf /root/.cache /tmp/* /etc/*- /var/lib/dpkg/*-old /var/cache/debconf/*-old \
      /var/cache/ldconfig/aux-cache /var/cache/apt/*.bin /var/lib/apt/lists/* \
 && find /var/log -type f -delete \
 && find / -xdev -regex '/\(mnt\|dev\|sys\|proc\)' -prune -o -name __pycache__ -type d -prune \
      -exec rm -rf {} + \
 && find / -xdev -regex '/\(mnt\|dev\|sys\|proc\|etc/hosts\|etc/hostname\|etc/resolv\.conf\)' -prune \
      -o -newermt "@${SOURCE_DATE_EPOCH}" \
      -exec touch --no-dereference --date="@${SOURCE_DATE_EPOCH}" {} +
ENV PATH=/opt/rewardkit/bin:/usr/lib/postgresql/16/bin:/usr/bin:/bin
WORKDIR /
USER 2002:2002
CMD ["sleep", "infinity"]
