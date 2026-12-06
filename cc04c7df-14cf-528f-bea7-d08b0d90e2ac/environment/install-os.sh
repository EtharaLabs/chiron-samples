#!/bin/bash
# install-os.sh <debs-dir> <debs.lock>
# Runtime operating system, offline: install exactly the pinned .debs fetched for this architecture
# (apt orders and configures them from the local files; no index or network is read), check that
# every package landed at its pinned version, add the agent user, and leave nothing that differs
# between two builds (logs, caches, backups, byte-compiled Python, the generated snakeoil key).
set -euo pipefail
debs="$1"; lock="$2"; sde="${SOURCE_DATE_EPOCH:?}"
arch="$(dpkg --print-architecture)"
export DEBIAN_FRONTEND=noninteractive

# No default cluster: the agent starts a private one with /opt/original/start-postgres.
install -d -m 0755 /etc/postgresql-common/createcluster.d
printf 'create_main_cluster = false\n' > /etc/postgresql-common/createcluster.d/00-no-main-cluster.conf

mapfile -t files < <(awk -v a="$arch" -v d="$debs" '$1 == a {n = split($6, p, "/"); print d "/" p[n]}' "$lock")
[ "${#files[@]}" -gt 0 ] || { echo "install-os: no .debs pinned for $arch" >&2; exit 1; }
apt-get install -y --no-install-recommends -o APT::Sandbox::User=root "${files[@]}"
mapfile -t auto < <(awk -v a="$arch" '$1 == a && $7 == "auto" {print $2}' "$lock")
apt-mark auto "${auto[@]}" > /dev/null

# Every pinned package, and every package required present in the base, at its exact version
bad=0
while read -r pkg ver; do
  if ! have="$(dpkg-query -W -f='${Version}' "$pkg" 2>/dev/null)"; then have=""; fi
  [ "$have" = "$ver" ] || { echo "install-os: $pkg is '$have', pinned $ver" >&2; bad=1; }
done < <(awk -v a="$arch" '$1 == a || $1 == "present" {print $2, $3}' "$lock")
[ "$bad" -eq 0 ]

# The agent user (uid/gid 1000) replaces the base image's ubuntu user
userdel -r ubuntu 2> /dev/null
groupadd -g 1000 agent
useradd -m -u 1000 -g 1000 -s /bin/bash agent

# Nondeterministic or build-only leftovers
rm -f /etc/ssl/private/ssl-cert-snakeoil.key /etc/ssl/certs/ssl-cert-snakeoil.pem
find /etc/ssl/certs -xtype l -delete
rm -rf /var/lib/apt/lists/* /var/cache/apt/*.bin /var/cache/apt/archives/partial/* \
  /var/cache/ldconfig/aux-cache /var/cache/debconf/*-old /var/lib/dpkg/*-old /etc/*-
find /var/log -type f -delete
prune=(\( -path /proc -o -path /sys -o -path /dev -o -path /mnt -o -path /etc/hosts -o -path /etc/hostname -o -path /etc/resolv.conf \) -prune)
find / -xdev "${prune[@]}" -o -type d -name __pycache__ -prune -exec rm -rf {} +
find / -xdev "${prune[@]}" -o -newermt "@$sde" -exec touch -h -d "@$sde" {} +
