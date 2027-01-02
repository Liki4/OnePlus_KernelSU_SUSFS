# OP13 OOS 17 r7 — stable baseline (2027-01-02)

Built on the [phone-tested r6 baseline](2026-12-26-oos17-300-changelog.md), commit `165bc91`. CPH2653 EX01 only: `17.0.2.300` / `17.0.1.202`. Kernel Flasher from the running Android installation, **active boot slot only**. Do not select the inactive slot or flash during OTA postinstall. Keep an off-device backup of the matching boot image and a local copy of the **dual-signer r6** ZIP accessible without ADB. Do not use an old .202-only kernel on .300. The OOS 17 AK3 build now defaults to r7. Pass `r6` explicitly for the previous build profile.

## Device acceptance

The owner selected this exact `r7-rc1` build as stable after daily use on `.300`.
Keep the original filename and profile so the tested artifact remains identifiable.
The active boot Image matched the ZIP byte for byte; live kernel notes matched
that Image and the running config matched the digest below. The `.202` result
for this ZIP is limited to offline checks, not a second hardware test.

On `.300`, 89/96 system and 461/467 vendor modules were loaded. KSUN 33355,
SUSFS v2.4.0 GKI, SELinux enforcing and BBRv3 were observed. All six UFS queues
selected ADIOS. The USB gate reported `open` during a working wired ADB session.
The SDP table read 4500 mW, not a measurement of current at the port.

**Known limitation:** the live `HMBIRD_OGKI` device reported `scx_enable=0`
and `hmbird.enabled=0` with both vendor scheduler modules loaded. Guest tests
confirm the auto-start and fallback paths, not sustained activation on the
phone. The reason for that observation is unresolved. No scheduler change
was made when promoting this build.

## Identity

| Artifact | SHA-256 |
|---|---|
| `Liki4Kernel_OP13_A17_300_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0_r7-rc1.zip` | `4d840f348f50d43da2745fa739170d5421078ea499753cc3f93aece49b420ce4` |
| Image | `0447ca5942e0da8f097c23a44c48ae0034533a2bc2b149dbe5b36b4e02ac1faa` |
| Embedded configuration | `a7a77277acfdb0e43ff31d0699a9991f7744a67c761d26bcd6445301da3d4309` |
| Module.symvers (identical to r6) | `36b77581ad04e9e05aa6875789b99f0a216709a68d993deb7e34a6f4b44c3cb2` |
| Known-good r6 dual ZIP | `774f1307af2dad41e566694e174d3d2ca250b0ce24dd0e691e32d3f4d84b9e39` |

For a new local build, use `bash experimental/oos17-6.6.118/build-release-ak3.sh /absolute/new-work /absolute/new-dist r7` with the r6 tool prerequisites. Hashes above identify this build, not a rebuild with a new signing key. Upstream inputs: [ADIOS](https://github.com/WildKernels/kernel_patches/blob/8a39172af1c1f96d93f41c865cd0ff1ab7e762f2/common/adios/adios_ioscheduler_6.6.patch) and [anonymous device IDs](https://github.com/WildKernels/kernel_patches/blob/8a39172af1c1f96d93f41c865cd0ff1ab7e762f2/common/droidspaces/fix_anon_dev_order_6.6.patch). KSUN 33355, SUSFS 2.4.0, CFI, GKI signature protection, r43/r37 public signers, r6 BBRv3 default, stock Unicode and stock BTF mismatch policy are retained. Native split BTF debug information is not guaranteed to match.

## Controls and trade-offs

- **ADIOS 4.0.0-rc1** is selected for eligible queues, respecting queue opt-outs and required features. Check the bracketed name in `/sys/block/sd*/queue/scheduler` for actual UFS state; Android may override it. A supported name from the same file can be selected at runtime. This is not a phone performance claim.
- **HMBIRD** auto-starts only with the exact `HMBIRD_OGKI` DT value. On Sun it waits for `oplus_bsp_sched_ext` to go live. Write `0` or `1` as root to `/proc/hmbird_sched/scx_enable` to disable or enable. An early manual off cancels auto-start. There is no required app heartbeat; scheduler watchdog retained. CPU offlining yields to the normal scheduler and allows a delayed restart when all CPUs are online. Deep suspend paths use a PM notifier; hardware suspend still requires testing.
- **USB-ADB Gate** defaults on for the `adb` FunctionFS data endpoints, with a 40 ms settling interval and disconnect invalidation. Inspect `/sys/module/usb_f_fs/parameters/usbadb_status` (`closed`, `settling`, `open`, `bypass`); write `0` or `1` to `usbadb_gate` in the same directory from a local root shell to bypass or re-enable. This deliberately controls the wired transport, **not** Android's global debugging preference or the shared adbd process. It does not grant authorization, forcibly turn on debugging, force MTP or disable wireless debugging. No companion app or module. Controls reset on reboot.
- **SDP** defaults to a 900 mA request on recognized 450/500 mA V1 and 2250/2500 mW V2 entries. `/proc/sdp900ma` reports the table, not measured current. Boot option `oplus_sdp_900ma=0` retains stock limits; no live rewriting after charger probe. Only use a suitable port and cable: a USB 2.0 SDP may only support 500 mA. Port capability is not inferred by this DT change. Vendor charging and thermal enforcement remain essential.
- **IP_SET_MAX=65534** reserves about 512 KiB of pointers per network namespace on arm64 before set content. New devtmpfs and mqueue anonymous IDs prefer 2048–4095. MIDAS handling remains bound to the verified .202 Build ID; the .300 driver has a different task lookup contract and checks for a missing task. BBG remained at the verified upstream revision.

## Evidence and remaining phone checks

The packed Image passed independent .202 and .300 QEMU 52/52 module probes and AF_TIPC socket creation, both simulated slot repacks with nine rejection cases each, KSUN/SUSFS, NTSync, CAKE/PIE/FQ-PIE, tmpfs, TCP, TTL/HL, IPv6 NAT, IP sets, and Droidspaces 7.2.0 with and without user namespace sandboxing. A virtual NVMe queue selected ADIOS, exposed its cgroup control and passed 1 MiB comparisons through scheduler switches. Synthetic charger nodes verified defaults, adjacent values and opt-out. The HMBIRD probe traced a normal task, disable/re-enable, early cancel, wrong DT and CPU7 hotplug; a QEMU-only module notification fixture checked Sun sequencing, not actual WALT behavior. The USB state test exercised defaults/bypass in QEMU and the gate policy with synthetic event timing; these guest probes do not exercise a physical USB cable.

With `ACK_SRC` and `ACK_OUT` referring to the prepared build, use `qemu/r7-runtime.sh Image NEW_DIR`, `CANDIDATE_TYPES=$ACK_OUT/vmlinux bash qemu/r7-hmbird-run.sh STOCK_IMAGE Image NEW_DIR`, `BBR3_DEFAULT=1 bash qemu/r5-tcp-run.sh STOCK_IMAGE Image NEW_DIR`, and `R7_DEFAULTS=1 bash qemu/run.sh smoke Image MODULE_DIR NEW_LOG` under `experimental/oos17-6.6.118` (invoke scripts with bash). Use a new directory per run.

Daily use is not a controlled benchmark or a complete peripheral test. Remaining checks include sustained HMBIRD dispatch, USB reconnect and mixed modes, UFS latency, thermals, suspend/resume, standby and actual charging current. Revert to the verified dual r6 on regressions.
