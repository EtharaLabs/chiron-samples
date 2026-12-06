#!/bin/bash
# build-state-a.sh <files> <m2-original> <ctx> <out>
# Build State A's two web archives offline from the original Maven set with the build platform's
# JDK 11 and Maven 3.8.6, reproducibly: project.build.outputTimestamp pins every archive entry time
# and drops the build timestamp from pom.properties, so the wars are byte-identical on every build.
set -euo pipefail
files="$1"; m2="$2"; ctx="$3"; out="$4"; sde="${SOURCE_DATE_EPOCH:?}"
umask 022
install -d /opt/jdk-11 /opt/maven /src/state-a "$out"
tar -xzf "$files/jdk11-build.tar.gz" -C /opt/jdk-11 --strip-components=1 --no-same-owner
tar -xzf "$files/maven.tar.gz" -C /opt/maven --strip-components=1 --no-same-owner
tar -xzf "$ctx/state-a.tar.gz" -C /src/state-a --strip-components=1 --no-same-owner
cp -a "$m2" /m2
cd /src/state-a
JAVA_HOME=/opt/jdk-11 PATH="/opt/jdk-11/bin:$PATH" /opt/maven/bin/mvn \
  -s "$ctx/settings-offline.xml" -gs "$ctx/settings-offline.xml" -Dmaven.repo.local=/m2 -o -B -ntp \
  -DskipTests "-Dproject.build.outputTimestamp=$(date -u -d "@$sde" +%Y-%m-%dT%H:%M:%SZ)" \
  install -pl folding-stats-war,stubbed-folding-endpoints-war -am
install -m 0644 folding-stats-war/target/folding-stats-war*.war "$out/folding-stats-war.war"
install -m 0644 stubbed-folding-endpoints-war/target/stubbed-folding-endpoints-war*.war "$out/ROOT.war"
touch -d "@$sde" "$out"/*.war "$out"
