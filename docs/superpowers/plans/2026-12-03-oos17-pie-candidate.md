# OOS 17 PIE-only candidate

Goal: build one optional qdisc on the `.202` r1 base (`cc62fe4`).
Use in-tree `sch_pie` without changing TCP, qdisc or root-policy defaults.
Do not bring in CAKE, FQ-PIE or the combined features patch set.

1. Test and add the `ksun-susfs-pie` verifier, one-line `pie.fragment`,
   manual workflow choice and distinct local AK3 identification.
2. With the r1 sources and a private copy of its build output, change
   only `NET_SCH_PIE` to `y`. Compare effective settings (enabling PIE
   may make an otherwise invisible disabled FQ-PIE option visible).
3. Boot the same network probe on r1 and the candidate. Require r1 to
   reject an explicit `pie` attach; on the candidate require the same
   global default, ordered loopback UDP delivery, and advancement of
   PIE's own `packets_in` counter as well as the generic qdisc counters.
4. Check stock signer and 9,450 exports, unforced loads of the four
   matching `.202` modules, and the r1 SUSFS runtime probes. Verify that
   the AK3, raw boot image and an actual AK3 magiskboot repack contain the
   measured Image. Keep this local; no upload, flashing or r1 changes.
