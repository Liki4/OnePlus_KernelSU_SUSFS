#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 4 || ( $1 != smoke && $1 != btf && $1 != ksun && $1 != pie && $1 != fq-pie && $1 != tmpfs && $1 != cake ) ]]; then
  echo "Usage: $0 {smoke|btf|ksun|pie|fq-pie|tmpfs|cake} Image extracted-system-module-directory new-serial-log" >&2
  exit 2
fi
mode=$1
image=$(realpath "$2")
modules=$(realpath "$3")
log=$(realpath -m "$4")
[[ ! -e "$log" && ! -L "$log" ]] || { echo "Refusing to overwrite $log" >&2; exit 1; }
src=$(cd "$(dirname "$0")" && pwd)
ack=$(realpath "${ACK_SRC:?set ACK_SRC to the r43 common checkout}")
out=$(realpath "${ACK_OUT:?set ACK_OUT to the prepared arm64 Kbuild output}")
clang=$(command -v "${CLANG:-clang}")
qemu=$(command -v "${QEMU:-qemu-system-aarch64}")
tmp=$(mktemp -d)
trap 'rm -r -- "$tmp"' EXIT
cd "$tmp"
mods=(libarc4 rfkill bluetooth tls)
for mod in "${mods[@]}"; do cp "$modules/$mod.ko" .; done
sha256sum --check "$src/modules.sha256"

probe="$src/$mode-init.c"
flags=()
if [[ $mode == smoke && ${R7_DEFAULTS:-0} == 1 ]]; then flags=(-DPROBE_R7); fi
if [[ $mode == fq-pie ]]; then
  probe="$src/pie-init.c"
  flags=(-DPROBE_FQ_PIE)
fi
"$clang" "${flags[@]}" --target=aarch64-linux-gnu -fuse-ld=lld -Os -static -fno-stack-protector \
  -fno-builtin -nostdlib -nostdinc -I"$ack/tools/include/nolibc" \
  -isystem "$("$clang" -print-resource-dir)/include" -isystem "$out/usr/include" \
  -o init "$probe"
{
  printf '%s\n' 'dir /dev 0755 0 0' 'dir /sys 0755 0 0' 'dir /proc 0755 0 0' \
    'dir /mnt 0755 0 0' 'nod /dev/console 0600 0 0 c 5 1' \
    'nod /dev/ttyAMA0 0600 0 0 c 204 64' 'file /init init 0755 0 0'
  for mod in "${mods[@]}"; do echo "file /$mod.ko $mod.ko 0444 0 0"; done
} > initrd.list
"$out/usr/gen_init_cpio" initrd.list | gzip -1 > initrd.gz
sha256sum "$image"
timeout 140 "$qemu" -M virt,gic-version=3 -cpu max -accel tcg -m 1024 -smp 2 \
  -nodefaults -nographic -no-reboot -nic none -monitor none -serial stdio \
  -kernel "$image" -initrd initrd.gz \
  -append 'console=ttyAMA0 earlycon=pl011,0x9000000 rdinit=/init loglevel=6 kvm-arm.mode=none' \
  > "$log" 2>&1
tr -d '\r' < "$log" > serial.txt
if [[ $mode == smoke ]]; then
  grep '^OP13-' serial.txt
  grep -qx OP13-SMOKE-PASSED serial.txt
elif [[ $mode == ksun ]]; then
  grep '^OP13-' serial.txt
  grep -qx OP13-KSUN-SUSFS-PASSED serial.txt
elif [[ $mode == pie || $mode == fq-pie || $mode == tmpfs || $mode == cake ]]; then
  label=${mode^^}
  grep -E "^($label-|OP13-$label-)" serial.txt
  grep -Fxq "OP13-$label-PASSED" serial.txt
else
  grep '^BTF-' serial.txt
  grep -qx BTF-PROBE-DONE serial.txt
  for mod in "${mods[@]}"; do
    grep -Fqx "BTF-RESULT /$mod.ko loaded=1 readable_v1=1" serial.txt || {
      echo "Module BTF acceptance failed for $mod; see $log" >&2
      exit 1
    }
  done
fi
