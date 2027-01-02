#!/usr/bin/env bash
# OOS 17 AK3 release build (r7 stable, r6 rollback): fresh workdir/distdir only, absolute paths.
# Produces exactly one AK3 zip; no boot.img, no QEMU, no packaging beyond the zip.
set -euo pipefail

if [[ $# != 2 && $# != 3 ]]; then
  echo "Usage: bash build-release-ak3.sh FRESH_WORKDIR FRESH_DISTDIR [r6|r7]" >&2
  exit 2
fi
version=${3:-r7}
[[ $version == r6 || $version == r7 ]] || { echo 'expected r6 or r7' >&2; exit 2; }
profile=ksun-susfs-$version-rc1
[[ $1 == /* && $2 == /* && ! -L $1 && ! -L $2 ]] || { echo 'expected absolute non-symlink paths' >&2; exit 2; }
work=$(realpath -m -- "$1")
dist=$(realpath -m -- "$2")
[[ ! -e $work && ! -e $dist ]] || { echo 'refusing existing workdir or distdir' >&2; exit 2; }
[[ $work != "$dist" && $work != "$dist/"* && $dist != "$work/"* ]] || { echo 'workdir and distdir must be disjoint' >&2; exit 2; }
T=$(cd "$(dirname "$0")" && pwd)
ack_commit=cfe96e1b603c6dbc4e916e54e30ef4b984326e0a
clang_commit=2d4dcbff7cb42f360f368bacf51cfe711fd1cb0f

# verify pinned non-secret inputs before any fetching
echo "052cfa419ef7bca031efd0fd861fe9d09f9835ed0bbe7bc923917a4c42c80bd6  $T/r5-base.config" | sha256sum -c -
echo "f5e0b0e62e82c6e2e9b26e41ea745fc36a98320af05af07909d68bedff5bc3e3  $T/r37-abi-symbols.raw" | sha256sum -c -

mkdir -p "$work" "$dist"
s=$work/common
out=$work/out

# --- kernel/common source, depth=1 ---
mkdir -p "$s"
cd "$s"
git init -q
git remote add origin https://android.googlesource.com/kernel/common
git fetch --depth=1 origin "$ack_commit"
git checkout -q --detach FETCH_HEAD
test "$(git rev-parse HEAD)" = "$ack_commit"

# --- sparse filtered clang r547379 ---
mkdir -p "$work/toolchain"
cd "$work/toolchain"
git init -q
git remote add origin https://android.googlesource.com/platform/prebuilts/clang/host/linux-x86
git fetch --depth=1 --filter=blob:none origin "$clang_commit"
git sparse-checkout init --no-cone
git sparse-checkout set --no-cone --stdin <<'SPARSE'
/clang-r547379/bin/clang
/clang-r547379/bin/clang++
/clang-r547379/bin/clang.real
/clang-r547379/bin/clang++.real
/clang-r547379/bin/clang-20
/clang-r547379/bin/lld
/clang-r547379/bin/ld.lld
/clang-r547379/bin/llvm-ar
/clang-r547379/bin/llvm-as
/clang-r547379/bin/llvm-nm
/clang-r547379/bin/llvm-objcopy
/clang-r547379/bin/llvm-objdump
/clang-r547379/bin/llvm-ranlib
/clang-r547379/bin/llvm-readelf
/clang-r547379/bin/llvm-readobj
/clang-r547379/bin/llvm-strip
/clang-r547379/lib/clang/*/include/**
/clang-r547379/lib/libc++*.so*
/clang-r547379/lib/x86_64-unknown-linux-gnu/libc++*.so*
/clang-r547379/lib64/libc++*.so*
/clang-r547379/lib/libLLVM*.so*
/clang-r547379/lib/x86_64-unknown-linux-gnu/libLLVM*.so*
/clang-r547379/lib64/libLLVM*.so*
SPARSE
git checkout -q --detach FETCH_HEAD
test "$(git rev-parse HEAD)" = "$clang_commit"
tc=$work/toolchain/clang-r547379
echo "93cdd5d8f133481ab673e9c8e26ba448c491fbde333e62c02338ef6149e9a7d8  $tc/bin/clang-20" | sha256sum -c -
echo "55bfa2be5af6af9a3d9a17e310c501c0aca10f5431649988ed0a9a233c911652  $tc/bin/lld" | sha256sum -c -
"$tc/bin/clang" --version | head -1
pahole --version

# --- patch chain: post-r5 tree plus the genksyms counted_by fix ---
cd "$work"
bash "$T/apply-ksun-susfs.sh" "$s"
bash "$T/apply-r4.sh" "$s"
bash "$T/apply-r5-bbr3.sh" "$s"
bash "$T/apply-r5-hmbird.sh" --apply "$s"
patch -d "$s" -p1 --forward --batch --fuzz=0 < "$T/r6-counted-by-genksyms.patch"
if [[ $version == r7 ]]; then
  bash "$T/apply-r7.sh" "$s"
fi
cp "$T/gki-module-signer.pem" "$s/certs/op13-r43.pem"
mv "$s/.git" "$work/common.git"

# --- output tree preparation ---
mkdir -p "$out"
cp "$T/r5-base.config" "$out/.config"
LC_ALL=C sort -u "$T/r37-abi-symbols.raw" "$T/r43-abi-additions.raw" > "$out/abi_symbollist.raw"
echo "9c37a73f2ce5e1cfb03502563be97ac25ce9d7e055343bee5a6178a107e04edd  $out/abi_symbollist.raw" | sha256sum -c -
printf '%s\n' '-android15-8' > "$out/localversion.liki4"
"$s/scripts/config" --file "$out/.config" -d LTO_NONE -e LTO_CLANG_THIN -d DEFAULT_CUBIC -e DEFAULT_BBR3 \
    --set-str SYSTEM_TRUSTED_KEYS certs/op13-r43.pem

if [[ $version == r7 ]]; then
  "$s/scripts/config" --file "$out/.config" -e MQ_IOSCHED_ADIOS -e MQ_IOSCHED_DEFAULT_ADIOS \
    -e USBADB_GATE --set-val IP_SET_MAX 65534
fi

export PATH="$tc/bin:$PATH"
export LC_ALL=C TZ=UTC KBUILD_BUILD_USER=builder KBUILD_BUILD_HOST=local KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP='Sat Dec 26 03:29:02 UTC 2026'
if [[ $version == r7 ]]; then
  export KBUILD_BUILD_VERSION=7 KBUILD_BUILD_TIMESTAMP='Mon Dec 28 02:30:00 UTC 2026'
fi
export KCFLAGS='-mtune=oryon-1 -mllvm -regalloc-enable-advisor=release'

cat > "$work/target-ld" <<'WRAP'
#!/bin/sh
exec ld.lld --threads=4 --thinlto-jobs=4 -mllvm -regalloc-enable-advisor=release "$@"
WRAP
chmod +x "$work/target-ld"

k=(make -C "$s" O="$out" ARCH=arm64 LLVM=1 LLVM_IAS=1 LD="$work/target-ld" -j5)
"${k[@]}" olddefconfig
# KSUN 33808 checks for generated UAPI headers when Kbuild is parsed.
"${k[@]}" headers
"${k[@]}" Image modules

# --- verification gates ---
release=$(cat "$out/include/config/kernel.release")
test "$release" = '6.6.118-android15-8-Liki4Kernel-4k' || { echo "release mismatch: $release" >&2; exit 1; }
python3 "$T/verify.py" "$out/arch/arm64/boot/Image" "$out/Module.symvers" --profile "$profile"
grep -Fq -- '-mtune=oryon-1' "$out/kernel/sched/.fair.o.cmd" || { echo "oryon tuning flag missing in .fair.o.cmd" >&2; exit 1; }

# --- pack exactly one AK3 zip into the fresh dist dir ---
zip=$dist/Liki4Kernel_OP13_A17_300_202_android15-6.6.118_KSUN_33808_SuSFS_v2.4.0_r7-rc1.zip
if [[ $version == r6 ]]; then zip=${zip%_r7-rc1.zip}_r6-rc1.zip; fi
bash "$T/pack-ak3.sh" "$out/arch/arm64/boot/Image" "$zip" "$profile"
unzip -p "$zip" Image | cmp - "$out/arch/arm64/boot/Image"
echo "build-release-ak3 OK: $zip"
