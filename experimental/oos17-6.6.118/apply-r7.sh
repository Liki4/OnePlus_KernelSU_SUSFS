#!/usr/bin/env bash
# Add only the r7 delta, after the complete r6 train and before olddefconfig.
set -euo pipefail
s=$(realpath "${1:?expected post-r6 r43 common tree}")
t=$(cd "$(dirname "$0")" && pwd)
rev=8a39172af1c1f96d93f41c865cd0ff1ab7e762f2
base="https://raw.githubusercontent.com/WildKernels/kernel_patches/$rev/common"
[[ $(git -C "$s" rev-parse HEAD) == cfe96e1b603c6dbc4e916e54e30ef4b984326e0a ]]
[[ ! -e $s/block/adios.c && ! -L $s/block/adios.c ]]
grep -qx 'KSU_VERSION_FALLBACK := 33355' "$s/drivers/kernelsu/Kbuild"
grep -q '^#if defined(CONFIG_CC_HAS_COUNTED_BY) && !defined(__GENKSYMS__)' "$s/include/linux/compiler_types.h"
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
fetch() {
  local path=$1 file=$2 sha=$3
  mkdir "$work/$file"
  curl --proto '=https' --proto-redir '=https' -fsSL --retry 2 "$base/$path" -o "$work/$file/upstream.patch"
  printf '%s  %s\n' "$sha" "$work/$file/upstream.patch" | sha256sum -c -
}
fetch adios/adios_ioscheduler_6.6.patch adios 7e1ebb1010d132ee1f3a597ccbc38fe6e6a09c238047f04f87c959a77569a3ab
fetch droidspaces/fix_anon_dev_order_6.6.patch anon 27db36217df2378ec293c05a2454a9f146a10286277d05ef13e3df1ed0c1bafe
# r43 has a different elevator_get_default(). Preserve its queue opt-outs and
# fallback when the ADIOS elevator isn't registered. See r7-defaults.patch.
sed '/^diff --git a\/block\/elevator\.c /,$d' "$work/adios/upstream.patch" > "$work/adios-source.patch"
for f in "$work/adios-source.patch" "$work/anon/upstream.patch" "$t/r7-defaults.patch" "$t/r7-hmbird-default.patch" "$t/r7-usb.patch"; do
  patch -d "$s" -p1 --batch --forward --fuzz=0 --no-backup-if-mismatch < "$f"
done
git -C "$s" diff --exit-code HEAD -- fs/unicode kernel/module/main.c kernel/bpf/btf.c
