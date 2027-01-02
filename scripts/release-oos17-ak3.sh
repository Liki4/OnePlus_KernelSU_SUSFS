#!/usr/bin/env bash
# Only accept the six current-run AK3 packages. Check all digests again on the draft.
set -euo pipefail

if [[ $# != 1 ]]; then
  echo "Usage: bash release-oos17-ak3.sh AK3_DIST_DIR" >&2
  exit 2
fi
dir=$(realpath "$1")
: "${GH_TOKEN:?}" "${GH_REPO:?}" "${GITHUB_SHA:?}"
tag=ksun-v3.5.0-33808
new_name=Liki4Kernel_OP13_A17_300_202_android15-6.6.118_KSUN_33808_SuSFS_v2.4.0_r7-rc1.zip
assets=(
  Liki4Kernel_OP13-CPH_A15_android15-6.6.56_KSUN_33808_SuSFS_v2.4.0.zip
  Liki4Kernel_OP13-CPH_A15_android15-6.6.89_KSUN_33808_SuSFS_v2.4.0.zip
  Liki4Kernel_OP13_A15_android15-6.6.30_KSUN_33808_SuSFS_v2.4.0.zip
  Liki4Kernel_OP13_A16_android15-6.6.118_KSUN_33808_SuSFS_v2.4.0.zip
  Liki4Kernel_OP13_A16_android15-6.6.89_KSUN_33808_SuSFS_v2.4.0.zip
  "$new_name"
)

# A filename alone does not prove that the Image was rebuilt.
python3 -I - "$dir" "${assets[@]}" <<'PY'
import hashlib
from pathlib import Path
import sys
import zipfile

seen = set()
for name in sys.argv[2:]:
    path = Path(sys.argv[1]) / name
    if not path.is_file() or path.is_symlink():
        raise SystemExit(f'missing new candidate zip: {name}')
    with zipfile.ZipFile(path) as package:
        files = package.namelist()
        image = package.read('Image') if files.count('Image') == 1 else b''
        if b'v3.5.0\0' not in image:
            raise SystemExit(f'{name}: expected one KSUN v3.5.0 Image')
        model, os_version, kernel = name.split('_')[1:4]
        if os_version == 'A17':
            metadata = 'OP13-6.6.118_A17_300.txt'
            expected = {'ksu_type=KSUN', 'ksu_version=33808', 'susfs_version=v2.4.0',
                        'profile=ksun-susfs-r7-rc1', 'module_signers=r43,r37'}
        else:
            metadata = f'{model}-{kernel.removeprefix("android15-")}_{os_version}.txt'
            expected = {kernel, os_version, 'KSUN', '33808', 'v2.4.0'}
        if files.count(metadata) != 1 or not expected.issubset(package.read(metadata).decode().splitlines()):
            raise SystemExit(f'{name}: missing or mismatched {metadata}')
        digest = hashlib.sha256(image).digest()
        if digest in seen:
            raise SystemExit(f'{name}: duplicate Image')
        seen.add(digest)
PY
(cd "$dir" && sha256sum "${assets[@]}") > "$dir/release.sha256"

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

notes="$dir/release-notes.md"
{
  echo "KernelSU-Next v3.5.0 (33808) + SUSFS v2.4.0 for the OnePlus 13. All six AK3 packages were built in this run."
  echo
  echo "New in this release: \`$new_name\` for CPH2653 GLO on \`17.0.2.300(EX01)\` or \`17.0.1.202(EX01)\`"
  echo "(BBRv3, ThinLTO, Oryon tuning, ADIOS, OGKI HMBIRD auto-start, USB-ADB Gate, SDP 900 mA request)."
  echo "The BBRv3 default affects newly created connections only, unless a socket"
  echo "overrides its congestion control explicitly."
  echo
  echo "SHA256:"
  echo
  echo '```'
  cat "$dir/release.sha256"
  echo '```'
  echo
  echo "Install from Android on the active slot only. Do not select the inactive slot."
  echo "Keep a backup of the boot image for your exact firmware. An older .202-only"
  echo "kernel is not a rollback for .300. This hosted rebuild is distinct from the"
  echo "[locally tested image](https://github.com/$GH_REPO/blob/$GITHUB_SHA/docs/OOS17-R7-RC1-TEST.md);"
  echo "it makes no hardware, performance or split module BTF parity claims."
} > "$notes"

gh release create "$tag" --draft --target "$GITHUB_SHA" --repo "$GH_REPO" \
  --title "KernelSU-Next v3.5.0 (33808) + SUSFS v2.4.0" --notes-file "$notes" \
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
