#!/usr/bin/env bash
# RAM-only QEMU tests. No disks, NICs, adb, vendor modules or boot packaging.
# ACK_SRC and ACK_OUT: r43 sources and prepared arm64 output (dtc, guest UAPI).
# CANDIDATE_TYPES: matching candidate vmlinux (BTF), or built policy TU (DWARF).
set -euo pipefail
[[ $# == 3 ]] || { echo "usage: $0 stock-Image candidate-Image NEW_EVIDENCE_DIR" >&2; exit 2; }
control=$(realpath -e "$1"); image=$(realpath -e "$2")
src=$(realpath -e "${ACK_SRC:?}"); out=$(realpath -e "${ACK_OUT:?}")
types=$(realpath -e "${CANDIDATE_TYPES:?}")
f=$(dirname "$(realpath -e "$0")"); c=$(command -v "${CLANG:-clang}"); q=$(command -v "${QEMU:-qemu-system-aarch64}")
pahole=$(command -v "${PAHOLE:-pahole}")
mkdir -m700 -- "$3"; cd -- "$3"
# Record explicit type evidence for the return-value dereference. Never guess.
if [[ $types == *.o ]]; then
	"$pahole" -F dwarf -C task_struct "$types" > task-layout.txt || test -s task-layout.txt
else
	"$pahole" -F btf -C task_struct "$types" > task-layout.txt
fi
grep -Eq 'pid_t[[:space:]]+pid;[[:space:]]*/\*[[:space:]]+1560[[:space:]]+4[[:space:]]+\*/' task-layout.txt
"$c" --target=aarch64-linux-gnu -fuse-ld=lld -Os -static -fno-stack-protector -fno-builtin -nostdlib -nostdinc \
	-I"$src/tools/include/nolibc" -isystem "$("$c" -print-resource-dir)/include" -isystem "$out/usr/include" \
	"$f/r7-hmbird-init.c" -o init
printf '%s\n' 'dir /dev 0755 0 0' 'nod /dev/console 0600 0 0 c 5 1' \
	'dir /proc 0755 0 0' 'dir /tr 0755 0 0' 'dir /sys 0755 0 0' 'file /init init 0755 0 0' > init.list
"$out/usr/gen_init_cpio" init.list | gzip -1 > init.gz
opts=(-cpu max -accel tcg,thread=single -smp 8 -m 512 -nodefaults -nographic -no-reboot -nic none -monitor none)
"$q" "${opts[@]}" -machine virt,gic-version=3,dumpdtb=virt.dtb -serial none
sha256sum "$control" "$image" "$types" init.gz > inputs.sha256
for mode in control missing gki negative positive cancel hotplug; do
	type=HMBIRD_OGKI; kernel=$image
	[[ $mode != negative ]] || type=HMBIRD_OGKI_UNKNOWN
	[[ $mode != gki ]] || type=HMBIRD_GKI
	[[ $mode != control ]] || kernel=$control
	if [[ $mode == missing ]]; then
		# Repack the padded 1 MiB dump just as fdtoverlay does for the
		# other cases. Do not add any scheduler nodes or properties.
		"$out/scripts/dtc/dtc" -q -I dtb -O dtb -o "$mode.dtb" virt.dtb
	else
		printf '/dts-v1/;\n/plugin/;\n&{/} {soc {oplus,hmbird {version_type {type = "%s"; }; }; }; };\n' "$type" > "$mode.dts"
		"$out/scripts/dtc/dtc" -I dts -O dtb -o "$mode.dtbo" "$mode.dts"
		"$out/scripts/dtc/fdtoverlay" -i virt.dtb -o "$mode.dtb" "$mode.dtbo"
	fi
	sha256sum "$mode.dtb" >> inputs.sha256
	timeout 65 nice -n 10 "$q" "${opts[@]}" -machine virt,gic-version=3 -serial stdio \
		-kernel "$kernel" -initrd init.gz -dtb "$mode.dtb" \
		-append "console=ttyAMA0 rdinit=/init kvm-arm.mode=none loglevel=5 HB_PRIVATE_QEMU=1 hbcase=$mode panic=1" \
		> "$mode.log" 2>&1
	tr -d '\r' < "$mode.log" > "$mode.txt"
	grep -E "^HB (OGKI|guest-only|trace|workload|PASS $mode:)" "$mode.txt"
	grep -q "^HB PASS $mode:" "$mode.txt"
	! grep -Ei 'kernel panic|BUG:|Oops:|WARNING: CPU:|CFI failure|HB FAIL' "$mode.txt" || exit 1
done
