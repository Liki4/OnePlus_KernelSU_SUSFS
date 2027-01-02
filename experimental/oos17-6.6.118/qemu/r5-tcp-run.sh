#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 3 ]]; then
  echo "Usage: $0 r4-userns-Image r5-Image new-evidence-directory" >&2
  exit 2
fi
control=$(realpath "$1")
candidate=$(realpath "$2")
src=$(cd "$(dirname "$0")" && pwd)
ack=$(realpath "${ACK_SRC:?}")
out=$(realpath "${ACK_OUT:?prepared UAPI and gen_init_cpio}")
clang=$(command -v "${CLANG:-clang}")
qemu=$(command -v "${QEMU:-qemu-system-aarch64}")
mkdir -m 700 -- "$3"
cd "$3"
"$clang" --target=aarch64-linux-gnu -fuse-ld=lld -Os -static -fno-stack-protector \
  -fno-builtin -nostdlib -nostdinc -I"$ack/tools/include/nolibc" \
  -isystem "$("$clang" -print-resource-dir)/include" -isystem "$out/usr/include" \
  -o r5-tcp "$src/r5-tcp.c"
printf '%s\n' 'dir /dev 0755 0 0' 'nod /dev/console 0600 0 0 c 5 1' \
  'nod /dev/ttyAMA0 0600 0 0 c 204 64' 'file /init r5-tcp 0755 0 0' > guest.list
"$out/usr/gen_init_cpio" guest.list | gzip -1 > guest.gz
sha256sum "$control" "$candidate" guest.gz r5-tcp > inputs.sha256
for role in control candidate; do
  image=$control; expected=ABSENT
  if [[ $role == candidate ]]; then image=$candidate; expected=PASSED; fi
  args=''
  if [[ $role == candidate && ${BBR3_DEFAULT:-0} == 1 ]]; then args=' -- bbr3-default'; fi
  timeout 220 "$qemu" -M virt,gic-version=3 -cpu max -accel tcg -m 512 -smp 2 \
    -nodefaults -nographic -no-reboot -nic none -monitor none -serial stdio \
    -kernel "$image" -initrd guest.gz \
    -append "console=ttyAMA0 rdinit=/init loglevel=4 kvm-arm.mode=none$args" > "$role.log" 2>&1
  tr -d '\r' < "$role.log" > "$role.txt"
  grep '^R5-TCP ' "$role.txt"
  grep -Fx "OP13-R5-TCP-BBR3-$expected" "$role.txt"
  if grep -Ei 'BUG:|Oops:|WARNING: CPU:|Kernel panic|R5-TCP-FAIL' "$role.txt"; then exit 1; fi
done
sha256sum -c inputs.sha256
