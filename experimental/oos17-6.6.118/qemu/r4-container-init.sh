#!/bin/sh
export PATH=/bin:/sbin
set -eu
test "$$" = 1
for ns in pid mnt net ipc; do
    inner=$(readlink "/proc/self/ns/$ns")
    outer=$(cat "/parent-$ns")
    test -n "$inner" && test -n "$outer" && test "$inner" != "$outer" || exit 1
done
mkdir -p /probe-tmp /probe-mq
mount -t tmpfs tmpfs /probe-tmp
if [ -e /probe-sandbox ]; then
    /userns on >/r4-sandbox-result
fi
echo ok >/probe-tmp/test
test "$(cat /probe-tmp/test)" = ok
mount -t mqueue none /probe-mq
/ipc
ip link set lo up
ping -c 1 -W 2 127.0.0.1 >/dev/null
until ip link show r4peer >/dev/null 2>&1; do sleep .25; done
ip addr add 192.0.2.2/30 dev r4peer
ip link set r4peer up
ping -c 1 -W 3 192.0.2.1 >/dev/null
echo 'DROIDSPACES-PID1 namespaces=distinct tmpfs=rw sysv-posix-ipc=roundtrip veth-ping=ok' >/r4-result
exec sleep 90
