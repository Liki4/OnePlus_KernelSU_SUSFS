#!/usr/bin/env bash
# Local post-gate handoff; never boots a phone or invokes a kernel build.
set -euo pipefail
if [[ $# != 4 ]]; then
  echo "Usage: package-r5.sh KBUILD_OUT EVIDENCE STOCK_BOOT FRESH_DEST" >&2
  exit 2
fi
export LC_ALL=C
die() { echo "package-r5: $*" >&2; exit 1; }
digest() { sha256sum < "$1" | cut -d' ' -f1; }
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
out=$(realpath -e -- "$1")
e=$(realpath -e -- "$2")
stock=$(realpath -e -- "$3")
parent=$(realpath -e -- "$(dirname -- "$4")")
dest=$parent/$(basename -- "$4")
[[ ! -e $dest && ! -L $dest ]] || die "destination already exists: $dest"
image=$out/arch/arm64/boot/Image
stock_hash=1e22e97c72d0989f2540cae386619d1a1b30f77fa1a8b773ea3529f58cd736c1
pass=OP13-R5-BASE-GATES-PASSED
cmp -s <(printf '%s\n' "$pass") "$e/BASE-GATES-PASSED" || die 'missing/invalid BASE-GATES-PASSED'
(cd "$e" && sha256sum --check --strict image.sha256) || die 'invalid evidence/image.sha256'
mapfile -t rows < "$e/image.sha256"
[[ ${#rows[@]} == 1 ]] || die 'expected one gated Image in image.sha256'
# The dispatch test owner writes this receipt only after the positive and
# wrong-DT negative guests both pass on the integrated candidate.
if [[ ! -f $e/hmbird.sha256 ]] || ! cmp -s "$e/hmbird.sha256" "$e/image.sha256"; then
  die 'missing or mismatched hmbird.sha256 dispatch evidence'
fi
gated_hash=${rows[0]%% *}
[[ $(digest "$image") == "$gated_hash" ]] || die 'KBUILD_OUT Image does not match gated Image'
cmp -s "$e/kernel.config" "$out/.config" || die 'KBUILD_OUT .config does not match gated kernel.config'
[[ $(digest "$stock") == "$stock_hash" ]] || die 'wrong .202 stock boot SHA-256'

for f in "$out/Module.symvers" "$out/include/config/kernel.release" "$out/vmlinux" \
         "$e/transport/inputs.sha256" "$e/transport/r5-tcp"; do
  [[ -f $f && -s $f ]] || die "missing or empty input: $f"
done
# The transport gate records this executable *before* testing it in the VM.
probe_hash=$(awk '$2=="r5-tcp" && NF==2 {print $1}' "$e/transport/inputs.sha256")
objcopy=${LLVM_OBJCOPY:-llvm-objcopy}
command -v -- "$objcopy" >/dev/null || die 'put llvm-objcopy on PATH or set LLVM_OBJCOPY'

# Stage privately on the destination filesystem; clean up only this staging dir.
stage=$(mktemp -d -- "$parent/.r5-package.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
cp -- "$image" "$stage/Image"
[[ $(digest "$stage/Image") == "$gated_hash" ]] || die 'staged Image changed'
cp -- "$out/Module.symvers" "$out/include/config/kernel.release" "$stage"
python3 "$here/verify.py" "$stage/Image" "$stage/Module.symvers" \
  --profile ksun-susfs-r5-rc1 --config-out "$stage/kernel.config"
cmp -- "$stage/kernel.config" "$e/kernel.config"
"$objcopy" --only-section=.notes -O binary "$out/vmlinux" "$stage/kernel.notes"
install -m 755 -- "$e/transport/r5-tcp" "$stage/r5-tcp"
[[ $(digest "$stage/r5-tcp") == "$probe_hash" ]] || die 'probe differs from transport/inputs.sha256'
[[ $(file -b "$stage/r5-tcp") == 'ELF 64-bit LSB executable, ARM aarch64,'*'statically linked,'* ]] ||
  die 'expected the gated static AArch64 transport probe'
{
  echo 'profile=ksun-susfs-r5-rc1'
  printf 'stock_boot_sha256=%s\ngated_Image_sha256=%s\nbase_gate=%s\n' "$stock_hash" "$gated_hash" "$pass"
  python3 "$here/r5-package-check.py" metadata "$out" "$stage"
  echo 'hmbird_provider=compiled; dispatch and disable tested in emulated OGKI; wrong-DT control passed'
  echo 'phone_scheduler_selection=not forced; physical selection pending'
} > "$stage/build-metadata.txt"
cp -- "$here/../../docs/OOS17-R5-RC1-TEST.md" "$here/test-r5.sh" "$stage"
cat -- "$here/adb-baseline.sh" "$here/adb-r5-extra.sh" > "$stage/adb-r5-report.sh"

base=Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0_r5-rc1
boot=$stage/${base}_boot.img
zip=$stage/$base.zip
python3 "$here/pack-boot.py" "$stock" "$stage/Image" "$boot"
bash "$here/pack-ak3.sh" "$stage/Image" "$zip" ksun-susfs-r5-rc1
python3 "$here/r5-package-check.py" readback "$stock" "$stage/Image" "$zip" "$boot"
[[ $(digest "$stage/Image") == "$gated_hash" ]] || die 'final Image differs from gated Image'
(
  cd "$stage"
  files=(*)
  sha256sum -- "${files[@]}" > SHA256SUMS
  sha256sum --check --strict SHA256SUMS
)
# -T: never nest inside a competing directory. Older mv -n can skip with exit 0.
mv -nT -- "$stage" "$dest"
[[ ! -e $stage ]] || die "destination already exists: $dest"
trap - EXIT
printf 'Created local package: %s\n' "$dest"
