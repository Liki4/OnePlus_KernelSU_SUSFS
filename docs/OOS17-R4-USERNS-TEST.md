# OnePlus 13 `.202` r4: USER_NS on/off test

This is the `r4-rc1-userns` sibling of `r4-rc1`, not an OTA or an
additional patch to flash on top. Both use the same release name; check
the running config and kernel notes, not `uname -r`, to distinguish them.
The kernel feature is on in this build. Droidspaces **Allow Sandboxing**
remains a separate, per-container opt-in. Enable it only for a trusted
test container; it gives that container a less restricted view of procfs.

## Before switching

- Only use these images on an **unlocked CPH2653 already on
  CPH2653_17.0.1.202(EX01)**. Back up important data, including the container
  rootfs/config. Disable container autostart for the test.
- Keep **both packages** on the computer in **separate directories**.
  Check `sha256sum -c SHA256SUMS` in each (Mac: `shasum -a 256 -c SHA256SUMS`).
  The **off** r4 boot SHA-256 is
  `722bc4b425782b1a399d23f19a4f2cd41512d4ee7df73e5fc500465633c098c8`.
  The separately phone-tested tagfix1 fallback boot SHA-256 is
  `d00178c75a321ba474f362c40cc6eaa6b15c15b07f5bf9ce2b189091381d9404`.
- Record `adb shell getprop ro.product.model`, `adb shell getprop ro.build.display.id`
  and `adb shell getprop ro.boot.slot_suffix`. In fastboot, confirm exactly one
  device and that `fastboot getvar current-slot` matches the recorded `.202` slot.
  Do not assume the other slot is also `.202`.

## Try the on version

Prefer temporary boot, if supported. In the **on** package directory:

```sh
fastboot boot Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0_r4-rc1-userns_boot.img
```

If rejected or Android doesn't start, stop; do not substitute `flash`.
The alternative AK3 ZIP contains the same Image; it is not a second step.
Once Android is up, stream the supplied read-only device script:

```sh
adb shell -T 'su -c sh' < ./adb-baseline.sh > oos17-r4-userns-report.txt
```

Expect `CONFIG_USER_NS=y`, `selinux=Enforcing`, and `kernel_notes_sha256`
matching `kernel.notes` in the **on** package's `SHA256SUMS`. The script
does not create namespaces or alter SELinux. In Droidspaces run **Check
Requirements**, enable **Allow Sandboxing** on a disposable container,
start it, and try the application that actually needs user namespaces.
An available kernel feature is not proof that every Android domain or app
may use it. Do not disable SELinux or enable privileged mode to pass this test.

## Return to the off version

1. Stop the test container and switch off its **Allow Sandboxing** setting
   before returning. Back up any changes you need. Rebooting replaces the
   kernel, **not** the container's files, ownership or app configuration.
   Sandboxing-dependent workloads won't acquire that feature on the off kernel.
2. **If only temporarily booted:** reboot normally. The phone returns to
   the previously installed kernel (off r4 **only if** that was installed).
3. **If persistently installed:** a normal reboot is not a rollback. Restore
   the verified off r4 boot image to the **same recorded `.202` boot slot**
   using the original installation method. Recheck model/build/slot before
   writing; if the slot is uncertain or the firmware has changed, stop.
   No wipe, slot switch, module replacement, or `init_boot`/`vendor_boot`/
   `vbmeta` write is part of this change.
4. Boot normally and run the same ADB script into a **new** report. For off r4
   expect `CONFIG_USER_NS=n` and kernel notes SHA-256
   `cb1af14c1dbed49ffca3c0244365d734685b4a4b16128085cd3d55cbcb598f3f`.
   Do not carry separately built kernel modules that depend on the six new
   UID/GID exports back to the off kernel.
