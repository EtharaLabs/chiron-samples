#!/bin/bash
# rpms.sh SET ARCH: install the SET packages that rpms.lock lists for ARCH (amd64 or arm64).
# Each package is fetched from the UBI 9 CDN by its exact file name, checked against its sha256
# and against the Red Hat release key, then installed. A rebuild therefore installs the same
# bytes after the repository has moved on to newer versions.
# With FAKETIME_LIB set, rpm runs under that libfaketime at SOURCE_DATE_EPOCH, so the install
# times it records in the package database are the same on every build.
set -euo pipefail
set_name=$1
case "$2" in
  amd64) arch=x86_64 ;;
  arm64) arch=aarch64 ;;
  *) echo "rpms.sh: unsupported architecture $2" >&2; exit 1 ;;
esac
cdn=https://cdn-ubi.redhat.com/content/public/ubi/dist/ubi9/9
dir=$(mktemp -d)
count=0
while read -r entry_set entry_arch repo nevra sha; do
  [[ $entry_set == "$set_name" && $entry_arch == "$arch" ]] || continue
  curl -fsSL -o "$dir/$nevra.rpm" "$cdn/$arch/$repo/os/Packages/${nevra:0:1}/$nevra.rpm"
  echo "$sha  $dir/$nevra.rpm" | sha256sum -c --quiet -
  count=$((count + 1))
done < <(grep -v '^#' /mnt/rpms.lock)
if [[ $count -eq 0 ]]; then
  echo "rpms.sh: rpms.lock lists no $set_name packages for $arch" >&2
  exit 1
fi
run() {
  if [[ -n ${FAKETIME_LIB:-} ]]; then
    LD_PRELOAD=$FAKETIME_LIB FAKETIME="$(date -u -d "@$SOURCE_DATE_EPOCH" '+%Y-%m-%d %H:%M:%S')" "$@"
  else
    "$@"
  fi
}
run rpm --import /etc/pki/rpm-gpg/RPM-GPG-KEY-redhat-release
rpm -K --quiet "$dir"/*.rpm
run rpm -U --excludedocs "$dir"/*.rpm
rm -rf "$dir"
# Two things the install leaves behind differ from build to build: the package database's
# write-ahead-log index (rpmdb.sqlite-shm holds random salts) and ldconfig's inode cache. The
# database goes back to rollback journaling, which readers need no index file for, and the
# cache, which ldconfig rebuilds when it next runs, is dropped.
/opt/scylladb/python3/bin/python3 -B -c 'import sqlite3; db = sqlite3.connect("/var/lib/rpm/rpmdb.sqlite"); db.execute("PRAGMA journal_mode=DELETE"); db.close()'
rm -f /var/cache/ldconfig/aux-cache
# The base image's repository metadata cache goes too, as microdnf clean all would drop it.
rm -rf /var/cache/yum/*
