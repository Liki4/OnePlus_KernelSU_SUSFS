#!/usr/bin/env bash
set -euo pipefail

target=$(cd "$(dirname "$0")" && pwd)
common=$(realpath "${1:?expected r37 common source with the features profile applied}")
rev=48d9fdea643bcb41d204541400e9d8656b97a54f
dest="$common/security/baseband-guard"
[[ ! -e "$dest" && ! -L "$dest" ]]
grep -q '^#define DEFINE_LSM(lsm)' "$common/include/linux/lsm_hooks.h"
grep -qx 'source "security/Kconfig.hardening"' "$common/security/Kconfig"
tmp=$(mktemp -d)
trap 'rm -r -- "$tmp"' EXIT
curl -fsSL --retry 3 "https://codeload.github.com/vc-teahouse/Baseband-guard/tar.gz/$rev" -o "$tmp/guard.tar.gz"
echo "7345d95042796c1ad6c5f3c26f5f87d607b87184d284b4207675f8c9130b7383  $tmp/guard.tar.gz" | sha256sum -c -
tar -xzf "$tmp/guard.tar.gz" -C "$tmp"
src="$tmp/Baseband-guard-$rev"
mkdir -p "$dest/tracing"
cp "$src"/*.[ch] "$src"/{Kconfig,LICENSE} "$dest/"
cp "$src"/tracing/*.[ch] "$dest/tracing/"
cp "$target/guard.Kbuild" "$dest/Kbuild"
patch -d "$dest" -p1 --forward --batch --no-backup-if-mismatch --fuzz=0 < "$target/guard-r37.patch"
printf '\nobj-$(CONFIG_BBG) += baseband-guard/\n' >> "$common/security/Makefile"
sed -i '/^source "security\/Kconfig.hardening"$/i source "security/baseband-guard/Kconfig"' "$common/security/Kconfig"
