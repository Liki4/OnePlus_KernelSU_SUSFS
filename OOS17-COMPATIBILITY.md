# OnePlus 13 GLO: OOS 17 compatibility investigation

**Verdict: do not reuse the A16 ZIP as an OOS 17 release.** Its installer
accepts the stock boot version, but the reference system modules are not
all ABI-compatible. The independent A17 baseline is experimental, not a
supported flash target. The supplied
images are identified by the owner as CPH2653_17.0.0.102. Results apply to
these images; they do not establish compatibility with a later OTA.

| Global OTA (CPH2653) | Evidence | Support |
| --- | --- | --- |
| `17.0.0.102(EX01)` | Stock boot, vendor boot and vendor DLKM inspected; Google build 15863337 matches the boot kernel byte for byte. | Experimental reference; no device boot test. |
| `17.0.1.202(EX01)` | [OnePlus rollout announcement (IN/GLO)](https://community.oneplus.com/thread/2261370158842904579). No GLO partition images verified here yet. | Next target; kernel version, source revision, and module compatibility not assumed. |

For `.202`, compare `boot.img` first, then `vendor_boot.img`,
`vendor_dlkm.img` and `system_dlkm.img` from the **same GLO OTA**. If only
the boot kernel matches `.102`, reuse its common-source pin but verify
the new module set separately. If the kernel differs, identify its build
before pinning a target; do not change the `.102` reference in place.

| Input | SHA-256 |
| --- | --- |
| `boot.img` | `b83602958c464a6a344589cd41b1fceec49f8e1d2513e215afcd003f93493bd4` |
| `vendor_boot.img` | `ba81b50a633cfc4b7a720110d32e5db8735d5b48fefbaddda2790aee67d86b8b` |
| `vendor_dlkm.img` | `05fe7fb056f1b5e9da7f410a8406336857db4292371c1653e733b59c7d3dc8d4` |
| A16 6.6.118 AnyKernel ZIP ([CI artifact 15511855557](https://github.com/Liki4/OnePlus_KernelSU_SUSFS/actions/runs/46686451502/artifacts/15511855557)) | `99c85726cfef8eee42c4450297fde9e247509b4afc892af562e40b8de5b172ed` |
| A16 6.6.118 AnyKernel ZIP ([published v2.4.0-r1](https://github.com/Liki4/OnePlus_KernelSU_SUSFS/releases/tag/v2.4.0-r1)) | `eb3b044f5ac76330744cd4418f5008b7879c0593c2a25c2d04357a439d12cca0` |

The two A16 ZIPs differ, but all 16,450 exported symbol names and CRCs in
their Images match between builds. The export comparison below therefore
also applies to the published ZIP; this is not a test of its signature
policy or of either ZIP on `.202`.

## What the device images establish

- Stock boot header v4 has a 36,801,024-byte raw arm64 Image and no ramdisk.
  The banner is `6.6.118-android15-8-gc4127a25dcf3-ab15863337-4k`.
  The ACK family is `android15-6.6`; its KMI generation here is **8**
  (`6.6-android15-8`). These are not competing branch names.
- The banner SHA resolves to [Android common `c4127a25dcf3c8923daffa62632816f6acf0e135`](https://android.googlesource.com/kernel/common/+/c4127a25dcf3c8923daffa62632816f6acf0e135).
  Its Makefile reports 6.6.118, its build constants specify clang r510928,
  and the committer timestamp matches the banner to the second. This pins
  the **common kernel**, not the vendor modules or the whole build manifest.
- Stock IKCONFIG selects `CONFIG_LTO_NONE`, `CONFIG_CFI_CLANG`,
  `CONFIG_MODVERSIONS`, and `CONFIG_MODULE_SIG_PROTECT`. It contains no
  `CONFIG_SCHED_CLASS_EXT` entry. The A16 OnePlusOSS `gki_defconfig` at
  [`e1b346b6`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8750/commit/e1b346b6b4f4096eb342ae3684838a942fd6f6c4)
  does select it; the commit explicitly names the **16.0.9.401** OTA.
  A source defconfig is not evidence of what shipped on 17.
- The vendor boot load list includes `sched-walt.ko`; the vendor DLKM load
  list includes `oplus_bsp_sched_ext.ko`. The latter depends on `sched-walt`,
  which exports `register_scx_sched_gki_ops`. These are vendor module
  interfaces; their presence alone does not establish the active scheduler.

## Comparison against the A16 artifact

Count all `.ko` entries, including modules repeated across partitions:
520 in `vendor_boot`, 464 in `vendor_dlkm`, 617 distinct file hashes.
Two release prefixes occur in module `vermagic`: `6.6.118-android15-8-o-4k`
and `6.6.118-android15-8-o-g1524d9b076be-4k`. Both carry
`SMP preempt mod_unload modversions aarch64`.

| Symbol comparison (distinct names, not number of import sites) | Count |
| --- | ---: |
| Imports with a CRC in the supplied modules' ELF `__versions` sections | 5,299 |
| Resolved by name and CRC against the stock boot Image | 3,269 |
| Of those, also resolved by name and CRC against the A16 artifact Image | 3,269 |
| Remaining imports resolved by exports in the supplied modules | 2,020 |
| Not resolved by the stock Image or either supplied module collection | 10 |

Method: decode the arm64 PREL32 plain/GPL export tables in each Image,
pair names with the corresponding ordered `__kcrctab` entries, and compare
them with the module imports. For module-to-module providers, read the
CRC values at the ELF `__crc_*` symbols. This checks **named exports**,
not whether a four-byte value appears somewhere in an Image.

The ten imports outside the supplied partitions are two `arc4_*` and eight `rfkill_*` symbols.
Stock `vendor_dlkm/lib/modules/modules.dep` references
`/system/lib/modules/libarc4.ko` and `/system/lib/modules/rfkill.ko`.
The same OTA's `system_dlkm.img` is the next input needed to verify those
providers on the actual device, not just in Google's reference distribution.

## Why the A16 ZIP is not a drop-in replacement

Google's [release 37](https://android.googlesource.com/kernel/common/+/refs/tags/android15-6.6-2026-01_r37)
points to [build 15863337, kernel_aarch64](https://ci.android.com/builds/submitted/15863337/kernel_aarch64/latest).
Its `Image` is **byte-identical** to the kernel extracted from this OTA's
boot partition (SHA-256 `3ccbdb1b4bd1c8610b4d6fd987ea9247ca95b43c0ddd21d3e51de771607bad24`).
The embedded kernel, not the entire phone firmware, is the same.

- The A16 ZIP's actual `do_check_boot_version` function passes with the
  supplied boot file as input: both releases parse as `6.6.118-android15`.
  It does not test any module. With modversions, the kernel itself ignores
  the release prefix in `vermagic` for modules carrying CRCs; a different
  `uname` alone is not the cause of the incompatibility.
- Of the **9,098 stock vmlinux exports**, 94 names are missing and 19 other
  names have different CRCs in the tested A16 binary. These fall outside
  the previously tested set of 3,269 vendor imports.
- The Google system DLKM staging archive (SHA-256
  `77064e14da1b8dc2c50353053bd36a2498bf35916bc1c1da55faa2df1b342c98`)
  contains 96 distinct modules. They import 1,427 distinct stock vmlinux
  symbols. Of those imports, 15 have different CRCs on A16: one used by
  `bluetooth.ko` and 14 used by `tls.ko`. If this OTA ships those modules
  unchanged, they cannot load on the tested A16 Image under normal modversion
  checks. This does **not** prove that the phone would fail to boot.
- Google's `libarc4.ko` and `rfkill.ko` supply all ten outstanding vendor
  imports at the required CRCs. Their detached module signatures both
  verify with the certificate extracted from stock boot; neither verifies
  with the sole X.509 certificate found in the A16 Image. Signature
  verification and loader policy are distinct: this test is not a device
  load failure. The baseline keeps protection on and trusts the original
  **public** module signer in addition to its build key.
- Source-only trials used WildKernels patches at `70c394f16d82b0f85a4f07617630d82dde6d203c`
  against the exact Google common commit. The A16 Fengchi patch failed
  (59 failed hunks and 39 skipped files); it expects OnePlus-specific
  source that is not in pristine ACK. BBRv3, the NTSync pair in build order,
  and SDP 900 mA applied in isolated trees. Applying a diff is not a compile
  or runtime test. No A16 patch is enabled in the baseline.

## Experimental build

[`oos17-baseline.yml`](.github/workflows/oos17-baseline.yml) is manual-only,
with read-only repository permissions. It uses Google's original
[`manifest_15863337.xml`](experimental/oos17-6.6.118/manifest_15863337.xml)
(33 projects pinned to full SHAs), the 4K Kleaf target and clang r510928.
It adds the public r37 module certificate via `CONFIG_SYSTEM_TRUSTED_KEYS`;
it does not copy a private key, replace system modules or relax module checks.

The [verifier](experimental/oos17-6.6.118/verify.py) checks selected effective
config settings, the embedded public certificate and all 9,450 official
`Module.symvers` rows, including provider, export class and namespace. Only
`Image`, `kernel_aarch64_Module.symvers` and checksums are uploaded, after
those checks pass. There is no installer, root feature stack or Release.
Passing this gate is a prerequisite for adapting patches, not proof of boot.

## Admission criteria

1. Keep 17 out of the published A15/A16 matrix. Use a separate experimental
   target pinned to the verified common SHA and OTA, not an A16 alias or a
   moving 6.6 branch. No dedicated OP13 17 branch was found in the public
   OnePlusOSS SM8750 common/modules repositories checked for this comparison.
2. Compare a stock-like 4K build (stock clang, config and module protections)
   to the supplied boot Image before changing compiler, scheduler, or other
   features. Record the effective `.config` and `Module.symvers` from the
   build, rather than relying on its version string.
3. Include the OTA's actual `system_dlkm.img` in the comparison. Check export
   namespaces, signature policy and the module load lists; CRC equality
   alone does not validate these, struct semantics, or scheduler behavior.
4. Verify boot and actual module loading on the matching OTA with a recovery
   path, then check Wi-Fi, radio, storage and the scheduler under load.
   Only promote a target tested on hardware; do not flash the A16 ZIP on
   the strength of the static result.
