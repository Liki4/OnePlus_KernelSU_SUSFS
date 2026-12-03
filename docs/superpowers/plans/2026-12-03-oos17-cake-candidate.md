# OOS 17 CAKE Candidate Implementation Plan

**Goal:** Test one optional queue discipline on top of the device-tested `.202` r1. No change to the network default, installer target, permissions or module policy.

**Architecture:** `ksun-susfs-cake` uses the r1 sources and config plus `CONFIG_NET_SCH_CAKE=y`. Keep the existing profiles unchanged. Do not import the combined `features` fragment or apply extra patches.

**Tech stack:** ACK r37 Kbuild/Kleaf, Python unittest, arm64 QEMU and the existing AK3/v4 packers.

**Spec:** Feature parity section in `OOS17-COMPATIBILITY.md`. This is a test candidate, not an r2 release.

1. Test the new profile in `tests/test_oos17_ksun_susfs.py`: accept built-in CAKE and r1 defaults, reject absent/modular CAKE, changed defaults and optional feature leakage; retain r1's CAKE rejection. Wire `verify.py`, the separate workflow profile, and distinct AK3 metadata and filenames.
2. Build from a separate copy of the prepared r1 output. Require effective configs to differ only in CAKE, verify the full export table and signer, and keep the four `.202` modules unchanged. Do not write to a phone.
3. In a NIC-less QEMU guest, attach CAKE to the VM loopback device, measure its counters, deliver UDP locally and require both packet and byte counters to advance. Use r1 as a negative control. Compare module BTF readability and base/split metadata against r1; do not treat a readable BTF header as proof of correct types.
4. Verify the candidate ZIP and boot image contain the same measured kernel and exercise the actual AK3 magiskboot. Keep local packaging, CI reproduction and subsequent human hardware results separate; stop before publication if any acceptance check fails.
