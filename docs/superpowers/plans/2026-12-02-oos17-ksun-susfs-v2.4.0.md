# OOS 17 (.202) KSUN v3.4.2 (33355) + SUSFS v2.4.0 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build, verify (9,450-row ABI + QEMU 4-module + SUSFS v2.4.0 supercall + real `magiskboot` repack check), and package the first hardware-testable OnePlus 13 OOS 17 `.202` kernel carrying ONLY KSUN `v3.4.2` (`33355`) + SUSFS `v2.4.0` as both a repacked `.202` `boot.img` and an AnyKernel3 ZIP, integrated into `experimental/oos17-6.6.118/` and `.github/workflows/oos17-baseline.yml`.

**Architecture:** Reuse the shared zero-reject `patches/ksun-33355-susfs-v2.4.0.patch` plus verbatim upstream SUSFS `v2.4.0` (`27dd26e169d1ccec7b4d48bb2d157aaa90bb18a5`) + `CFLAGS_exec.o += -DKSU_NO_PREINIT` on top of the frozen Google ACK build `15863337` (`c4127a25dcf3c8923daffa62632816f6acf0e135`, `clang r510928`, `CONFIG_LTO_NONE=y`, stock GKI public signer). Keep all non-KSUN/SUSFS features disabled, retain stock BTF configuration, verify the built `Image` and `Module.symvers` locally against build `15863337` and in QEMU, test AnyKernel3 `magiskboot` repack against the real `.202` `boot.img`, and deliver both `.img` and AnyKernel3 `.zip`.

**Tech Stack:** Bash, Python 3 (`unittest`, `struct`, `hashlib`), C (`nolibc` QEMU init), GNU `patch`, Android 15 Linux 6.6 Kbuild/Kleaf + Clang `r510928`, QEMU AArch64, AnyKernel3 / `magiskboot`.

**Spec:** `docs/superpowers/specs/2026-12-02-oos17-ksun-susfs240-design.md`

## Global Constraints

- Base kernel: `experimental/oos17-6.6.118/manifest_15863337.xml`, ACK common `c4127a25dcf3c8923daffa62632816f6acf0e135`, `clang r510928`, `CONFIG_LTO_NONE=y`, `CONFIG_ARM64_4K_PAGES=y`, stock GKI public module certificate (`gki-module-signer.pem`).
- KSUN: `v3.4.2` (`33355`), immutable commit `4c706b5938665866ebe16944a481a7b91e3396af`, patched via shared `patches/ksun-33355-susfs-v2.4.0.patch` (`--fuzz=0`, zero rejects).
- SUSFS: `v2.4.0`, immutable commit `27dd26e169d1ccec7b4d48bb2d157aaa90bb18a5`, kernel patch applied verbatim (`--fuzz=1`, zero rejects) with `CFLAGS_exec.o += -DKSU_NO_PREINIT` in `fs/Makefile`.
- No other features enabled (`BASELINE_DISABLED`, `BBR3`, `BBG`, `hide_adb_jdwp_sockets.patch` all excluded).
- All 9,450 official `Module.symvers` rows must match stock build `15863337` (`SYMVERS` digest in `verify.py`).
- Stock BTF config retained (`CONFIG_DEBUG_INFO_BTF=y`, `CONFIG_DEBUG_INFO_BTF_MODULES=y`, `CONFIG_MODULE_ALLOW_BTF_MISMATCH=y`).
- Both `boot.img` (96 MiB zero-padded v4 header, zero stale `AVB0`/`AVBf` outside `Image`) and AnyKernel3 ZIP must be produced from the exact same verified `Image`.
- Never commit OEM firmware (`firmware/`, `*.img`) or build artifacts (`artifacts/`).

## Review Focus

1. **Kleaf sandbox compatibility for in-tree `drivers/kernelsu/`:** External symlinks fail in Bazel/Kleaf sandboxes; `apply-ksun-susfs.sh` must copy KSUN `kernel/` files directly into `common/drivers/kernelsu/` and verify `common/BUILD.bazel` globs include them.
2. **Stale `AVB0` / `AVBf` records in repacked `boot.img` or AK3 `magiskboot` repack:** Leaving old `AVB0` digests or trailing `AVBf` on a modified boot image can break verification; verified by `pack-boot.py` self-checks (zero `AVB0`/`AVBf` outside `Image` payload) and mandatory local `magiskboot` unpack/repack test on real `firmware/CPH2653_17.0.1.202_GLO/boot.img`.
3. **Unintended `EXPORT_SYMBOL` or KMI CRC drift from KSUN/SUSFS:** Any added or mutated symbol breaks the 9,450-row `Module.symvers` fingerprint; verified by `verify.py --profile ksun-susfs`.
4. **SUSFS `v2.4.0` supercall & hook liveness at runtime:** A kernel can compile yet fail to answer `CMD_SUSFS_SHOW_VERSION` or fail to load signed `.202` modules; verified by QEMU `run.sh ksun` loading all 4 `.202` modules with `flags=0` and verifying `v2.4.0` + `GKI` + enabled features via `SYS_reboot`.
5. **Accidental leakage of `features` / `BBG` / `BBR3` into `ksun-susfs`:** Verified by `verify.py --profile ksun-susfs` rejecting every `BASELINE_DISABLED`, `CONFIG_BBG`, and `CONFIG_TCP_CONG_BBR3` option, plus unit tests in `tests/test_oos17_ksun_susfs.py`.

---

### Task 1: Add OOS 17 `ksun-susfs` Pipeline, Verifier Profile, QEMU Probe, Packagers & Unit Tests

**Files:**
- Create: `experimental/oos17-6.6.118/apply-ksun-susfs.sh`
- Create: `experimental/oos17-6.6.118/ksun-susfs.fragment`
- Create: `experimental/oos17-6.6.118/pack-boot.py`
- Create: `experimental/oos17-6.6.118/pack-ak3.sh`
- Create: `experimental/oos17-6.6.118/qemu/ksun-init.c`
- Modify: `experimental/oos17-6.6.118/verify.py`
- Modify: `experimental/oos17-6.6.118/qemu/run.sh`
- Modify: `.github/workflows/oos17-baseline.yml`
- Create: `tests/test_oos17_ksun_susfs.py`

**Interfaces:**
- Consumes: `patches/ksun-33355-susfs-v2.4.0.patch`, `experimental/oos17-6.6.118/gki-module-signer.pem`, `experimental/oos17-6.6.118/verify.py` (`SYMVERS`, `CERT`, `REQUIRED`, `BASELINE_DISABLED`).
- Produces:
  - `bash experimental/oos17-6.6.118/apply-ksun-susfs.sh <common-dir>` (supports optional `KSUN_SRC` and `SUSFS_SRC` env vars for offline local builds; otherwise fetches pinned GitHub/GitLab archives and verifies SHA-256).
  - `python3 experimental/oos17-6.6.118/verify.py <Image> <Module.symvers> --profile ksun-susfs [--config-out <path>]`.
  - `bash experimental/oos17-6.6.118/qemu/run.sh ksun <Image> <system-modules-dir> <new-serial.log>`.
  - `python3 experimental/oos17-6.6.118/pack-boot.py <stock-boot.img> <Image> <out-boot.img>` (zero-padded 96 MiB v4 boot image, zero stale `AVB0`/`AVBf` outside `Image`, self-verified).
  - `bash experimental/oos17-6.6.118/pack-ak3.sh <Image> <out-zip>` (supports optional `AK3_SRC` env var for offline local builds; otherwise clones/fetches pinned AnyKernel3).

- [ ] **Step 1: Write failing unit tests in `tests/test_oos17_ksun_susfs.py`**

Test:
- `verify.py --profile ksun-susfs` accepts a synthetic valid `ksun-susfs` config + cert + symvers, and rejects configs missing `CONFIG_KSU=y` / `CONFIG_KSU_SUSFS_PRIORITY_UID_FILTER=y` or enabling any `BASELINE_DISABLED` / `CONFIG_BBG=y` / `CONFIG_TCP_CONG_BBR3=y`.
- `pack-boot.py` builds a valid 96 MiB v4 `boot.img` from a synthetic v4 stock boot image containing trailing `AVB0` + `AVBf` records: preserves `os_version`/`cmdline`, sets `kernel_size == len(Image)`, embeds exact `Image` bytes at page offset 4096, pads to exact stock size, and leaves zero `AVB0`/`AVBf` bytes outside the `Image` region.
- `.github/workflows/oos17-baseline.yml` exposes `ksun-susfs` profile, invokes `apply-ksun-susfs.sh`, uses `ksun-susfs.fragment`, and runs `verify.py --profile ksun-susfs`.

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest tests/test_oos17_ksun_susfs.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement all Task 1 files cleanly**

Implement `apply-ksun-susfs.sh`, `ksun-susfs.fragment`, `verify.py`, `qemu/ksun-init.c`, `qemu/run.sh`, `pack-boot.py`, `pack-ak3.sh`, and `.github/workflows/oos17-baseline.yml` per spec Section 5.

- [ ] **Step 4: Run unit tests and YAML syntax check**

Run: `python3 -m unittest discover -s tests -v` and YAML parse check on `.github/workflows/oos17-baseline.yml`.
Expected: ALL PASS.

---

### Task 2: Local Full Arm64 Build, ABI Check, QEMU Runtime Probe, Dual Packaging & Real `magiskboot` Verification

**Files:**
- Output (gitignored): `artifacts/CPH2653_17.0.1.202_GLO-6.6.118-ksun-susfs-v2.4.0/` containing:
  - `Image`
  - `Module.symvers`
  - `kernel.config`
  - `qemu-ksun.log`
  - `Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0_boot.img`
  - `Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0.zip`
  - `SHA256SUMS`

- [ ] **Step 1: Full local arm64 Kbuild link of `Image` and `Module.symvers`**

Use a scratch copy of r37 `common` (`c4127a25dcf3`), run `apply-ksun-susfs.sh`, configure `.202` IKCONFIG + `ksun-susfs.fragment` + `CONFIG_LOCALVERSION="-Liki4Kernel-4k"` + `CONFIG_SYSTEM_TRUSTED_KEYS="certs/op13-r37.pem"` + `abi_symbollist.raw`, and link `Image` + `Module.symvers` with local `clang r510928` and `pahole` (reusing `/home/switch/.cache/liki4-202-stock-control.r3XkIE` copy as incremental seed if clean).

- [ ] **Step 2: Run `verify.py --profile ksun-susfs`**

Verify arm64 4K, banner `6.6.118-android15-8-Liki4Kernel-4k`, effective config, embedded stock GKI public signer, and exact match of all 9,450 `Module.symvers` rows.

- [ ] **Step 3: Run `qemu/run.sh ksun`**

Boot the built `Image` in QEMU AArch64 with the 4 extracted `.202` system modules (`/tmp/liki4-202-system.msDNmO/root/lib/modules/`):
- Assert all 4 modules (`libarc4.ko`, `rfkill.ko`, `bluetooth.ko`, `tls.ko`) load via `finit_module` with `flags=0`.
- Assert `SYS_reboot` `SUSFS_MAGIC` supercalls return `v2.4.0`, `GKI`, and enabled feature bitmask/strings, and serial log ends with `OP13-KSUN-SUSFS-PASSED`.

- [ ] **Step 4: Package BOTH `boot.img` and AnyKernel3 ZIP + run mandatory `magiskboot` unpack/repack test**

1. Run `pack-boot.py firmware/CPH2653_17.0.1.202_GLO/boot.img Image ..._boot.img` and verify self-check passes.
2. Run `pack-ak3.sh Image ...zip` and verify ZIP layout (`Image`, `anykernel.sh`, `tools/`, `META-INF/`).
3. Execute the actual `tools/magiskboot` from the produced ZIP against a scratch copy of `firmware/CPH2653_17.0.1.202_GLO/boot.img` (`unpack` -> replace `kernel` with our `Image` -> `repack`) — using `qemu-aarch64` or an arm64 QEMU helper — and inspect the repacked image header, embedded `Image` bytes, and `AVB0`/`AVBf` handling! Record exact findings.

---

### Task 3: Document Measured Evidence & Runbook, Review, and Commit

**Files:**
- Modify: `OOS17-COMPATIBILITY.md`
- Modify: `README.md` (briefly mention `ksun-susfs` experimental profile if appropriate)

- [ ] **Step 1: Update `OOS17-COMPATIBILITY.md`**

Record measured SHA-256 digests (`Image`, `Module.symvers`, `kernel.config`, `boot.img`, AnyKernel3 ZIP), QEMU `ksun` probe results, `magiskboot` unpack/repack verification findings, and the Pre-Reboot Verification + Recovery Runbook.

- [ ] **Step 2: Run full test suite & commit cleanly**

Run `python3 -m unittest discover -s tests -v`, review `git diff`, and commit all OOS 17 changes.
