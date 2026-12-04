#!/usr/bin/env bash
# apply-r5-bbr3.sh: apply the pinned upstream BBRv3 backport plus the
# zero-fuzz Android-KABI adapter (r5-bbr3-kabi.patch) to a post-r4 ACK tree.
#
# Usage: bash apply-r5-bbr3.sh /path/to/r4-common
#
# The target must be a post-r4 tree (r4 patches already applied, KSUN/SUSFS
# present) that does not yet contain tcp_bbr3.c. The upstream patch is the
# immutable pin already recorded in patches.sha256; the adapter patch is
# repo-local and applied with zero fuzz. Any reject aborts the script.
set -euo pipefail

target=$(cd "$(dirname "$0")" && pwd)
common=$(realpath "${1:?expected post-r4 ACK common tree}")
base=https://raw.githubusercontent.com/WildKernels/kernel_patches/70c394f16d82b0f85a4f07617630d82dde6d203c
bbr3_path=common/bbrv3/0001-net-tcp-backport-BBRv3-to-android15-6.6.patch
bbr3_sha=b1d39b1469a7cfb4ce800cba6e21526b99985791e981d57c49c5db1b003008b6

# unique r4 marker: the r4 patch train adds the OPlus SDP 900 mA driver
# (CONFIG_OPLUS_SDP_900MA in drivers/misc/Kconfig), and the post-KSUN
# fallback version lines must be present.
grep -qxF 'KSU_VERSION_FALLBACK := 33355' "$common/drivers/kernelsu/Kbuild"
grep -qxF 'KSU_VERSION_TAG_FALLBACK := v3.4.2' "$common/drivers/kernelsu/Kbuild"
grep -qxF 'config OPLUS_SDP_900MA' "$common/drivers/misc/Kconfig"
test -f "$common/drivers/misc/oplus_sdp_900ma.c"
# shellcheck disable=SC2016  # literal text matched with grep -qxF, no expansion wanted
sdp_makefile_line='obj-$(CONFIG_OPLUS_SDP_900MA)	+= oplus_sdp_900ma.o'
grep -qxF "$sdp_makefile_line" "$common/drivers/misc/Makefile"

# absence of tcp_bbr3.c: refuse to double-apply
[[ ! -e "$common/net/ipv4/tcp_bbr3.c" && ! -L "$common/net/ipv4/tcp_bbr3.c" ]]

tmp=$(mktemp -d)
trap 'rm -r -- "$tmp"' EXIT
cd "$tmp"
curl -fsSL --retry 3 "$base/$bbr3_path" -o bbrv3.patch
echo "$bbr3_sha  bbrv3.patch" | sha256sum --check --strict

# upstream backport (needs one line of context fuzz on this ACK); rejects fail
patch -d "$common" -p1 --forward --batch --no-backup-if-mismatch --fuzz=1 < bbrv3.patch
# repo-local KABI adapter, exact zero-fuzz application
patch -d "$common" -p1 --forward --batch --no-backup-if-mismatch --fuzz=0 < "$target/r5-bbr3-kabi.patch"
