#!/bin/bash
# fetch.sh <target-arch> <build-arch> <out>
# Download, in one parallel pass, every pinned input of the image and check each against its sha256:
#   <out>/debs/      the target architecture's .debs named in debs.lock (exact snapshot pool URLs)
#   <out>/files/     jdk11-target, jdk17-target, jdk11-build, maven, wildfly, libfaketime (downloads.txt)
#   <out>/m2/        the union of target.sha256 and original.sha256 in Maven local-repository layout
# Every request has a connect timeout, a stall timeout and a hard cap, and is retried with
# exponential backoff on transient failures (HTTP 408/425/429/5xx, resets, timeouts, short reads,
# checksum mismatch). A permanent failure (404, 403, ...) or exhausted retries stops the build.
# Nothing is unpinned: a file is kept only when its sha256 matches the pin.
#   fetch.sh one <url> <sha256> <dest>   one download (used by the parallel workers)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
CENTRAL=https://repo1.maven.org/maven2
ATTEMPTS=10

one() { # url sha256 dest
  local url="$1" sha="$2" dest="$3" n=0 delay=2 rc code source
  mkdir -p "$(dirname "$dest")"
  while :; do
    n=$((n + 1)); rc=0
    source="$url"
    if [[ $n == 2 && $url == https://snapshot.ubuntu.com/ubuntu/*/pool/*.deb ]]; then
      source="https://launchpad.net/ubuntu/+archive/primary/+files/${url##*/}"
    fi
    code=$(curl -sS -L --proto '=https' --proto-redir '=https' --connect-timeout 20 \
      --speed-limit 1024 --speed-time 60 --max-time 1800 -o "$dest.part" -w '%{http_code}' "$source") || rc=$?
    if [ "$rc" -eq 0 ] && [ "$code" = 200 ]; then
      if [ "$(sha256sum "$dest.part" | cut -d' ' -f1)" = "$sha" ]; then
        mv "$dest.part" "$dest"; return 0
      fi
      echo "fetch: sha256 mismatch on $source (attempt $n)" >&2
    else
      case "$code" in
        000 | 408 | 425 | 429 | 5??) ;;
         *) if [[ $source == "$url" ]] && { [ "$rc" -eq 0 ] || [ "$rc" -eq 22 ]; }; then
              echo "fetch: permanent HTTP $code on $source" >&2; rm -f "$dest.part"; return 1
           fi ;;
      esac
      echo "fetch: retryable failure (curl $rc, HTTP $code) on $source (attempt $n)" >&2
    fi
    rm -f "$dest.part"
    if [ "$n" -ge "$ATTEMPTS" ]; then echo "fetch: giving up on $url" >&2; return 1; fi
    sleep $((delay + RANDOM % delay)); delay=$((delay * 2 > 120 ? 120 : delay * 2))
  done
}

if [ "${1:-}" = one ]; then shift; one "$@"; exit; fi

target="$1"; build="$2"; out="$3"
mkdir -p "$out/debs" "$out/files" "$out/m2"
work="$(mktemp -d)"

# .debs: url sha dest for the target architecture, from the snapshot named in debs.lock
snapshot="$(awk '$1 == "snapshot" {print $2}' "$here/debs.lock")"
awk -v a="$target" -v s="$snapshot" -v o="$out/debs" '$1 == a {n = split($6, p, "/"); print s "/" $6, $4, o "/" p[n]}' \
  "$here/debs.lock" > "$work/debs"
[ -s "$work/debs" ] || { echo "fetch: no .debs pinned for $target" >&2; exit 1; }

# files: name arch -> dest
pick() { # name arch dest
  awk -v n="$1" -v a="$2" -v d="$3" '$1 == n && ($2 == a || $2 == "all") {print $4, $3, d; f = 1} END {exit !f}' \
    "$here/downloads.txt" || { echo "fetch: no pinned download for $1/$2" >&2; exit 1; }
}
{
  pick jdk11 "$target" "$out/files/jdk11-target.tar.gz"
  pick jdk17 "$target" "$out/files/jdk17-target.tar.gz"
  pick jdk11 "$build" "$out/files/jdk11-build.tar.gz"
  pick maven all "$out/files/maven.tar.gz"
  pick wildfly all "$out/files/wildfly.tar.gz"
  pick libfaketime all "$out/files/libfaketime.tar.gz"
} > "$work/files"

# Maven: the union of both sets, once per path (a path pinned to two digests is an error)
sort -u -k2,2 -k1,1 "$here/target.sha256" "$here/original.sha256" > "$work/m2.sha256"
if [ -n "$(awk '{print $2}' "$work/m2.sha256" | uniq -d)" ]; then
  echo "fetch: a Maven path is pinned to two different digests" >&2; exit 1
fi
awk -v c="$CENTRAL" -v o="$out/m2" '{print c "/" $2, $1, o "/" $2}' "$work/m2.sha256" > "$work/m2"

start=$(date +%s)
xargs -P 16 -L 1 bash "$0" one < "$work/debs" & p1=$!
xargs -P 6 -L 1 bash "$0" one < "$work/files" & p2=$!
xargs -P 16 -L 1 bash "$0" one < "$work/m2" & p3=$!
rc=0; wait "$p1" || rc=1; wait "$p2" || rc=1; wait "$p3" || rc=1
[ "$rc" -eq 0 ] || { echo "fetch: some downloads failed" >&2; exit 1; }
(cd "$out/m2" && sha256sum --quiet -c "$work/m2.sha256")
echo "fetch: $(wc -l < "$work/debs") debs, $(wc -l < "$work/files") files, $(wc -l < "$work/m2.sha256") Maven artifacts verified in $(($(date +%s) - start))s"
rm -rf "$work"
