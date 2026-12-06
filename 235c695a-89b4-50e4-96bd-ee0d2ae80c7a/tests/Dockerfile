# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e

# Verifier image. It starts from the published task image, so a submission builds here with the
# toolchain the agent had, and adds only what grading needs: the make program, the pinned Reward
# Kit, a root-owned copy of the original tree and the grading files.
# Two clean builds of this recipe write the same image: every file a step adds is dated
# SOURCE_DATE_EPOCH. The final stage copies /tests whole, a new top-level directory, so its layer
# carries only the modes and dates the grader-files stage gave it.
ARG SOURCE_DATE_EPOCH=1796256000

# The grading files, laid out with their final modes and dates in a build stage. The final stage
# makes them root-owned.
FROM --platform=$BUILDPLATFORM public.ecr.aws/d4u1d3p6/chiron@sha256:29810257e9b4cd0ec947ed519450ce95c86dbaeabf142fe0146b504fe776e8bb AS grader-files
ARG SOURCE_DATE_EPOCH
COPY --chown=10001:10001 .grader/engine /out/opt/grader/engine
COPY --chown=10001:10001 .grader/expect /out/opt/grader/expect
COPY --chown=10001:10001 .grader/controls /out/opt/grader/controls
COPY --chown=10001:10001 .grader/items.json .grader/controls.json .grader/request.py /out/opt/grader/
COPY --chown=10001:10001 test.sh test_output.py reward.toml judge.toml /out/tests/
COPY --chown=10001:10001 judge/stages.json judge/prompt.md /out/tests/judge/
COPY --chown=10001:10001 .gate/judge.toml .gate/zero.toml /out/tests/.gate/
COPY --chown=10001:10001 .veto/veto.toml /out/tests/.veto/
RUN find /out/opt/grader /out/tests -type d -exec chmod 0700 {} + \
 && find /out/opt/grader /out/tests -type f -exec chmod 0600 {} + \
 && chmod 0755 /out/opt/grader \
 && chmod 0700 /out/tests/test.sh \
 && find /out/opt/grader /out/tests -exec touch --no-dereference --date="@${SOURCE_DATE_EPOCH}" {} +

FROM public.ecr.aws/d4u1d3p6/chiron@sha256:29810257e9b4cd0ec947ed519450ce95c86dbaeabf142fe0146b504fe776e8bb
ARG SOURCE_DATE_EPOCH
USER root
LABEL org.opencontainers.image.base.digest="sha256:29810257e9b4cd0ec947ed519450ce95c86dbaeabf142fe0146b504fe776e8bb" \
      org.opencontainers.image.base.name="public.ecr.aws/d4u1d3p6/chiron" \
      org.opencontainers.image.licenses="ISC" \
      org.opencontainers.image.revision="8125af88d61c61dc47c23537abb32e87bd1206e8" \
      org.opencontainers.image.source="https://github.com/YosysHQ/yosys"
# The make program, reinstalled at its pinned version from the image's dated snapshot source.
RUN --mount=type=cache,id=apt-archives,target=/var/cache/apt/archives,sharing=locked \
    apt-get -o Acquire::Retries=20 -o APT::Sandbox::User=root update \
 && DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Retries=20 -o APT::Sandbox::User=root \
      install -y --no-install-recommends --reinstall make=4.3-4.1build2 \
 && rm -rf /var/lib/apt/lists/* \
 && rm -f /var/log/dpkg.log /var/log/alternatives.log /var/log/apt/history.log /var/log/apt/term.log \
      /var/log/apt/eipp.log.xz /var/cache/ldconfig/aux-cache \
 && test -x /usr/bin/make \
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
# The sealed declarations, root-owned and readable by root alone.
COPY --from=grader-files --chown=0:0 /out/tests /tests
# The original tree moves out of /app, so /app holds only what the trial delivers.
RUN --mount=type=bind,from=grader-files,source=/out,target=/mnt/files \
    groupadd --gid 10002 grader \
 && useradd --uid 10002 --gid 10002 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin grader \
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
USER 10002:10002
CMD ["/bin/bash"]
