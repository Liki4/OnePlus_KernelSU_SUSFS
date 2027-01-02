# OnePlus 13 GLO: OOS 17 compatibility investigation

**Verdict: do not reuse the A16 ZIP as an OOS 17 release.** Its installer
accepts the stock boot version, but the reference system modules are not
all ABI-compatible. For the stable active-slot r7 package, see the [verified .300 baseline](docs/OOS17-R7-RC1-TEST.md). Earlier candidate instructions below are historical. The original three images were supplied as
CPH2653_17.0.0.102; the `.202` findings below use a separate verified OTA.

| Global OTA (CPH2653) | Evidence | Support |
| --- | --- | --- |
| `17.0.0.102(EX01)` | Stock boot, vendor boot and vendor DLKM inspected; Google build 15863337 matches the boot kernel byte for byte. | Experimental reference; no device boot test. |
| `17.0.1.202(EX01)` | Verified all four images against the OTA manifest; the kernel matches `.102`. All 96 system modules match Google build 15863337 by name and SHA-256. | The tester reports KernelSU-Next and SUSFS v2.4.0 working on a physical phone with `ksun-susfs`. The separate `features-guard` profile is QEMU-tested only. |
| `17.0.2.300(EX01)` | Inspected `firmware/CPH2649IN_17.0.2.300_H.10` (`system_dlkm`, `vendor_dlkm`, `vendor_boot`, `dtbo`); all four match the live `CPH2653_17.0.2.300(EX01)` `_b` partitions byte-for-byte. Boot kernel matches Google build 16683816 (`android15-6.6-2026-01_r43`, `cfe96e1b603c6dbc4e916e54e30ef4b984326e0a`) byte-for-byte. | The local dual-signer r7 and previous r6 were verified on the phone; this result does not apply to subsequent CI builds. |

For [`.202` GLO](https://community.oneplus.com/thread/2261370158842904579),
the vendor update service identifies the target as `CPH2653_11.H.08_3080_202611130254`.
The payload metadata received by byte range matches the service's SHA-256
(`5b4e93c9f047dc763c300213e48c0dd64373405e7c6e7b66a644e73bc364bf20`).
All four extracted images match their manifest target hashes; no whole-ZIP
checksum is claimed. The `boot.img` partitions differ, but their embedded
kernel Images are byte-identical. When the actual `.202` system modules
are compared against the published A16 ZIP, `bluetooth.ko` has one
mismatched kernel import CRC and `tls.ko` has fourteen. This is a static
module incompatibility, not a measured boot failure.

### `.202` vendor and system module check

The `.202` `vendor_boot`, `vendor_dlkm` and `system_dlkm` images contain
519, 467 and 96 module paths respectively (712 distinct module binaries).
Of 6,217 distinct versioned imports, 3,904 resolve by name and CRC against
stock vmlinux and the remaining 2,313 against providers in the supplied
module set. This checks neither load order nor runtime semantics.
The two vendor partitions use 3,275 stock kernel exports, including
`__tracepoint_android_vh_mm_get_zone_mark` (`0xb74f2db0`), required by
`oplus_bsp_zram_opt.ko` and **absent** from the A16 release. In particular,
the older `.102` result (3,269 vendor-used exports all matched) does not
carry over. The `.202` scheduler module imports `register_scx_sched_gki_ops`
from `sched-walt.ko`; this does not establish equivalence to the A16 patch.
The shipped module includes `HMBIRD_GKI`, `HMBIRD_OGKI`, `hmbird_enable`
and SCX runqueue/dispatch code. Keep the OTA's vendor modules and load
order intact; check which path the firmware actually selects on hardware.

### What `.202` already ships

**Source availability (2026-12-02 UTC).** The four OP13 manifests (excluding
13s/13t) at [OnePlusOSS SM8750 `f8e50677`](https://github.com/OnePlusOSS/kernel_manifest/tree/f8e50677874c65b6da41057d2f39be7b4ef3c08a)
point to Android 15 or 16 revisions. The public refs of the OnePlusOSS
SM8750 common, msm-kernel and modules/devicetree repos had no matching
17 target; the corresponding `oppo-source` SM8750 repos did not supply
one either. This is a dated public-source check, not evidence that no OEM
source exists anywhere. The **actual common kernel is public**: Google
build 15863337's raw Image is identical to both shipping kernels. Missing
vendor source affects rebuilding/changing OEM modules and board code, not
building common from the pinned ACK or using unchanged signed modules.

| Subsystem | Stock `.202` | Experimental `features` |
| --- | --- | --- |
| TCP congestion control | New socket uses `cubic`; selecting `bbr` on that socket succeeds. | Same; neither is the diagnostic BBRv3 backport. |
| IPv4 TTL / IPv6 hop limit | The `ttl`/`hl` **matches** are registered. The `TTL`/`HL` **rewrite targets** are not. | Both matches and rewrite targets are registered. |
| IP sets / IPv6 NAT | No legacy IP set protocol endpoint or `ip6tables` `nat` table. The general NAT framework is present. | IP set protocol reports v7; the IPv6 `nat` table returns hooks and entries. |
| Queueing, tmpfs, Unicode | `fq`, `fq_codel`, tmpfs and Unicode are built in; CAKE, PIE and tmpfs POSIX ACL/xattrs are not active. | Enable the optional queue disciplines and tmpfs features by configuration; preserve the stock Unicode implementation. |
| Containers | UTS and network namespaces are on; user/PID namespaces, System V IPC and POSIX message queues are off. | Not a complete Droidspaces port. |

For the first three rows the test booted stock `3ccbdb1b` and `features`
`775a57f7` with the **same initramfs, no modules and no NIC**. It read the
per-socket TCP algorithm back, queried xtables extension revisions and
the IPv6 NAT table, and requested the IP set protocol version. This tests
the running kernel interface, not hotspot forwarding, throughput, or
Android's choice of userspace networking backend.

**Scheduler selection.** We also extracted the separate 25,165,824-byte
`dtbo.img` from the same `.202` full OTA. Its SHA-256 matches the payload
manifest: `82d52cce70ffdad9cdb8ca092bb7b14c7f2dd8869e305dd50c6b0ecd56a51343`.
Only one of the six overlays (zero-based index 4, `dodge`, project 23821)
sets `oplus,hmbird/version_type/type = "HMBIRD_OGKI"` under `&soc`; none
sets `"HMBIRD_GKI"`. Applying overlay 4 offline to the Sun base DTB from
`vendor_boot` produces that property. This does not identify the overlay
selected by a particular phone's bootloader.

The `oplus_bsp_sched_ext.ko` copies in the two vendor partitions are
byte-identical. The shipped module's `init_module` looks up that device-tree
property: the GKI branch calls `scx_init`, the OGKI branch calls
`hmbird_minidump_init`, and an unrecognized or missing value takes neither
branch there. A successful module load is therefore **not** evidence of an
active SCX scheduler. Do not force a different property or transplant the
A16 scheduler. The useful next observation on a matching, already-running
`.202` phone is the live DT property plus scheduler state, not a write test.

## `.102` inputs and A16 comparison artifacts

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
`Module.symvers` rows, including provider, export class and namespace.
`Image`, `kernel_aarch64_Module.symvers`, the effective `kernel.config`
and checksums are uploaded only after those checks pass. The `ksun-susfs` family
also uploads an AnyKernel3 ZIP. The workflow does not upload a repacked
`boot.img` or publish a GitHub Release.
CI rebuilds are not the preserved phone-test packages. Identify the original
r4 ZIP and boot image using the [off](docs/OOS17-R4-RC1.SHA256SUMS) or
[on](docs/OOS17-R4-USERNS.SHA256SUMS) manifest. The shared KSUN build
script now uses the corrected Manager tag; for the original pre-tagfix r3
build and its verifier, use commit `3b80b72`, not a new r3 workflow run.
Passing this gate is a prerequisite for adapting patches, not proof of boot.

Choose `baseline` to retain stock functionality, or `features` for the
pinned experimental `.202` series. The latter applies NTSync and
SDP support. It enables CAKE/PIE/FQ-PIE,
TTL/HL, IP sets, IPv6 NAT and tmpfs ACL/xattrs. The `.202` SDP adaptation
leaves stock current limits unchanged unless explicitly enabled on a
suitable port. A stock Image must fail the feature-profile config gate.
The NTSync backport does not relabel `/dev/ntsync` as a GPU device or set
world-write permissions. Access from Android apps needs an explicit device
node policy; testing ioctls as the VM's PID 1 does not establish app access.

Keep stock Unicode normalization. Running the r37 normalizer with the
actual Unicode 12.1 tables for `A` + U+200B + `B`, the stock length API
and cursor agree on two output bytes in both NFDI and NFDICF modes.
With the upstream `unicode_bypass_fix_6.1+.patch`, `utf8nlen()` still
reports two but `utf8byte()` emits five in NFDI. Compiling this change
successfully does not make it safe for an existing casefold filesystem.

The separate `features-bbr3` diagnostic profile applies the BBRv3 patch;
`features` does not even apply its source changes and keeps stock BBR.
Comparing `pahole` output for stock Image BTF and patched arm64
`tcp_input.o` DWARF, `rate_sample` grows from 72 to 88 bytes. The two
`tcp_skb_cb` send timestamps narrow from 64 to 32 bits despite the struct
staying 48 bytes. `__GENKSYMS__` branches can hide these differences from
CRC checks. This is not proof of a specific runtime failure, but it
disqualifies that backport from the stock-layout profile.
The optional `features-guard` profile adds Baseband Guard commit
`48d9fdea643bcb41d204541400e9d8656b97a54f` after the original LSMs
without replacing SELinux or enabling boot/recovery write protection.
Its r37 adapter resolves each block device live instead of permanently
caching device numbers, checks for NULL on lookup, and rate-limits denial
logs without copying command-line arguments into the kernel log.
The A16 Fengchi patch, CPU/toolchain tuning, Droidspaces
and the root/hiding stack are not in this feature profile. It is not a
full-feature OOS 17 release.

### Locally linked `.202` candidates

This was a local arm64 Kbuild link of `Image` and `modules` from the pinned
source, not a GitHub Kleaf run. Inputs included `.202` IKCONFIG, clang
r510928, pahole 1.25, and the official `abi_symbollist.raw` (SHA-256
`f5e0b0e62e82c6e2e9b26e41ea745fc36a98320af05af07909d68bedff5bc3e3`).
The build signs with its own key and also trusts the public stock signer;
different build keys and timestamps can yield different Image bytes.

| `features` output | SHA-256 |
| --- | --- |
| `Image` (37,411,328 bytes, `6.6.118-android15-8-Liki4Kernel-4k`) | `775a57f7639f91d9c6d96ae5ad94f55dc6319ff419467e88b0c6e1a0a1e44993` |
| `Module.symvers` | `49c001544aa6be9dc33c96c47da79717094161dfafca04e2c43aeba258d35ac0` |
| Embedded effective config | `0845a9a989ad18fa2a3ca7c5ca04d1fce8a778ade5e747f16983a9beff75beef` |

All 9,450 export records in `Module.symvers` are byte-identical to the
Google artifact. Independently decoding the candidate Image yields the
same 9,098 vmlinux export names and CRCs as stock. The BTF declarations
of `tcp_sock`, `tcp_skb_cb` and `rate_sample` match stock. All 96 actual
`.202` system module CMS signatures verify against the stock certificate
in this Image. The OTA vendor modules have not been loaded on a device;
none of these checks exercise Android boot, scheduler selection or hardware.

The separately linked `features-guard` Image is also 37,411,328 bytes
(SHA-256 `170a9d2ed4d088c7477c6bf86c39f284c5a0f5bdb8afe52fe96d704610f3153a`).
Its effective config SHA-256 is
`a6caa69cbebe05e39d0e1d174a64a2b2fdfaeaf7e31ec90ec8fee890e296d47a`.
Its 9,450 `Module.symvers` rows are again byte-identical to stock; all
9,098 vmlinux export names and CRCs were independently decoded from this
Image and matched. `System.map` contains the `__lsm_baseband_guard`
descriptor and the permission hook. The older local Images prefixed
`5d63fecf` and `56bc716b` predate the NTSync device policy correction;
they are superseded.

### QEMU and boot packaging

On QEMU 10.0.13 AArch64 `virt` (TCG, no phone, host block devices or
network), the `features-guard` kernel reached a small initramfs, reported
`baseband_guard` in the active LSM list, registered NTSync (`10:258`),
created and read a semaphore, and round-tripped a tmpfs xattr. Stock BBR
was available; SDP 900 mA was disabled. The original `.202` `libarc4`,
`rfkill`, `bluetooth` and `tls` modules all loaded via `finit_module`
without force flags. This does not exercise Bluetooth hardware, TLS
traffic, Android userspace or Baseband Guard enforcement.

**Known module BTF regression:** a second QEMU test used the same initramfs
and signed `.ko` files on the stock and `features-guard` Images. All four
modules loaded on both. On stock all four exposed readable BTF v1 headers
in `/sys/kernel/btf/`; on **both** `features` and `features-guard` only
`libarc4` did. `rfkill`, `bluetooth` and `tls` did not. The guard
candidate logged a module BTF mismatch.
Both kernels have the stock `CONFIG_MODULE_ALLOW_BTF_MISMATCH=y`; this is
not a signature or CRC failure. Do not assume module type information
is available to tracing/BPF users. Removing Baseband Guard alone does not
restore it. The next control is the unmodified networking/filesystem
baseline built with the pinned Kleaf manifest. Do not replace stock
modules or remove checks to mask the difference.

A local **Kbuild** control disabled the optional features and guard while
retaining the stock public signer. Its effective active config differs
from `.202` only in `SYSTEM_TRUSTED_KEYS` and three build capability
options (`CC_CAN_LINK`, `CC_CAN_LINK_STATIC`, `UAPI_HEADER_TEST`). Its
Image `4668ac05` passed the baseline export/config checks, but the same
three modules still lacked readable BTF in QEMU. This is not the pristine
Kleaf control. Stock vmlinux BTF has 141,468 type records, this control
141,469, and `features` 142,738. The stock and control string tables are
byte-identical, whereas the larger `features` table also shifts split-BTF
string references: the stock `libarc4.ko` offset for `arc4_ctx` resolves
to `imote_queue_worker` with the `features` base. **Even a readable module
BTF v1 header does not establish correct type names or IDs.**

A second **feature-disabled Kbuild control** reproduced the stock base
BTF without copying it into the kernel. Encoding the same first-control
DWARF with the pinned Google `pahole` and the local encoder produced
byte-identical output, so changing encoder alone did not fix it. The
first control had an extra BTF array type; its temporary and final version
objects had different banner lengths. In a separate output directory we
kept its `.config` byte-for-byte, used the same-length (but distinctly
branded) release suffix `-android15-8-Liki4Kernel-r37-stockctl`, and set
`KBUILD_BUILD_USER=liki4`, `KBUILD_BUILD_HOST=r37-audit0`,
`KBUILD_BUILD_VERSION=1`, and `KBUILD_BUILD_TIMESTAMP` to
`Wed Jul 15 13:58:53 UTC 2026` for both objects. These were tested as a
group, not one variable at a time.

The resulting Image SHA-256 is
`dbf5f2dd9e2ef6d08678bfb22dbefab088eef63d2d8e1faa3d2b2ae27b7ace24`.
Its embedded 6,118,877-byte base BTF is **byte-identical** to Google
15863337 (`369f09626d9e546d6d140abc388f1cd6f7a022d8d26798d73e7a291d43bfb2c2`).
The 9,450 export rows still match; the four original modules all loaded
and exposed BTF in the same QEMU check (4/4, previously 1/4). This
establishes a local comparison baseline for testing one feature group at
a time. It does **not** change the results for either existing feature
Image or establish Android/hardware compatibility.

To repeat these checks locally, point `ACK_SRC` at the pinned common tree,
`ACK_OUT` at an arm64 build with `usr/include` and `usr/gen_init_cpio`,
and `CLANG` at clang-r510928. Use the extracted `.202` system module
directory, not rebuilt modules. Each command takes a **new** serial log
path; the BTF check returns nonzero if a module loads without its metadata.

```bash
probe=experimental/oos17-6.6.118/qemu/run.sh
bash "$probe" smoke "$GUARD_IMAGE" "$SYSTEM_MODULES" qemu-smoke.log
bash "$probe" btf "$STOCK_IMAGE" "$SYSTEM_MODULES" qemu-btf-stock.log
bash "$probe" btf "$GUARD_IMAGE" "$SYSTEM_MODULES" qemu-btf-guard.log
```

The actual `.202` `boot.img` is 96 MiB. Its v4 header has no ramdisk
and declares zero signature bytes, **but the kernel is not the last
payload**. A 16 KiB region after the page-aligned kernel contains two
`AVB0` records: their salted SHA-256 descriptors match the stock boot
prefix and `generic_kernel` respectively. The outer AVB hash descriptor
covers both the prefix and that region (36,823,040 bytes). A patched
Image fits in the partition, but retaining the old records would attest
the wrong bytes. No boot image, signature, or installer was generated.

### Experimental `ksun-susfs` profile (KSUN `33355` + SUSFS `v2.4.0`)

The `ksun-susfs` profile combines the stock `.202` GKI baseline with
KernelSU-Next `v3.4.2` / manager version `33355` and SUSFS `v2.4.0`.
The base uses pinned common `c4127a25dcf3`, clang `r510928`,
`CONFIG_LTO_NONE=y`, `CONFIG_MODULE_ALLOW_BTF_MISMATCH=y`, the trusted
stock GKI public signer, and no non-KSUN/SUSFS feature options. It adds
KSUN `33355` (`4c706b5938665866ebe16944a481a7b91e3396af`) through the
shared `patches/ksun-33355-susfs-v2.4.0.patch`, applied with `--fuzz=0`
and zero rejects, then applies upstream SUSFS `v2.4.0`
(`27dd26e169d1ccec7b4d48bb2d157aaa90bb18a5`) using the verbatim
`50_add_susfs_in_gki-android15-6.6.patch` plus
`CFLAGS_exec.o += -DKSU_NO_PREINIT` in `fs/Makefile`.

Measured local outputs are gitignored under
`artifacts/CPH2653_17.0.1.202_GLO-6.6.118-ksun-susfs-v2.4.0/`:

| `ksun-susfs` artifact | SHA-256 |
| --- | --- |
| `Image` (37,194,240 bytes, `6.6.118-android15-8-Liki4Kernel-4k`) | `bec855964eac2f435d0ef6bda83634cab8992fad501007500df1cf251fe543b7` |
| `Module.symvers` (all 9,450 rows byte-identical to build 15863337) | `49c001544aa6be9dc33c96c47da79717094161dfafca04e2c43aeba258d35ac0` |
| `kernel.config` | `f8280e7fbd5f812a210afb2ac44b27c32598978a6d60f0026373cfd6dd576cf5` |
| `Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0_boot.img` (96 MiB / 100,663,296 bytes, v4 header, stale AVB records stripped) | `2d58b03a01874baa1d2b47fca6656e5305d110c27c69e1e0839290b52776cf94` |
| `Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0.zip` (AnyKernel3) | `e1394c584343479ad0e6a270cda82e0688a25f802fd1dea7ce1a1f6396fb9965` |
| `qemu-ksun.log` | `9ffd454598f3ec0a8d7e477b4a8cd09f35b65f2f98cfb99ae5b8d3226429a7c5` |

`verify.py --profile ksun-susfs` passed: arm64 4K pages, clang
`r510928`, the embedded stock GKI public signer, all 9,450 of 9,450
`Module.symvers` rows, and no leaked feature, Baseband Guard or BBRv3
options. This remains a QEMU/static verification result, not proof of a
physical `.202` hardware boot.

On QEMU 10.0.13 AArch64 `virt`, `run.sh ksun` booted the Image, loaded
all four original `.202` system modules (`libarc4`, `rfkill`, `bluetooth`
and `tls`) through `finit_module` with `flags=0`, and passed live
`SYS_reboot` supercall probes. The log records the expected
`CONFIG_MODULE_ALLOW_BTF_MISMATCH=y` module-BTF message, SUSFS version
`v2.4.0`, variant `GKI`, `CONFIG_KSU_SUSFS_SUS_PATH=1`,
`CONFIG_KSU_SUSFS_PRIORITY_UID_FILTER=1`, and `OP13-KSUN-SUSFS-PASSED`.

**Device reports.** The tester initially reported KernelSU-Next and SUSFS v2.4.0
working on OOS 16 `.600` and OOS 17 `.202` with their respective kernels.
The tester subsequently confirmed Wi-Fi, mobile data, Bluetooth, storage,
enforcing SELinux and root isolation on `.202` r1. These observations do not
identify the installed image digest or validate a subsequent CI rebuild.
For the later r4 phone baseline, see the [feature matrix](OOS17-FEATURE-MATRIX.md).

The [`.202` r1 prerelease](https://github.com/Liki4/OnePlus_KernelSU_SUSFS/releases/tag/oos17-17.0.1.202-r1)
publishes the local ZIP and boot image listed above, not the binaries from
[Kleaf run 46926465142](https://github.com/Liki4/OnePlus_KernelSU_SUSFS/actions/runs/46926465142).
The CI Image SHA-256 is `f002df3310414979ae17f54b10b932e5045094213f94ed9835a18e304dfcbd0b`;
it passed the same 9,450-row export check but is not byte-identical to the
local Image.

**Feature parity after the device test.** Comparing embedded configs from
the `.202` stock kernel (`3ccbdb1b`) and the local `ksun-susfs` Image
(`bec85596`) gives the following starting point:

| Decision | Evidence | Next check |
| --- | --- | --- |
| Keep stock BBR, Unicode, FQ and FQ-CoDel. | All four are built into both kernels. Both configs default to CUBIC; stock QEMU can select BBR on a socket. | Read Android's available and selected TCP algorithms before proposing any change to defaults. |
| Evaluate one missing option in isolation. | Neither kernel enables CAKE, PIE, FQ-PIE or NTSync. There is also no `sch_cake.ko`, `sch_pie.ko`, `sch_fq_pie.ko` or `ntsync.ko` among the extracted `.202` system DLKM (96), vendor boot (519) or vendor DLKM (467) module paths. | Start with CAKE alone: attach it to a disposable QEMU interface and verify packet counters advance, without changing Android's default qdisc. |
| Keep scheduler and root-policy checks separate. | The tester confirms enforcing SELinux and root isolation on r1. The offline DT overlay does not identify the live scheduler. | Read the live scheduler state before proposing scheduler changes; preserve r1's permissions. |

The packaging check ran the actual static arm64 `tools/magiskboot`
(SHA-256 `4c480c9ffc51b4b9d8c3760bb188fd1eb73972a90983963ef791bca6faa65d6c`)
extracted from the AnyKernel3 ZIP inside arm64 QEMU. Against the stock
`.202` `boot.img`, real `unpack` and `repack` produced a
100,663,296-byte v4 image with SHA-256
`15fe293fa73fa821d651daf4c19e2c60e045a6e0c2566c15844df5779d91e11d`.
The replacement `Image` bytes at offset 4096 matched exactly. The repack
dropped the two extra pre-vbmeta `AVB0` descriptors at stock offsets
`36806656` and `36808896`, preserved the footer-declared 2,368-byte
vbmeta payload byte-for-byte (SHA-256
`17179c6d59a7fcc2cd1d6d354dc65051d893f668f8b46da4a91846e41bc7248b`),
relocated it to the new page-aligned kernel end `37199872`, and updated
`original_image_size` and `vbmeta_offset` in the trailing `AVBf` footer.
By contrast, `pack-boot.py` strips all stale AVB markers for standalone
`fastboot`/`dd` recovery images.

#### Historical r1 only: pre-reboot inactive-slot flashing, verification and recovery

**Not for r6 or r7:** the dual-signer AK3 refuses inactive slots and OTA postinstall.

This runbook is for a rooted OOS 16 `.600` installation with the `.202`
OTA already present on the inactive slot. It is not evidence that the
profile has booted on hardware.

1. Before flashing, confirm the slot layout with
   `getprop ro.boot.slot_suffix`; if the active slot is `_a`, the
   inactive slot is `_b`, and vice versa. Confirm
   `/dev/block/by-name/boot_<inactive>` currently contains the stock `.202`
   kernel (`6.6.118-android15-8-gc4127a25dcf3-ab15863337-4k`). Record the active
   `boot_<active>` partition hash before making any change. Keep both
   stock `firmware/CPH2653_17.0.1.202_GLO/boot.img` and the repacked
   `Liki4Kernel_..._boot.img` available on the PC.
2. In Kernel Flasher, explicitly select the **inactive** slot and flash
   `Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0.zip`.
3. Do **not** reboot until verifying from the still-rooted `.600` system
   that `/dev/block/by-name/boot_<inactive>` contains the banner
   `6.6.118-android15-8-Liki4Kernel-4k` and that the active `.600`
   `boot_<active>` partition hash is unchanged. If Kernel Flasher did not
   update the inactive partition or reported a `magiskboot` error, write
   the verified repacked `Liki4Kernel_..._boot.img` to
   `/dev/block/by-name/boot_<inactive>` with `dd` followed by `sync`,
   triple-checking the slot first, then repeat the banner and active-slot
   checks.
4. After rebooting into `.202`, confirm `uname -a` reports
   `6.6.118-android15-8-Liki4Kernel-4k`, KernelSU-Next Manager is
   `v3.4.2` / `33355` with root active, `ksu_susfs show version` returns
   `v2.4.0`, and basic hardware works: Wi-Fi, Bluetooth, cellular/radio
   and storage.
5. Recovery with an unlocked bootloader: if `.202` boots but root is
   missing, run `adb reboot bootloader`, confirm the current slot, and
   flash `fastboot flash boot_<current_slot> Liki4Kernel_..._boot.img`.
   If `.202` bootloops, flash stock with
   `fastboot flash boot_<current_slot> firmware/CPH2653_17.0.1.202_GLO/boot.img`,
   or use `fastboot set_active <old_slot>` if the prior `.600` slot is
   intact and still bootable.

### PIE-only candidate (local rc1)

`ksun-susfs-pie` starts at `.202` r1 (`cc62fe4`). The only newly enabled
option in the embedded config is `CONFIG_NET_SCH_PIE=y`. FQ-PIE becomes
visible to Kconfig but stays disabled; CAKE stays disabled. TCP still
defaults to CUBIC. No device startup scripts or network defaults changed.

In a NIC-less arm64 QEMU guest, `qemu/run.sh pie` explicitly attaches
`pie` to loopback. The published r1 Image rejected the attach (`ENOENT`).
On the candidate, eight numbered UDP datagrams were delivered in order;
the selected queue counted eight packets / 368 bytes and PIE's
`tc_pie_xstats.packets_in` advanced from 0 to 8. Both guests initially
reported `pfifo_fast`. This establishes that the queue is selectable
and used, not that it improves latency or throughput on a phone.

`qemu/run.sh ksun` passed on that same Image: four original `.202`
modules loaded without force and SUSFS reported `v2.4.0` / `GKI`.
The stock GKI signer check passed and all 9,450 export rows were
byte-identical to Google's table. The AK3 ZIP, standalone boot image
and actual arm64 magiskboot repack all contain that same kernel.

| PIE rc1 local artifact | SHA-256 |
| --- | --- |
| Image | `8d0ee7b2c77767d9cd6d98f3e03f5117fb73af5b6840cce07f783d3c01c44a51` |
| AK3 (`_PIE_rc1.zip`) | `2fec4e2a5e430bc876f1b6d64c01a1018bf724f38bfe9c692cb9353f411a7b07` |
| Standalone boot (`_PIE_rc1_boot.img`) | `e426f1cad1c486dd97e207f6972612ddfb7bed4c6d15ee82f7b11f33614b5048` |

Local only: no remote CI or `.202` hardware result for this candidate.
Keep r1 available for recovery. FQ-PIE can now be tested separately
against this PIE-only control, since its Kconfig option depends on PIE.

### Historical .202 CAKE-only rc1: diagnostic, withheld from flashing

`ksun-susfs-cake` reuses the r1 kernel sources. Its only effective local
config change is `CONFIG_NET_SCH_CAKE=y`. Its Image SHA-256 is
`08855564987f26ee1e60d0073627a83547ad737356f6a3f497926831cc761688`.
The signer, all 9,450 exports, four-module load and SUSFS `v2.4.0` QEMU
checks passed. Local ZIP, raw boot and actual AK3 magiskboot repack all
embed that Image. This establishes packaging, not permission to flash.

`qemu/run.sh cake` uses the VM's loopback with no external NIC. On r1
the CAKE attach failed with `ENOENT`; on rc1 eight UDP datagrams were
delivered and the attached CAKE instance counted 8 packets / 368 bytes.
Both guests initially reported `pfifo_fast`. This is not a throughput
benchmark or a measurement of Android's active interface queues.

| QEMU Image | Base BTF type records | Stock modules loaded | Modules exposing BTF v1 | Stock `libarc4` pointer target ID 141470 |
| --- | ---: | ---: | --- | --- |
| `.202` stock | 141,468 | 4/4 | 4/4 | `struct arc4_ctx` |
| Published local r1 | 142,154 | 4/4 | 0/4 | Function `xhci_queue_address_device` (BTF unavailable at runtime) |
| CAKE rc1 | 142,222 | 4/4 | 1/4: `libarc4` only | Function `xhci_hc_died` (incorrect BTF exposed) |

The same split struct's name offset resolves to `xfrm_policy_destroy_rcu`
on rc1 rather than `arc4_ctx`. The other three modules expose no BTF.
The r1 Kleaf CI Image also exposed 0/4 in the same QEMU probe. The
`libarc4` result on rc1 is **not** an improvement over r1: a BPF/tracing
consumer can read incorrect type information. This is a metadata
regression, not an observed radio, Bluetooth or Wi-Fi failure.

To reproduce, run the `cake`, `ksun` and `btf` modes with the same
`.202` modules and distinct serial logs. The targeted offline semantic
check `python3 experimental/oos17-6.6.118/qemu/check-arc4-btf.py Image
libarc4.ko` should pass on stock and fail on these two custom Images.
Even passing this one reference does not certify the full module BTF.

Keep r1 as the device baseline. CI for rc1 is diagnostics-only; do not
upload a flashable rc1 ZIP, publish r2, or stack another feature here.
Moving CAKE to a `.ko` is not a demonstrated workaround: the built-in
`sch_cake.o` references `flow_hash_from_keys` and `nf_ct_get_tuple_skb`,
neither of which is in r1's export table. Do not widen the KMI as a
shortcut. Next investigate stock base type-ID/string compatibility for
signed split modules; retain their bytes and the signature and ABI checks.

#### Attribution: same signed modules, CAKE off / on / off

The stock control was the Image verified byte-for-byte against the
kernel payload of the `.202` OTA boot partition. One NIC-less QEMU
initramfs loaded 16 `.202` system modules with `finit_module(..., "", 0)`:
`libarc4`, `rfkill`, `bluetooth`, `tls`, `zsmalloc`, `zram`,
`virtio_pci_modern_dev`, `virtio_pci_legacy_dev`, `virtio_pci`, `virtio_blk`,
`mii`, `can-dev`, `vcan`, `can`, `slhc`, `usbmon`. Each module matched
the corresponding Google 15863337 module byte-for-byte. For readable
sysfs entries the probe compared the **whole** blob to the module's
ELF `.BTF` section, then checked nonzero type-name offsets against
their meanings with the stock base. A proven wrong name is sufficient
to reject the metadata; correct names alone do not prove correct types.

All 16 modules loaded in every row:

| Image | Readable module BTF / 16 | Proven wrong by name among readable entries |
| --- | ---: | --- |
| Stock `.202` | 16 | None; reference. |
| Locally rebuilt no-feature control `dbf5f2dd` | 16 | None; base BTF identical to stock. |
| Published r1 `bec85596` | 0 | No metadata exposed in this sample. |
| Withheld CAKE rc1 `08855564` | 2 | Both: `libarc4` resolves `arc4_ctx` as `xfrm_policy_destroy_rcu`; `slhc` resolves `cstate` as `PER`. |

A separate incremental A/B/A build fixed the patched source, output
directory, signer, compiler, pahole, build user/host, build number and
timestamp (including the temporary version object). Embedded configs
differed only at `CONFIG_NET_SCH_CAKE`; all three matched the stock
9,450-row export fingerprint. **Off / on / off** reproduced **0 / 2 / 0**
readable entries, with the same two wrong names in the on build. The
two off Images were not byte-identical, but their entire base BTF was
(`d280a6ae4f774fe05133ed317cbe5461c7677595802ab3a31d30f104ba6b8a32`);
on had base `88d5bf44f2f8808439a1140579ba003a862a26b9a4a19d74b81f7c9017a8de49`
and 68 more type records. This isolates the change in **exposure** to
the CAKE build toggle on this root baseline, not a defect in CAKE packet
scheduling. It does not isolate KSUN versus SUSFS in the earlier r1 loss.

**Release decision:** missing module type information can be a documented
limitation on the experimental r1 for users who do not need it; incorrect
information registered as usable is a blocker. The 16-module result does
not certify the other system/vendor modules or Android BPF workloads.
For short-term containment, investigate skipping registration of split
metadata of unverified base provenance, while retaining vmlinux BTF,
module loading/signature checks and an explicit diagnostic. Hiding sysfs
alone is insufficient: the r37 module notifier allocates a BTF ID and
registers the object before creating the sysfs entry. For full parity,
resolve the unchanged module's old base and local IDs and strings against
the stock reference, then remap onto structurally equivalent types in the
actual kernel; reject ambiguous or changed layouts. Simply copying the
stock table or appending new base types is not a fix for split-local IDs.
Neither mitigation is implemented. Recheck semantic correctness (including
member offsets and referenced types), BPF API visibility, stock module
loads and representative Android workloads before promotion.

## `.300` upgrade investigation and `r43` adaptation

Flashing the `.202` AnyKernel3 package onto a `CPH2653_17.0.2.300(EX01)`
(`CPH2653_11.H.10_3100_202612081708`) device boots, but Wi-Fi, Bluetooth,
and mobile data all fail. Investigation on the live device and the matching
`firmware/CPH2649IN_17.0.2.300_H.10` images identified the module loading failure:
**module signing key rotation**, not a KMI/CRC break.

- `.300` updates the GKI kernel and all 96 `system_dlkm` modules from Google
  build `15863337` (`android15-6.6-2026-01_r37`, `c4127a25dcf3`) to build
  `16683816` (`android15-6.6-2026-01_r43`, `cfe96e1b603c6dbc4e916e54e30ef4b984326e0a`).
  The stock `.300` `boot.img` Image (`4b190249bd9845f134d081b255d5e9f1cb5056a5e08491034866a330cdc718fc`)
  matches Google CI `16683816` byte-for-byte.
- Checking the live device partitions against `firmware/CPH2649IN_17.0.2.300_H.10`
  confirmed `system_dlkm.img` (`20ee07dc769b9e40b663c7ad1806e3166b21a074cf4088c06b6dab94c2a99faf`),
  `vendor_dlkm.img` (`a85a6c6821b3d685bcac4c75e26bf5b0a5c57385c28ca03a2bea8e09913ea264`),
  `vendor_boot.img` (`8855b965664cc27ebe125e9865207e48ac21fe6b6a6320a1850e0ad4d026a204`),
  and `dtbo.img` (`66fca326401fee839da6f511ab86ab09ad30efc2aa65e9d1dadc42d1d7b427cd`,
  still setting `HMBIRD_OGKI`) match the phone's `_b` slot byte-for-byte.
- Comparing all 9,104 exported kernel CRCs from the running `.202` `boot_b`
  against `.300` modules showed **0 CRC mismatches and 0 missing symbols** across
  all 96 `system_dlkm` modules and **0 CRC mismatches** across all 467
  `vendor_dlkm` modules.
- Under `CONFIG_MODULE_SIG_PROTECT=y`, the `.202` kernel only trusts the `r37`
  signer (serial `5A358FA1E4039F06B44982CE80BFE689F8B77239`, DER SHA-256
  `35378257571909317a22f1a71edd672034b86e877874699cea1d317205353d6e`).
  The `.300` `system_dlkm` modules are signed with the new `r43` key
  (serial `01E70AC151426BD8BB94A2DEFCA5D68F4EF923CA`, SKI
  `CD:12:B3:4F:48:7B:21:64:CD:17:43:14:B8:C6:D1:16:64:5E:4C:BC`, DER SHA-256
  `dcbd74f43c4c9847651f2939bd4f3613ef43277a149e645d08502e8977642846`).
  Unsigned `vendor_dlkm` modules still loaded so the device booted, while
  `system_dlkm` stayed at **0 / 96 loaded**:
  - **Wi-Fi**: missing `rfkill.ko` and `libarc4.ko` blocked `cfg80211.ko` /
    `mac80211.ko` and caused `qca_cld3_peach_v2.ko` unknown-symbol failures
    (`CMD_STA_START_FAILURE` / `WifiNative Failure`).
  - **Bluetooth**: missing `rfkill.ko`, `bluetooth.ko`, `btqca.ko`, `btbcm.ko`,
    `hci_uart.ko`, `hidp.ko`, and `rfcomm.ko` blocked `btpower.ko`,
    `btfm_slim_codec.ko`, and `bt_fm_swr.ko` (repeated Bluetooth crashes and
    `audiohalservice.qti` restarts).
  - **Mobile data**: the old Image failed the `AF_TIPC` socket probe. Both
    `nicmd` and `qcrilNrd` use libraries containing TIPC messengers, making
    the missing `tipc.ko` a plausible cause. `SETUP_DATA_CALL` returned
    `OEM_DCFAILCAUSE_4 (0x1004)` with `rmnet_data*` left `DOWN`.
    Both TIPC and LTE recovered, but this does not isolate the cause of the modem error.

**Differences from `r37` (`15863337`) to `r43` (`16683816`):**

- **IKCONFIG**: only one addition, `CONFIG_ARM64_ERRATUM_4118414=y`.
- **Exports**: `9,098 -> 9,116` (`9,468` `Module.symvers` rows, sorted SHA-256
  `ab67374169d595cdcbe9591ee618d66f2458432b866f97d05568bd18a2958bae`).
  Zero removed symbols and zero CRC/export-type changes; 18 Android vendor
  hooks were added, none of which are referenced by `.300` `vendor_boot.img`
  or `vendor_dlkm.img`.
- **Manifest**: `experimental/oos17-6.6.118/manifest_16683816.xml` (SHA-256
  `891bc20b7ce93a6bba45b1ab14de96e1e3b242d67a4f36f7d7f429a7dc941025`); only
  `common` (`cfe96e1b603c6dbc4e916e54e30ef4b984326e0a`) and `build/kernel`
  (`a4049bc9debc1f1aa10f5846911d2c8d655be8ee`) changed relative to
  `manifest_15863337.xml` (kept for reference).
- **Dual-signer policy and CI update**:
  `experimental/oos17-6.6.118/gki-module-signer.pem` now embeds both public
  certificates (`r43` first, `r37` second) so a single `r43`-based kernel
  keeps `CONFIG_MODULE_SIG_PROTECT=y` while accepting both `.300` and `.202`
  signed `system_dlkm` modules. Linux 6.6 `certs/extract-cert.c` loops over
  multiple PEM certificates in one file. `verify.py`, `apply-*.sh`,
  `pack-ak3.sh`, `qemu/`, `.github/workflows/oos17-baseline.yml`, and the
  OOS 17 unit tests are updated accordingly.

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
