# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e
# Reproducible: a plain `docker buildx build --no-cache --platform <one> --output type=oci,...` with
# no build argument gives the same manifest digest every time. Every base image is pinned by digest
# and every download by sha256. Every file the image adds carries SOURCE_DATE_EPOCH or an older
# upstream time: the fetch stage dates its whole /out tree, and the runtime stage's one COPY
# lays that tree over / with the dates and owners it carries.

ARG SOURCE_DATE_EPOCH=1796256000

FROM --platform=$BUILDPLATFORM docker.io/library/ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b AS fetch
ARG TARGETOS
ARG TARGETARCH
ARG BUILDARCH
ARG SOURCE_DATE_EPOCH
SHELL ["/bin/bash", "-euo", "pipefail", "-c"]
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 UV_NO_INSTALLER_METADATA=1
COPY apt-runtime-${TARGETARCH}.tsv apt-fetch-${TARGETARCH}.tsv apt-runtime-${TARGETARCH}.sha256 apt-fetch-${TARGETARCH}.sha256 bootstrap-ca.crt /build/apt/
COPY --chmod=0755 install-apt.sh /build/install-apt.sh
RUN /build/install-apt.sh fetch "$TARGETARCH"
COPY --chmod=0644 oracle-amd64.txt /build/manifests/oracle-amd64.txt
COPY --chmod=0644 oracle-arm64.txt /build/manifests/oracle-arm64.txt
COPY --chmod=0644 oracle-requirements.txt /build/manifests/oracle-requirements.txt
COPY --chmod=0644 target-amd64.txt /build/manifests/target-amd64.txt
COPY --chmod=0644 target-arm64.txt /build/manifests/target-arm64.txt
COPY --chmod=0644 sanitize-wheels.py /build/scripts/sanitize-wheels.py
COPY --chmod=0755 datalab-oracle /build/scripts/datalab-oracle
COPY --chmod=0755 fetch-files.sh /build/scripts/fetch-files.sh
COPY --chmod=0644 listing.py /build/scripts/listing.py
COPY --chmod=0644 mkindex.py /build/scripts/mkindex.py
COPY --chmod=0644 mksrc.py /build/scripts/mksrc.py
COPY --chmod=0644 oracle_server.py /build/scripts/oracle_server.py
COPY --chmod=0644 plugin-sources.py /build/scripts/plugin-sources.py
COPY --chmod=0755 start-mongodb /build/scripts/start-mongodb

RUN arch() { case $1 in arm64) echo aarch64;; amd64) echo x86_64;; *) echo "unsupported $1" >&2; return 1;; esac; } \
 && py_sha() { case $1 in aarch64) echo ecf28575cd67fa7a53c7bf2355bae5cff2c496efeb51780d50a8b54441cdce74;; x86_64) echo 17c4978a36c496dc53c08899ef8dad1ad2734f6325f08d6033a1e66419e0af26;; esac; } \
 && uv_sha() { case $1 in aarch64) echo 14590f644805a6234ffe071154340669e38137f38e60aa9629690119704107d2;; x86_64) echo bf65ac1a0af10f92c522d91ac096c7c0a39657647b155577e7836c2cbbb4526c;; esac; } \
 && mongo_sha() { case $1 in aarch64) echo 52655dd90adf0dbcbb87011075233285f44e262048ea30a9a48ad2a834c67736;; x86_64) echo 3e55cdcf7013fbc805d29d8195230df4b23c7688733ee15ad58ac6bc2a416611;; esac; } \
 && get() { curl -fsSL --retry 5 --retry-all-errors -o "$1" "$2" && printf '%s  %s\n' "$3" "$1" | sha256sum -c --quiet -; } \
 && py() { mkdir -p "$2" && get /tmp/py.tgz "https://github.com/astral-sh/python-build-standalone/releases/download/20261026/cpython-3.11.18%2B20261026-$1-unknown-linux-gnu-install_only_stripped.tar.gz" "$(py_sha "$1")" && tar -xzf /tmp/py.tgz -C "$2" --strip-components=1 && rm /tmp/py.tgz; } \
 && uvx() { mkdir -p "$2" && get /tmp/uv.tgz "https://github.com/astral-sh/uv/releases/download/0.13.10/uv-$1-unknown-linux-gnu.tar.gz" "$(uv_sha "$1")" && tar -xzf /tmp/uv.tgz -C "$2" --strip-components=1 && rm /tmp/uv.tgz; } \
 && build=$(arch "$BUILDARCH") && target=$(arch "$TARGETARCH") \
 && test "$TARGETOS" = linux \
 && py "$build" /build/host/python && uvx "$build" /build/host/bin \
 && py "$target" /out/opt/python && uvx "$target" /out/usr/local/bin \
 && get /tmp/mongodb.tgz "https://fastdl.mongodb.org/linux/mongodb-linux-$target-ubuntu2404-8.0.34.tgz" "$(mongo_sha "$target")" \
 && mkdir -p /out/opt/mongodb && tar -xzf /tmp/mongodb.tgz -C /out/opt/mongodb --strip-components=1 && rm /tmp/mongodb.tgz \
 && echo "$target" > /build/target-arch

RUN /build/scripts/fetch-files.sh "/build/manifests/target-$TARGETARCH.txt" /out/opt/wheelhouse
RUN /build/host/python/bin/python3 -B /build/scripts/sanitize-wheels.py /out/opt/wheelhouse "/build/manifests/target-$TARGETARCH.txt" \
 && /build/host/python/bin/python3 -B /build/scripts/mkindex.py "/build/manifests/target-$TARGETARCH.txt" /out/opt/wheelhouse/simple ../.. \
 && /build/host/python/bin/python3 -B /build/scripts/listing.py "/build/manifests/target-$TARGETARCH.txt" /out/opt/wheelhouse/LISTING.txt \
 && /build/host/python/bin/python3 -B /build/scripts/mksrc.py /out/opt/wheelhouse /out/opt/pydantic-src \
      pydantic-2.13.4-py3-none-any.whl pydantic_settings-2.15.0-py3-none-any.whl \
      "$(basename /out/opt/wheelhouse/pydantic_core-2.46.4-*.whl)"

RUN curl -fsSL --retry 5 -o /tmp/state-a.tgz https://codeload.github.com/datalab-org/datalab/tar.gz/d153f80a71b411c074896f6559c775a91c531e4a \
 && echo '7c4378fd7862ba39462e94b426d5d00b80a43ba7832c250f2561ca95eaea9a4a  /tmp/state-a.tgz' | sha256sum -c - \
 && mkdir -p /build/src /out/app /out/opt/oracle /out/usr/share/doc/datalab /out/opt/plugins \
 && tar -xzf /tmp/state-a.tgz -C /build/src --strip-components=1 \
 && rm /tmp/state-a.tgz \
 && cp /build/src/LICENSE /out/usr/share/doc/datalab/LICENSE \
 && sed -i 's/bokeh ~= 2.4, < 3.0/bokeh ~= 3.8/; s/pillow>=11,<13/pillow>=11,<14/; s/apps,server,chat/apps,server/; /^chat = \[/,/^]/d' /build/src/pydatalab/pyproject.toml \
 && cp -a /build/src/pydatalab /out/app/pydatalab \
 && for l in README.md docs/CHANGELOG.md docs/CODE_OF_CONDUCT.md docs/CONTRIBUTING.md docs/LICENSE; do test -L "/out/app/pydatalab/$l"; rm "/out/app/pydatalab/$l"; done \
 && cp -a /build/src/pydatalab/example_data /out/opt/oracle/example_data \
 && curl -fsSL --retry 5 -o /out/opt/plugins/datalab-app-plugin-insitu-0.4.1.tar.gz https://codeload.github.com/datalab-org/datalab-app-plugin-insitu/tar.gz/853840a211a3891cf900dd40d2ce0283366adad1 \
 && echo '49cd258ad9ac296e703e0d6513b659f70195ceabba9c542aa2e264ce2f460849  /out/opt/plugins/datalab-app-plugin-insitu-0.4.1.tar.gz' | sha256sum -c - \
 && curl -fsSL --retry 5 -o /out/opt/plugins/datalab-app-plugin-xps-0.2.0.tar.gz https://codeload.github.com/datalab-industries/datalab-app-plugin-xps/tar.gz/57a719f6da2eba406cd5ddb2acb1b50c46bf77f0 \
 && echo '0be4d865c759662c01e7f0ebd2a497a920827c3907d245eb38314a2739fda4ab  /out/opt/plugins/datalab-app-plugin-xps-0.2.0.tar.gz' | sha256sum -c - \
 && /build/host/python/bin/python3 -B /build/scripts/plugin-sources.py /out/app/pydatalab \
 && rm /out/app/pydatalab/uv.lock \
 && ! find /build /out -name .git -print -quit | grep -q .

RUN --mount=type=bind,source=pytest_dependency-0.6.1-py3-none-any.whl,target=/host-wheels/pytest_dependency-0.6.1-py3-none-any.whl --mount=type=bind,source=odfpy-1.4.1-py2.py3-none-any.whl,target=/build/wh-oracle/odfpy-1.4.1-py2.py3-none-any.whl target=$(cat /build/target-arch) \
 && printf '%s  %s\n' 2e7ae58e7b4d235355daf60d2abce3955ecfe9cec33068812a5f1d3e81c38a3c /host-wheels/pytest_dependency-0.6.1-py3-none-any.whl df5556d4a90f5424cdafc3c93804423afdd49e0d966c9eb8b6dfcb7b2056f027 /build/wh-oracle/odfpy-1.4.1-py2.py3-none-any.whl | sha256sum -c - \
 && /build/scripts/fetch-files.sh "/build/manifests/oracle-$TARGETARCH.txt" /build/wh-oracle \
 && /build/host/python/bin/python3 -B /build/scripts/sanitize-wheels.py /build/wh-oracle "/build/manifests/oracle-$TARGETARCH.txt" /build/manifests/oracle-requirements.txt \
 && /build/host/bin/uv pip install --python=/build/host/python/bin/python3.11 --no-index --find-links=/build/wh-oracle --upgrade pip==26.3 setuptools==84.2.1 \
 && rm -rf /build/host/python/lib/python3.11/ensurepip/_bundled \
 && site=/out/opt/oracle/lib/python3.11/site-packages && mkdir -p "$site" /out/opt/oracle/bin \
 && printf 'home = /opt/python/bin\ninclude-system-site-packages = false\nversion = 3.11.18\n' > /out/opt/oracle/pyvenv.cfg \
 && ln -s /opt/python/bin/python3.11 /out/opt/oracle/bin/python \
 && /build/host/bin/uv pip install -q --python=/build/host/python/bin/python3.11 --python-platform="$target-manylinux_2_39" --python-version=3.11 --target="$site" --no-index --find-links=/build/wh-oracle --no-cache \
      --require-hashes -r /build/manifests/oracle-requirements.txt \
 && cp -a /build/src/pydatalab /build/oracle-src \
 && /build/host/bin/uv pip install -q --python=/build/host/python/bin/python3.11 --python-platform="$target-manylinux_2_39" --python-version=3.11 --target="$site" --no-index --find-links=/build/wh-oracle --no-cache \
      --no-deps /build/oracle-src \
 && /build/host/bin/uv pip install --python=/build/host/python/bin/python3.11 --target=/out/opt/python/lib/python3.11/site-packages --no-index --find-links=/build/wh-oracle --upgrade pip==26.3 setuptools==84.2.1 \
 && rm -rf /out/opt/python/lib/python3.11/ensurepip/_bundled \
  && /build/host/bin/uv pip install --no-installer-metadata --no-deps --no-cache --python=/build/host/python/bin/python3.11 --target=/out/opt/python/lib/python3.11/site-packages /host-wheels/pytest_dependency-0.6.1-py3-none-any.whl /build/wh-oracle/odfpy-1.4.1-py2.py3-none-any.whl \
 && rm -rf "${site:?}/bin"

# /out is everything the runtime adds above its operating system: owned and dated here.
RUN install -m 0755 /build/scripts/start-mongodb /build/scripts/datalab-oracle /out/usr/local/bin/ \
 && install -m 0644 /build/scripts/oracle_server.py /out/opt/oracle/oracle_server.py \
 && chown -R 10001:10001 /out/app \
 && find /out -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +

FROM docker.io/library/ubuntu:24.04@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b AS runtime
ARG TARGETARCH
ARG SOURCE_DATE_EPOCH
SHELL ["/bin/bash", "-euo", "pipefail", "-c"]
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 UV_NO_INSTALLER_METADATA=1
RUN --mount=type=bind,target=/mnt/ctx \
    install -d -m 0755 /build/apt \
 && install -m 0644 /mnt/ctx/apt-runtime-${TARGETARCH}.tsv /mnt/ctx/apt-fetch-${TARGETARCH}.tsv /mnt/ctx/apt-runtime-${TARGETARCH}.sha256 /mnt/ctx/apt-fetch-${TARGETARCH}.sha256 /mnt/ctx/bootstrap-ca.crt /build/apt/ \
 && install -m 0755 /mnt/ctx/install-apt.sh /build/install-apt.sh \
 && /build/install-apt.sh runtime "$TARGETARCH" \
 && groupadd -g 10001 agent && useradd -u 10001 -g 10001 -d /app -M -s /bin/bash agent \
 && find / -xdev -type f -perm /6000 -exec chmod a-s {} + \
 && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
      -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
COPY --from=fetch /out/ /
RUN rm -rf /var/cache/apt/* /var/log/* /var/cache/ldconfig/* /root/.cache /etc/machine-id /var/lib/dbus/machine-id \
 && ! find / -xdev \( -name .git -o -type d -name '*.git' -o -name packed-refs \) -print -quit | grep -q . \
 && find / -xdev \( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune \
      -o -newermt "@${SOURCE_DATE_EPOCH}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
ENV PATH=/opt/python/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    HOME=/app \
    UV_PYTHON=/opt/python/bin/python3.11 \
    UV_PYTHON_DOWNLOADS=never \
    UV_DEFAULT_INDEX=file:///opt/wheelhouse/simple
LABEL org.opencontainers.image.title="datalab pydantic 2 migration: agent sandbox" \
      org.opencontainers.image.source="https://github.com/datalab-org/datalab" \
      org.opencontainers.image.revision="d153f80a71b411c074896f6559c775a91c531e4a" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.base.name="docker.io/library/ubuntu:24.04" \
      org.opencontainers.image.base.digest="sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b"
WORKDIR /app
USER 10001:10001
CMD ["/bin/bash"]
