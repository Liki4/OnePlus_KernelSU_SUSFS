# Liki4Kernel

Liki4Kernel (`Liki4/OnePlus_KernelSU_SUSFS`) is an automated custom kernel build pipeline for the **OnePlus 13 running OxygenOS** (OOS 15, OOS 16 and experimentally OOS 17). It builds KernelSU/KernelSU-Next kernels with SUSFS and a curated set of performance, networking, security, and compatibility patches.

## Supported targets

Every target is pinned to an exact kernel version and exact OnePlusOSS commit SHAs. No target tracks a floating `latest` branch.

| Config | OxygenOS | Kernel version | Common SHA | Modules/devicetree SHA | Manifest |
|--------|----------|----------------|------------|------------------------|----------|
| `OP13-6.6.118` | OOS 16 | 6.6.118 | `e1b346b6b4f4` | `d50b305f7da9` | `oneplus_13_6.6.118_w.xml` |
| `OP13-6.6.89` | OOS 16 | 6.6.89 | `5a5534458764` | `9e08115481a5` | `oneplus_13_6.6.89_w.xml` |
| `OP13-CPH-6.6.89` | OOS 15 global | 6.6.89 | `aabe047d52d1` | `94abfbeabb2b` | `oneplus_13_global_6.6.89_v.xml` |
| `OP13-CPH-6.6.56` | OOS 15 global | 6.6.56 | `cec4a1056a32` | `de0016ff6d2b` | `oneplus_13_global_6.6.56_v.xml` |
| `OP13-6.6.30` | OOS 15 | 6.6.30 | `f9c1a38fe1bf` | `1fdb1a2da147` | `oneplus_13_6.6.30_v.xml` |

The normal A15/A16 release matrix covers the five targets above.

### OOS 17: CPH2653 EX01

The [stable r7 baseline](docs/OOS17-R7-RC1-TEST.md) is the exact
`A17_300_202` AK3 tested on `17.0.2.300(EX01)`. It retains the `r7-rc1`
filename for traceability. It uses GKI r43 with the r43 and r37 public module
signers, Clang 20, ThinLTO, Oryon tuning and BBRv3 by default. It adds ADIOS,
OGKI HMBIRD auto-start, a wired ADB endpoint gate and an SDP 900 mA request.
The [dual-signer r6](docs/2026-12-26-oos17-300-changelog.md) remains the rollback.
Both `.300` and `.202` passed the 52-module guest checks; only `.300` was phone-tested
with this ZIP. Use Kernel Flasher on the **active slot** of the matching
running firmware. A `.202`-only AK3 is **not** suitable for `.300`.

The OP13 GLO 17.0.0.102 and 17.0.1.202 stock kernels share the same GKI pin.
The separate OOS 17 workflow offers experimental `baseline`, `features`,
`features-guard`, `ksun-susfs`, `ksun-susfs-cake` (diagnostic only), `ksun-susfs-pie`, `ksun-susfs-fq-pie`,
`ksun-susfs-tmpfs`, `ksun-susfs-r2-rc1`, `ksun-susfs-r3-rc1`, `ksun-susfs-r4-rc1`, `ksun-susfs-r4-rc1-userns`, `ksun-susfs-r2-ttl-hl`,
`ksun-susfs-r2-ipset`, `ksun-susfs-r2-nat6`, and an isolated `features-bbr3` diagnostic profile.
The `.202` [root-only r1 prerelease](https://github.com/Liki4/OnePlus_KernelSU_SUSFS/releases/tag/oos17-17.0.1.202-r1)
is separate from the A15/A16 release matrix. The local `.202 r3-rc1-tagfix1`
phone build combines the three optional qdiscs, tmpfs xattrs/ACLs, TTL/HL
rewrite, IP sets and IPv6 NAT. See the [current feature matrix](OOS17-FEATURE-MATRIX.md)
for device versus QEMU evidence, the NTSync experiment and the stock-module BTF
limitation, or the [r3 test/rollback guide](docs/OOS17-R3-RC1-FLASH.md) for the local package.
The separate [r4 device-test guide](docs/OOS17-R4-RC1-FLASH.md) covers NTSync,
Baseband Guard, default-off SDP charging and Droidspaces. The USER_NS-enabled r4 has a matching phone baseline; tagfix1 remains a tested rollback.
For the USER_NS-enabled r4 sibling and how to return to the off build,
see the [USER_NS on/off guide](docs/OOS17-R4-USERNS-TEST.md).
The local [`.202` r5 candidate guide](docs/OOS17-R5-RC1-TEST.md) covers r4 USER_NS
plus a default-off OGKI HMBIRD provider, opt-in BBRv3 and the MLGO trial.
The [r5 phone report](oos17-r5-report.txt) matches the [package checksums](docs/OOS17-R5-RC1.SHA256SUMS): Android booted, BBRv3 was available with CUBIC still default, and the OGKI scheduler control was off at collection. See the [feature matrix](OOS17-FEATURE-MATRIX.md) for the distinction between device observations and guest tests, and the [build pressure report](docs/OOS17-R5-BUILD-PRESSURE.md) for host measurements.

The hosted [`oos17-ak3-release` workflow](.github/workflows/oos17-ak3-release.yml)
builds the `.300/.202` r7 profile with **KSUN v3.5.0 (33808)**. This is a new build,
not the phone-tested 33355 binary above. By default it builds only the OOS 17 AK3
and publishes nothing. Set `build_all` to build all six AK3 ZIPs without publishing.
`publish` always requires fresh builds of all six targets from the same run on `main`.
The release helper checks the embedded KSUN tag and the draft asset digests before
publishing `ksun-v3.5.0-33808`. It never downloads earlier releases or overwrites
existing tags. These build checks do not establish phone or runtime compatibility.

## Pinning policy

Kernel source manifests never track moving OnePlusOSS branch names. Each supported target is immutable: its manifest points both OnePlusOSS kernel projects at exact 40-character commit SHAs, and its config filename/model identify the corresponding kernel version.

Future OnePlus kernel updates are added as **new pinned entries** rather than moving existing entries. The upstream monitor distinguishes two kinds of upstream changes:

- KernelSU-Next, SUSFS, WildKernels kernel patches, and Baseband Guard changes automatically rebuild all pinned targets.
- OnePlusOSS kernel source changes, including newly published OnePlus 13 branches, open a `new-kernel-source` issue with the exact new SHAs or branch names so a new pinned config and manifest can be added deliberately.

## KernelSU-Next stable release pinning

KernelSU-Next release discovery is dynamic only while a workflow run is planned: the upstream monitor resolves the latest published stable upstream release once, then passes that concrete tag and expected commit SHA into the build. The build itself uses only the immutable 40-character commit SHA; it never consumes `dev`, another moving branch, or a prerelease, and it fails if the release tag no longer points at the monitored snapshot. Classic KernelSU remains available as the alternative KSU option.

The rolling A15/A16 release workflow downloads both official Manager APKs from
the same upstream release and checks their published SHA-256 digests. The combined
AK3 snapshot is ZIP-only and pins the same version across all six targets.

**OOS 15/16/17 compatibility target (2027-01-02):** [KernelSU-Next v3.5.0](https://github.com/KernelSU-Next/KernelSU-Next/releases/tag/v3.5.0)
(`33808`, `11c5ff88ed5da6dde1ffef055335352a37c36ae6`) with Android 15 / 6.6
SUSFS `v2.4.0` (`27dd26e169d1ccec7b4d48bb2d157aaa90bb18a5`).

`patches/ksun-33808-susfs-v2.4.0.patch` is the direct diff against pristine
33808 after applying `0001-susfs-port-to-kernelsu-next-dev.patch`,
`overwrite_hook_mode.patch` and `ksu_toolkit.patch`, in order, from the
[WildKernels v2.4.0 patch set](https://github.com/WildKernels/kernel_patches/tree/340becc1f323aa8446670c82ccb4a9fc1091ba22/next/susfs_fix_patches/v2.4.0).
Both pipelines apply it with zero fuzz. Generate UAPI headers before compiling
the preinit runner. Only explicit legacy `v3.4.2` builds use the 33355 patch
and `-DKSU_NO_PREINIT`.

## Features

- KernelSU or KernelSU-Next
- SUSFS hiding and compatibility patches
- Baseband Guard
- HMBIRD SCX scheduler support
- BBR and BBRv3 TCP congestion control
- CAKE and PIE qdisc support
- Thin LTO, MLGO, and `-mcpu=oryon-1` compiler tuning
- General kernel optimisation patches
- TTL target support
- IP_SET and IPv6 NAT support
- TMPFS XATTR and POSIX ACL support
- Unicode bypass fix
- Droidspaces support
- NTSync support
- Faster SDP 900 mA USB charging

## Builds and automation

- **Manual builds:** run the `Build and Release Liki4Kernel` workflow (`.github/workflows/build-kernel-release.yml`). It supports all five pinned configurations individually, `A15`, `A16`, or all targets through `A15+16`, and can publish a GitHub Release directly.
- **Automatic upstream monitoring:** the `Upstream Monitor & Auto-Build` workflow (`.github/workflows/upstream-monitor.yml`) runs every 12 hours. It tracks KernelSU-Next, SUSFS, WildKernels kernel patches, Baseband Guard, the OnePlusOSS OnePlus 13 kernel/module branches, and the list of published OnePlus 13 branch names.
- **Automatic rebuilds:** patch and root upstream changes trigger an `A15+16` release build automatically.
- **Kernel update notifications:** OnePlusOSS source updates and newly detected OnePlus 13 branches open a GitHub issue labeled `new-kernel-source` instead of rebuilding old pinned SHAs.
- **Status dashboard:** the latest upstream state is published to the [`status-page` branch](../../tree/status-page).

Builds are packaged as flashable AnyKernel3 ZIP files named `Liki4Kernel_*.zip` and published as GitHub Release assets when releases are enabled.

## Credits and special thanks

- [WildKernels](https://github.com/WildKernels) — upstream build system, patches, and kernel patch infrastructure
- [tiann](https://github.com/tiann) — KernelSU
- [rifsxd](https://github.com/rifsxd) — KernelSU-Next
- [simonpunk](https://gitlab.com/simonpunk) — SUSFS
- [sidex15](https://github.com/sidex15) — SUSFS module ecosystem
- [vc-teahouse](https://github.com/vc-teahouse) — Baseband Guard
- [ravindu644](https://github.com/ravindu644) — kernel build contributions
- [OnePlusOSS](https://github.com/OnePlusOSS) — kernel source releases
