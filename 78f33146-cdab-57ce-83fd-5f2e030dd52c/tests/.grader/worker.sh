#!/bin/bash
# This entire process tree is UID 24502, launched only by the broker.
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export BLIS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
case "$(uname -m)" in
  aarch64) export OPENBLAS_CORETYPE=ARMV8;;
  x86_64) export OPENBLAS_CORETYPE=NEHALEM;;
  *) exit 2;;
esac
export UV_PYTHON_DOWNLOADS=never UV_OFFLINE=1 UV_NO_PROGRESS=1
export UV_CACHE_DIR=/tmp/datalab-build/cache HOME=/tmp/datalab-build/home
# Copy, never hardlink, from the cache: metadata_reader.py refuses any dist-info file whose
# st_nlink is not 1, and uv's default hardlink mode leaves installed files linked to the cache.
export UV_LINK_MODE=copy
case "$1" in
  build)
    ulimit -S -f 76800
    export UV_CONCURRENT_INSTALLS=2 UV_CONCURRENT_DOWNLOADS=2 UV_CONCURRENT_BUILDS=2
    mkdir -p /tmp/datalab-build/home
    cp -R /handoff/source /tmp/datalab-build/tree
    chmod -R u+rwX /tmp/datalab-build/tree
    cd /tmp/datalab-build/tree
    uv export --offline --no-config --frozen --no-emit-project --format requirements-txt --no-header --extra server --extra apps > /tmp/datalab-build/requirements.txt
    # A lock made against the other platform's wheelhouse pins the same releases under that
    # platform's hashes; platform_hashes.py adds this platform's file of each such release.
    /opt/python/bin/python3.11 -I -B /handoff/tools/platform_hashes.py /tmp/datalab-build/requirements.txt
    uv venv --offline --no-config --python /opt/python/bin/python3.11 /tmp/datalab-build/venv
    uv pip install --offline --no-config --python /tmp/datalab-build/venv/bin/python --no-index --find-links /opt/wheelhouse --require-hashes -r /tmp/datalab-build/requirements.txt
    uv pip install --offline --no-config --python /tmp/datalab-build/venv/bin/python --no-index --find-links /opt/wheelhouse --no-deps .
    ;;
  replay)
    ulimit -f 153600
    mkdir -p /tmp/datalab-build/mongodb
    /opt/mongodb/bin/mongod --bind_ip 127.0.0.1 --port 27017 --dbpath /tmp/datalab-build/mongodb --fork --logpath /tmp/datalab-build/mongodb/mongod.log --quiet >&2
    # -I implies -E, dropping PYTHONHASHSEED=0 and making hash-ordered output nondeterministic; re-export
    # worker.sh's own env under -s -P -B instead, matching how record_state_a.py recorded State A.
    replay_env=(
      "PYTHONDONTWRITEBYTECODE=$PYTHONDONTWRITEBYTECODE" "PYTHONHASHSEED=$PYTHONHASHSEED"
      "OPENBLAS_NUM_THREADS=$OPENBLAS_NUM_THREADS" "OMP_NUM_THREADS=$OMP_NUM_THREADS" "MKL_NUM_THREADS=$MKL_NUM_THREADS"
      "BLIS_NUM_THREADS=$BLIS_NUM_THREADS" "VECLIB_MAXIMUM_THREADS=$VECLIB_MAXIMUM_THREADS" "NUMEXPR_NUM_THREADS=$NUMEXPR_NUM_THREADS"
      "OPENBLAS_CORETYPE=$OPENBLAS_CORETYPE" "UV_PYTHON_DOWNLOADS=$UV_PYTHON_DOWNLOADS" "UV_OFFLINE=$UV_OFFLINE"
      "UV_NO_PROGRESS=$UV_NO_PROGRESS" "UV_CACHE_DIR=$UV_CACHE_DIR" "HOME=$HOME"
    )
    env -i "${replay_env[@]}" /tmp/datalab-build/venv/bin/python -s -P -B /handoff/tools/installed.py files > /tmp/datalab-build/files.txt
    export PYDATALAB_SECRET_KEY=ee26b0dd4af7e749aa1a8ee3c10ae9923f618980772e473f8819a5d4940e0db27ac185f8a0e1d5f84f88bc887fd67b143732c304cc5fa9ad8e6f57f50028a8ff
    export PYDATALAB_CONFIG_FILE=/app/capture/work/absent-config.json
    mkdir -p /app/capture/work
    env -i "${replay_env[@]}" "PYDATALAB_SECRET_KEY=$PYDATALAB_SECRET_KEY" "PYDATALAB_CONFIG_FILE=$PYDATALAB_CONFIG_FILE" /tmp/datalab-build/venv/bin/python -s -P -B /handoff/tools/drive.py /handoff/tools/cases.json /tmp/datalab-build/observed.json --files /tmp/datalab-build/files.txt --work /app/capture/work --mongo mongodb://127.0.0.1:27017 --example-data /opt/oracle/example_data >&2
    /bin/cat /tmp/datalab-build/observed.json
    ;;
  *) exit 2;;
esac
