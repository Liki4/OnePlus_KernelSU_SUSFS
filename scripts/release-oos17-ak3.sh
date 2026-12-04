#!/usr/bin/env bash
# Publish the v2.4.0-r5 AK3 release: exactly the five byte-unchanged v2.4.0-r4
# packages plus the new r6 .202 candidate zip. Draft first, verify remote asset
# names and digests against the local rows, publish only on exact match.
# Asset integrity downloads only: no A15/A16 rebuilds or retests happen here.
set -euo pipefail

if [[ $# != 1 ]]; then
  echo "Usage: bash release-oos17-ak3.sh AK3_DIST_DIR" >&2
  exit 2
fi
dir=$(realpath "$1")
: "${GH_TOKEN:?}" "${GH_REPO:?}" "${GITHUB_SHA:?}"
tag=v2.4.0-r5
old_tag=v2.4.0-r4
T="$(cd "$(dirname "$0")" && pwd)/../experimental/oos17-6.6.118"
new_name=Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0_r6-rc1.zip

mapfile -t old_assets < <(awk '{print $2}' "$T/v2.4.0-r4-ak3.sha256")
[[ ${#old_assets[@]} == 5 ]] || { echo "pinned r4 sums file must list exactly 5 assets" >&2; exit 1; }
assets=("${old_assets[@]}" "$new_name")

test -f "$dir/$new_name" || { echo "missing new candidate zip: $dir/$new_name" >&2; exit 1; }

# refuse to clobber an existing tag or release
if gh api "repos/$GH_REPO/git/matching-refs/tags/$tag" | jq -e --arg ref "refs/tags/$tag" 'all(.[]; .ref != $ref)' >/dev/null; then
  :
else
  echo "tag $tag already exists; refusing to clobber" >&2
  exit 1
fi
if gh release view "$tag" --repo "$GH_REPO" >/dev/null 2>&1; then
  echo "release $tag already exists; refusing to clobber" >&2
  exit 1
fi

# fetch the five historical assets, one explicit name at a time, verify pinned digests
cp "$T/v2.4.0-r4-ak3.sha256" "$dir/old.sha256"
for name in "${old_assets[@]}"; do
  test -f "$dir/$name" || gh release download "$old_tag" --repo "$GH_REPO" --pattern "$name" --dir "$dir"
done
(cd "$dir" && sha256sum -c old.sha256)

# exactly six local digest rows: five pinned old (unchanged bytes) plus the new build
sha256sum "$dir/$new_name" | sed "s|  .*/|  |" > "$dir/new.sha256"
cat "$dir/old.sha256" "$dir/new.sha256" > "$dir/release.sha256"
test "$(wc -l < "$dir/release.sha256")" = 6

notes="$dir/release-notes.md"
{
  echo "KernelSU-Next + SUSFS v2.4.0 AnyKernel3 snapshots for the OnePlus 13."
  echo
  echo "New in this release: \`$new_name\` for CPH2653 GLO on \`CPH2653_17.0.1.202(EX01)\` only"
  echo "(BBRv3 default congestion control, ThinLTO, Oryon tuning, opt-in OGKI HMBIRD)."
  echo "The BBRv3 default affects newly created connections only, unless a socket"
  echo "overrides its congestion control explicitly."
  echo "The five Android 15/16 packages are byte-unchanged re-uploads of the verified"
  echo "v2.4.0-r4 assets; no rebuild or retest of those targets was performed or needed."
  echo
  echo "SHA256:"
  echo
  echo '```'
  cat "$dir/release.sha256"
  echo '```'
  echo
  echo "The .202 candidate is a hosted snapshot build: it carries no BTF-parity, runtime,"
  echo "phone or performance validation claims. Fallback options are the previous"
  echo "phone-tested local r5 .202 build or the original same-firmware boot image per"
  echo "the [previous r5 temporary-boot and rollback guide](https://github.com/$GH_REPO/blob/$GITHUB_SHA/docs/OOS17-R5-RC1-TEST.md);"
  echo "that guide documents r5, not a test of this r6 snapshot. AnyKernel3 flashes the"
  echo "slot the kernel is currently installed on; do not flash other targets."
} > "$notes"

for name in "${assets[@]}"; do
  test -f "$dir/$name" || { echo "missing asset $name" >&2; exit 1; }
done

gh release create "$tag" --draft --target "$GITHUB_SHA" --repo "$GH_REPO" \
  --title "KernelSU-Next + SUSFS v2.4.0 r5" --notes-file "$notes" \
  "${assets[@]/#/$dir/}"

# verify the draft: remote asset names and sha256 digests must equal the six local rows
gh release view "$tag" --repo "$GH_REPO" --json assets,isDraft \
  --jq '.assets[] | .digest[7:] + "  " + .name' | LC_ALL=C sort > "$dir/remote.sha256"
is_draft=$(gh release view "$tag" --repo "$GH_REPO" --json isDraft --jq '.isDraft')
test "$is_draft" = "true" || { echo "remote release is not a draft; refusing to publish" >&2; exit 1; }
LC_ALL=C sort "$dir/release.sha256" > "$dir/local.sorted.sha256"
if ! diff -u "$dir/local.sorted.sha256" "$dir/remote.sha256"; then
  echo "draft assets do not match local digests; leaving draft $tag unpublished" >&2
  exit 1
fi

gh release edit "$tag" --draft=false --repo "$GH_REPO"
echo "published $tag with exactly 6 verified assets"
