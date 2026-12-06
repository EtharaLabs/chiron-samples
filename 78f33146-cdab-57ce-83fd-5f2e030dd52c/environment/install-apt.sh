#!/bin/bash
set -euo pipefail
stage=$1 arch=$2
directory=$(mktemp -d)
while IFS=$'\t' read -r package version architecture url sha size; do
    /usr/lib/apt/apt-helper -o Acquire::https::CaInfo=/build/apt/bootstrap-ca.crt download-file "$url" "$directory/${url##*/}" "SHA256:$sha"
done < "/build/apt/apt-$stage-$arch.tsv"
(cd "$directory" && sha256sum -c "/build/apt/apt-$stage-$arch.sha256")
apt-get -o Dir::Etc::sourcelist=/dev/null -o Dir::Etc::sourceparts=/dev/null install -y --no-install-recommends "$directory/"*.deb
rm -rf "$directory" /var/log/apt /var/log/dpkg.log /var/log/alternatives.log /var/cache/ldconfig/aux-cache /var/lib/apt/lists/* /var/cache/apt/archives/*.deb
