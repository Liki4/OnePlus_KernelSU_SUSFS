# OnePlus 13 GLO `.202`: r4-rc1 device test

Only for an **unlocked CPH2653 already running CPH2653_17.0.1.202(EX01)**.
This is a cumulative test build, not a stable release. The independently
phone-tested rollback is `r3-rc1-tagfix1`. No R5 changes belong in this build.

## Before boot

1. Keep the working tagfix1 boot image on the computer, not just on the phone.
   Its SHA-256 is `d00178c75a321ba474f362c40cc6eaa6b15c15b07f5bf9ce2b189091381d9404`.
   Back up important data. In the r4 artifact directory run `sha256sum -c SHA256SUMS`
   (Mac: `shasum -a 256 -c SHA256SUMS`). Stop on any mismatch.
2. Record `adb shell getprop ro.product.model`, `adb shell getprop ro.build.display.id`
   and `adb shell getprop ro.boot.slot_suffix`. In the bootloader, verify
   `fastboot devices` lists only the intended phone and `fastboot getvar current-slot`
   agrees with the recorded `.202` slot. The other slot need not contain `.202`.
3. Prefer **temporary boot**. From the r4 directory:

   ```sh
   fastboot boot Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0_r4-rc1_boot.img
   ```

   If unsupported, rejected, or Android fails to start, **stop**; do not
   substitute `flash`. Temporary boot does not install anything; reboot to the
   original slot normally. Do not switch slots, wipe data, relock, or write
   `init_boot`, `vendor_boot` or `vbmeta`. The AK3 ZIP and boot image are
   alternatives, not two stages. No persistent write is needed for this test.

## After boot

From the **r4 artifact directory** on the host, stream just one read-only
shell script. Use a new report name for each run:

```sh
adb shell -T 'su -c sh' < ./adb-baseline.sh > oos17-r4-rc1-report.txt
```

Keep the complete report ending in `OP13-BASELINE-DONE`. Compare
`kernel_notes_sha256` and `config_text_sha256` to the `kernel.notes` and
`kernel.config` entries of `SHA256SUMS`. Expected: `uid=0`, SELinux `Enforcing`,
Manager `v3.4.2(33355)`, stock BBR available, TCP default `cubic`.

| What to check | What counts |
| --- | --- |
| NTSync | Registered misc device and `/dev/ntsync` are the kernel baseline. Separately report whether your intended Wine client actually selects NTSync. Do not chmod or relabel the node to pass a test. |
| Baseband Guard | `baseband_guard` in the active LSMs **alongside** SELinux. Exercise normal radio/data. Do **not** test protection by writing or issuing block ioctls to phone partitions. |
| USB SDP | On an ordinary boot expect `enabled=0`. It does **not** auto-enable on a capable port. The optional boot argument is `oplus_sdp_900ma=1`, not a runtime `/proc` switch. This package does not add it. A status line or kernel limit is not a current measurement. No charging change is needed to validate the rest of r4. |
| Droidspaces | From the app run **Settings > Requirements > Check Requirements**; start a test container, verify its PID 1, mounts, and chosen network mode. Leave optional **Allow Sandboxing** off: `USER_NS` is not in the phone profile. Report app/rootfs/version and whether Wi-Fi/mobile data remain usable on the host. Roll back on reboot or a kernel fault; do not disable SELinux. |

Also report Wi-Fi, mobile data, Bluetooth, storage and any change in normal
root authorization. Mark untested items as such. If the phone will not boot,
report the stage and exact fastboot or boot-screen message instead.
