#!/bin/sh
# Disposable guest only. No host storage, USB or network passthrough.
[ "$$" = 1 ] && [ -e /r7-guest-only ] || exit 2
export PATH=/bin:/usr/sbin:/sbin
/bin/busybox --install -s /bin
fail() { echo "R7-FAIL $*"; poweroff -f; exit 1; }
mount -t proc proc /proc && mount -t sysfs sysfs /sys && mount -t devtmpfs devtmpfs /dev || fail mounts
mount -t mqueue none /mq || fail mqueue
mount -t cgroup2 none /sys/fs/cgroup || fail cgroup
mount -t securityfs none /sys/kernel/security || fail securityfs
grep -qw baseband_guard /sys/kernel/security/lsm || fail BBG
hex() { od -An -tx1 "$1" | tr -d ' \n'; }
dt=/sys/firmware/devicetree/base
case " $(cat /proc/cmdline) " in
  *' oplus_sdp_900ma=0 '*) v1=000001f4; a=000008ca; b=000009c4; sdp=0;;
  *) v1=00000384; a=00001194; b=00001194; sdp=1;;
esac
cat /proc/sdp900ma
grep -q "enabled=$sdp" /proc/sdp900ma &&
[ "$(hex "$dt/test-v1/qcom,input_current_usb_ma")" = "$v1" ] &&
[ "$(hex "$dt/test-v1/qcom,input_current_charger_ma")" = 000007d0 ] &&
[ "$(hex "$dt/test-v2-a/oplus_spec,input-power-mw")" = "000008ca${a}00001d4c" ] &&
[ "$(hex "$dt/test-v2-b/oplus_spec,input-power-mw")" = "000009c4${b}00001c20" ] &&
[ "$(hex "$dt/test-v2-c/oplus_spec,input-power-mw")" = 000009c4000003e800001c20 ] &&
[ ! -e "$dt/test-v2-empty/oplus_spec,input-power-mw" ] || fail SDP
echo "R7-SDP default/opt-out enabled=$sdp; adjacent entries and unsupported limits unchanged"
u=/sys/module/usb_f_fs/parameters
[ "$(cat "$u/usbadb_gate")" = Y ] && [ "$(cat "$u/usbadb_status")" = closed ] || fail usb-default
echo 0 > "$u/usbadb_gate" && [ "$(cat "$u/usbadb_status")" = bypass ] || fail usb-off
echo 1 > "$u/usbadb_gate" && [ "$(cat "$u/usbadb_status")" = closed ] || fail usb-on
echo 'R7-USB gate closed -> bypass -> closed'
awk '$5=="/dev" || $5=="/mq" {split($3, a, ":"); print $5, $3; if (a[1]!=0 || a[2]<2048 || a[2]>4095 || seen[$3]++) bad=1; n++} END {exit n!=2 || bad}' /proc/self/mountinfo || fail anon-minors
for i in $(seq 1 300); do echo "create guest$i bitmap:port range 1-4"; done | ipset restore || fail ipset-restore
[ "$(ipset list -n | wc -l)" -eq 300 ] && ipset destroy && [ -z "$(ipset list -n)" ] || fail ipset-clean
echo 'R7-IPSET 300 concurrent sets created and destroyed'
q=/sys/block/nvme0n1/queue
for i in $(seq 1 100); do [ -e "$q/scheduler" ] && break; sleep .1; done
cat "$q/scheduler"
grep -Fq '[adios]' "$q/scheduler" && [ "$(cat "$q/iosched/adios_version")" = 4.0.0-rc1 ] || fail adios-default
echo +io > /sys/fs/cgroup/cgroup.subtree_control && mkdir /sys/fs/cgroup/guest || fail cg-io
[ -e /sys/fs/cgroup/guest/io.adios.weight ] || fail adios-cgroup
# Require the host-created, disposable 64 MiB test namespace.
[ "$(cat /sys/class/nvme/nvme0/serial | tr -d ' ')" = R7GUEST ] && [ "$(cat /sys/block/nvme0n1/size)" = 131072 ] || fail disk-identity
for mode in adios mq-deadline kyber bfq none adios; do
    echo "$mode" > "$q/scheduler" && grep -Fq "[$mode]" "$q/scheduler" || fail "switch $mode"
    dd if=/dev/urandom of=/tmp/pattern bs=4096 count=256 2>/dev/null || fail generate
    dd if=/tmp/pattern of=/dev/nvme0n1 bs=4096 conv=fsync 2>/dev/null || fail write
    blockdev --flushbufs /dev/nvme0n1 || fail flush
    dd if=/dev/nvme0n1 of=/tmp/check bs=4096 count=256 2>/dev/null && cmp /tmp/check /tmp/pattern || fail readback
    echo "R7-IO $mode 1 MiB readback OK"
done
echo R7-PASS
poweroff -f
