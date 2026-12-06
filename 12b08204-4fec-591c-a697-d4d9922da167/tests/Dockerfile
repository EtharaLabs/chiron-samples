# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e

# Reproducible: `docker buildx build --no-cache --platform <one> --output type=oci` with no build
# argument gives the same manifest digest every time. Every stage starts from the same pinned image
# the agent is given, which already carries the interpreter, uv, the target wheel set, libfaketime
# and the runtime packages, so the verifier installs no operating-system package of its own and
# therefore keeps no copy of any agent-visible build input. The two wheel sets the base does not
# carry are fetched by exact name and hash, and every file the verifier gains beyond the base is
# dated SOURCE_DATE_EPOCH. The runtime stage takes those files through bind mounts; its one COPY
# makes /tests, a new top-level directory, so that layer carries only the modes and dates the tree
# stage gave it.
ARG SOURCE_DATE_EPOCH=1796256000

# fetch: runs on the build platform as the base image's own unprivileged user and downloads, for the
# target architecture, the two wheel sets the base does not carry: the grader's own (Reward Kit and
# the database driver) and the retired stack's released source for the transplant check.
FROM --platform=$BUILDPLATFORM public.ecr.aws/d4u1d3p6/chiron@sha256:27164277150f4472ed61f98cf6f877acb803c21d65e1a09270065b536e9ff3fb AS fetch
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG TARGETARCH
WORKDIR /home/agent/fetch
# The base image keeps pip offline against its own wheel directory for the agent; this stage drops
# those two settings so each download below reads the index named by its own lock file alone. The
# hashes decide what is kept, so the version of any build backend pip fetches cannot change a byte.
RUN --mount=type=bind,source=locks.json,target=/mnt/locks.json \
    unset PIP_NO_INDEX PIP_FIND_LINKS \
 && /opt/python/bin/python3 -B -c 'import json, pathlib; out = pathlib.Path("locks"); out.mkdir(); [(out / name).write_text(text, encoding="utf-8", newline="") for name, text in json.loads(pathlib.Path("/mnt/locks.json").read_text(encoding="utf-8"))["files"].items()]' \
 && case "$TARGETARCH" in \
      amd64) arch=x86_64 ;; \
      arm64) arch=aarch64 ;; \
      *) echo "unsupported TARGETARCH $TARGETARCH" >&2; exit 1 ;; \
    esac \
 && mkdir -p out/wheels/grader wheels/retired \
 && for set in grader:out/wheels/grader retired:wheels/retired; do \
      /opt/python/bin/python3 -m pip download --no-cache-dir --quiet --no-deps --require-hashes --only-binary=:all: \
        --platform "manylinux_2_28_$arch" --platform "manylinux2014_$arch" --platform "manylinux_2_17_$arch" --platform "linux_$arch" \
        --python-version 3.12 --implementation cp --abi cp312 --abi abi3 --abi none \
        -d "${set#*:}" -r "locks/${set%%:*}.txt" \
      || exit 1; \
    done \
 && /opt/python/bin/python3 -m pip download --no-cache-dir --quiet --no-deps --require-hashes --no-binary=:all: -d wheels/retired -r locks/retired-sdist.txt \
 && cp locks/grader.txt out/wheels/grader.txt
RUN /opt/python/bin/python3 -B - <<'PY'
import tarfile, zipfile
from pathlib import Path

fetched = Path("/home/agent/fetch/wheels/retired")
out = Path("/home/agent/fetch/out/opt/grader/retired")
packages = {"blinker": "blinker", "flask": "flask", "flask_login": "flask_login",
            "flask_wtf": "flask_wtf", "wtforms": "wtforms",
            "prometheus_flask_exporter": "prometheus_flask_exporter",
            "a2wsgi": "a2wsgi", "asgiref": "asgiref"}
for wheel in sorted(fetched.glob("*.whl")):
    with zipfile.ZipFile(wheel) as archive:
        for name in archive.namelist():
            top = name.split("/", 1)[0]
            if top in packages and name.endswith(".py"):
                target = out / packages[top] / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(name))
for sdist in sorted(fetched.glob("uwsgi-*.tar.gz")):
    with tarfile.open(sdist) as archive:
        for member in archive.getmembers():
            if member.isfile() and member.name.endswith(".py"):
                target = out / "uwsgi" / member.name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.extractfile(member).read())
PY

# tree: /tests as Reward Kit reads it, laid out with fixed modes (directories 0755, test.sh 0755,
# every other file 0644) and dated SOURCE_DATE_EPOCH, as the base image's own unprivileged user.
FROM --platform=$BUILDPLATFORM public.ecr.aws/d4u1d3p6/chiron@sha256:27164277150f4472ed61f98cf6f877acb803c21d65e1a09270065b536e9ff3fb AS tree
ARG SOURCE_DATE_EPOCH
COPY --chown=1000:1000 test.sh test_output.py judge.toml reward.toml cheat-checks.json /out/tests/
COPY --chown=1000:1000 .gate/judge.toml .gate/zero.toml /out/tests/.gate/
COPY --chown=1000:1000 .veto/veto.toml /out/tests/.veto/
COPY --chown=1000:1000 judge/stages.json judge/prompt.md /out/tests/judge/
RUN find /out/tests -type d -exec chmod 0755 {} + \
 && find /out/tests -type f -exec chmod 0644 {} + \
 && chmod 0755 /out/tests/test.sh \
 && find /out/tests -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +

# runtime: the separate verifier. The stage 1 pipeline and its recorded State A answers live under
# /opt/grader, readable by the grading process alone; /tests holds the sealed declarations. The
# interpreter, uv, the target wheel set and libfaketime come from the base image unchanged.
FROM public.ecr.aws/d4u1d3p6/chiron@sha256:27164277150f4472ed61f98cf6f877acb803c21d65e1a09270065b536e9ff3fb AS runtime
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ARG SOURCE_DATE_EPOCH
USER root
# Files from the build context keep the mode bits git records (directories 0755, files 0644
# or 0755), whatever umask the checkout used, and every added file is dated SOURCE_DATE_EPOCH.
RUN --mount=type=bind,from=fetch,source=/home/agent/fetch/out,target=/mnt/fetch \
    --mount=type=bind,source=.,target=/mnt/tests \
    unset PIP_NO_INDEX PIP_FIND_LINKS \
 && groupadd --gid 1001 grader \
 && useradd --uid 1001 --gid 1001 --create-home --home-dir /home/grader --shell /bin/bash grader \
 && install -d -m 0755 /opt/grader \
 && /opt/python/bin/python3 -m venv /opt/grader/venv \
 && /opt/grader/venv/bin/pip install --no-cache-dir --quiet --no-index \
      --find-links /mnt/fetch/wheels/grader --no-deps --require-hashes -r /mnt/fetch/wheels/grader.txt \
 && /opt/grader/venv/bin/rewardkit --help >/dev/null \
 && find /opt/grader/venv -name '__pycache__' -prune -exec rm -rf {} + \
 && cp -a /mnt/fetch/opt/grader/retired /opt/grader/retired \
 && cp -a /mnt/tests/.grader/. /opt/grader/ \
 && find /opt/grader -path /opt/grader/venv -prune -o -path /opt/grader/retired -prune -o -type d -exec chmod 0755 {} + \
 && find /opt/grader -path /opt/grader/venv -prune -o -path /opt/grader/retired -prune -o -type f -exec chmod 0644 {} + \
 && chown -R 1001:1001 /opt/grader \
 && chmod 0700 /opt/grader/data \
 && install -d -m 0755 /logs \
 && install -d -o 1001 -g 1001 /logs/verifier \
 && find /opt/grader -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} + \
 && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
# The sealed declarations, owned by the grading account.
COPY --from=tree --chown=1001:1001 /out/tests /tests
ENV PATH=/opt/grader/venv/bin:/opt/python/bin:/usr/local/bin:/usr/bin:/usr/sbin:/bin \
    PYTHONDONTWRITEBYTECODE=1
LABEL org.opencontainers.image.title="argus-flask-to-fastapi verifier" \
      org.opencontainers.image.source="https://github.com/scylladb/argus" \
      org.opencontainers.image.revision="8a0367430a024b78caff70cfb7059807b3e127da" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.base.name="public.ecr.aws/d4u1d3p6/chiron" \
      org.opencontainers.image.base.digest="sha256:27164277150f4472ed61f98cf6f877acb803c21d65e1a09270065b536e9ff3fb"
WORKDIR /tests
ENTRYPOINT []
CMD ["/bin/bash"]
USER 1001:1001
