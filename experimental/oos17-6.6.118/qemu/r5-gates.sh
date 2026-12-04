#!/usr/bin/env bash
# Replay the retained .202 fixtures against one candidate; do not contact a phone.
set -euo pipefail
if [[ $# != 3 ]]; then
  echo "Usage: $0 r5-Image artifacts-root fresh-evidence-dir" >&2
  exit 2
fi
image=$(realpath "$1")
a=$(realpath "$2")
e=$(realpath -m "$3")
q=$(cd "$(dirname "$0")" && pwd)
b=$a/build-scratch
prefix=$a/CPH2653_17.0.1.202_GLO-6.6.118
r4=$prefix-r4-rc1-userns
fixtures=$b/r4-rc1-userns/gates-final
mkdir -m 700 "$e"
cd "$e"
export ACK_SRC ACK_OUT CLANG QEMU
: "${ACK_SRC:?}" "${ACK_OUT:?}" "${CLANG:?}" "${QEMU:?}"
sha256sum "$image" > image.sha256
python3 "$q/../verify.py" "$image" "$ACK_OUT/Module.symvers" --profile ksun-susfs-r5-rc1 --config-out kernel.config
cmp "$ACK_OUT/.config" kernel.config
python3 "$q/../check-r5-layout.py" "$r4/Image" "$image" | tee layout.log
# Check the compiled-in signatures used by the .202 WALT and BSP callbacks.
python3 - "$image" "$ACK_OUT/System.map" "$r4/kernel.config" kernel.config <<'PY'
import struct
import sys
from pathlib import Path

image, symmap, baseline, config = map(Path, sys.argv[1:])
before, after = (set(p.read_text().splitlines()) for p in (baseline, config))
if before - after or after - before != {
    "CONFIG_HMBIRD_SCHED=y", "CONFIG_TCP_CONG_BBR3=y", "# CONFIG_DEFAULT_BBR3 is not set",
}:
    raise SystemExit("unexpected configuration delta against r4 USER_NS-on")
expected = {
    "get_hmbird_ops_enabled": 0x7f318e9b,
    "get_non_hmbird_task": 0x7f318e9b,
    "hmbird_get_md_info": 0x723fdc1a,
}
symbols = {}
for row in symmap.read_text().splitlines():
    address, kind, name = row.split()[:3]
    if name in expected or name == "_text":
        if name in symbols or kind != "T":
            raise SystemExit(f"ambiguous or non-text symbol: {name}")
        symbols[name] = int(address, 16)
with image.open("rb") as f:
    for name, value in expected.items():
        f.seek(symbols[name] - symbols["_text"] - 4)
        if struct.unpack("<I", f.read(4))[0] != value:
            raise SystemExit(f".202 vendor callback KCFI mismatch: {name}")
        print(f"{name}: stock caller type {value:#010x} matches")
PY
CANDIDATE_TYPES="$ACK_OUT/vmlinux" bash "$q/r5-hmbird-run.sh" "$r4/Image" "$image" hmbird
(cd hmbird && sha256sum -c inputs.sha256)
sha256sum "$image" > hmbird.sha256
cmp image.sha256 hmbird.sha256
bash "$q/r5-tcp-run.sh" "$r4/Image" "$image" transport
for mode in ksun cake pie fq-pie tmpfs; do
  bash "$q/run.sh" "$mode" "$image" "$b/tmpfs-rc1/post-reboot/modules" "$e/$mode.log"
done
check_file() { printf '%s  %s\n' "$2" "$1" | sha256sum -c -; }
boot() {
  local name=$1 guest=$2 want=$3 cmdline=$4
  shift 4
  timeout 140 "$QEMU" -M virt,gic-version=3 -cpu max -accel tcg -m 1024 -smp 2 \
    -nodefaults -nographic -no-reboot -nic none -monitor none -serial stdio \
    -kernel "$image" -initrd "$guest" -append "console=ttyAMA0 rdinit=/init loglevel=4 kvm-arm.mode=none $cmdline" \
    "$@" > "$name.log" 2>&1
  tr -d '\r' < "$name.log" > "$name.txt"
  grep -Fx "$want" "$name.txt"
  if grep -Ei 'BUG:|Oops:|WARNING: CPU:|Kernel panic|R4-FAIL' "$name.txt"; then return 1; fi
}
for row in \
  'ttl-hl ttl-hl-rc1/replayable e8486fcd19bb63768b15cea1af15d21bcb018cf3aa4e725be9eb8276be796bc9' \
  'ipset ipset-rc1/ipset 4f15e89caa81277fb63667e65212a4c920a0e6da43eb9fee20081059c0e50c21' \
  'nat6 nat6-rc1/nat6 9901f11551224d5f8c702550e7c2cde0c0c458450a98ad8f355e11d196614abf'; do
  read -r mode path hash <<< "$row"
  guest=$b/$path/guest.gz; check_file "$guest" "$hash"
  boot "$mode" "$guest" "OP13-${mode^^}-CANDIDATE-PASSED" "${mode//-/_}_test=candidate"
done
check_file "$fixtures/ntsync/guest.gz" d00c0aa465043a759c0d64f49e387718be3a5bd5cd56411f93b4d7c3bbed13f2
boot ntsync "$fixtures/ntsync/guest.gz" OP13-NTSYNC-PASSED ''
check_file "$fixtures/runtime/guest.gz" 3c31d3c500d8a49554e52b9602203f0396b0594366eefd2d7ebb8d1327a7260d
check_file "$fixtures/runtime/guest.dtb" f75597800a56f4844f7db70ed5fa637ba7e85eed74a1527dd373d37aa35754a4
for mode in candidate sdp container; do
  args="enforcing=1 r4_vm_test=$mode"
  if [[ $mode == sdp ]]; then args+=" oplus_sdp_900ma=1"; fi
  boot "$mode" "$fixtures/runtime/guest.gz" "R4-PASS $mode" "$args" -dtb "$fixtures/runtime/guest.dtb"
done
check_file "$fixtures/sandbox/guest.gz" 4c47c1169bec8826b42acb6c8cd3606f8964a69806375d584b40b6b8bb208a9e
check_file "$fixtures/sandbox/guest.dtb" bb04a1ba63684329124d58bfb4f4737a034ce4b4b4116f6ed97d99bf7d90226c
boot userns "$fixtures/sandbox/guest.gz" 'R4-PASS userns-on' 'enforcing=1 r4_vm_test=userns-on' -dtb "$fixtures/sandbox/guest.dtb"
audit=$a/btf-attribution-PANRGQ/cpio.gz
check_file "$audit" 1e655b0c299206c52363a574f3e420dffb1ee4dec428a6dcd011a6515839b916
boot modules "$audit" AUDIT-DONE ''
awk '/^AUDIT / {if ($3 != "load_errno=0" || seen[$2]++) bad=1; n++} END {exit (bad || n!=16)}' modules.txt
for mode in ksun cake pie fq-pie tmpfs; do
  if grep -Ei 'BUG:|Oops:|WARNING: CPU:|Kernel panic' "$mode.log"; then exit 1; fi
done
sha256sum -c image.sha256
printf '%s\n' OP13-R5-BASE-GATES-PASSED > BASE-GATES-PASSED
echo OP13-R5-BASE-GATES-PASSED
