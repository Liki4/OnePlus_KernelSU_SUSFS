# OnePlus 13 .202 r2-rc1: install and return to r1

For an **unlocked CPH2653 GLO already running 17.0.1.202(EX01) r1**.
This is one integrated test kernel, not a stack of four installers.
Use the AK3 **or** the standalone `boot.img`, not both. No vendor, init_boot,
vbmeta, userdata or other-slot changes are needed. Do not relock the bootloader.

## Before changing anything

1. In the directory containing the two `r2-rc1` files and `SHA256SUMS`,
   run `shasum -a 256 -c SHA256SUMS` on the Mac. Both must report `OK`.
2. With Android running, check `adb shell getprop ro.product.model`,
   `adb shell getprop ro.build.display.id` and `adb shell getprop ro.boot.slot_suffix`.
   Record the actual `.202` slot (`_a` or `_b`). **Do not use the other slot
   just because it is inactive**: it may still contain `.600`. If the
   identity or slot is ambiguous, stop. The ZIP's version check is not a
   check of the full OTA build.
3. Keep the [published r1 standalone boot image](https://github.com/Liki4/OnePlus_KernelSU_SUSFS/releases/tag/oos17-17.0.1.202-r1)
   on the Mac; its SHA-256 is `2d58b03a01874baa1d2b47fca6656e5305d110c27c69e1e0839290b52776cf94`.
   Keep the matching stock `.202` boot image as a second fallback
   (SHA-256 `1e22e97c72d0989f2540cae386619d1a1b30f77fa1a8b773ea3529f58cd736c1`).
   Verify `fastboot devices` works in the bootloader before relying on recovery.

## Test one method

- **AK3:** Boot back into r1 if necessary. In Kernel Flasher select the
  recorded `.202` slot and install the `r2-rc1.zip`. An installer error
  is a reason to stop, not to reboot and see what happens. Before reboot,
  read back the boot partition you selected. For example, **only if `.202`
  is on `a`**, run `adb exec-out 'su -c "cat /dev/block/by-name/boot_a"' > r2-readback.img`
  in a fresh directory. Use `boot_b` instead for slot `b`.
- **Standalone boot image:** If the bootloader supports temporary boot,
  `fastboot boot <r2-rc1_boot.img>` tests it without writing the slot.
  This capability is not verified on this phone. For a persistent install,
  confirm `fastboot getvar current-slot` agrees with the recorded `.202`
  slot; only then flash **that slot's boot partition**. For example, on
  confirmed slot `a`: `fastboot flash boot_a <r2-rc1_boot.img>`. Substitute
  the actual filename and partition. Do not flash both slots.

For the AK3 readback, run this on the Mac with the actual ZIP and readback
paths. AK3 can repack the boot container differently from the standalone
image; compare its **kernel**, not the whole partition or `uname -r`.

```sh
python3 - /path/to/r2-rc1.zip r2-readback.img <<'PY'
import struct, sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as z, open(sys.argv[2], "rb") as boot:
    if b"profile=ksun-susfs-r2-rc1" not in z.read("OP13-6.6.118_A17_202.txt").splitlines():
        sys.exit("Wrong reference ZIP; expected the .202 r2-rc1 profile.")
    kernel = z.read("Image")
    header = boot.read(4096)
    if (len(header) != 4096 or header[:8] != b"ANDROID!" or
        struct.unpack_from("<I", header, 40)[0] != 4 or
        struct.unpack_from("<I", header, 8)[0] != len(kernel) or
        boot.read(len(kernel)) != kernel):
        sys.exit("Wrong or incomplete kernel payload; do not reboot.")
    print("Verified r2-rc1 kernel payload.")
PY
```

## After boot or on failure

- Run `adb shell -T 'su -c sh' < adb-baseline.sh > oos17-r2-rc1-report.txt`
  on the Mac. Confirm `uid=0`, SELinux `Enforcing`, the five new options
  set to `y`, and `OP13-BASELINE-DONE`. The embedded config hash should
  match `kernel.config` in `BUILD-SHA256SUMS`. The release string is
  intentionally unchanged for module compatibility. Check Manager/SUSFS,
  Wi-Fi, mobile data, Bluetooth, storage, and root authorization as on r1.
  The report does not change phone queues or test Android app ACL access.
- If you only used `fastboot boot`, nothing was installed. Return to the
  bootloader if necessary and boot the original recorded slot normally;
  no recovery flash is needed.
- If a **persistent install** fails to boot or loses root, enter the
  bootloader and recheck `fastboot getvar current-slot` (failed boots may
  switch it). Restore the verified **r1** `boot.img` to the **recorded `.202`
  partition only**. Example for recorded slot `a`:
  `fastboot flash boot_a <r1_boot.img>`. After a successful restore, if the
  current slot changed, explicitly select the restored slot (for this
  example `fastboot set_active a`), recheck `current-slot`, then reboot.
  If any slot identity is unclear, stop; do not overwrite a working `.600`
  fallback. Stock `.202` boot is the fallback without kernel root.
