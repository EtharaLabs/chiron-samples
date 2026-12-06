# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e
# Verifier image, built from the published task image. Two clean builds write the same image: every
# file a step adds is dated SOURCE_DATE_EPOCH. The final stage takes files from the other stages
# through bind mounts, and its one COPY makes /tests, a new top-level directory, so that layer
# carries only the modes, owners and dates the tree stage gave it.
ARG SOURCE_DATE_EPOCH=1796256000
FROM public.ecr.aws/d4u1d3p6/chiron@sha256:3f43f21c74a958cb2cc09f8c56aa5a5a9892540b7efb17d0bfa148559847d7d3 AS verifier-tools
USER 0:0
ARG TARGETARCH
ARG SOURCE_DATE_EPOCH
SHELL ["/bin/bash", "-euo", "pipefail", "-c"]
RUN --mount=type=bind,source=apt-closure/verifier-tools-${TARGETARCH}.sha256,target=/tmp/apt-closure.sha256 \
    mkdir /tmp/apt-debs \
 && /opt/python/bin/python3.11 -B -c 'from pathlib import Path; import urllib.request; files=[line.split()[1] for line in Path("/tmp/apt-closure.sha256").read_text().splitlines()]; [urllib.request.urlretrieve("https://launchpad.net/ubuntu/+archive/primary/+files/" + name, "/tmp/apt-debs/" + name) for name in files]' \
 && sed 's#  #  /tmp/apt-debs/#' /tmp/apt-closure.sha256 | sha256sum -c - \
 && apt-get -o Dir::Etc::sourcelist=/dev/null -o Dir::Etc::sourceparts=/dev/null install -y --no-install-recommends /tmp/apt-debs/*.deb \
 && rm -rf /tmp/apt-debs /var/lib/apt/lists/* /var/log/dpkg.log /var/log/alternatives.log /var/log/apt/history.log /var/log/apt/term.log /var/log/apt/eipp.log.xz /var/cache/ldconfig/aux-cache
RUN --mount=type=bind,source=grader/broker.c,target=/tmp/broker.c \
    gcc -O2 -Wall -Wextra -Werror /tmp/broker.c -o /tmp/isolation-broker -lcap -lseccomp \
 && touch -d "@${SOURCE_DATE_EPOCH}" /tmp/isolation-broker
USER 24501:24501
FROM public.ecr.aws/d4u1d3p6/chiron@sha256:3f43f21c74a958cb2cc09f8c56aa5a5a9892540b7efb17d0bfa148559847d7d3 AS verifier-dependencies
USER 0:0
ARG TARGETARCH
ARG SOURCE_DATE_EPOCH
SHELL ["/bin/bash", "-euo", "pipefail", "-c"]
RUN --mount=type=bind,source=grader/locks/rewardkit.txt,target=/tmp/rewardkit.txt \
    case "$TARGETARCH" in \
      amd64) arch=x86_64; sha=ce4f6d0a6cfdb3bed6e44c2f9affd85943c76a42e25ad3a259002f31d6fb8a20;; \
      arm64) arch=aarch64; sha=bb4b6392670c5d3f93876996fcaa19858a4a413a0c7720144c18b0d6f1f0db2d;; \
      *) exit 2;; esac \
 && /opt/python/bin/python3.11 -B -c 'import sys,urllib.request; urllib.request.urlretrieve(sys.argv[1], "/tmp/grader-python.tgz")' "https://github.com/astral-sh/python-build-standalone/releases/download/20261026/cpython-3.12.16%2B20261026-$arch-unknown-linux-gnu-install_only_stripped.tar.gz" \
 && echo "$sha  /tmp/grader-python.tgz" | sha256sum -c - \
 && mkdir -p /opt/grader-python \
 && /opt/python/bin/python3.11 -B -c 'import tarfile; t=tarfile.open("/tmp/grader-python.tgz"); t.extractall("/opt/grader-python", filter="data")' \
 && rm -rf /opt/grader-python/python/lib/python3.12/site-packages/pip* /opt/grader-python/python/lib/python3.12/site-packages/setuptools* /opt/grader-python/python/lib/python3.12/ensurepip/_bundled \
 && uv venv --no-config --python /opt/grader-python/python/bin/python3.12 /opt/rewardkit \
 && uv pip install --no-config --default-index https://pypi.org/simple --python /opt/rewardkit/bin/python --require-hashes --no-build -r /tmp/rewardkit.txt \
 && rm /tmp/grader-python.tgz \
 && find /opt/grader-python /opt/rewardkit -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
USER 24501:24501
# The grading files, root-owned and readable by the verifier group only; test.sh alone is executable.
FROM public.ecr.aws/d4u1d3p6/chiron@sha256:3f43f21c74a958cb2cc09f8c56aa5a5a9892540b7efb17d0bfa148559847d7d3 AS tree
USER 0:0
ARG SOURCE_DATE_EPOCH
SHELL ["/bin/bash", "-euo", "pipefail", "-c"]
# test.sh enters by COPY, so the recipe itself shows the grader landing at /tests/test.sh.
COPY test.sh /tests/test.sh
RUN --mount=type=bind,target=/mnt/context \
    install -d -o 0 -g 24501 -m 0750 /tests \
 && chmod 0750 /tests \
 && install -d -m 0755 /tests/.gate /tests/.veto /tests/.grader /tests/judge \
 && cp -R /mnt/context/grader /tests/grader \
 && rm -rf /tests/grader/locks \
 && cp /mnt/context/test_output.py /mnt/context/reward.toml /mnt/context/cheat-checks.json /mnt/context/judge.toml /tests/ \
 && cp /mnt/context/.gate/zero.toml /mnt/context/.gate/judge.toml /tests/.gate/ \
 && cp /mnt/context/.veto/veto.toml /tests/.veto/ \
 && cp -R /mnt/context/.grader/. /tests/.grader/ \
 && cp -R /mnt/context/judge/. /tests/judge/ \
 && find /tests/grader -type d -exec chmod 0750 {} + \
 && find /tests -type f -exec chmod 0640 {} + \
 && chmod 0750 /tests/test.sh \
 && chown -R 0:24501 /tests \
 && ! find /tests \( -name .git -o -name packed-refs \) -print -quit | grep -q . \
 && find /tests -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
USER 24501:24501
FROM public.ecr.aws/d4u1d3p6/chiron@sha256:3f43f21c74a958cb2cc09f8c56aa5a5a9892540b7efb17d0bfa148559847d7d3
USER 0:0
ARG TARGETARCH
ARG SOURCE_DATE_EPOCH
SHELL ["/bin/bash", "-euo", "pipefail", "-c"]
RUN --mount=type=bind,source=apt-closure/final-${TARGETARCH}.sha256,target=/mnt/apt-closure.sha256 \
    --mount=type=bind,from=verifier-dependencies,source=/opt,target=/mnt/dependencies \
    --mount=type=bind,from=verifier-tools,source=/tmp/isolation-broker,target=/mnt/isolation-broker \
    cp -a /mnt/dependencies/grader-python /opt/grader-python \
 && cp -a /mnt/dependencies/rewardkit /opt/rewardkit \
 && install -D -m 0755 /mnt/isolation-broker /usr/local/libexec/isolation-broker \
 && mkdir /tmp/apt-debs \
 && /opt/python/bin/python3.11 -B -c 'from pathlib import Path; import urllib.request; files=[line.split()[1] for line in Path("/mnt/apt-closure.sha256").read_text().splitlines()]; [urllib.request.urlretrieve("https://launchpad.net/ubuntu/+archive/primary/+files/" + name, "/tmp/apt-debs/" + name) for name in files]' \
 && sed 's#  #  /tmp/apt-debs/#' /mnt/apt-closure.sha256 | sha256sum -c - \
 && apt-get -o Dir::Etc::sourcelist=/dev/null -o Dir::Etc::sourceparts=/dev/null install -y --no-install-recommends /tmp/apt-debs/*.deb \
 && rm -rf /tmp/apt-debs /var/lib/apt/lists/* /var/log/dpkg.log /var/log/alternatives.log /var/log/apt/history.log /var/log/apt/term.log /var/log/apt/eipp.log.xz /var/cache/ldconfig/aux-cache \
 && groupadd -g 24501 verifier \
 && useradd -u 24501 -g 24501 -m -d /home/verifier -s /bin/bash verifier \
 && install -d -m 0700 -o 24501 -g 24501 /private \
 && install -d -m 0755 -o 24501 -g 24501 /handoff \
 && install -d -m 0750 -o 24501 -g 0 /logs/verifier \
 && install -d -m 0700 -o 24502 -g 24502 /app/capture \
 && cp -a /app/pydatalab /private/state-a \
 && chown -R 24501:24501 /private \
 && chown root:24501 /usr/local/libexec/isolation-broker \
 && chmod 0750 /usr/local/libexec/isolation-broker \
 && setcap cap_chown,cap_dac_override,cap_setuid,cap_setgid,cap_kill=ep /usr/local/libexec/isolation-broker \
 && ! find / -xdev \( -name .git -o -name packed-refs \) -print -quit | grep -q . \
 && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
      -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
COPY --from=tree /tests /tests
ENV HOME=/home/verifier PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
WORKDIR /home/verifier
USER 24501:24501
CMD ["sleep", "infinity"]
