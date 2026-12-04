#!/usr/bin/env bash
# Host runner for isolated BBG/SDP/Droidspaces tests. No disks, NICs or ADB.
set -euo pipefail
if [[ $# != 3 && ! ( $# == 4 && $4 == userns ) ]]; then
  echo "Usage: $0 tagfix1-Image r4-Image new-evidence-directory | $0 r4-off-Image r4-on-Image new-evidence-directory userns" >&2
  exit 2
fi
control=$(realpath "$1"); candidate=$(realpath "$2")
src=$(cd "$(dirname "$0")" && pwd)
ack=$(realpath "${ACK_SRC:?r37 common}")
out=$(realpath "${ACK_OUT:?prepared arm64 output with installed UAPI headers}")
tools=$(realpath "${R4_GUEST_TOOLS:?directory with bin/busybox, lib/ld-musl-aarch64.so.1 and droidspaces}")
netguest=$(realpath "${R4_NET_GUEST:?set to the retained nat6-rc1/nat6/guest.gz}")
checkpolicy=$(command -v "${CHECKPOLICY:-checkpolicy}")
clang=$(command -v "${CLANG:-clang}")
qemu=$(command -v "${QEMU:-qemu-system-aarch64}")
mkdir -m 700 -- "$3"; cd "$3"
{ "$qemu" --version; "$clang" --version; "$checkpolicy" -V; sha256sum "$out/scripts/selinux/mdp/mdp"; } > tool-versions.txt
cp "$tools/bin/busybox" busybox; cp "$tools/lib/ld-musl-aarch64.so.1" musl
cp "$tools/droidspaces" droidspaces
sha256sum --check <<'HASHES'
e53b01c346fad01cda534b333c7d4c6eeef5185f795431333b7703cb70934130  busybox
42fb025bc758b76e60e7b3b0fcdcfab93b6ba1694b363244c2e8e6f51847e28c  musl
54dac6cc9cdc18a9cc61eeaaf7587c25dadd65e20e544a4f470e4b77c9e5db07  droidspaces
HASHES
echo "9901f11551224d5f8c702550e7c2cde0c0c458450a98ad8f355e11d196614abf  $netguest" | sha256sum -c -
gzip -dc "$netguest" | cpio --quiet -idm 'sbin/ip' 'usr/lib/libcap.so*' 'usr/lib/libelf*.so*' \
  'usr/lib/libmnl.so*' 'usr/lib/libz.so*' 'usr/lib/libzstd.so*'
"$out/scripts/selinux/mdp/mdp" -m vm.conf contexts
sed -e 's/user_u/u/g' -e 's/base_r/r/g' -e 's/base_t/su/g' vm.conf > bbg.conf
"$checkpolicy" -M -c 33 -o vm.policy bbg.conf
for program in bbg-io ipc userns; do
  "$clang" --target=aarch64-linux-gnu -fuse-ld=lld -Os -static -fno-stack-protector \
    -fno-builtin -nostdlib -nostdinc -I"$ack/tools/include/nolibc" \
    -isystem "$("$clang" -print-resource-dir)/include" -isystem "$out/usr/include" \
    -o "$program" "$src/r4-$program.c"
done
cp "$src/r4-init.sh" init; cp "$src/r4-container-init.sh" init-container
touch sentinel
{
  for prefix in '' /rootfs; do
    [[ -z "$prefix" ]] || echo "dir /rootfs 0755 0 0"
    for d in bin lib dev etc proc sys run tmp var sbin usr usr/sbin; do
      echo "dir $prefix/$d 0755 0 0"
    done
    echo "file $prefix/bin/busybox busybox 0755 0 0"
    echo "file $prefix/lib/ld-musl-aarch64.so.1 musl 0755 0 0"
    echo "slink $prefix/lib/libc.musl-aarch64.so.1 ld-musl-aarch64.so.1 0777 0 0"
    for app in sh cat mount mkdir sleep ip ping readlink; do
      echo "slink $prefix/bin/$app busybox 0777 0 0"
    done
  done
  echo 'file /sbin/ip sbin/ip 0755 0 0'
  echo 'dir /usr/lib 0755 0 0'
  for lib in usr/lib/*; do
    if [[ -L $lib ]]; then echo "slink /$lib $(readlink "$lib") 0777 0 0"
    else echo "file /$lib $lib 0644 0 0"; fi
  done
  printf '%s\n' 'file /init init 0755 0 0' 'file /rootfs/sbin/init init-container 0755 0 0' \
    'file /vm.policy vm.policy 0444 0 0' 'file /bbg-io bbg-io 0755 0 0' 'file /rootfs/ipc ipc 0755 0 0' \
    'file /userns userns 0755 0 0' 'file /rootfs/userns userns 0755 0 0' 'file /rootfs/r4-guest-only sentinel 0444 0 0' \
    'file /droidspaces droidspaces 0755 0 0' 'file /r4-guest-only sentinel 0444 0 0' \
    'nod /dev/console 0600 0 0 c 5 1' 'nod /dev/null 0666 0 0 c 1 3'
} > guest.list
"$out/usr/gen_init_cpio" guest.list | gzip -1 > guest.gz
sha256sum "$control" "$candidate" guest.gz > inputs.sha256
machine=(-cpu max -accel tcg -m 768 -smp 2 -nodefaults -nographic -no-reboot -nic none -monitor none)
"$qemu" "${machine[@]}" -M virt,gic-version=3,dumpdtb=virt.dtb -serial none
cat > charger.dts <<'DTS'
/dts-v1/;
/plugin/;
&{/} {
  test-v1 { compatible = "qcom,battery-charger"; qcom,input_current_usb_ma = <500>; qcom,input_current_charger_ma = <2000>; };
  test-v2-a { compatible = "oplus,wired"; oplus_spec,input-power-mw = <2500 2500 7500>; };
  test-v2-b { compatible = "oplus,wired"; oplus_spec,input-power-mw = <2400 2500 7200>; };
};
DTS
"$out/scripts/dtc/dtc" -I dts -O dtb -o charger.dtbo charger.dts
"$out/scripts/dtc/fdtoverlay" -i virt.dtb -o guest.dtb charger.dtbo
sha256sum guest.dtb >> inputs.sha256
modes=(control candidate sdp container)
if [[ ${4:-} == userns ]]; then modes=(userns-off userns-on); fi
for mode in "${modes[@]}"; do
  image=$candidate; opt=
  if [[ $mode == control || $mode == userns-off ]]; then image=$control; fi
  if [[ $mode == sdp ]]; then opt=oplus_sdp_900ma=1; fi
  timeout 95 "$qemu" -M virt,gic-version=3 "${machine[@]}" -serial stdio \
    -kernel "$image" -initrd guest.gz -dtb guest.dtb \
    -append "console=ttyAMA0 rdinit=/init loglevel=4 kvm-arm.mode=none enforcing=1 r4_vm_test=$mode $opt" \
    > "$mode.log" 2>&1
  tr -d '\r' < "$mode.log" > "$mode.txt"
  grep -E '^(BBG-IO|DROIDSPACES-|USERNS-|R4-)' "$mode.txt"
  grep -Fxq "R4-PASS $mode" "$mode.txt"
done
