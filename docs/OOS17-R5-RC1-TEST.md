# OnePlus 13 `.202`: test r5-rc1 against r4 USER_NS on

**Local candidate; phone validation pending.** This is a replacement kernel
based on `r4-rc1-userns`, not an OTA or something to layer over r4. Test only
on an **unlocked OnePlus 13 CPH2653 already running CPH2653_17.0.1.202(EX01)**.

| Item | What to compare |
| --- | --- |
| 11: vendor scheduler | R5 adds the built-in OGKI HMBIRD scheduler provider. On an exact `HMBIRD_OGKI` DT match its control starts **off**. The stock DTBO, boot arguments and vendor modules stay in place. Leave scheduler controls untouched on the phone. |
| 13: TCP congestion control | `bbr3` is an additional opt-in algorithm. Stock `bbr` should still be available and `cubic` selected by default. |
| 14: compiler trial | The only compiler change under test is `-mllvm -regalloc-enable-advisor=release` with pinned clang r510928, `-O2` and `CONFIG_LTO_NONE=y`. No ThinLTO or `oryon-1` (not accepted by this compiler). |

Item 15 (general optimization patches) is explicitly out of scope. A config
or compiler flag is not a speed, power or stability result.

In the isolated NIC-less QEMU test with the matching DT, the HMBIRD class
selected an unprivileged workload when enabled; disabling it returned that
workload to its normal class. A wrong-prefix DT exposed neither the control
node nor the policy. This is evidence for the provider, not a result for the
combined Image or for a phone. Packaging requires both dispatch cases to
pass again on the **same Image** as the BBRv3, MLGO and inherited r4 gates.

## 1. Prepare the control and the rollback

Back up important data. Keep the known-working **r4 USER_NS-on** package and
the local r5 test package in **separate directories** on the computer. In
each package directory run:

```sh
sha256sum -c SHA256SUMS
```

Stop if anything is missing or mismatched. The r5 target files are:

- `Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0_r5-rc1_boot.img`
- `Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0_r5-rc1.zip`

The AK3 ZIP is an alternative delivery format, **not** the next step
after booting the image. For rollback, the `.202` **r4-on** file is
`Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0_r4-rc1-userns_boot.img`,
SHA-256 `946422645e8a4e27f50c6e4b8ea44496dc138868eb555a174e8379d6fdeaa30e`.
The off variant is a different kernel.

While still on the r4-on control, record the model, build and **current slot**
(`_a` or `_b`):

```sh
adb shell getprop ro.product.model
adb shell getprop ro.build.display.id
adb shell getprop ro.boot.slot_suffix
```

From the **r5 package directory**, stream its combined read-only collector to
r4 first. Use fresh host report filenames; keep historical reports unchanged.

```sh
adb shell -T 'su -c sh' < ./adb-r5-report.sh > oos17-r4-before-r5.txt
```

Alternatively use `bash test-r5.sh report > oos17-r4-before-r5.txt`. This
host helper first checks the package manifest (diagnostics on stderr), then
streams the same collector. It does not reboot, install or select a kernel.
For r5 choose `oos17-r5-report.txt` instead; always redirect to a fresh file.

In the report, compare `kernel_notes_sha256` to `kernel.notes` and
`config_text_sha256` to `kernel.config` in the **r4-on** `SHA256SUMS`.
Expected notes: `ba77c806d51270f3a4f8c103d69b858b57cf63aea0fcb86f631242623edaeea0`;
config: `8836edfbbb362e183ff01ac0747a47d187a8dacd20af1ba6dc30e10ffb88943c`.
The release string is shared and cannot identify these builds.

## 2. Temporarily boot r5 first

Enter bootloader fastboot. Check `fastboot devices` shows exactly the intended
phone and `fastboot getvar current-slot` returns the slot recorded above
(`a` for `_a`, `b` for `_b`). **Do not assume the other slot is also `.202`.**
If the slot, build, or image identity is unclear, stop. From the r5 directory:

```sh
fastboot boot Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0_r5-rc1_boot.img
```

If temporary boot is unsupported, rejected, or Android fails to start, stop
the trial. Do not substitute a permanent flash. Otherwise, repeat the model,
build and slot checks, then use the **same** collector:

```sh
adb shell -T 'su -c sh' < ./adb-r5-report.sh > oos17-r5-report.txt
```

Look for `OP13-BASELINE-DONE`, then `OP13-R5-REPORT v1` and a terminal
`OP13-R5-REPORT-DONE`. Check `uid=0`, `selinux=Enforcing`, and match the
running notes and config text hashes to **this r5 package's** `kernel.notes`
and `kernel.config` entries in `SHA256SUMS`. If either read fails or
mismatches, don't attribute observations to this build.

## 3. Interpret the comparison

- **Scheduler:** Expect `CONFIG_HMBIRD_SCHED=y` on r5. Compare both DT
  aliases, module init states, vendor enable nodes and mainline `sched_ext`
  state separately. The earlier r4-on phone report showed `HMBIRD_OGKI`;
  the DT value, module `live`, or a literal init marker in dmesg is not
  evidence that a task used the class. `r5_hmbird_proc_enable=1` is a
  snapshot of the enable control, **not** evidence of dispatch.
- **One process only:** `r5_self_hmbird_enabled` is the exact `hmbird.enabled`
  field from `/proc/self/sched` for the collector's reader process. `1` means
  that process was in the HMBIRD class at the read; `0` means it was not.
  Neither describes other apps or the whole device. `not-listed` means the
  field was absent on a successful read; `read-error` is not a zero. Likewise
  a missing/denied node or an unobserved log marker is not proof of “off”.
  Physical selection remains unconfirmed without phone class evidence.
- **TCP:** Check `CONFIG_USER_NS=y`, `CONFIG_TCP_CONG_BBR3=y`,
  `CONFIG_DEFAULT_TCP_CONG="cubic"` and `CONFIG_LTO_NONE=y` on r5. Compare
  `tcp_default` (expected `cubic` on an unmodified setup) with `tcp_available`
  (look for both `bbr` and `bbr3` on r5). The collector does not switch the
  default, select an algorithm for a socket, or test throughput.
- **Normal use:** Try the same unlock, suspend/resume, Wi-Fi, cellular data
  and calls, camera, audio, USB/charging and usual root/Manager checks on both
  kernels. Record failures and which build showed them. Keep the workload,
  duration, charge state, ambient conditions and starting temperature alike.
  Compare the thermal status enum (0–6 if reported) and battery temperature
  (tenths of °C, **not** CPU temperature). A snapshot is not a performance
  measurement. An r4/r5 difference alone cannot isolate MLGO from HMBIRD
  and BBRv3; attributing a compiler effect requires otherwise identical builds.

### Optional: exercise BBRv3 on loopback

This is **separate from the read-only report**. It writes a test executable
to the phone and runs it. Only after verifying hashes and identifying the
running kernel, and only if you want this extra test, run from the r5 package:

```sh
adb push ./r5-tcp /data/local/tmp/r5-tcp
adb shell 'chmod 700 /data/local/tmp/r5-tcp && timeout 45 /data/local/tmp/r5-tcp --socket-only' > oos17-r5-tcp.txt
```

If Android restricts per-socket congestion control to root, use the same
verified probe and `--socket-only` invocation via your approved `su -c`;
do not weaken SELinux, change a sysctl, or alter the global TCP default.
`OP13-R5-TCP-BBR3-PASSED` means the probe selected algorithms on its own
loopback sockets and verified data transfer. It made no link or global
configuration changes. This does **not** measure WAN throughput or establish
a performance benefit. If it times out or fails, report that rather than a
pass. You may remove `/data/local/tmp/r5-tcp` after the test.

## 4. Return to r4-on

After a **temporary** boot, reboot normally: that returns to the installed
kernel (r4-on only if it was installed before the trial). If r5 was instead
installed persistently, rebooting will not restore r4. Recheck model/build and
slot, then restore the verified r4-on boot image by the known recovery method
to the **same recorded `.202` boot slot**. Stop if firmware or slot has changed.
No slot switch, wipe, module replacement or `dtbo`/`init_boot`/`vendor_boot`/
`vbmeta` write is part of this test. Re-run the collector into a fresh file and
confirm the r4 notes/config hashes above.
