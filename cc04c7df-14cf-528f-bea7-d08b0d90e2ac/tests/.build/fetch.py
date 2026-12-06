"""Pull every row of downloads.lock that matches one CPU architecture into a directory.

Usage: python3 fetch.py LOCKFILE ARCH OUTDIR

A row is taken when its arch column is ARCH or "all". Each body is read over HTTPS only, written to a
temporary name, and kept only when its sha256 matches the lock. Network trouble (refused or reset
connections, timeouts, HTTP 408/425/429/5xx) is retried with a doubling, deterministic pause; any other
failure or a digest mismatch stops the build at once.
"""

import hashlib
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

TRIES = 8
FIRST_PAUSE = 3.0
LONGEST_PAUSE = 90.0
SOCKET_SECONDS = 60
RETRYABLE = {408, 425, 429}


def rows(lock, arch):
    with open(lock, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            row_arch, digest, name, url = line.split()
            if row_arch in (arch, "all"):
                if not url.startswith("https://") or "/" in name:
                    raise SystemExit(f"bad row: {line}")
                yield digest, name, url


def pull_once(url, part, context):
    request = urllib.request.Request(url, headers={"User-Agent": "verifier-fetch/1"})
    digest = hashlib.sha256()
    with urllib.request.urlopen(request, timeout=SOCKET_SECONDS, context=context) as reply:
        with open(part, "wb") as sink:
            while True:
                block = reply.read(1 << 20)
                if not block:
                    break
                digest.update(block)
                sink.write(block)
    return digest.hexdigest()


def pull(digest, name, url, outdir, context):
    part = os.path.join(outdir, name + ".part")
    pause = FIRST_PAUSE
    for attempt in range(1, TRIES + 1):
        try:
            got = pull_once(url, part, context)
        except urllib.error.HTTPError as err:
            if err.code not in RETRYABLE and err.code < 500:
                raise SystemExit(f"{name}: HTTP {err.code}, not retried")
            problem = f"HTTP {err.code}"
        except (urllib.error.URLError, OSError, TimeoutError) as err:
            problem = type(err).__name__
        else:
            if got != digest:
                os.unlink(part)
                raise SystemExit(f"{name}: sha256 {got} differs from the lock {digest}")
            os.replace(part, os.path.join(outdir, name))
            print(f"ok {name}")
            return
        if attempt == TRIES:
            raise SystemExit(f"{name}: gave up after {TRIES} tries ({problem})")
        wait = min(pause, LONGEST_PAUSE)
        print(f"retry {name} in {wait:.1f}s after {problem}", file=sys.stderr)
        time.sleep(wait)
        pause *= 2


def main():
    lock, arch, outdir = sys.argv[1:4]
    os.makedirs(outdir, exist_ok=True)
    context = ssl.create_default_context()
    for digest, name, url in rows(lock, arch):
        pull(digest, name, url, outdir, context)


if __name__ == "__main__":
    main()
