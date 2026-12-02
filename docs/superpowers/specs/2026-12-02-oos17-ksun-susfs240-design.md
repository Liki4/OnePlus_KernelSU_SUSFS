# OOS 17 (.202) Phase 1 Design: KSUN v3.4.2 (33355) + SUSFS v2.4.0 First Bootable Test Package

Date: 2026-12-02
Target: OnePlus 13 GLO OxygenOS 17 `CPH2653 17.0.1.202(EX01)` (`6.6.118-android15-8`, Google ACK build `15863337`)

## 1. Intent and Why

Move OnePlus 13 OxygenOS 17 adaptation from static/QEMU baseline experiments to the **first real-hardware bootable kernel package** with working root and hiding.

The immediate real-world driver: the device is currently running OxygenOS 16 `.600` with active root and KernelSU-Next Manager `v3.4.2` (`33355`), while the OxygenOS 17 `.202` OTA has already been installed to the **inactive A/B slot** awaiting reboot. Before rebooting into `.202`, we need a verified OOS 17 `.202` kernel carrying **KernelSU-Next `v3.4.2` (`33355`) + SUSFS `v2.4.0`** that can be flashed to the inactive slot via Kernel Flasher (AnyKernel3 ZIP), plus a matching standalone repacked `boot.img` for `fastboot` recovery if root is lost or boot fails.

To minimize first-boot blast radius, Phase 1 isolates **only** KSUN + SUSFS on top of the stock `.202` GKI baseline. All other OOS 16 features (Baseband Guard, NTSync, SDP 900mA, networking/qdisc, Droidspaces, compiler/LTO tuning, HMBIRD) are intentionally deferred to Phase 2+ so they can be audited against live `.202` hardware and ported one by one only where OOS 17 does not already provide an active equivalent.

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
1. **Pure `.202` stock GKI baseline + KSUN `33355` + SUSFS `v2.4.0`**:
   - Base kernel: pinned Google ACK `manifest_15863337.xml`, common commit `c4127a25dcf3c8923daffa62632816f6acf0e135`, `clang r510928`, `CONFIG_LTO_NONE=y`, `CONFIG_ARM64_4K_PAGES=y`, trusting the stock GKI public module signer (`gki-module-signer.pem`).
   - Root: KernelSU-Next `v3.4.2` (`33355`, immutable commit `4c706b5938665866ebe16944a481a7b91e3396af`) matching the device's installed Manager APK.
   - Hiding: SUSFS `v2.4.0` (immutable `gki-android15-6.6` commit `27dd26e169d1ccec7b4d48bb2d157aaa90bb18a5`), including `v2.4.0` features (`priority_uid_filter`, `sus_path_uid_filter`, `TIF_PROC_NO_SU`, updated `selinux_hide` hashing, and full `ksu_susfs` supercall support).
2. **Strict ABI & pre-flash runtime verification**:
   - Preserve all 9,450 official `Module.symvers` export rows (name, CRC, provider, export class, namespace) from build `15863337`.
   - Pass QEMU AArch64 boot smoke test: boot cleanly without panic/oops, load all 4 original `.202` system modules (`libarc4.ko`, `rfkill.ko`, `bluetooth.ko`, `tls.ko`) via `finit_module` with zero force flags, and confirm KSUN `33355` + SUSFS `v2.4.0` initialize and report `v2.4.0` via supercall.
3. **Dual flashable artifacts from the exact same verified `Image`**:
   - **AnyKernel3 ZIP**: for flashing to the inactive slot via Kernel Flasher while rooted on OOS 16 `.600`, and for later in-OS kernel updates on `.202`.
   - **Repacked `.202` `boot.img`**: for emergency `fastboot flash` recovery (or direct partition write) if root is lost after rebooting into OOS 17.
4. **Reproducible repo integration & runbook**:
   - Land the scripts, checksummed patchset, config fragment, verifier profile, QEMU smoke probe, and packaging tool under `experimental/oos17-6.6.118/` and `.github/workflows/oos17-baseline.yml`.
   - Document pre-reboot verification steps and post-reboot recovery procedures in `OOS17-COMPATIBILITY.md`.

### Non-Goals (Phase 1)
- No non-KSUN/SUSFS features in this build (`features.fragment`, Baseband Guard, BBRv3, Droidspaces, Thin LTO, `-mcpu=oryon-1`, HMBIRD/Fengchi).
- No changes to the published OOS 15/16 release pipeline (`.github/workflows/build-kernel-release.yml` or `upstream-monitor.yml`) in Phase 1.
- No attempt to force zero-diff prebuilt module split-BTF (see Section 3).

### Anti-Goals (Failure Conditions)
- Any modification or CRC drift in the 9,450 stock `Module.symvers` rows, or loss of trust in the stock GKI public module signing certificate.
- Leaving stale `.202` `AVB0` descriptors or trailing `AVBf` footer inside a repacked `boot.img` with a replaced `Image`.
- Shipping a patch chain that relies on ignored `.rej` files, missing `v2.4.0` KSUN hooks, or mismatched `KSU_VERSION` (must report `33355`).
- Delivering an AnyKernel3 ZIP whose `magiskboot` repack behavior on `.202`'s `boot.img` (with its 16 KiB `AVB0` region) has not been verified beforehand.

### Recorded Follow-Up / Sequenced Projects
1. **Sequenced First (Step 1) — Migrate OOS 15/16 from SUSFS `v2.3.0` to `v2.4.0`**: Per user direction, execute this migration FIRST so the shared `patches/ksun-33355-susfs-v2.4.0.patch` + `KSU_NO_PREINIT` integration can be live-tested on the user's current OOS 16 `.600` phone, retiring the `v2.3.0` (`ebf876ee`) workaround completely before building the OOS 17 `.202` dual package (Step 2).
2. **Follow-Up B — OOS 17 Incremental Feature Alignment**: Once `.202` boots on hardware with root, inspect live `.202` state (DT HMBIRD path, networking/qdisc, etc.) and port remaining OOS 16 features one by one, skipping any feature already present and active in stock OOS 17.
3. **Follow-Up C — Production CI Promotion**: Promote OOS 17 into the release workflow only after real-device validation (boot, root, Wi-Fi, Bluetooth, cellular/radio, storage, scheduler) succeeds.

## 3. Constraints and Engineering Decisions

### Immutable Input Pins
- **ACK manifest & common SHA**: `experimental/oos17-6.6.118/manifest_15863337.xml`, common `c4127a25dcf3c8923daffa62632816f6acf0e135`, clang `r510928`.
- **KSUN**: `v3.4.2` (`33355`), commit `4c706b5938665866ebe16944a481a7b91e3396af`.
- **SUSFS**: `v2.4.0`, commit `27dd26e169d1ccec7b4d48bb2d157aaa90bb18a5` (`simonpunk/susfs4ksu`, branch `gki-android15-6.6`).
- **Local stock `.202` reference images** (gitignored): `firmware/CPH2653_17.0.1.202_GLO/{boot.img,system_dlkm.img,vendor_boot.img,vendor_dlkm.img,dtbo.img}`.

### BTF Policy (Lead Call)
- **Decision**: Retain the exact stock `.202` BTF configuration (`CONFIG_DEBUG_INFO_BTF=y`, `CONFIG_DEBUG_INFO_BTF_MODULES=y`, `CONFIG_MODULE_ALLOW_BTF_MISMATCH=y`).
- **Rationale**:
  - Compiling KSUN + SUSFS into `vmlinux` (`CONFIG_KSU=y`, `CONFIG_KSU_SUSFS=y`) inevitably adds C types to `vmlinux`'s base BTF and shifts its string table relative to stock build `15863337`.
  - Both stock OOS 17 `.202` and our existing OOS 16 `6.6.118` kernel enable `CONFIG_MODULE_ALLOW_BTF_MISMATCH=y` specifically so prebuilt vendor/system `.ko` modules continue loading normally when base BTF changes.
  - Module linking and verification depend on `Module.symvers` CRCs and CMS module signatures (both verified strictly), **not** split-BTF. The only practical impact of split-BTF mismatch is that eBPF/fentry tracing tools cannot read `/sys/kernel/btf/<mod>` for unchanged stock `.ko` modules; core kernel BTF and normal Android hardware/subsystem execution are unaffected.
  - QEMU verification will confirm all 4 original `.202` system modules load cleanly via `finit_module` without force flags.

### `preinit` Exclusion Policy (Lead Call)
- **Decision**: Define `KSU_NO_PREINIT` for `fs/exec.c` (via `CFLAGS_exec.o += -DKSU_NO_PREINIT` in `fs/Makefile` or equivalent Kbuild flag) rather than backporting `kernel/preinit/` into KSUN `33355`.
- **Rationale**: Upstream SUSFS `v2.4.0`'s `50_add_susfs_in_gki-android15-6.6.patch` already guards every `preinit` reference in `fs/exec.c` with `#ifndef KSU_NO_PREINIT`. KSUN `33355` predates `preinit` and does not use it. Keeping `50_add_susfs_in_gki-android15-6.6.patch` unmodified preserves full upstream auditability and zero patch conflicts on r37.

## 4. Approaches Considered

1. **Approach 1 (Selected): Verbatim upstream SUSFS `v2.4.0` + `KSU_NO_PREINIT` on kernel side; clean zero-reject direct patch for KSUN `33355` + SUSFS `v2.4.0`**
   - *How it works*: Copy `fs/susfs.c` and `include/linux/susfs*.h` from pinned `27dd26e1...` and apply `50_add_susfs_in_gki-android15-6.6.patch` verbatim (verified zero conflicts and zero `include/` header edits on r37) with `-DKSU_NO_PREINIT`. On the KSUN `33355` side, maintain a single clean, checksummed, zero-reject patch targeting pristine `33355` that implements the full SUSFS `v2.4.0` KSUN integration (including `overwrite_hook_mode` and `ksu_toolkit` behavior).
   - *Trade-offs*: Eliminates fragile `.rej` repair chains across 9 conflicting files (especially `selinux_hide.c`, `init.c`, `ksud_integration.c`, `sucompat.c`) and makes every line of `33355` adaptation directly auditable. Future `v2.4.x` bumps require updating the direct patch, which is low cost because `33355` itself is frozen.
2. **Approach 2 (Rejected): Strip `preinit` from upstream `10_enable_susfs_for_ksu.patch` and maintain 9 separate `.rej` fix patches**
   - *Trade-offs*: Mirrors the OOS 15/16 `action.yml` pattern, but resolving 9 heavily conflicting files via reject-repair patches invites subtle context drift and duplicate hunks (such as the `sucompat` bug previously hit on `v2.3.0`).
3. **Approach 3 (Rejected): Ship `KSUN 33355 + SUSFS v2.3.0` first, then upgrade to `v2.4.0` after `.202` boots**
   - *Trade-offs*: Lowest initial delta, but requires two flashes and defers the `v2.4.0` exploration the user explicitly requested now.

## 5. System Architecture & Component Design

### 5.1 Kernel + KSUN + SUSFS Patch Pipeline
New script `experimental/oos17-6.6.118/apply-ksun-susfs.sh`:
1. Verifies the target `common` checkout is pristine at `c4127a25dcf3c8923daffa62632816f6acf0e135`.
2. Fetches pinned KSUN `4c706b5938665866ebe16944a481a7b91e3396af` (verified by commit/archive SHA-256) and installs its `kernel/` tree directly into `common/drivers/kernelsu/` (copied in-tree rather than an external symlink so both local Kbuild and CI Kleaf sandboxes build identically), wiring `drivers/Makefile` and `drivers/Kconfig`, and pinning `DKSU_VERSION=33355` (plus the existing `CONFIG_STACKPROTECTOR_PER_TASK` guard fix if present).
3. Fetches pinned SUSFS `27dd26e169d1ccec7b4d48bb2d157aaa90bb18a5` (verified by archive/file SHA-256):
   - Copies `kernel_patches/fs/*` -> `common/fs/` and `kernel_patches/include/linux/*` -> `common/include/linux/`.
   - Applies `kernel_patches/50_add_susfs_in_gki-android15-6.6.patch` verbatim (`--fuzz=1`, zero rejects — dry-run verified on `c4127a25dcf3`: 25 files apply at fuzz 0, hunk #4 in `fs/proc/task_mmu.c` applies at fuzz 1; fail on any reject).
   - **No separate `scope_min_manual_hooks` patch is used**: in SUSFS `v2.0+` / `v2.4.0`, `50_add_susfs_in_gki-android15-6.6.patch` itself supplies all inline non-kprobe KSU + SUSFS kernel hooks (`execveat`, `faccessat`, `sys_read`, `vfs_fstat`, `stat`, `input_handle_event`, `sys_reboot`, `setresuid`, and SELinux hooks), matching OOS 15/16's `NEED_HOOKS=false` path.
   - Adds `CFLAGS_exec.o += -DKSU_NO_PREINIT` in `common/fs/Makefile` so `fs/exec.c` compiles cleanly without `preinit`.
4. Applies our shared repo-local, checksummed `patches/ksun-33355-susfs-v2.4.0.patch` to KSUN `33355` (before copying `kernel/` into `common/drivers/kernelsu/`) with `--fuzz=0` and zero rejects.
   - Must provide every `extern` symbol invoked by `50_add_susfs_in_gki-android15-6.6.patch`: `ksu_is_input_hook_enabled`, `ksu_handle_input_handle_event`, `ksu_su_compat_enabled`, `ksu_handle_execveat`, `ksu_handle_execveat_sucompat`, `ksu_handle_post_execveat_sucompat`, `__ksu_is_allow_uid_for_current`, `ksu_handle_faccessat`, `ksu_is_init_rc_hook_enabled`, `ksu_handle_sys_read`, `ksu_handle_vfs_fstat`, `ksu_handle_stat`, `ksu_handle_sys_reboot`, `ksu_handle_setresuid`, `susfs_ksu_sid`, `susfs_is_current_ksu_domain`, `ksu_selinux_hide_running`, and `ksu_selinux_hide_enabled`.
   - Must wire all `v2.4.0` KSUN-side functionality: Kconfig/Kbuild (`CONFIG_KSU_SUSFS*`, disabling KSUN's bundled LKM `susfs/` subdir when `CONFIG_KSU_SUSFS=y`), `init.c`, `adb_root`, `kernel_umount`, `selinux_hide` (safer hash + full tuple comparison), `sucompat` (`TIF_PROC_NO_SU` + `ksu_handle_post_execveat_sucompat`), `setuid_hook`, `pkg_observer` (`susfs_parse_priority_app_strings` + `susfs_parse_sus_path_app_strings`), `allowlist`, `app_profile`, `boot_event`, `ksud_integration`, `selinux/{rules,selinux,sepolicy}`, `sulog`, `supercall/{dispatch,supercall}`, plus `overwrite_hook_mode` and `ksu_toolkit` support.
   - Note on `hide_adb_jdwp_sockets.patch`: keep **out** of Phase 1 unless required by SUSFS `v2.4.0` (it is a separate WildKernels patch, not part of simonpunk's `susfs4ksu`).
5. Ensures `common/BUILD.bazel` / Kleaf filegroups include the added in-tree `drivers/kernelsu/**` and `fs/susfs.c` + `include/linux/susfs*.h` files if needed for Kleaf builds.

### 5.2 Config Fragment & Verification Gate
- New fragment `experimental/oos17-6.6.118/ksun-susfs.fragment`:
  - Enables `CONFIG_KSU=y`, `CONFIG_KSU_KPROBES_HOOK=n`, and the full SUSFS `v2.4.0` built-in feature set (`CONFIG_KSU_SUSFS=y`, `CONFIG_KSU_SUSFS_HAS_MAGIC_MOUNT=y`, `CONFIG_KSU_SUSFS_SUS_PATH=y`, `CONFIG_KSU_SUSFS_SUS_MOUNT=y`, `CONFIG_KSU_SUSFS_AUTO_ADD_SUS_KSU_DEFAULT_MOUNT=y`, `CONFIG_KSU_SUSFS_AUTO_ADD_SUS_BIND_MOUNT=y`, `CONFIG_KSU_SUSFS_SUS_KSTAT=y`, `CONFIG_KSU_SUSFS_TRY_UMOUNT=y`, `CONFIG_KSU_SUSFS_AUTO_ADD_TRY_UMOUNT_FOR_BIND_MOUNT=y`, `CONFIG_KSU_SUSFS_SPOOF_UNAME=y`, `CONFIG_KSU_SUSFS_ENABLE_LOG=y`, `CONFIG_KSU_SUSFS_HIDE_KSU_SUSFS_SYMBOLS=y`, `CONFIG_KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG=y`, `CONFIG_KSU_SUSFS_OPEN_REDIRECT=y`, `CONFIG_KSU_SUSFS_SUS_MAP=y`, `CONFIG_KSU_SUSFS_PRIORITY_UID_FILTER=y`, with `CONFIG_KSU_SUSFS_SUS_OVERLAYFS` and `CONFIG_KSU_SUSFS_SUS_SU` off / unset per `v2.4.0` Kconfig).
  - Sets `CONFIG_LOCALVERSION="-Liki4Kernel-4k"`.
  - Keeps **all** `BASELINE_DISABLED` options off (no NTSync, SDP 900mA, CAKE/PIE, IP_SET, IPv6 NAT, tmpfs ACL/xattr, BBRv3, or BBG).
- Extend `experimental/oos17-6.6.118/verify.py`:
  - Add `--profile ksun-susfs`: checks `REQUIRED`, `ksun-susfs.fragment`, rejects any `BASELINE_DISABLED` / `BBR3` / `BBG` option, checks `clang r510928`, `-Liki4Kernel-4k` release suffix, embedded stock GKI public certificate (`CERT`), and exact match of all 9,450 stock `Module.symvers` rows (`SYMVERS`).
  - Also verify no KSUN/SUSFS unexpected `EXPORT_SYMBOL` leaks break the 9,450-row table (under `CONFIG_TRIM_UNUSED_KSYMS=y` + `abi_symbollist.raw`, exact 9,450-row fingerprint must hold).

### 5.3 QEMU Pre-Flash Verification
Extend `experimental/oos17-6.6.118/qemu/` with a `ksun` mode (`ksun-init.c` + `run.sh ksun ...`):
1. Boots the built `Image` in QEMU AArch64 `virt` with the 4 original `.202` system modules (`libarc4`, `rfkill`, `bluetooth`, `tls`).
2. Loads all 4 modules via `finit_module` with `flags=0` and asserts every load returns `0` (verifying both stock GKI public signer trust and modversions CRC resolution at runtime).
3. Verifies KSUN + SUSFS `v2.4.0` runtime presence from PID 1:
   - Invokes the `SYS_reboot` supercall (`KSU_INSTALL_MAGIC1` / `SUSFS_MAGIC` with `CMD_SUSFS_SHOW_VERSION` and `CMD_SUSFS_SHOW_ENABLED_FEATURES`) and asserts version string equals `v2.4.0` and key features are reported enabled. This works directly in a minimal initramfs because `ksu_handle_sys_reboot()` gates `SUSFS_MAGIC` solely on `current_uid().val == 0` (no allowlist, manager, or SELinux context required).
   - Verifies KSU version / initialization banner in kernel logs (`OP13-KSUN-SUSFS-PASSED` sentinel).

### 5.4 Dual Artifact Packaging (`boot.img` + AnyKernel3 ZIP)
New packaging tooling under `experimental/oos17-6.6.118/`:
1. **Repacked `.202` `boot.img`** (`pack-boot.py`):
   - Takes stock `.202` `boot.img` (or extracted header template) + verified `Image` and writes a clean Android boot image v4 (`header_version=4`, `header_size=1584`, `page_size=4096`, `ramdisk_size=0`, `signature_size=0`, preserving stock `os_version` and `cmdline`).
   - **Strips the stale 16 KiB dual `AVB0` region and stale trailing `AVBf` footer** (never copying old hashes that attest to the stock `Image`).
   - Builder decision (noted below): verify whether minimal page-aligned v4 `boot.img` (~37 MiB) vs zero-padded 96 MiB `boot.img` is safer for both `fastboot flash` and `dd` — default recommendation is **zero-padded to exact 96 MiB (100,663,296 bytes)** ONLY if `dd` is used, OR minimal page-aligned v4 image for `fastboot` (note: `fastboot flash` erases the target partition before writing, whereas raw `dd` of a 37 MiB image leaves old `AVBf` at byte `100,663,232`!). Because users might flash `boot.img` with either `fastboot` OR `dd`, **padding with zeros to the exact 96 MiB partition size (or clearly checking fastboot max-download-size)** avoids any leftover `AVBf` tail on `dd` — builder to confirm `fastboot` compatibility with 96 MiB (OnePlus 13 stock `boot.img` itself is 96 MiB = 100,663,296 bytes, so `fastboot` already flashes 96 MiB `boot.img` natively!).
   - Produces deterministic SHA-256 checksums and runs a self-check verifying magic `ANDROID!`, `header_version == 4`, `kernel_size == len(Image)`, embedded `Image` bytes match 100%, and zero `AVB0`/`AVBf` magic bytes remain.
2. **AnyKernel3 ZIP** (`pack-ak3.sh`):
   - Uses the same pinned AnyKernel3 core/tools used by Liki4Kernel (`WildKernels/AnyKernel3`), configured with:
     - `do.check_boot_version=1`, `block=boot`, `is_slot_device=auto`, `patch_vbmeta_flag=auto` (matching the proven OOS 15/16 OnePlus 13 AK3 configuration; no manual `fastboot flash --disable-verification vbmeta` step is needed on unlocked OP13), `no_magisk_check=1`, ramdisk-less `flash_boot` path.
     - Liki4Kernel OOS 17 `.202` branding (`Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0.zip`).
   - **Mandatory pre-delivery local AK3 test**: Before delivering any flashable ZIP, run an offline local test executing `magiskboot unpack` + kernel swap + `magiskboot repack` against the real stock `firmware/CPH2653_17.0.1.202_GLO/boot.img` and inspect the repacked bytes to verify `magiskboot` does not preserve stale `AVB0` descriptors or corrupt the v4 boot image. If `magiskboot` has any quirk with `.202`'s `AVB0` region, fix or flag it before delivery.

### 5.5 CI Workflow Integration
- Add `ksun-susfs` as a new selectable `profile` in `.github/workflows/oos17-baseline.yml` (staying manual-only, read-only permissions, separate from `build-kernel-release.yml`).
- When `profile == ksun-susfs`, run `apply-ksun-susfs.sh`, build via Kleaf (`//common:kernel_aarch64_abi_dist`), verify with `verify.py --profile ksun-susfs`, package the AnyKernel3 ZIP, and upload artifacts + `SHA256SUMS`.
- **Delivery boundary (Lead Call)**: Because stock OEM firmware (`firmware/CPH2653_17.0.1.202_GLO/boot.img`) is gitignored and never committed to CI, the mandatory `magiskboot` repack test and `.202` `boot.img` generation run locally against the verified stock `.202` image. CI-built artifacts remain experimental verification outputs; only artifacts validated by the local `verify.py` + QEMU `ksun` probe + `magiskboot` check are delivered for flashing.

## 6. Flashing, Pre-Reboot Verification, and Recovery Runbook

### Pre-Reboot Procedure (While Still Rooted on OOS 16 `.600`)
1. Confirm active and inactive slots from root shell on `.600`:
   - `getprop ro.boot.slot_suffix` (e.g. `_a` -> inactive is `_b`).
   - Confirm `/dev/block/by-name/boot_<inactive>` currently contains the stock `.202` kernel (`6.6.118-android15-8-gc4127a25dcf3-ab15863337-4k`).
2. Keep a verified copy of stock `firmware/CPH2653_17.0.1.202_GLO/boot.img` AND our repacked `Liki4Kernel...boot.img` on PC beforehand.
3. In **Kernel Flasher**, select the **inactive slot** and flash `Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0.zip`.
4. **Mandatory pre-reboot check (do NOT reboot before verifying)**:
   - From root shell on `.600`, inspect the inactive `boot_<inactive>` partition to confirm:
     - Our custom banner (`6.6.118-android15-8-Liki4Kernel-4k`) is present in `boot_<inactive>`.
     - The active `.600` `boot_<active>` partition hash is completely unchanged.
   - If Kernel Flasher failed to update `boot_<inactive>` (or showed any `magiskboot` error), do NOT reboot; instead write our verified repacked `boot.img` to `/dev/block/by-name/boot_<inactive>` via `dd` + `sync`, re-verify the banner/hash, and only then reboot.

### Post-Reboot Verification (On OOS 17 `.202`)
1. Confirm Android boots to launcher; check `uname -a` shows `6.6.118-android15-8-Liki4Kernel-4k`.
2. Open **KernelSU-Next Manager `v3.4.2` (`33355`)** and verify root is active and working.
3. Verify SUSFS `v2.4.0` (`ksu_susfs show version` -> `v2.4.0`) and spot-check Wi-Fi, Bluetooth, cellular/radio, and storage.

### Recovery Procedures (If Something Goes Wrong After Reboot)
- **Scenario 1 — OOS 17 `.202` boots cleanly, but root is missing** (e.g. inactive slot wasn't overwritten, or stock `.202` boot booted):
  - Because the bootloader is unlocked, Android OTA rollback is not needed:
  - Run `adb reboot bootloader`, verify current slot (`fastboot getvar current-slot`), and flash our repacked boot image directly:
    - `fastboot flash boot_<current_slot> Liki4Kernel_..._boot.img`
    - `fastboot reboot`
  - This restores root directly on `.202` without wiping user data.
- **Scenario 2 — OOS 17 `.202` bootloops or fails to boot**:
  - A/B slot may auto-fall back to OOS 16 `.600` after failed boot attempts.
  - If it remains on the `.202` slot, enter bootloader (`Vol- + Power`) and either:
    - Flash stock `.202` boot to boot cleanly without root: `fastboot flash boot_<current_slot> firmware/CPH2653_17.0.1.202_GLO/boot.img`
    - Or switch back to the `.600` slot if untouched: `fastboot set_active <old_slot>` (only if OTA didn't mark it unbootable).

## 7. Left to the Builder
- Authoring and compiling `experimental/oos17-6.6.118/ksun-33355-susfs-v2.4.0.patch` line by line against pristine `33355` (referencing upstream `27dd26e1...`, WildKernels `v2.4.0` fix patches, and our existing `ksun-v3.4.2-susfs-v2.3.0` patches) with zero rejects and clean compilation under `clang r510928`.
- Checking exact `BUILD.bazel` / Kleaf wiring for in-tree `drivers/kernelsu/` and `fs/susfs.c`.
- Running the local `magiskboot` unpack/repack test against `firmware/CPH2653_17.0.1.202_GLO/boot.img` to validate AnyKernel3 behavior on `.202`'s `AVB0` region, and choosing exact `pack-boot.py` padding (96 MiB zero-padded recommended) after verifying header/footer cleanliness.
- Writing unit tests covering `verify.py --profile ksun-susfs` and `pack-boot.py`, and updating `OOS17-COMPATIBILITY.md` with measured SHAs, QEMU logs, and the runbook.
