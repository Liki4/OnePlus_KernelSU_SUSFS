# Liki4Kernel

Liki4Kernel (`Liki4/OnePlus_KernelSU_SUSFS`) is an automated custom kernel build pipeline for the **OnePlus 13 running OxygenOS** (OOS 15 and OOS 16). It builds KernelSU/KernelSU-Next kernels with SUSFS and a curated set of performance, networking, security, and compatibility patches.

## Supported targets

| Config | OxygenOS | Kernel branch/version | Manifest |
|--------|----------|-----------------------|----------|
| `OP13` | OOS 16 | android15-6.6 latest | `oneplus_13_w.xml` |
| `OP13-6.6.89` | OOS 16 | android15-6.6.89 | `oneplus_13_6.6.89_w.xml` |
| `OP13-CPH` | OOS 15 | android15-6.6 latest global | `oneplus_13_global_v.xml` |
| `OP13-CPH-6.6.56` | OOS 15 | android15-6.6.56 global | `oneplus_13_global_6.6.56_v.xml` |
| `OP13-6.6.30` | OOS 15 | android15-6.6.30 | `oneplus_13_6.6.30_v.xml` |

Only the five OxygenOS configurations above are in scope.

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

- **Manual builds:** run the `Build and Release Liki4Kernel` workflow (`.github/workflows/build-kernel-release.yml`). It supports all five configurations individually, `A15`, `A16`, or all targets through `A15+16`, and can publish a GitHub Release directly.
- **Automatic upstream monitoring:** the `Upstream Monitor & Auto-Build` workflow (`.github/workflows/upstream-monitor.yml`) runs every 12 hours. It tracks the OnePlus OSS kernel/module branches, KernelSU-Next, SUSFS, WildKernels kernel patches, and Baseband Guard. When a tracked upstream commit changes, it triggers an `A15+16` release build automatically.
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
