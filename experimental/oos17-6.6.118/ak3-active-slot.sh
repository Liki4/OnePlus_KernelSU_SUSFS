# Active-slot install from Android only. AK3's own KMI check cannot distinguish these OTAs.
op13_refuse() {
    echo "OP13 refused: $*" >&2
    exit 1
}
[ "$(getprop ro.product.device)" = OP5D55L1 ] || op13_refuse 'expected OnePlus 13 OP5D55L1'
case "$(getprop ro.build.display.id):$(getprop ro.build.version.incremental)" in
    'CPH2653_17.0.2.300(EX01):V.R4T3.456e089-1df6ee4-1df6c34'|'CPH2653_17.0.1.202(EX01):V.R4T3.3c2f68a-1536804-1545cf6') ;;
    *) op13_refuse 'expected the validated CPH2653 .300 or .202 firmware' ;;
esac
op13_running=$(getprop ro.boot.slot_suffix)
case "$op13_running" in _a|_b) ;; *) op13_refuse 'unknown running slot' ;; esac
op13_boot_slot=$(sed -n 's/^androidboot.slot_suffix = "\(_[ab]\)"$/\1/p' /proc/bootconfig)
[ "$op13_boot_slot" = "$op13_running" ] || op13_refuse 'slot and bootconfig disagree'
[ ! -d /postinstall/tmp ] || op13_refuse 'OTA postinstall environment'
[ "$SLOT_SELECT" != inactive ] && [ "$slot_select" != inactive ] || op13_refuse 'inactive-slot install'
[ -z "${CUSTOMDD:-}${customdd:-}" ] || op13_refuse 'custom block I/O arguments'
unset CUSTOMDD customdd
. tools/ak3-core.sh
[ "$SLOT" = "$op13_running" ] || abort 'OP13 refused: AK3 selected a different slot'
op13_boot=/dev/block/by-name/boot$op13_running
[ -b "$op13_boot" ] && [ "$BLOCK" = "$op13_boot" ] || abort 'OP13 refused: unexpected boot block'
ui_print "OP13 target: $BLOCK"
