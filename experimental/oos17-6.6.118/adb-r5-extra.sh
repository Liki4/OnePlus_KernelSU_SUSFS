# Append to adb-baseline.sh. Keep the baseline keys comparable with old reports.
printf '\nOP13-R5-REPORT v1\n'

r5_value() {
    key=$1
    path=$2
    if result=$(LC_ALL=C cat "$path" 2>&1); then
        # These nodes contain small integers or known enum names. Never echo
        # an unrecognised string, address, multiline value or error message.
        case "$result" in
            '') result='<empty>' ;;
            HMBIRD_GKI|HMBIRD_OGKI|live|coming|going|enabled|disabled|enabling|disabling) ;;
            *) case "${result#-}" in
                ''|*[!0-9]*|?????*) result=unexpected-value ;;
            esac ;;
        esac
    else
        case "$result" in
            *'Permission denied'*|*'Operation not permitted'*) result=denied ;;
            *'No such file or directory'*) result=missing ;;
            *) result=read-error ;;
        esac
    fi
    printf '%s=%s\n' "$key" "$result"
}

r5_value r5_vendor_scx_enable /proc/sys/oplus_sched_ext/scx_enable
r5_value r5_hmbird_proc_enable /proc/hmbird_sched/scx_enable
r5_value r5_sched_ext_state /sys/kernel/sched_ext/state
r5_value r5_oplus_bsp_sched_ext_initstate /sys/module/oplus_bsp_sched_ext/initstate
r5_value r5_sched_walt_initstate /sys/module/sched_walt/initstate
r5_value r5_dt_sysfs_type /sys/firmware/devicetree/base/soc/oplus,hmbird/version_type/type
r5_value r5_dt_proc_type /proc/device-tree/soc/oplus,hmbird/version_type/type

# Each filter consumes the entire stream; the final line is the reader's
# status, so a partial read is never reported as a successful observation.
r5_read_with_status() {
    rc=0
    "$@" 2>/dev/null || rc=$?
    printf '\n%d\n' "$rc"
}

r5_read_with_status gzip -dc /proc/config.gz | LC_ALL=C awk '
    /^CONFIG_HMBIRD_SCHED=/ {
        n++; state=($0 ~ /^CONFIG_HMBIRD_SCHED=[ymn]$/ ? substr($0,length($0)) : "read-error")
    }
    $0=="# CONFIG_HMBIRD_SCHED is not set" {n++; state="n"}
    END {print "CONFIG_HMBIRD_SCHED=" ($0!="0" || n>1 ? "read-error" : n ? state : "not-listed")}
'

# /proc/self belongs to the cat process collecting this observation. Never
# print the sched header, task identifiers, or any other scheduler fields.
r5_read_with_status cat /proc/self/sched | LC_ALL=C awk '
    /^[[:space:]]*hmbird\.enabled[[:space:]]*:/ {
        n++; sub(/^[^:]*:[[:space:]]*/, ""); sub(/[[:space:]]*$/, "")
        bit=($0 ~ /^[01]$/ ? $0 : "read-error")
    }
    END {print "r5_self_hmbird_enabled=" ($0!="0" || n>1 ? "read-error" : n ? bit : "not-listed")}
'

r5_read_with_status dmesg | LC_ALL=C awk '
    index($0, "hmbird_minidump_init") {minidump=1}
    /(^|[^[:alnum:]_])scx_init([^[:alnum:]_]|$)/ {scx=1}
    function marker(seen) {return ($0 != "0" ? "read-error" : seen ? "observed" : "not-observed")}
    END {
        print "r5_dmesg_hmbird_minidump_init=" marker(minidump)
        print "r5_dmesg_scx_init=" marker(scx)
    }
'

# Android thermal severity enum only (not a CPU temperature or a benchmark).
r5_read_with_status dumpsys -t 3 thermalservice | LC_ALL=C awk '
    $1=="Thermal" && $2=="Status:" && NF==3 && $3~/^[0-6]$/ {status=$3; found=1}
    END {print "r5_thermal_status_enum=" ($0=="0" && found ? status : "unavailable")}
'
r5_value r5_battery_temp_deci_c /sys/class/power_supply/battery/temp
echo 'OP13-R5-REPORT-DONE'
