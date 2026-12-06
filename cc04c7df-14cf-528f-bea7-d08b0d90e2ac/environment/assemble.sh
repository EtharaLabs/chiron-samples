#!/bin/bash
# assemble.sh <files> <m2> <wars> <faketime> <ctx> <rootfs>
# Lay out everything the runtime image adds on top of its operating system, as three trees that
# the runtime stage copies onto / one layer each, with the ownership and modes the agent sees:
#   <rootfs>/tools  /opt/jdk-11 /opt/jdk-17 /opt/maven /opt/wildfly-24 /opt/faketime /opt/original
#   <rootfs>/m2     /opt/m2/{target,original,settings-offline.xml}
#   <rootfs>/app    /app (State A) and /home/agent/.m2/settings.xml
# Every timestamp newer than SOURCE_DATE_EPOCH is clamped to it.
set -euo pipefail
files="$1"; m2="$2"; wars="$3"; faketime="$4"; ctx="$5"; root="$6"; sde="${SOURCE_DATE_EPOCH:?}"
umask 022
t="$root/tools"; m="$root/m2"; a="$root/app"
untar() { # archive dest
  install -d -m 0755 "$2"
  tar -xzf "$1" -C "$2" --strip-components=1 --no-same-owner
}
install -d -m 0755 "$t/opt" "$m/opt" "$a/home"

# State A sources, readable by the agent with the modes the archive carries
untar "$ctx/state-a.tar.gz" "$a/app"
install -d -m 0750 "$a/home/agent"
install -d -m 0755 "$a/home/agent/.m2"
sed 's|<interactiveMode>|<localRepository>/opt/m2/target</localRepository>\n  <interactiveMode>|' \
  "$ctx/settings-offline.xml" > "$a/home/agent/.m2/settings.xml"
chmod 0644 "$a/home/agent/.m2/settings.xml"

# Declared starting repository (ADR 0441): closed .git set, and an index rebuilt without stat data so it reproduces
(
  export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null HOME=/nonexistent \
         GIT_AUTHOR_NAME=start GIT_AUTHOR_EMAIL=start@chiron.invalid GIT_AUTHOR_DATE="$sde +0000" \
         GIT_COMMITTER_NAME=start GIT_COMMITTER_EMAIL=start@chiron.invalid GIT_COMMITTER_DATE="$sde +0000"
  git -C "$a/app" init -q --template= -b main
  git -C "$a/app" add -A
  git -C "$a/app" -c commit.gpgsign=false -c core.logAllRefUpdates=false commit -q --no-verify -m start
  rm -rf "$a/app/.git/logs"
  rm -f "$a/app/.git/index"
  git -C "$a/app" read-tree HEAD
)
chown -R 1000:1000 "$a/app" "$a/home/agent"

# JDKs, Maven, WildFly 24 with State A's configuration and both wars
untar "$files/jdk11-target.tar.gz" "$t/opt/jdk-11"
untar "$files/jdk17-target.tar.gz" "$t/opt/jdk-17"
untar "$files/maven.tar.gz" "$t/opt/maven"
untar "$files/wildfly.tar.gz" "$t/opt/wildfly-24"
cp "$a/app/docker/wildfly/config/standalone.xml" "$t/opt/wildfly-24/standalone/configuration/standalone.xml"
cp "$a/app/docker/wildfly/config/standalone.conf" "$t/opt/wildfly-24/bin/standalone.conf"
install -m 0644 "$wars/folding-stats-war.war" "$wars/ROOT.war" "$t/opt/wildfly-24/standalone/deployments/"
install -m 0644 "$ctx/settings-offline.xml" "$t/opt/maven/conf/settings.xml"

# The original's helpers: scripts and README for the agent, init SQL owned by root
install -d -m 0755 "$t/opt/original" "$t/opt/original/init"
install -m 0644 "$ctx/original/README.md" "$t/opt/original/README.md"
install -m 0755 "$ctx/original/run-state-a.sh" "$t/opt/original/run-state-a"
install -m 0755 "$ctx/original/start-postgres.sh" "$t/opt/original/start-postgres"
chown -R 1000:1000 "$t/opt/jdk-11" "$t/opt/jdk-17" "$t/opt/maven" "$t/opt/wildfly-24" "$t/opt/original"
install -m 0644 -o 0 -g 0 "$a/app/docker/postgres/scripts/init/"*.sql "$t/opt/original/init/"
chown 0:0 "$t/opt/original/init"

# libfaketime without FAKE_PTHREAD
install -d -m 0755 -o 0 -g 0 "$t/opt/faketime"
install -m 0644 -o 0 -g 0 "$faketime/libfaketime-nopthread.so.1" "$t/opt/faketime/"

# Both Maven sets and the offline settings
cp -a "$m2" "$m/opt/m2"
install -m 0644 -o 1000 -g 1000 "$ctx/settings-offline.xml" "$m/opt/m2/settings-offline.xml"

find "$root" -newermt "@$sde" -exec touch -h -d "@$sde" {} +
