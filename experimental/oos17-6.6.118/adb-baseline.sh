#!/system/bin/sh
# Stream to adb shell -T (optionally via su -c sh). stdout is the report.
# Do not dump identifiers, the complete config, network addresses or rules.

available() { command -v "$1" >/dev/null 2>&1; }
if ! available getprop; then
    echo 'Run via adb shell, not directly on the host.' >&2
    exit 2
fi

value() {
    if v=$(cat "$2" 2>/dev/null); then
        printf '%s=%s\n' "$1" "${v:-<empty>}"
    else
        printf '%s=unavailable\n' "$1"
    fi
}

printf 'OP13-BASELINE v2\nmodel=%s\nbuild=%s\nincremental=%s\nkernel=%s\nuid=%s\n' \
    "$(getprop ro.product.model)" "$(getprop ro.build.display.id)" \
    "$(getprop ro.build.version.incremental)" "$(uname -r)" "$(id -u)"
printf 'selinux=%s\n' "$(getenforce 2>/dev/null || echo unavailable)"
if available sha256sum && notes=$(sha256sum /sys/kernel/notes 2>/dev/null); then
    printf 'kernel_notes_sha256=%s\n' "${notes%% *}"
else
    echo 'kernel_notes_sha256=unavailable'
fi

printf '\n[compiled: running kernel]\n'
if available gzip && rows=$(
    # Android printf is an executable: never put the full IKCONFIG in argv.
    { gzip -dc /proc/config.gz 2>/dev/null && echo 'END-OF-IKCONFIG'; } | awk '
        BEGIN {
            n=split("KSU KSU_SUSFS UNICODE TCP_CONG_BBR TCP_CONG_BBR3 DEFAULT_TCP_CONG NET_SCH_FQ NET_SCH_FQ_CODEL NET_SCH_CAKE NET_SCH_PIE NET_SCH_FQ_PIE NET_SCH_DEFAULT TMPFS TMPFS_XATTR TMPFS_POSIX_ACL NETFILTER_XT_MATCH_HL IP_NF_TARGET_TTL IP6_NF_TARGET_HL IP_SET NF_NAT IP6_NF_NAT IP6_NF_TARGET_MASQUERADE NTSYNC BBG OPLUS_SDP_900MA UTS_NS NET_NS USER_NS PID_NS SYSVIPC POSIX_MQUEUE LTO_NONE LTO_CLANG_THIN IPC_NS DEVTMPFS MACVLAN VETH BRIDGE OVERLAY_FS SECCOMP_FILTER", k)
        }
        /^CONFIG_/ {
            pos=index($0,"="); if (pos) {v[substr($0,8,pos-8)]=substr($0,pos+1); seen=1}
        }
        /^# CONFIG_[A-Z0-9_]+ is not set$/ {v[substr($2,8)]="n"}
        /^END-OF-IKCONFIG$/ {complete=1}
        END {
            if (!complete || !seen) exit 1
            for(i=1;i<=n;i++) print "CONFIG_" k[i] "=" ((k[i] in v)?v[k[i]]:"not-listed")
        }
    '
); then
    if available sha256sum; then
        gzip -dc /proc/config.gz | sha256sum | awk '{print "config_text_sha256=" $1}'
    fi
    printf '%s\n' "$rows"
else
    echo 'config=unavailable (do not infer disabled)'
fi

printf '\n[live network: selected vs available]\n'
value tcp_default /proc/sys/net/ipv4/tcp_congestion_control
value tcp_available /proc/sys/net/ipv4/tcp_available_congestion_control
value qdisc_default /proc/sys/net/core/default_qdisc
if available tc && queues=$(tc qdisc show 2>/dev/null); then
    # Report queue kinds and attachment points, never addresses or counters.
    printf '%s\n' "$queues" | awk '
        $1=="qdisc" {for(i=3;i<NF;i++) if($i=="dev") {
            print "attached_qdisc=" $2 " dev=" $(i+1); n++; break
        }} END {if(!n) print "attached_qdiscs=none-reported"}
    '
else
    echo 'attached_qdiscs=unavailable'
fi

registered() {
    if ! lines=$(cat "$2" 2>/dev/null); then
        printf '%s=unavailable\n' "$1"
    elif printf '%s\n' "$lines" | grep -Fxq "$3"; then
        printf '%s=registered\n' "$1"
    else
        printf '%s=not-listed\n' "$1"
    fi
}
registered ipv4_ttl_match /proc/net/ip_tables_matches ttl
registered ipv6_hl_match /proc/net/ip6_tables_matches hl
registered ipv4_TTL_rewrite /proc/net/ip_tables_targets TTL
registered ipv6_HL_rewrite /proc/net/ip6_tables_targets HL
registered ip6tables_nat /proc/net/ip6_tables_names nat

printf '\n[live scheduler: module / selected DT / state are independent]\n'
if [ -d /sys/module/oplus_bsp_sched_ext ]; then
    echo 'oplus_bsp_sched_ext=present'
else
    echo 'oplus_bsp_sched_ext=not-observed'
fi
dt=/sys/firmware/devicetree/base/soc/oplus,hmbird/version_type/type
[ -r "$dt" ] || dt=/proc/device-tree/soc/oplus,hmbird/version_type/type
if [ -r "$dt" ] && dt_type=$(tr -d '\000' < "$dt"); then
    printf 'dt_version_type=%s\n' "${dt_type:-<empty>}"
else
    echo 'dt_version_type=unavailable'
fi
value vendor_scx_enable /proc/sys/oplus_sched_ext/scx_enable
value hmbird_proc_enable /proc/hmbird_sched/scx_enable
value sched_ext_state /sys/kernel/sched_ext/state

printf '\n[other runtime interfaces]\n'
value active_lsms /sys/kernel/security/lsm
value ntsync_registration /sys/class/misc/ntsync/dev
if [ -c /dev/ntsync ]; then
    echo 'ntsync_node=present (Android app permissions not tested)'
else
    echo 'ntsync_node=not-observed'
fi
value sdp_override /proc/sdp900ma
printf '\n[Droidspaces prerequisites: observation only, no container started]\n'
for ns in pid ipc mnt net uts; do
    if readlink "/proc/self/ns/$ns" >/dev/null 2>&1; then
        printf 'ns_%s=observable\n' "$ns"
    else
        printf 'ns_%s=unavailable\n' "$ns"
    fi
done
if [ -r /proc/filesystems ]; then
    awk '$NF=="mqueue"{found=1} END{print "mqueue_fs=" (found?"registered":"not-listed")}' /proc/filesystems
else
    echo 'mqueue_fs=unavailable'
fi
echo 'OP13-BASELINE-DONE'
