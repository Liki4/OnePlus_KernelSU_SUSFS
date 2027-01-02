#!/usr/bin/env bash
# Use only the QEMU guest resources, never the phone. The scratch NVMe is a new sparse file.
set -euo pipefail
[[ $# == 2 ]] || { echo 'usage: r7-runtime.sh Image NEW_DIR' >&2; exit 2; }
src=$(cd "$(dirname "$0")" && pwd)
image=$(realpath "$1"); dir=$(realpath -m "$2")
qemu=${QEMU:-qemu-system-aarch64}
out=${ACK_OUT:?prepared build output}
mkdir -m 700 "$dir"
list="$dir/ipset-guest.list"
python3 -I "$src/xtables-guest.py" "$dir" ipset > "$list"
sed '/^file \/init /d' "$list" > "$dir/list"
printf 'dir /mq 0755 0 0\nslink /bin/sh busybox 0777 0 0\nfile /init %s 0755 0 0\nfile /r7-guest-only %s 0444 0 0\n' "$src/r7-init.sh" "$src/r7-init.sh" >> "$dir/list"
"$out/usr/gen_init_cpio" "$dir/list" | gzip -1 > "$dir/guest.gz"
truncate -s 64M "$dir/scratch.raw"
opts=(-cpu max -accel tcg -m 1024 -smp 4 -nodefaults -nographic -no-reboot -nic none -monitor none -drive "file=$dir/scratch.raw,format=raw,if=none,id=testdisk,snapshot=on" -device nvme,drive=testdisk,serial=R7GUEST)
"$qemu" "${opts[@]}" -machine "virt,gic-version=3,dumpdtb=$dir/virt.dtb" -serial none
cat > "$dir/charger.dts" <<'DTS'
/dts-v1/;
/plugin/;
&{/} {
  test-v1 { compatible = "qcom,battery-charger"; qcom,input_current_usb_ma = <500>; qcom,input_current_charger_ma = <2000>; };
  test-v2-a { compatible = "oplus,wired"; oplus_spec,input-power-mw = <2250 2250 7500>; };
  test-v2-b { compatible = "oplus,wired"; oplus_spec,input-power-mw = <2500 2500 7200>; };
  test-v2-c { compatible = "oplus,wired"; oplus_spec,input-power-mw = <2500 1000 7200>; };
  test-v2-empty { compatible = "oplus,wired"; };
};
DTS
"$out/scripts/dtc/dtc" -I dts -O dtb -o "$dir/charger.dtbo" "$dir/charger.dts"
"$out/scripts/dtc/fdtoverlay" -i "$dir/virt.dtb" -o "$dir/guest.dtb" "$dir/charger.dtbo"
for mode in default disabled; do
  opt=''; if [[ $mode == disabled ]]; then opt=oplus_sdp_900ma=0; fi
  log="$dir/$mode.log"
  timeout 130 "$qemu" "${opts[@]}" -machine virt,gic-version=3 -serial stdio -kernel "$image" -initrd "$dir/guest.gz" -dtb "$dir/guest.dtb" -append "console=ttyAMA0 rdinit=/init loglevel=5 kvm-arm.mode=none panic=1 $opt" > "$log" 2>&1 || { tail -30 "$log"; exit 1; }
  grep -E 'R7-|\[adios\]|/dev 0:|/mq 0:' "$log" || true
  grep -q '^R7-PASS' "$log" || { tail -30 "$log"; exit 1; }
  if grep -E 'Kernel panic|BUG: |Oops:|WARNING: CPU:|R7-FAIL|adios: no cgroup support' "$log"; then exit 1; fi
done
