#!/bin/bash
# Pack a build into release assets: a .dat pair and two archives per variant.
# Archives get fixed dates and owners, so the same lists give the same bytes
# and an unchanged night doesn't make a new release.
#   tools/package.sh dist out
set -euo pipefail
dist=${1:?dist}; out=${2:?out}
mkdir -p "$out"
pack() {
  tar -C "$1" --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner -cf - "$2" | gzip -n > "$3"
}
for variant in $(ls "$dist"); do
  cp "$dist/$variant/geosite.dat" "$out/geosite-$variant.dat"
  cp "$dist/$variant/geoip.dat" "$out/geoip-$variant.dat"
  pack "$dist/$variant" mihomo "$out/mihomo-$variant.tar.gz"
  pack "$dist/$variant" text "$out/text-$variant.tar.gz"
done
(cd "$out" && sha256sum -- * > SHA256SUMS)
