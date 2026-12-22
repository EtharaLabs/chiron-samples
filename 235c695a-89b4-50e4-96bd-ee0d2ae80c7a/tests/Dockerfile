# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e

# Verifier image. It starts from the published task image, so a submission builds here with the
# toolchain the agent had, and adds only what grading needs: the make program, the pinned Reward
# Kit, sudo, a root-owned copy of the original tree and the grading files.
# Two clean builds of this recipe write the same image: every file a step adds is dated
# SOURCE_DATE_EPOCH. The final stage copies /tests whole, a new top-level directory, with the
# modes and dates the grader-files stage gave it; a later step only opens /tests and its scripts
# to the verifier group.
ARG SOURCE_DATE_EPOCH=1796256000

# The grading files, laid out with their final modes and dates in a build stage. The final stage
# makes them root-owned.
FROM --platform=$BUILDPLATFORM public.ecr.aws/d4u1d3p6/chiron@sha256:10778b97d7933c4ff557677894102e60b0229c461f26fb8ae485701578c1bc10 AS grader-files
ARG SOURCE_DATE_EPOCH
COPY --chown=10001:10001 .grader/engine /out/opt/grader/engine
COPY --chown=10001:10001 .grader/expect /out/opt/grader/expect
COPY --chown=10001:10001 .grader/items.json /out/opt/grader/
COPY --chown=10001:10001 *.sh test_output.py reward.toml judge.toml /tests/
RUN find /out/opt/grader /tests -type d -exec chmod 0700 {} + \
 && find /out/opt/grader /tests -type f -exec chmod 0600 {} + \
 && chmod 0755 /out/opt/grader \
 && find /tests -maxdepth 1 -type f -name '*.sh' -exec chmod 0700 {} + \
 && find /out/opt/grader /tests -exec touch --no-dereference --date="@${SOURCE_DATE_EPOCH}" {} +

FROM public.ecr.aws/d4u1d3p6/chiron@sha256:10778b97d7933c4ff557677894102e60b0229c461f26fb8ae485701578c1bc10
ARG SOURCE_DATE_EPOCH
USER root
LABEL org.opencontainers.image.base.digest="sha256:10778b97d7933c4ff557677894102e60b0229c461f26fb8ae485701578c1bc10" \
      org.opencontainers.image.base.name="public.ecr.aws/d4u1d3p6/chiron" \
      org.opencontainers.image.licenses="ISC" \
      org.opencontainers.image.revision="8125af88d61c61dc47c23537abb32e87bd1206e8" \
      org.opencontainers.image.source="https://github.com/YosysHQ/yosys"
# The make program, reinstalled at its pinned version, and sudo, from the image's dated snapshot
# source. sudo is pinned to its 1.9 series, as the exact noble snapshot version was not checked.
RUN --mount=type=cache,id=apt-archives,target=/var/cache/apt/archives,sharing=locked \
    apt-get -o Acquire::Retries=20 -o APT::Sandbox::User=root update \
 && DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Retries=20 -o APT::Sandbox::User=root \
      install -y --no-install-recommends --reinstall make=4.3-4.1build2 \
 && DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Retries=20 -o APT::Sandbox::User=root \
      install -y --no-install-recommends "sudo=1.9.*" \
 && rm -rf /var/lib/apt/lists/* \
 && rm -f /var/log/dpkg.log /var/log/alternatives.log /var/log/apt/history.log /var/log/apt/term.log \
      /var/log/apt/eipp.log.xz /var/cache/ldconfig/aux-cache \
 && test -x /usr/bin/make \
 && test -x /usr/bin/sudo \
 && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /var/cache/apt/archives \
      -o -path /etc/hosts -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
      -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
# The Reward Kit venv gets no bytecode, so two builds of this recipe write the same bytes.
RUN --mount=type=bind,source=.grader/rewardkit.lock.txt,target=/mnt/rewardkit.lock.txt \
    python3 -m venv --without-pip /opt/rewardkit \
 && PYTHONDONTWRITEBYTECODE=1 python3 -m pip --python /opt/rewardkit/bin/python install --no-cache-dir \
      --no-compile --no-deps --only-binary=:all: --require-hashes -r /mnt/rewardkit.lock.txt \
 && PYTHONDONTWRITEBYTECODE=1 /opt/rewardkit/bin/rewardkit --help > /dev/null \
 && test -z "$(find /opt/rewardkit -name '*.pyc' -print -quit)" \
 && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt \
      -o -path /etc/hosts -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
      -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
# The sealed declarations, root-owned and readable by root alone; the next step opens only /tests
# and its scripts to the verifier group.
COPY --from=grader-files --chown=0:0 /tests /tests
# The original tree moves out of /app, so /app holds only what the trial delivers.
# Two accounts: grader (10002) is the uid the engine runs submitted code as; verifier (10003) is
# the account the image ends on, which may run only /tests/test.sh, as root, through sudo.
RUN --mount=type=bind,from=grader-files,source=/out,target=/mnt/files \
    groupadd --gid 10002 grader \
 && useradd --uid 10002 --gid 10002 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin grader \
 && groupadd --gid 10003 verifier \
 && useradd --uid 10003 --gid 10003 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin verifier \
 && printf '%s\n' \
      'Defaults:verifier env_keep += "OPENAI_API_KEY OPENAI_BASE_URL LITELLM_LOCAL_MODEL_COST_MAP"' \
      'verifier ALL=(root) NOPASSWD: /tests/test.sh' > /etc/sudoers.d/verifier \
 && chmod 0440 /etc/sudoers.d/verifier \
 && visudo -cf /etc/sudoers.d/verifier \
 && chgrp verifier /tests \
 && chmod 0750 /tests \
 && find /tests -maxdepth 1 -type f -name '*.sh' -exec chgrp verifier {} + -exec chmod 0750 {} + \
 && install -d -o 0 -g 0 -m 0755 /opt/grader /var/grader \
 && mv /app /opt/grader/statea \
 && install -d -o 0 -g 0 -m 0755 /app \
 && chown -R 0:0 /opt/grader/statea \
 && chmod -R u+rwX,go+rX,go-w /opt/grader/statea \
 && cp -a /mnt/files/opt/grader/. /opt/grader/ \
 && chown -R 0:0 /opt/grader \
 && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt \
      -o -path /etc/hosts -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
      -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
WORKDIR /opt/grader
# The image runs as verifier, which may run only /tests/test.sh, as root: the grader needs root
# to drop submitted code to the grader uid and to take /logs/verifier.
USER 10003:10003
CMD ["/bin/bash"]
