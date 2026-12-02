# Liki4Kernel

Liki4Kernel (`Liki4/OnePlus_KernelSU_SUSFS`) is an automated custom kernel build pipeline for the **OnePlus 13 running OxygenOS** (OOS 15 and OOS 16). It builds KernelSU/KernelSU-Next kernels with SUSFS and a curated set of performance, networking, security, and compatibility patches.

## Supported targets

Every target is pinned to an exact kernel version and exact OnePlusOSS commit SHAs. No target tracks a floating `latest` branch.

| Config | OxygenOS | Kernel version | Common SHA | Modules/devicetree SHA | Manifest |
|--------|----------|----------------|------------|------------------------|----------|
| `OP13-6.6.118` | OOS 16 | 6.6.118 | `e1b346b6b4f4` | `d50b305f7da9` | `oneplus_13_6.6.118_w.xml` |
| `OP13-6.6.89` | OOS 16 | 6.6.89 | `5a5534458764` | `9e08115481a5` | `oneplus_13_6.6.89_w.xml` |
| `OP13-CPH-6.6.89` | OOS 15 global | 6.6.89 | `aabe047d52d1` | `94abfbeabb2b` | `oneplus_13_global_6.6.89_v.xml` |
| `OP13-CPH-6.6.56` | OOS 15 global | 6.6.56 | `cec4a1056a32` | `de0016ff6d2b` | `oneplus_13_global_6.6.56_v.xml` |
| `OP13-6.6.30` | OOS 15 | 6.6.30 | `f9c1a38fe1bf` | `1fdb1a2da147` | `oneplus_13_6.6.30_v.xml` |

Only the five pinned configurations above are published. The OP13 GLO
17.0.0.102 and 17.0.1.202 stock kernels share the same GKI pin.
The separate OOS 17 workflow offers `baseline`, `features`, `features-guard`
and an isolated `features-bbr3` diagnostic experiment, not flashable
releases. See [OOS 17 compatibility](OOS17-COMPATIBILITY.md)
for the patch list, verified module interfaces and outstanding checks.

## Pinning policy

Kernel source manifests never track moving OnePlusOSS branch names. Each supported target is immutable: its manifest points both OnePlusOSS kernel projects at exact 40-character commit SHAs, and its config filename/model identify the corresponding kernel version.

Future OnePlus kernel updates are added as **new pinned entries** rather than moving existing entries. The upstream monitor distinguishes two kinds of upstream changes:

- KernelSU-Next, SUSFS, WildKernels kernel patches, and Baseband Guard changes automatically rebuild all pinned targets.
- OnePlusOSS kernel source changes, including newly published OnePlus 13 branches, open a `new-kernel-source` issue with the exact new SHAs or branch names so a new pinned config and manifest can be added deliberately.

## KernelSU-Next stable release pinning

KernelSU-Next release discovery is dynamic only while a workflow run is planned: the upstream monitor resolves the latest published stable upstream release once, then passes that concrete tag and expected commit SHA into the build. The build itself uses only the immutable 40-character commit SHA; it never consumes `dev`, another moving branch, or a prerelease, and it fails if the release tag no longer points at the monitored snapshot. Classic KernelSU remains available as the alternative KSU option.

For KernelSU-Next releases, both official Manager APKs (standard and spoofed) are downloaded from the same upstream release and checked against their published SHA-256 digests. As of 2026-12-02, the verified stable release is `v3.4.2`, manager version code `33355`, commit `4c706b5938665866ebe16944a481a7b91e3396af`. This policy is not retroactive to the already published `r1` release. OxygenOS 17 is not enabled as a KernelSU-Next stable release target.

**OOS 15/16 compatibility target:** pair `33355` with upstream
SUSFS `v2.3.0` rather than backporting the `v2.4.0` integration. The build
pins SUSFS to immutable commit `ebf876ee4ec4761989b30bc9d545d8e2b85c2270`,
a pre-preinit `v2.3.0` commit whose Android 15 / 6.6 base patch matches the
`33355` file set. The `v2.4.0` patch is incompatible because it requires two
preinit files absent from `33355`.

KernelSU-Next `33355` predates the newer preinit hook architecture expected
by parts of WildKernels' generic `v2.3.0` repair patchset. The build therefore
keeps the upstream patchset and adds only three repo-local compatibility
patches for `init.c`, `setuid_hook.c`, and `dispatch.c`. The complete KSUN-side
patch chain has been rehearsed without unresolved rejects; it still requires a
CI kernel compile before being treated as a validated release.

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
