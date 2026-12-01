# OnePlus 13 GLO: OOS 17 compatibility investigation

**Status: static comparison only, not a supported flash target.** The supplied
images are identified by the owner as CPH2653_17.0.0.102. Results apply to
these images and the single CI artifact below, not to later OTAs.

| Input | SHA-256 |
| --- | --- |
| `boot.img` | `b83602958c464a6a344589cd41b1fceec49f8e1d2513e215afcd003f93493bd4` |
| `vendor_boot.img` | `ba81b50a633cfc4b7a720110d32e5db8735d5b48fefbaddda2790aee67d86b8b` |
| `vendor_dlkm.img` | `05fe7fb056f1b5e9da7f410a8406336857db4292371c1653e733b59c7d3dc8d4` |
| A16 6.6.118 AnyKernel ZIP ([CI artifact 15511855557](https://github.com/Liki4/OnePlus_KernelSU_SUSFS/actions/runs/46686451502/artifacts/15511855557)) | `99c85726cfef8eee42c4450297fde9e247509b4afc892af562e40b8de5b172ed` |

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

The ten outstanding imports are two `arc4_*` and eight `rfkill_*` symbols.
Stock `vendor_dlkm/lib/modules/modules.dep` references
`/system/lib/modules/libarc4.ko` and `/system/lib/modules/rfkill.ko`.
The same OTA's `system_dlkm.img` is the next input needed to verify those
providers and check the system modules' own imports.

## Admission criteria

1. Keep 17 out of the published A15/A16 matrix. Use a separate experimental
   target pinned to the verified common SHA and OTA, not an A16 alias or a
   moving 6.6 branch. No dedicated OP13 17 branch was found in the public
   OnePlusOSS SM8750 common/modules repositories checked for this comparison.
2. Compare a stock-like 4K build (stock clang, config and module protections)
   to the supplied boot Image before changing compiler, scheduler, or other
   features. Record the effective `.config` and `Module.symvers` from the
   build, rather than relying on its version string.
3. Include the stock system modules in the comparison. Check export
   namespaces, signature policy and the module load lists; CRC equality
   alone does not validate these, struct semantics, or scheduler behavior.
4. Verify boot and actual module loading on the matching OTA with a recovery
   path, then check Wi-Fi, radio, storage and the scheduler under load.
   Only promote a target tested on hardware; do not flash the A16 ZIP on
   the strength of the static result.
