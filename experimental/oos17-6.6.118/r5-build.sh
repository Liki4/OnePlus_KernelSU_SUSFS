#!/usr/bin/env bash
# r5-build.sh: reproducible combined R5 (OPlus HMBIRD + BBRv3 KABI adapter +
# experimental MLGO register-allocation advisor flag) kernel build for the
# r5-rc1 phone candidate.
#
# Inputs are pinned and verified before any mutation:
#   - control .config digest 8836edfbbb362e183ff01ac0747a47d187a8dacd20af1ba6dc30e10ffb88943c
#     (the versioned r4-rc1-userns output config; USER_NS=y, stock defaults,
#     CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE=y i.e. -O2, CONFIG_LTO_NONE=y - no LTO)
#   - prebuilt pinned r37 abi_symbollist.raw digest
#     f5e0b0e62e82c6e2e9b26e41ea745fc36a98320af05af07909d68bedff5bc3e3
#     (unchanged export allowlist; no module interface expansion)
#   - clang r510928 from the pinned r37 kit; MLGO experiment (#14, no benefit
#     claimed) is only KCFLAGS='-mllvm -regalloc-enable-advisor=release',
#     verified accepted by the effective compiler before the build
#
# ACK_SRC must be a FRESH post-r4 source clone (r4 train applied, no BBRv3 or
# HMBIRD content). This script refuses any already-patched tree: it requires
# net/ipv4/tcp_bbr3.c to be absent, runs the HMBIRD owner's --check gate, then
# mutates exactly once: apply-r5-bbr3.sh followed by apply-r5-hmbird.sh
# --apply. No force, no scheduler selector writes.
#
# Caller-provided environment (all resolved to absolute paths):
#   ACK_SRC    fresh post-r4 ACK source clone (mutated in place)
#   ACK_OUT    output (O=) directory; must not exist or be empty
#   R4_CONFIG  pinned r4-userns .config (digest-checked)
#   R37_KIT    clang r510928 + host tools kit directory
#   ABI_SYMBOLLIST  pinned r37 abi_symbollist.raw (digest-checked)
#   EVIDENCE   directory for logs/evidence; must not exist or be empty
set -euo pipefail

s=$(realpath "${ACK_SRC:?expected ACK_SRC}")
O=$(realpath -m "${ACK_OUT:?expected ACK_OUT}")
R4_CONFIG=$(realpath "${R4_CONFIG:?expected R4_CONFIG}")
kit=$(realpath "${R37_KIT:?expected R37_KIT}")
abi=$(realpath "${ABI_SYMBOLLIST:?expected ABI_SYMBOLLIST}")
E=$(realpath -m "${EVIDENCE:?expected EVIDENCE}")
target=$(cd "$(dirname "$0")" && pwd)

want_config_sha=8836edfbbb362e183ff01ac0747a47d187a8dacd20af1ba6dc30e10ffb88943c
want_abi_sha=f5e0b0e62e82c6e2e9b26e41ea745fc36a98320af05af07909d68bedff5bc3e3

# input guards, all before any mutation
test -d "$s" || { echo "ACK_SRC not a directory: $s"; exit 1; }
test -f "$R4_CONFIG" || { echo "missing versioned R4_CONFIG: $R4_CONFIG"; exit 1; }
test -f "$abi" || { echo "missing pinned abi_symbollist.raw: $abi"; exit 1; }
got_config_sha=$(sha256sum "$R4_CONFIG" | awk '{print $1}')
test "$got_config_sha" = "$want_config_sha" || {
	echo "R4_CONFIG digest mismatch: got $got_config_sha want $want_config_sha (refusing unpinned/fallback config)"; exit 1; }
got_abi_sha=$(sha256sum "$abi" | awk '{print $1}')
test "$got_abi_sha" = "$want_abi_sha" || {
	echo "ABI_SYMBOLLIST digest mismatch: got $got_abi_sha want $want_abi_sha"; exit 1; }
if test -e "$s/net/ipv4/tcp_bbr3.c" || test -L "$s/net/ipv4/tcp_bbr3.c"; then
	echo "refusing already-patched source: $s/net/ipv4/tcp_bbr3.c present; use a fresh post-r4 clone"; exit 1
fi
test -f "$target/apply-r5-hmbird.sh" || {
	echo "apply-r5-hmbird.sh not checked in by its owner; cannot run final combined build"; exit 1; }
if test -e "$E" && test -n "$(ls -A "$E" 2>/dev/null)"; then
	echo "EVIDENCE dir not empty, refusing to reuse old output: $E"; exit 1
fi
test ! -e "$O" || test -z "$(ls -A "$O" 2>/dev/null)" || { echo "ACK_OUT not empty: $O"; exit 1; }

# owner's pre-mutation gate on the fresh tree
bash "$target/apply-r5-hmbird.sh" --check "$s"

# exactly-once mutation: BBRv3 adapter, then the independent HMBIRD provider
bash "$target/apply-r5-bbr3.sh" "$s"
bash "$target/apply-r5-hmbird.sh" --apply "$s"

mkdir -p "$O" "$E"

export PATH="$kit/clang/bin:$kit/host/usr/bin:$PATH" HOSTCFLAGS="-I$kit/host/usr/include" HOSTLDFLAGS="-L$kit/host/usr/lib/x86_64-linux-gnu" LIBRARY_PATH="$kit/host/usr/lib/x86_64-linux-gnu" C_INCLUDE_PATH="$kit/host/usr/include"
export M4="$kit/host/usr/bin/m4" BISON_PKGDATADIR="$kit/host/usr/share/bison"
export KBUILD_BUILD_USER=switch KBUILD_BUILD_HOST=LiPi KBUILD_BUILD_VERSION=3 KBUILD_BUILD_TIMESTAMP='Wed Dec  2 15:59:34 UTC 2026' TZ=UTC LC_ALL=C
# experimental MLGO advisor flag (#14): accepted by effective clang r510928,
# -O2 and LTO_NONE inherited unchanged from the pinned control config;
# no benefit claimed
export KCFLAGS='-mllvm -regalloc-enable-advisor=release'

echo 'int main(void) { return 0; }' > "$E/cc-test.c"
"$kit/clang/bin/clang" -mllvm -regalloc-enable-advisor=release -c "$E/cc-test.c" -o "$E/cc-test.o" 2> "$E/cc-test.log" || {
	echo "clang rejects -mllvm -regalloc-enable-advisor=release"; cat "$E/cc-test.log"; exit 1; }
"$kit/clang/bin/clang" --version | head -2 | tee "$E/clang-version.txt"

echo "r5-build-start $(date -u +%FT%TZ)"
cp "$R4_CONFIG" "$O/.config"
printf '%s\n' '-android15-8' > "$O/localversion.liki4"
cp "$abi" "$O/abi_symbollist.raw"
cp "$O/.config" "$E/config.before"
"$s/scripts/config" --file "$O/.config" -e TCP_CONG_BBR3 -e HMBIRD_SCHED
make -C "$s" O="$O" ARCH=arm64 LLVM=1 LLVM_IAS=1 PAHOLE="$kit/host/usr/bin/pahole" olddefconfig > "$E/olddefconfig.log" 2>&1
for required in CONFIG_TCP_CONG_BBR3 CONFIG_HMBIRD_SCHED CONFIG_USER_NS CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE CONFIG_LTO_NONE; do
	grep -qx "$required=y" "$O/.config" || { echo "$required=y missing from effective config"; exit 1; }
done
cp "$O/.config" "$E/config.after"

if make -C "$s" O="$O" ARCH=arm64 LLVM=1 LLVM_IAS=1 PAHOLE="$kit/host/usr/bin/pahole" -j2 Image modules > "$E/build.log" 2>&1; then
	build_rc=0
else
	build_rc=$?
fi
echo "$build_rc" > "$E/build.rc"
if test "$build_rc" != 0; then
	echo "r5-build-failed rc=$build_rc $(date -u +%FT%TZ)"
	exit "$build_rc"
fi
rel=$(cat "$O/include/config/kernel.release")
echo "kernel.release=$rel"
test "$rel" = "6.6.118-android15-8-Liki4Kernel-4k" || { echo "WRONG RELEASE"; exit 1; }
echo "r5-build-done $(date -u +%FT%TZ)"
