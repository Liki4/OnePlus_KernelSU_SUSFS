#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 3 ]]; then
  echo "Usage: $0 no-ntsync-Image ntsync-Image new-evidence-directory" >&2
  exit 2
fi
control=$(realpath "$1")
candidate=$(realpath "$2")
evidence=$(realpath -m "$3")
mkdir -m 700 "$evidence"
src=$(cd "$(dirname "$0")" && pwd)
ack=$(realpath "${ACK_SRC:?set ACK_SRC to r37 source}")
out=$(realpath "${ACK_OUT:?set ACK_OUT to a build with the backported usr/include/linux/ntsync.h}")
clang=$(command -v "${CLANG:-clang}")
qemu=$(command -v "${QEMU:-qemu-system-aarch64}")
"$clang" --target=aarch64-linux-gnu -fuse-ld=lld -Os -static -fno-stack-protector -fno-builtin -nostdlib -nostdinc \
  -I"$ack/tools/include/nolibc" -isystem "$("$clang" -print-resource-dir)/include" -isystem "$out/usr/include" -o "$evidence/init" "$src/ntsync-init.c"
# Keep paths in gen_init_cpio input relative, including for evidence paths with spaces.
(cd "$evidence" && "$out/usr/gen_init_cpio" <(printf '%s\n' 'dir /dev 0755 0 0' 'dir /sys 0755 0 0' 'dir /proc 0755 0 0' 'nod /dev/console 0600 0 0 c 5 1' 'nod /dev/ttyAMA0 0600 0 0 c 204 64' 'file /init init 0755 0 0') | gzip -1 > guest.gz)
sha256sum "$control" "$candidate" "$evidence/guest.gz" > "$evidence/inputs.sha256"
for role in control candidate; do
  image=$control; want=ABSENT
  if [[ $role == candidate ]]; then image=$candidate; want=PASSED; fi
  log="$evidence/$role.log"
  timeout 40 "$qemu" -M virt,gic-version=3 -cpu max -accel tcg -m 512 -smp 2 -nodefaults -nographic -no-reboot -nic none \
    -monitor none -serial stdio -kernel "$image" -initrd "$evidence/guest.gz" -append 'console=ttyAMA0 rdinit=/init loglevel=4 kvm-arm.mode=none' > "$log" 2>&1
  tr -d '\r' < "$log" > "$evidence/$role.txt"
  grep -E '^(OP13-NTSYNC-|NTSYNC-)' "$evidence/$role.txt"
  grep -Fxq "OP13-NTSYNC-$want" "$evidence/$role.txt"
done
