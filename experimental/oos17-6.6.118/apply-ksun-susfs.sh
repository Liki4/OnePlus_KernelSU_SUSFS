#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 ]]; then
  echo "Usage: bash apply-ksun-susfs.sh <ack-common-dir>" >&2
  exit 2
fi

common=$(realpath "$1")
target=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$target/../.." && pwd)
expected_common=cfe96e1b603c6dbc4e916e54e30ef4b984326e0a
ksun_commit=11c5ff88ed5da6dde1ffef055335352a37c36ae6
susfs_commit=27dd26e169d1ccec7b4d48bb2d157aaa90bb18a5
ksun_sha256=f8c9af19332c8a8eccce14dee8f364cefcea7c0165d96424026a1d8bdc1f07fe
susfs_sha256=d886c2647981a3afe92e2200feb43f2e644675235786fae6e6c2309605e247ad

git -C "$common" rev-parse --is-inside-work-tree >/dev/null 2>&1 || {
  echo "ERROR: $common is not the ACK common git checkout" >&2; exit 1;
}
[[ $(git -C "$common" rev-parse HEAD) == "$expected_common" ]] || {
  echo "ERROR: ACK common HEAD must be $expected_common" >&2; exit 1;
}
git -C "$common" diff --quiet HEAD -- || {
  echo "ERROR: ACK common checkout must be clean" >&2; exit 1;
}

tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir "$tmp/ksun" "$tmp/susfs"

if [[ -n ${KSUN_SRC:-} ]]; then
  if git -C "$KSUN_SRC" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git -C "$KSUN_SRC" cat-file -e "$ksun_commit^{commit}"
    git -C "$KSUN_SRC" archive "$ksun_commit" | tar -x -C "$tmp/ksun"
  else
    cp -a "$KSUN_SRC"/. "$tmp/ksun/"
  fi
else
  curl -fLsS --retry 3 "https://codeload.github.com/KernelSU-Next/KernelSU-Next/tar.gz/$ksun_commit" -o "$tmp/ksun.tar.gz"
  echo "$ksun_sha256  $tmp/ksun.tar.gz" | sha256sum -c -
  tar -xzf "$tmp/ksun.tar.gz" --strip-components=1 -C "$tmp/ksun"
fi
[[ -d $tmp/ksun/kernel && -d $tmp/ksun/uapi ]] || { echo "ERROR: KSUN source tree is incomplete" >&2; exit 1; }

patch -d "$tmp/ksun" -p1 --forward --batch --fuzz=0 < "$repo/patches/ksun-33808-susfs-v2.4.0.patch"
if find "$tmp/ksun/kernel" -name '*.rej' -print -quit | grep -q .; then
  echo "ERROR: KSUN SUSFS patch left rejects" >&2
  exit 1
fi

# The archive has no Git metadata. Pin both values returned to Manager.
sed -i 's/^KSU_VERSION_FALLBACK := .*/KSU_VERSION_FALLBACK := 33808/' "$tmp/ksun/kernel/Kbuild"
grep -qxF 'KSU_VERSION_FALLBACK := 33808' "$tmp/ksun/kernel/Kbuild"
sed -i 's/^KSU_VERSION_TAG_FALLBACK := v0\.0\.1$/KSU_VERSION_TAG_FALLBACK := v3.5.0/' "$tmp/ksun/kernel/Kbuild"
grep -qxF 'KSU_VERSION_TAG_FALLBACK := v3.5.0' "$tmp/ksun/kernel/Kbuild"

# kernel/include/uapi is a symlink to ../../uapi in the upstream archive.  Copy
# the real headers in its place because only kernel/ is installed in-tree and
# Kleaf sandboxing must not depend on external symlinks.
rm -f "$tmp/ksun/kernel/include/uapi"
mkdir -p "$tmp/ksun/kernel/include/uapi"
cp -a "$tmp/ksun/uapi"/. "$tmp/ksun/kernel/include/uapi/"
rm -rf "$common/drivers/kernelsu"
mkdir -p "$common/drivers/kernelsu"
cp -a "$tmp/ksun/kernel"/. "$common/drivers/kernelsu/"

if ! grep -qxF 'obj-$(CONFIG_KSU) += kernelsu/' "$common/drivers/Makefile"; then
  printf '\nobj-$(CONFIG_KSU) += kernelsu/\n' >> "$common/drivers/Makefile"
fi
if ! grep -qxF 'source "drivers/kernelsu/Kconfig"' "$common/drivers/Kconfig"; then
  sed -i '/^endmenu$/i source "drivers/kernelsu/Kconfig"' "$common/drivers/Kconfig"
fi

if [[ -n ${SUSFS_SRC:-} ]]; then
  if git -C "$SUSFS_SRC" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git -C "$SUSFS_SRC" cat-file -e "$susfs_commit^{commit}"
    git -C "$SUSFS_SRC" archive "$susfs_commit" | tar -x -C "$tmp/susfs"
  else
    cp -a "$SUSFS_SRC"/. "$tmp/susfs/"
  fi
else
  curl -fLsS --retry 3 "https://gitlab.com/simonpunk/susfs4ksu/-/archive/$susfs_commit/susfs4ksu-$susfs_commit.tar.gz" -o "$tmp/susfs.tar.gz"
  echo "$susfs_sha256  $tmp/susfs.tar.gz" | sha256sum -c -
  tar -xzf "$tmp/susfs.tar.gz" --strip-components=1 -C "$tmp/susfs"
fi

cp -a "$tmp/susfs/kernel_patches/fs"/. "$common/fs/"
cp -a "$tmp/susfs/kernel_patches/include/linux"/. "$common/include/linux/"
patch -d "$common" -p1 --forward --batch --no-backup-if-mismatch --fuzz=1 \
  < "$tmp/susfs/kernel_patches/50_add_susfs_in_gki-android15-6.6.patch"
if find "$common" -name '*.rej' -print -quit | grep -q .; then
  echo "ERROR: SUSFS kernel patch left rejects" >&2
  exit 1
fi
# No BUILD.bazel source-list edit is needed: pinned Kleaf revision
# a4049bc9debc1f1aa10f5846911d2c8d655be8ee defines common_kernel_sources with
# native.glob(["**"]), so drivers/kernelsu/**, fs/susfs.c and include/linux/susfs*.h
# are already part of the sandboxed kernel source filegroup.

echo "Applied KSUN 33808 + SUSFS v2.4.0 to $common"
