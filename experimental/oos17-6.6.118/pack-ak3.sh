#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 2 && $# != 3 ]]; then
  echo "Usage: bash pack-ak3.sh <Image> <out-zip> [ksun-susfs profile, e.g. ksun-susfs-r6-rc1]" >&2
  exit 2
fi

image=$(realpath "$1")
outzip=$(realpath -m "$2")
profile=${3:-ksun-susfs}
if [[ $profile != ksun-susfs && $profile != ksun-susfs-cake && $profile != ksun-susfs-pie && $profile != ksun-susfs-fq-pie && $profile != ksun-susfs-tmpfs && $profile != ksun-susfs-r2-rc1 && $profile != ksun-susfs-r2-ttl-hl && $profile != ksun-susfs-r2-ipset && $profile != ksun-susfs-r2-nat6 && $profile != ksun-susfs-r3-rc1 && $profile != ksun-susfs-r4-rc1 && $profile != ksun-susfs-r4-rc1-userns && $profile != ksun-susfs-r5-rc1 && $profile != ksun-susfs-r6-rc1 && $profile != ksun-susfs-r7-rc1 ]]; then
  echo "ERROR: unsupported profile: $profile" >&2
  exit 2
fi
ak3_commit=e1e9dce98430c5c6f231f7094a8c7f4ecaf50948
[[ -f $image ]] || { echo "ERROR: Image not found: $image" >&2; exit 1; }
[[ ! -e $outzip ]] || { echo "ERROR: refusing to overwrite $outzip" >&2; exit 1; }
python3 -I "$(dirname "$0")/../../scripts/verify-ksun-image.py" "$image"

tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir "$tmp/ak3src" "$tmp/pkg"

if [[ -n ${AK3_SRC:-} ]]; then
  if git -C "$AK3_SRC" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git -C "$AK3_SRC" cat-file -e "$ak3_commit^{commit}"
    git -C "$AK3_SRC" archive "$ak3_commit" | tar -x -C "$tmp/ak3src"
  else
    cp -a "$AK3_SRC"/. "$tmp/ak3src/"
  fi
else
  mkdir "$tmp/ak3repo"
  git -C "$tmp/ak3repo" init -q
  git -C "$tmp/ak3repo" remote add origin https://github.com/WildKernels/AnyKernel3.git
  git -C "$tmp/ak3repo" fetch -q --depth=1 origin "$ak3_commit"
  git -C "$tmp/ak3repo" archive FETCH_HEAD | tar -x -C "$tmp/ak3src"
fi

cp -a "$tmp/ak3src"/. "$tmp/pkg/"
rm -rf "$tmp/pkg/.git" "$tmp/pkg/.github" "$tmp/pkg/.gitignore" "$tmp/pkg/.gitattributes" "$tmp/pkg/README.md"
find "$tmp/pkg" -type f \( -name 'Image' -o -name '*.txt' \) -delete
cp "$image" "$tmp/pkg/Image"
cat > "$tmp/pkg/OP13-6.6.118_A17_300.txt" <<'INFO'
device=OnePlus 13 CPH2653
os=OxygenOS 17.0.2.300 / 17.0.1.202
module_signers=r43,r37
slot=active-only
kernel=6.6.118-android15-8
ksu_type=KSUN
ksu_version=33808
susfs_version=v2.4.0
INFO
if [[ $profile != ksun-susfs ]]; then
  printf 'profile=%s\n' "$profile" >> "$tmp/pkg/OP13-6.6.118_A17_300.txt"
fi

python3 -I - "$tmp/pkg/anykernel.sh" "$profile" "$(dirname "$0")/ak3-active-slot.sh" <<'PY'
import re
import sys
from pathlib import Path
path = Path(sys.argv[1])
profile = sys.argv[2]
text = path.read_text()
kernel_string = 'Liki4Kernel OP13 OOS 17 (.300/.202) KSUN 33808 + SUSFS v2.4.0'
if profile == 'ksun-susfs-cake':
    kernel_string += ' + CAKE (rc1)'
elif profile == 'ksun-susfs-pie':
    kernel_string += ' + PIE (rc1)'
elif profile == 'ksun-susfs-fq-pie':
    kernel_string += ' + FQ-PIE (rc1)'
elif profile == 'ksun-susfs-tmpfs':
    kernel_string += ' + tmpfs xattr/ACL (rc1)'
elif profile == 'ksun-susfs-r2-rc1':
    kernel_string += ' r2-rc1 (CAKE, PIE, FQ-PIE, tmpfs xattr/ACL)'
elif profile == 'ksun-susfs-r2-ttl-hl':
    kernel_string += ' r2 + TTL/HL (rc1)'
elif profile == 'ksun-susfs-r2-ipset':
    kernel_string += ' r2 + IP sets/xt_set (rc1)'
elif profile == 'ksun-susfs-r2-nat6':
    kernel_string += ' r2 + IPv6 NAT/MASQUERADE (rc1)'
elif profile == 'ksun-susfs-r3-rc1':
    kernel_string += ' r3-rc1 (CAKE, PIE, FQ-PIE, tmpfs ACL/xattr, TTL/HL, IP sets, IPv6 NAT)'
elif profile == 'ksun-susfs-r4-rc1':
    kernel_string += ' r4-rc1 (r3 + NTSync, Baseband Guard, opt-in SDP, Droidspaces kernel prerequisites)'
elif profile == 'ksun-susfs-r4-rc1-userns':
    kernel_string += ' r4-rc1-userns (r4 + USER_NS)'
elif profile == 'ksun-susfs-r5-rc1':
    kernel_string += ' r5-rc1 (r4 USER_NS + opt-in OGKI HMBIRD + BBRv3, MLGO trial)'
elif profile == 'ksun-susfs-r6-rc1':
    kernel_string += ' r6-rc1 (BBRv3 default, ThinLTO, Oryon tuning)'
elif profile == 'ksun-susfs-r7-rc1':
    kernel_string += ' r7-rc1 (ADIOS, HMBIRD OGKI, USB-ADB Gate, SDP 900mA, BBRv3)'
values = {
    'do.check_boot_version': '1',
    'do.devicecheck': '1',
    'device.name1': 'OP5D55L1',
    'kernel.string': kernel_string,
    'block': 'boot',
    'is_slot_device': '1',
    'patch_vbmeta_flag': 'auto',
    'no_magisk_check': '1',
}
for key, value in values.items():
    pattern = rf'^{re.escape(key)}=.*$'
    replacement = f'{key}={value}'
    if re.search(pattern, text, re.M):
        text = re.sub(pattern, replacement, text, count=1, flags=re.M)
    else:
        text += '\n' + replacement + '\n'
guard = Path(sys.argv[3]).read_text().rstrip()
anchor = '. tools/ak3-core.sh'
if text.count(anchor) != 1:
    raise SystemExit('unexpected AK3 setup entry point')
path.write_text(text.replace(anchor, guard))
PY
chmod +x "$tmp/pkg/anykernel.sh"
find "$tmp/pkg/tools" -type f -exec chmod +x {} + 2>/dev/null || true

mkdir -p "$(dirname "$outzip")"
if [[ $profile != ksun-susfs-r[567]-rc1 ]] && command -v zip >/dev/null 2>&1; then
  (cd "$tmp/pkg" && zip -q -r -X "$outzip" .)
else
  python3 -I - "$tmp/pkg" "$outzip" "$profile" <<'PY'
import os
import sys
import zipfile
root, output, profile = sys.argv[1:]
with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as zf:
    for base, dirs, files in os.walk(root):
        dirs.sort()
        for name in sorted(files):
            path = os.path.join(base, name)
            rel = os.path.relpath(path, root)
            info = zipfile.ZipInfo(rel)
            mode = os.stat(path).st_mode
            if profile in ('ksun-susfs-r5-rc1', 'ksun-susfs-r6-rc1', 'ksun-susfs-r7-rc1'):
                # Keep executable files executable without recording the builder's umask.
                # The tested r6 Image came from Kbuild with its executable bit set.
                # Preserve that ZIP entry mode even after extraction to a plain file.
                executable = mode & 0o111 or (profile in ('ksun-susfs-r6-rc1', 'ksun-susfs-r7-rc1') and rel == 'Image')
                mode = 0o100755 if executable else 0o100644
            info.external_attr = (mode & 0xffff) << 16
            with open(path, 'rb') as fh:
                zf.writestr(info, fh.read(), zipfile.ZIP_DEFLATED)
PY
fi

python3 -I - "$outzip" <<'PY'
import stat
import sys
import zipfile
required = {
    'Image',
    'anykernel.sh',
    'tools/magiskboot',
    'tools/ak3-core.sh',
    'META-INF/com/google/android/update-binary',
}
with zipfile.ZipFile(sys.argv[1]) as zf:
    names = set(zf.namelist())
    missing = required - names
    if missing:
        raise SystemExit('missing zip entries: ' + ', '.join(sorted(missing)))
    for name in ('anykernel.sh', 'tools/magiskboot', 'tools/ak3-core.sh'):
        mode = zf.getinfo(name).external_attr >> 16
        if not mode & stat.S_IXUSR:
            raise SystemExit(f'{name} is not executable in archive')
print('verified AnyKernel3 archive layout and executable modes')
PY

echo "Wrote $outzip"
