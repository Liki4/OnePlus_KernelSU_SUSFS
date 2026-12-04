#!/bin/sh
# PID 1 in an initramfs with no disks or NIC. Never run against a phone.
test "$$" = 1 && test -e /r4-guest-only || exit 2
export PATH=/bin:/sbin:/usr/sbin
/bin/busybox --install -s /bin
exec </dev/console >/dev/console 2>&1
mount -t proc proc /proc && mount -t sysfs sysfs /sys || exit 2
fail() { echo "R4-FAIL $*"; poweroff -f; exit 1; }
pass() { echo "R4-PASS $1"; poweroff -f; exit 0; }
args=" $(cat /proc/cmdline) "
case "$args" in
    *" r4_vm_test=control "*) mode=control ;;
    *" r4_vm_test=candidate "*) mode=candidate ;;
    *" r4_vm_test=sdp "*) mode=sdp ;;
    *" r4_vm_test=container "*) mode=container ;;
    *" r4_vm_test=userns-off "*) mode=userns-off ;;
    *" r4_vm_test=userns-on "*) mode=userns-on ;;
    *) fail "missing VM test selector" ;;
esac
# The guest DT has no charger hardware. Check the requested limits and ensure
# both nodes retain their own non-SDP cells rather than aliasing the last one.
if [ "$mode" = candidate ] || [ "$mode" = sdp ]; then
    dt=/sys/firmware/devicetree/base
    hex() { od -An -tx1 "$1" | tr -d ' \n'; }
    v1=000001f4; mw=000009c4
    if [ "$mode" = sdp ]; then v1=00000384; mw=00001194; fi
    [ "$(hex "$dt/test-v1/qcom,input_current_usb_ma")" = "$v1" ] &&
        [ "$(hex "$dt/test-v1/qcom,input_current_charger_ma")" = 000007d0 ] &&
        [ "$(hex "$dt/test-v2-a/oplus_spec,input-power-mw")" = "000009c4${mw}00001d4c" ] &&
        [ "$(hex "$dt/test-v2-b/oplus_spec,input-power-mw")" = "00000960${mw}00001c20" ] ||
        fail "SDP synthetic DT limits"
    echo "SDP-DT mode=$mode v1=$v1 v2_sdp=$mw adjacent_cells=unchanged"
fi
if [ "$mode" = sdp ]; then
    grep -qw 'enabled=1' /proc/sdp900ma || fail "explicit boot opt-in"
    cat /proc/sdp900ma
    pass sdp
fi
if [ "$mode" = userns-off ] || [ "$mode" = userns-on ]; then
    mkdir -p /probe-tmp && mount -t tmpfs tmpfs /probe-tmp || fail "mapping test tmpfs"
    /userns "${mode#userns-}" || fail "guest UID/GID mapping"
    [ "$mode" != userns-off ] || pass "$mode"
fi
if [ "$mode" = container ] || [ "$mode" = userns-on ]; then
    set --
    if [ "$mode" = userns-on ]; then
        set -- --allow-sandboxing
        touch /rootfs/probe-sandbox
    fi
    mount -t devtmpfs devtmpfs /dev || fail devtmpfs
    mkdir -p /dev/pts /sys/fs/cgroup /tmp /var /run
    mount -t devpts devpts /dev/pts || fail devpts
    mount -t cgroup2 none /sys/fs/cgroup || fail cgroup2
    # Commit results through the disposable directory rootfs after pivot_root.
    for ns in pid mnt net ipc; do
        readlink "/proc/self/ns/$ns" > "/rootfs/parent-$ns" || fail "host namespace $ns"
    done
    /droidspaces --name=r4probe --rootfs=/rootfs --net=none --init=/sbin/init "$@" start || fail "Droidspaces start"
    # Connect only two namespaces inside this VM, never a host interface.
    pid=$(awk '$1=="NSpid:" && NF==3 && $3==1 {print $2}' /proc/[0-9]*/status 2>/dev/null)
    case "$pid" in ''|*[!0-9]*) fail "cannot identify unique container PID 1" ;; esac
    /sbin/ip link add r4host type veth peer name r4peer &&
        /sbin/ip addr add 192.0.2.1/30 dev r4host &&
        /sbin/ip link set r4host up &&
        /sbin/ip link set r4peer netns "$pid" || fail "VM veth setup"
    for i in $(seq 1 240); do
        if [ -s /rootfs/r4-result ]; then break; fi
        sleep .25
    done
    if [ "$mode" = userns-on ]; then
        cat /rootfs/r4-sandbox-result
        grep -Fxq 'USERNS-MAPPED inner=0:0 outer=1000:1000' /rootfs/r4-sandbox-result || fail "Droidspaces UID/GID mapping"
    fi
    cat /rootfs/r4-result 2>/dev/null || fail "container init produced no result"
    grep -Fxq 'DROIDSPACES-PID1 namespaces=distinct tmpfs=rw sysv-posix-ipc=roundtrip veth-ping=ok' /rootfs/r4-result ||
        fail "container checks"
    pass "$mode"
fi

mount -t securityfs securityfs /sys/kernel/security || fail securityfs
lsms=$(cat /sys/kernel/security/lsm)
echo "R4-LSMS $lsms"
case ",$lsms," in
    *,baseband_guard,*) [ "$mode" = candidate ] || fail "unexpected guard" ;;
    *) [ "$mode" = control ] || fail "missing guard" ;;
esac
if [ "$mode" = candidate ]; then
    grep -qw 'enabled=0' /proc/sdp900ma || fail "SDP not off by default"
    cat /proc/sdp900ma
else
    [ ! -e /proc/sdp900ma ] || fail "unexpected SDP control"
fi
# Load a synthetic test-only MLS policy on BOTH kernels. Its init SID uses
# the same domain name BBG watches. This is not the phone's installed policy.
mkdir -p /selinux
mount -t selinuxfs selinuxfs /selinux || fail selinuxfs
dd if=/vm.policy of=/selinux/load bs=1M count=1 || fail "VM policy load"
[ "$(cat /selinux/enforce)" = 1 ] || fail "SELinux not enforcing"
# Only major 1 minor 0, the virtual ramdisk. No host block device is attached.
[ "$(cat /sys/devices/virtual/block/ram0/dev)" = 1:0 ] || fail "not a RAM disk"
mknod /ram-probe b 1 0 || fail mknod
/bbg-io "$mode" || fail "guard differential"
pass "$mode"
