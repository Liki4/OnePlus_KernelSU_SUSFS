#!/usr/bin/env bash
set -euo pipefail

target=$(cd "$(dirname "$0")" && pwd)
common=$(realpath "${1:?expected post-KSUN ACK common checkout}")
base=https://raw.githubusercontent.com/WildKernels/kernel_patches/70c394f16d82b0f85a4f07617630d82dde6d203c
[[ $(git -C "$common" rev-parse HEAD) == c4127a25dcf3c8923daffa62632816f6acf0e135 ]]
grep -qxF 'KSU_VERSION_FALLBACK := 33355' "$common/drivers/kernelsu/Kbuild"
grep -qxF 'KSU_VERSION_TAG_FALLBACK := v3.4.2' "$common/drivers/kernelsu/Kbuild"
[[ ! -e "$common/drivers/misc/ntsync.c" && ! -L "$common/drivers/misc/ntsync.c" ]]
[[ ! -e "$common/security/baseband-guard" && ! -L "$common/security/baseband-guard" ]]

tmp=$(mktemp -d)
trap 'rm -r -- "$tmp"' EXIT
cd "$tmp"
while read -r digest path; do
  mkdir -p "$(dirname "$path")"
  curl -fsSL --retry 3 "$base/$path" -o "$path"
done < "$target/r4-patches.sha256"
sha256sum --check "$target/r4-patches.sha256"

while read -r digest path; do
  patch -d "$common" -p1 --forward --batch --no-backup-if-mismatch --fuzz=0 < "$path"
done < "$target/r4-patches.sha256"
# Repo-local r4-sysvipc-kabi.patch is the r37-adapted form of upstream
# common/droidspaces/fix_sysvipc_kabi_6_7_8.patch (pinned SHA-256
# 1003d40a770dd0cfde412f3d9cbcf44c85f459be64fd87798314793a31d3de67); upstream
# context does not match because r37 places CONFIG_RV after KABI slot 8.
patch -d "$common" -p1 --forward --batch --no-backup-if-mismatch --fuzz=0 < "$target/r4-sysvipc-kabi.patch"
patch -d "$common" -p1 --forward --batch --no-backup-if-mismatch --fuzz=0 < "$target/r4-midas-comm.patch"
patch -d "$common" -p1 --forward --batch --no-backup-if-mismatch --fuzz=0 < "$target/ntsync-device-policy.patch"
patch -d "$common" -p1 --forward --batch --no-backup-if-mismatch --fuzz=0 < "$target/sdp-opt-in.patch"
patch -d "$common" -p1 --forward --batch --no-backup-if-mismatch --fuzz=0 < "$target/r4-sdp-properties.patch"
bash "$target/apply-guard.sh" "$common"
