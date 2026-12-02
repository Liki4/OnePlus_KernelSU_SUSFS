#!/usr/bin/env bash
set -euo pipefail

target=$(cd "$(dirname "$0")" && pwd)
common=$(realpath "${1:?expected ACK common checkout}")
profile=${2:?expected features, features-guard or features-bbr3}
[[ $profile == features || $profile == features-bbr3 || $profile == features-guard ]]
base=https://raw.githubusercontent.com/WildKernels/kernel_patches/70c394f16d82b0f85a4f07617630d82dde6d203c
[[ $(git -C "$common" rev-parse HEAD) == c4127a25dcf3c8923daffa62632816f6acf0e135 ]]
git -C "$common" diff --quiet HEAD --

tmp=$(mktemp -d)
trap 'rm -r -- "$tmp"' EXIT
cd "$tmp"
while read -r digest path; do
  mkdir -p "$(dirname "$path")"
  curl -fsSL --retry 3 "$base/$path" -o "$path"
done < "$target/patches.sha256"
sha256sum --check "$target/patches.sha256"

while read -r digest path; do
  # Only the diagnostic BBRv3 backport needs a line of context fuzz.
  fuzz=0
  if [[ $path == common/bbrv3/* ]]; then
    [[ $profile == features-bbr3 ]] || continue
    fuzz=1
  fi
  patch -d "$common" -p1 --forward --batch --no-backup-if-mismatch --fuzz="$fuzz" < "$path"
done < "$target/patches.sha256"
patch -d "$common" -p1 --forward --batch --no-backup-if-mismatch --fuzz=0 < "$target/ntsync-device-policy.patch"
patch -d "$common" -p1 --forward --batch --no-backup-if-mismatch --fuzz=0 < "$target/sdp-opt-in.patch"
git -C "$common" diff --exit-code HEAD -- fs/unicode
if [[ $profile != features-bbr3 ]]; then
  git -C "$common" diff --exit-code HEAD -- include/linux/tcp.h include/net/tcp.h net/ipv4
fi
if [[ $profile == features-guard ]]; then
  bash "$target/apply-guard.sh" "$common"
fi
