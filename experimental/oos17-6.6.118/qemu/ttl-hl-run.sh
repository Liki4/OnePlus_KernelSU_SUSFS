#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 3 ]]; then
  echo "Usage: $0 r2-rc1-Image candidate-Image new-evidence-directory" >&2
  exit 2
fi
control=$(realpath "$1")
candidate=$(realpath "$2")
evidence=$(realpath -m "$3")
[[ ! -e $evidence && ! -L $evidence ]] || { echo "Evidence directory must be new" >&2; exit 1; }
mkdir -m 700 "$evidence"
src=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -r -- "$tmp"' EXIT
qemu=$(command -v "${QEMU:-qemu-system-aarch64}")
test -x "${ACK_OUT:?set ACK_OUT to the prepared arm64 output}/usr/gen_init_cpio"
go version > "$evidence/go-version.txt"
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -trimpath -o "$tmp/init" "$src/ttl-hl-init.go"
python3 "$src/ttl-hl-guest.py" "$tmp" > "$tmp/guest.list"
"$ACK_OUT/usr/gen_init_cpio" "$tmp/guest.list" | gzip -1 > "$evidence/guest.gz"
sha256sum "$control" "$candidate" "$evidence/guest.gz" > "$evidence/inputs.sha256"
for mode in control candidate; do
  image=$control
  [[ $mode != candidate ]] || image=$candidate
  serial="$evidence/$mode.log"
  timeout 100 "$qemu" -M virt,gic-version=3 -cpu max -accel tcg -m 512 -smp 2 \
    -nodefaults -nographic -no-reboot -nic none -monitor none -serial stdio \
    -kernel "$image" -initrd "$evidence/guest.gz" \
    -append "console=ttyAMA0 rdinit=/init loglevel=5 kvm-arm.mode=none ttl_hl_test=$mode" > "$serial" 2>&1
  tr -d '\r' < "$serial" > "$tmp/serial.txt"
  grep -E '^(TTL-HL-|OP13-TTL-HL-)' "$tmp/serial.txt"
  grep -Fxq "OP13-TTL-HL-${mode^^}-PASSED" "$tmp/serial.txt"
done
