# OnePlus 13 CPH2653 GLO: OxygenOS 17.0.1.202 feature matrix

For the current `.300/.202` dual-signer build, see [stable r7](docs/OOS17-R7-RC1-TEST.md)
and the [r6 rollback](docs/2026-12-26-oos17-300-changelog.md). This matrix describes the earlier `.202` builds.

Scope: OnePlus 13 `CPH2653_17.0.1.202(EX01)` GLO, compared with the A15/A16
feature set. The fingerprint-matched `.202` phone boot here is local `r5-rc1`.
`r4-rc1-userns` is its previously tested rollback and historical control.
The [published root-only r1](https://github.com/Liki4/OnePlus_KernelSU_SUSFS/releases/tag/oos17-17.0.1.202-r1)
and the documented `r2-rc1` rollback are not the current feature baseline.
The two local r4 candidates are **`r4-rc1-userns` (on)** and
**`r4-rc1` (off)**. Of the 15 numbered items, each
includes 1-10 and 12 (11 items). That count is about kernel inclusion, not
Android client access, charging current or phone validation.

Package checksums: [r4-rc1 (USER_NS off)](docs/OOS17-R4-RC1.SHA256SUMS) and
[r4-rc1-userns (USER_NS on)](docs/OOS17-R4-USERNS.SHA256SUMS).

**Local device-test candidate: `r5-rc1`**, cumulative on **r4 USER_NS on**.
The combined Image (`3dc3a9181c23aa6c1d93f72da69c46fe19079c175e145ab52f75b0d4c6252cbe`)
passed the r4 guest suite, the HMBIRD dispatch/disable and wrong-DT controls,
and a 16 MiB loss-injected loopback transfer switching from CUBIC to BBRv3.
It retains all 9,456 r4-on export rows; 16 sampled stock modules loaded, not a
test of every vendor module or of split-BTF parity. Both install formats were
repacked byte-identically from that Image, not from a second kernel build.
See the [checksums](docs/OOS17-R5-RC1.SHA256SUMS) and the
[temporary-boot and rollback guide](docs/OOS17-R5-RC1-TEST.md).

## r5-rc1: phone boot confirmed; feature observations

The [r5 phone report](oos17-r5-report.txt) (SHA-256
`79ca6e82e4206dc04cfd9b977644aeb8f4d20581b6ab255d9ab8192c9090cb0b`)
contains both completion markers. Its kernel notes and running config hashes
match the r5 package, including all 41 sampled config values. The [earlier
r4-on report](oos17-r4-userns-report.txt) matches its own package and reports
the same model, build and incremental. It was **not** collected back-to-back
with r5 and lacks the r5 extension. Compare shared fields, not timing or power.

| Items | What the r5 phone actually reported | What it did not test |
| --- | --- | --- |
| Base, 1-7 | UID 0, SELinux enforcing; KSUN/SUSFS configured, optional qdiscs and tmpfs ACL/xattrs compiled, default qdisc `pfifo_fast`; TTL/HL matches/targets and IPv6 NAT table registered. | Manager behavior, Android workload throughput, packet rewriting or NAT traffic. |
| 8-10, 12 | `/dev/ntsync` present (10:258); Baseband Guard in active LSMs; SDP override off, DT entry 2250 mW (not measured charging current); namespace handles and mqueue visible, `USER_NS=y`. | Wine access, guard enforcement on hardware, 900 mA charging or a running Android-hosted container. |
| 11 HMBIRD | Both DT views read `HMBIRD_OGKI`; WALT and BSP scheduler modules were `live`. The HMBIRD control read `0` (r4: `unavailable`); the collector's reader reported class flag `0`. The other two state paths were missing. | Dispatch on a phone workload: the provider was present but the control was off at sampling. A missing log marker is not an initialization failure. |
| 13 BBRv3 | Available TCP algorithms changed from `reno bbr cubic` on r4 to `reno bbr bbr3 cubic`; default still `cubic`. | No per-socket selection or traffic probe in this phone capture. Those passed in QEMU. |
| 14 Compiler trial | The phone booted the identified MLGO build. Thermal severity was `0` and battery temperature was 37.0 C at collection. | No matched performance, thermal or battery comparison. #15 remains excluded. |

## r4 USER_NS on: phone boot and runtime interfaces confirmed

`ksun-susfs-r4-rc1-userns` uses the final r4 sources; its only effective
config difference from the off build is `CONFIG_USER_NS=y`. The original
off package and stricter verifier remain unchanged. The on Image is
`313af56effa0b661ab5ce113dab79a2020f6f2ae8c0be36b0fc27228412ba998`,
kernel notes `ba77c806d51270f3a4f8c103d69b858b57cf63aea0fcb86f631242623edaeea0`.

- The complete 9,450 original exports are unchanged, plus exactly the six
  measured UID/GID helper rows (9,456 total). The new profile checks each
  added row including CRC and provider, then checks the original fingerprint.
- In the same guest, an ordinary UID 1000 process on the off kernel got
  `EINVAL` creating a user namespace. On the on kernel it created one and
  mapped UID/GID 0 inside to 1000 outside, confirmed by ownership of an
  actual file from both sides. The same mapping passed **inside Droidspaces
  v7.2.0 with `--allow-sandboxing`**, alongside tmpfs, IPC and veth traffic.
- On this Image all inherited r4 probes passed, 16 sampled stock modules
  loaded, and the stock signer and selected structure layouts matched. Split
  BTF was readable for one of those modules; semantic parity is not claimed.
  These are QEMU results, not Android app, SELinux-policy or USB-current tests.

**Phone baseline (.202, USER_NS on only).** [Complete report](oos17-r4-userns-report.txt), SHA-256 `985aee3344757f463651c80591752471b8e51a549b7b2ffb3523ab8c0a9682b0`. Kernel notes and running config digests match the on package; 40/40 sampled config entries match. UID 0, SELinux enforcing, NTSync registered (10:258) with a device node, and Baseband Guard active alongside SELinux. The SDP override was off: the V2 SDP entry remained 2250 mW (450 mA at 5 V), not a current measurement. PID/IPC/mount/net/UTS namespace handles were observable and mqueue registered. No container, Android Wine client, guard enforcement, Manager version, or radio/data behavior was tested by this report.

See the [on/off test and rollback guide](docs/OOS17-R4-USERNS-TEST.md).
The app's per-container opt-in is distinct from the kernel config. Switching
the kernel itself requires booting another Image.

## r4-rc1: same-Image results, phone test pending

Image SHA-256: `3c1ff05dc622e58043c37646a726853f81d056c96319fa2faa73fa0ea1611f8c`.
The verifier matched the stock GKI certificate; all 9,450 `Module.symvers`
rows are byte-identical to tagfix1. Sixteen selected arm64 kernel structures
retain their checked sizes and prior field offsets/widths. Sixteen sampled
stock modules loaded in QEMU. The restored build kit used the pinned clang
r510928 but `pahole` 1.30 rather than 1.25. These checks are not a guarantee
for every vendor module; split-BTF parity remains an accepted limitation.
The AK3 ZIP (`327c748b…`) and the 96 MiB standalone boot (`722bc4b4…`) contain
this exact Image; repacking stock boot with the ZIP's arm64 `magiskboot` also
preserved the payload. The phone report should identify r4 by kernel notes
`cb1af14c1dbed49ffca3c0244365d734685b4a4b16128085cd3d55cbcb598f3f`.

| Item | Measured on this r4 Image | Still to establish on `.202` |
| --- | --- | --- |
| Base and 1-7 | KSUN dispatch compiled with `v3.4.2` / `33355`; SUSFS returned `v2.4.0`. CAKE, PIE and FQ-PIE each counted eight packets when selected; tmpfs ACL/xattrs, TTL/HL receiver tests, IP-set rule hits and IPv6 NAT replies passed. | Manager label, normal root access, hardware and Android networking. Optional qdiscs are not defaults. |
| 8 NTSync | Empty semaphore timed out; a blocked waiter woke on one release and consumed the token. The same guest on tagfix1 correctly reported the driver absent. | Intended Wine client can access and use `/dev/ntsync` under enforcing Android policy. No automatic chmod or relabel. |
| 9 Baseband Guard | Under the same synthetic enforcing policy, a regular file was writable, but the test-domain write to a QEMU RAM disk changed from success on tagfix1 to `EPERM` and unchanged data on r4. Both SELinux and Guard were active on r4. | Normal phone radio/data, app policy and module coexistence. Do not test by writing a phone partition. |
| 10 USB SDP 900 mA | Without a boot argument the synthetic charger DT kept 500 mA (V1) and 2500 mW (V2). Only explicit `oplus_sdp_900ma=1` changed these to 900 mA / 4500 mW; adjacent power modes stayed unchanged on both V2 nodes. | Negotiated current on a suitable port and cable. Reconnecting does not enable the override. |
| 12 Droidspaces | The pinned v7.2.0 backend booted an arm64 container with its own PID 1 and distinct mount/IPC/network namespaces. It wrote tmpfs, exchanged SysV and POSIX messages, and pinged the VM host over a manually connected veth pair. `USER_NS` was off. | Android app, chosen rootfs and actual network mode. No Internet, automatic NAT, systemd or optional user sandbox claim from this probe. |

Local evidence: `artifacts/build-scratch/r4-rc1/final-gate.log` and
`gates-final/` under the same build-scratch directory. To reproduce the new
checks use [NTSync](experimental/oos17-6.6.118/qemu/ntsync-run.sh),
[the runtime runner](experimental/oos17-6.6.118/qemu/r4-runtime.sh) and
[the layout check](experimental/oos17-6.6.118/check-r4-layout.py).
The [phone test guide](docs/OOS17-R4-RC1-FLASH.md) uses one read-only ADB
shell script; the previous phone-tested tagfix1 remains the rollback.

## Earlier phone baseline: tagfix1

Of the 15 numbered parity items, 1-7 are built into tagfix1; 8-15 are not
fully supported. Rows 0a-0c are baseline capabilities outside that count.
Built-in, selected by Android, and functionally tested are different claims.

| Item | Capability | In tagfix1 | Evidence / remaining gap |
| --- | --- | --- | --- |
| 0a | KSUN v3.4.2 (33355) + SUSFS v2.4.0 | Included | Manager label, UID 0 and enforcing SELinux on tagfix1; SUSFS version queried in tagfix1 QEMU. Root isolation was reported on r1, not retested here. |
| 0b | Stock BBR, FQ and FQ-CoDel | Built in | BBR available; live defaults remained CUBIC and `pfifo_fast`. |
| 0c | Unicode normalization | Stock implementation | A16 bypass deliberately omitted; it disagreed with the stock cursor/length contract. |
| 1-3 | CAKE, PIE, FQ-PIE | Built in, optional | r3-rc1 packet counters advanced for each; tagfix1 has the same config. No phone traffic or performance claim. |
| 4 | tmpfs xattrs and POSIX ACLs | Built in | Inheritance and access checked in r3-rc1 QEMU, not an Android app permission test. |
| 5 | IPv4 TTL / IPv6 hop-limit rewrite | Built in | Both targets registered on tagfix1; receiver-side rewriting tested in r3-rc1 QEMU. |
| 6 | Legacy IP sets / xt_set | Built in | Initial table 256; 16 types and dual-stack `hash:ip` rule hits in r3-rc1 QEMU. No phone rule changes. |
| 7 | Legacy IPv6 NAT / MASQUERADE | Built in | Legacy `nat` table registered on tagfix1; translation and replies tested in r3-rc1 QEMU, not Android tethering. |
| 8 | NTSync | No | No driver registration in tagfix1 QEMU and no device node observed on the phone. Tested separately on r4. |
| 9 | Baseband Guard | No | Not in the tagfix1 LSM list; see r4 differential test above. |
| 10 | USB SDP 900 mA override | No | No tagfix1 override or measured 900 mA negotiation. |
| 11 | HMBIRD / Fengchi SCX | Vendor path only | Module present, DT selects `HMBIRD_OGKI`; the live state nodes were unavailable. No proof of active SCX or A16 port. |
| 12 | Droidspaces | Prerequisites only | UTS/net namespaces present; user/PID namespaces, SysV IPC and POSIX mqueues off. No container validation. |
| 13 | BBRv3 | Current port excluded | Changes stock TCP structure layouts; not the supported stock BBR. |
| 14 | ThinLTO / MLGO / Oryon-1 tuning | Not adopted | Keep r37 clang r510928 and `LTO_NONE`; no comparable performance/thermal validation. |
| 15 | General optimization patches | Not adopted | No blanket A16 patch import or measured performance claim. |

## Decided scope for r4 and r5

The `.202` roadmap aims for A16 user-visible capabilities, not identical patches or compiler switches. These are version assignments, not claims of phone validation.

| Items | Version and acceptance |
| --- | --- |
| 8 NTSync, 9 Baseband Guard, 10 USB SDP 900 mA, 12 Droidspaces | **r4**, cumulative on tagfix1. Check Wine/client access under enforcing SELinux, guard protection on disposable devices, boot-time opt-in SDP (off by default; no automatic activation), and a running container. |
| 11 HMBIRD / Fengchi SCX | **r5: built-in, opt-in OGKI HMBIRD provider.** No DTBO or vendor module replacement. Combined QEMU Image: ordinary task dispatched under exact OGKI and returned to normal after disable; wrong-prefix DT exposed no control or policy. Phone: exact OGKI, control present and off, reader outside HMBIRD at collection. Physical task dispatch has not been observed. |
| 13 BBRv3 | **r5: separate opt-in `bbr3`**, not stock `bbr` renamed. Keep `cubic` the default and stock `bbr` available. Require the exact r4-on exports (all stock rows plus six) and unchanged module-visible layouts; exercise `bbr3` on a socket carrying traffic. Availability alone does not test that behavior. |
| 14 Compiler tuning | **r5: single-variable MLGO trial** (`-mllvm -regalloc-enable-advisor=release`) on pinned clang r510928 at `-O2`, `CONFIG_LTO_NONE=y`. This compiler does not accept `oryon-1`. No CPU-target change or ThinLTO; compare matched workloads and thermals before attributing a benefit. |
| 15 General optimization patches | **Excluded from r5 by user decision.** No blanket general optimization patch or A16 bundle. |

**Why the original `r4-rc1` profile leaves `USER_NS` off.** The diagnostic Image
`28844d613ba85c57c572685ba5e74fb3a57b450de98659afd6f883d2cdd005ae` booted
Droidspaces v7.2.0 in QEMU: container PID 1 had separate PID/mount/IPC/network
namespaces, wrote to tmpfs, exchanged SysV and POSIX messages and pinged its
VM host over a veth pair. That kernel is **not a phone package**. Its export
table retained all 9,450 stock rows but added six UID/GID helpers required by
modules compiled with `USER_NS`. The original off profile does not relax the stock
export check: it omits optional Droidspaces **Allow Sandboxing**, not PID
or IPC namespaces. This diagnostic does not validate the final Image.

**Accepted limitation, not a release or feature gate:** Tagfix1 has
`CONFIG_MODULE_ALLOW_BTF_MISMATCH=y`; the project does not require stock
split-module BTF parity. This tolerates metadata mismatch, not arbitrary
module ABI changes; consumers of module type information may be affected.
All 16 sampled stock modules loaded
on original r3-rc1, but its only two readable split-BTF entries (`libarc4` and
`virtio_pci_legacy_dev`) resolved incorrect names. Tagfix1 has byte-identical base
BTF (SHA-256 `8ec7036015dea0673f1e94af9cfefa334628fcb3eb17be9acbd0631547997dfb`);
the label fix does not repair this incompatibility. The 16-module exposure count
was measured on original rc1, not on the tagfix1 phone.

**Pre-r4 NTSync reference.** The [paired QEMU probe](experimental/oos17-6.6.118/qemu/ntsync-run.sh)
boots both Images with the same guest and no network. Tagfix1 (`c48f7fd7`) had no
registration. On the separate `features-guard` Image (`170a9d2e`), waiting on an
empty semaphore timed out; a child then blocked in `WAIT_ANY`, one release woke
it at index 0, and the final count/max was 0/1. Using tagfix1 as the candidate
correctly fails the check. The guest uses a private mode-0600 node as root; this
is not Wine or Android application access. The r4 kernel retains Android's
device-node policy; the target client still needs testing on the phone.

To reproduce, set `ACK_SRC` to r37, `ACK_OUT` to a prepared output with
`usr/gen_init_cpio` and the backport's installed `usr/include/linux/ntsync.h`,
and `CLANG`/`QEMU` to the arm64-capable tool binaries. Run:

```sh
bash experimental/oos17-6.6.118/qemu/ntsync-run.sh "$TAGFIX1_IMAGE" "$GUARD_IMAGE" new-ntsync-evidence
```

## Build history

**Earlier phone-tested build: `r3-rc1-tagfix1` (Manager label fix confirmed on hardware).**
On `CPH2653_17.0.1.202(EX01)`, the running `kernel_notes_sha256` matched the
maintenance build (`11ee5f36691e5475c16e6bb94f7ae707d1bad4caf6f670a045a2bc13740e4296`).
The config hash and all 33 sampled options matched; the shell reported UID 0
and enforcing SELinux. The tester separately confirmed that Manager now shows
`v3.4.2(33355)`. This confirms the version-label fix, not module BTF compatibility.
[Phone report](oos17-r3-tagfix1-report.txt), SHA-256
`a61fa37d18c25a9adbcc7c7e7ea3c8cf12d310fe77acf7875bd328ce80a0804b`.

**Original build: `r3-rc1` (original rc1 boot reported).** The cumulative
Image `c83b9873323561bbd8d0c528b12d91be647df2ff621abdcc9f0d5cb1c8a8cad4`
combines the r2 root/qdisc/tmpfs feature set with items 5-7 on the same
kernel. Its embedded config SHA-256 is
`53bfdffe9827b2c1a9bc91b2a3c0d0ff34ddcb5864fa821f9ec01a830a1244c6`; vs r2
only the expected 26 keys changed (23 enabled, `IP_SET_MAX=256`, two newly
visible disabled options). All 9,450 exports are byte-identical to r2.
On this exact Image, all probes passed in QEMU: kernel release correct,
four stock modules loaded unforced, SUSFS v2.4.0/GKI with SUS_PATH and
PRIORITY_UID_FILTER, the three qdisc counters, tmpfs two-UID ACL semantics,
TTL/HL receiver values, IP sets `hash:ip` rule hits and IPv6 masquerade
translation. AK3 and standalone boot image contain this same Image; the
arm64 `magiskboot` repack reproduced it exactly. **Original r3-rc1 phone report:** On CPH2653_17.0.1.202(EX01), the running config digest matched the r3 config and all 33 sampled options matched. The shell had uid 0 with SELinux Enforcing; IPv4 TTL and IPv6 HL rewrite targets and the legacy IPv6 nat table were registered. TCP and qdisc defaults remained cubic and pfifo_fast. The tester saw Manager report v0.0.1(33355) on this build. This does not test packet rewriting, tethering, or the tagfix1 rebuild on hardware. Report: oos17-r3-report.txt, SHA-256 4eb5df8f83515c9eb2657ac7b5ba5ac6e5449d5158b4cc0368ef61ac5d058c88. r2-rc1 remains the documented rollback. See the
[r3 flash and rollback guide](docs/OOS17-R3-RC1-FLASH.md).

**Common test of items 1-7 (QEMU only, no KernelSU/SUSFS):** A separate
pristine r37 reference Image, SHA-256
`c5d8ae63178e3e1264aac34f733e8f09691e3c64a2a1da8765e67addafe785c0`,
passed all seven behavioral probes. This rootless reference is superseded by the r3-rc1 cumulative build above, which passed the same probes plus the KSUN/SUSFS probe.

| Items | Behavior on that exact reference Image |
| --- | --- |
| 1-3: CAKE, PIE, FQ-PIE | Default `pfifo_fast` before attach; each explicitly selected queue counted eight packets. No phone interface or performance claim. |
| 4: tmpfs xattrs / ACLs | User attribute round trip and inherited ACL matched; UID 21001 could read but not write, UID 21002 could do neither. Not Android app/SELinux access. |
| 5: TTL / Hop Limit | Receiver: IPv4 `61 -> 37 -> 61`, IPv6 `59 -> 29 -> 59` before, during and after a loopback output rule. |
| 6: IP sets / xt_set | Protocol 7; 16 types created/destroyed. Only `hash:ip` was packet-tested: IPv4 and IPv6 counters each went `0 -> 1 -> 1` across add/remove. |
| 7: IPv6 NAT | Server saw the client, then the router's egress address, then the client again on a fresh flow. All replies reached the client. No Android tethering or carrier test. |

The 9,450 `Module.symvers` rows match r2 byte for byte. No AK3 or boot
image was made from this reference. The local evidence directory under
`artifacts/build-scratch/` is `qemu-netfs-post-reboot.Ivryk8`; it holds
`BUILD-SHA256SUMS`, the per-probe serial logs and `actual-vs-stock.json`
(the comparison to the .202 stock boot's embedded config).

**Previous device-tested build: `r2-rc1`.** The exact Image in the AK3
and standalone boot image has SHA-256
`c00a37288192f1f802a8863fa8c691e2b6e1c5326bb9602fadf223276a501933`.
Only the five config switches for items 1-4 changed from r1. On this Image:

| Capability | Published r1 | Integrated r2-rc1 in QEMU | r2-rc1 on the phone |
| --- | --- | --- | --- |
| Root baseline | Device-tested | Four stock modules loaded without force; SUSFS v2.4.0/GKI probes passed | Android booted; capture shell UID 0, SELinux enforcing. SUSFS runtime, app authorization boundaries and hardware not tested by this report. |
| CAKE | No | Explicit attach; 8 ordered UDP deliveries, 8 packets / 368 bytes counted | Built in; not attached in the snapshot |
| PIE | No | 8 ordered deliveries; 8 enqueues | Built in; not attached in the snapshot |
| FQ-PIE | No | 8 ordered deliveries, 8 enqueues and 8 flow activations | Built in; not attached in the snapshot |
| tmpfs xattrs / POSIX ACL | No | User xattr round trip, inherited file ACL, read-only access for UID 21001 and no access for UID 21002 | Both built in; Android xattr operations, ACL inheritance and app access not exercised |
| Items 5-15 | See queue below | No new features from that queue; the older broad `features` experiments are not part of this build | Not claimed |

Each queue probe observed `pfifo_fast` **before** explicitly attaching its
queue; the configured TCP default is still CUBIC. This is not a performance
benchmark. All 9,450 exports are byte-identical to r1. The arm64 `magiskboot`
repack also reproduced the tested kernel payload. The release string remains
unchanged; identify this build in a phone report by its embedded config
SHA-256 `e6fd94a184ad8018920b81f94f8955100de5ea1fce0c058975dc62f7133b2fce`.
See the [`.202` flash and rollback guide](docs/OOS17-R2-RC1-FLASH.md).

**Measured on r2-rc1:** The completed `CPH2653_17.0.1.202(EX01)` report
matches the embedded config hash above and all 33 sampled config values.
Compared with the r1 report, only the five expected options changed. Live
TCP remained `cubic` (`reno bbr cubic` available) and the default qdisc
remained `pfifo_fast`. `wlan0` showed `mq`/`pfifo_fast`; `rmnet_data3`
still showed `htb`, `ppq`, `tsd`, `sfq` and `clsact`. The existing IPv4
`ttl` and IPv6 `hl` matches were registered; both rewrite targets were
disabled and not listed at runtime. The report identifies the running
configuration; it is not a hash of the phone's boot partition.
Source: `oos17-r2-rc1-report.txt`, SHA-256
`47e4bff7da2930a82b3ba43ff85b7cac33cf47ce3b50f49c88870696102a8cdc`.

**Config first:** The [.202 ACK source pin](experimental/oos17-6.6.118/manifest_15863337.xml)
corresponds to Google build 15863337; what the project lacks is matching
public OnePlus vendor/board source, not the common kernel. WildKernels'
[pinned OnePlus build action](https://github.com/WildKernels/OnePlus_KernelSU_SUSFS/blob/34eae44087999a2d5d1371b3fb1551fad711d32b/.github/actions/build-kernel/action.yml#L1579-L1687)
enables the qdiscs, tmpfs extensions, TTL/HL, IP sets and IPv6 NAT
through defconfig. Reuse the applicable switches in small r37 fragments;
do not reimplement the features or import an entire A16 configuration.
NTSync, unlike those features, uses an upstream backport. The `.202`
experiment already pins WildKernels/kernel_patches at `70c394f1` and
[checks the input hashes](experimental/oos17-6.6.118/patches.sha256).

**Outside the active queue:** classic KernelSU is an A15/A16 alternative,
not the selected `.202` root implementation. The A16 module overlay /
blacklist, extra ADB/JDWP and config-display patches are not part of `.202`
r1 parity by default. Preserve the signed OTA modules and do not infer a
need for extra root-policy changes from an old build option.

**Delivery is separate from feature support:** r1 has an AK3 and a
standalone `.202` boot image; r1 CI independently rebuilt the kernel.
Candidates are local, optional and not upgrades to the published tag.
Kernel support for a queue does not mean Android selected it on Wi-Fi
or cellular, or that latency or throughput improved.

**Read-only device check** (run from the repository root in a host shell):

```sh
adb shell -T 'su -c sh' < experimental/oos17-6.6.118/adb-baseline.sh > "$(mktemp ./oos17-r3-tagfix1-retest.XXXXXX)"
```

Without root, substitute `adb shell -T sh`; some reads may be unavailable.
Send the report ending in `OP13-BASELINE-DONE`. No device-side files,
network rules, queue changes or charging writes are needed. Prefer an
attached queue or a live enable flag over a config flag as evidence of
current use. A missing path/tool or an unlisted proc entry is not proof
that the kernel lacks a feature. This snapshot cannot test ACL semantics,
NAT translations, actual charge current or container compatibility.

**Measured on r1:** The `CPH2653_17.0.1.202(EX01)` report completed as
UID 0 with enforcing SELinux. The full config text hash and all 33 sampled
config entries match the saved r1 config. The live global qdisc default
was `pfifo_fast`; `wlan0` listed `mq` and `pfifo_fast`, whereas `rmnet_data3`
listed `htb`, `ppq`, `tsd`, `sfq` and `clsact`. These are attachments,
not traffic measurements. IPv4 `ttl` and IPv6 `hl` matches were registered,
but the rewrite targets and legacy IPv6 NAT table were not listed. General
NAT was built in, IP sets and tmpfs ACL/xattrs were disabled, `/dev/ntsync`
was not observed, and active LSMs were `capability,selinux,bpf`. This is
baseline evidence only, not device validation of an optional candidate.
Source report SHA-256: `c71f2200db80571d5a504d1391e2adbd1812981cd6ae190cba09a171c2d88e8d`.

**FQ-PIE control:** Image `ee6fc03ce9ea855887872be6ecde501ce43eb06f2c7f30a0cdc0a8c1b59f2c3a`
was booted in a NIC-less VM. PIE-only Image `8d0ee7b2` rejected the
`fq_pie` attach with `ENOENT`. The new Image retained `pfifo_fast`,
delivered all eight numbered datagrams from two sockets, counted
8 enqueues / 368 bytes and 8 flow activations. Activations are not a
count of distinct flows and this is not a fairness benchmark. A separate
boot of the same Image passed the four unforced stock module loads and
the SUSFS `v2.4.0`/`GKI` probes. No on-device validation or publication.

**tmpfs comparison:** On a private QEMU tmpfs, r1 (`bec85596`) returned
`EOPNOTSUPP` for both `user.op13_probe` and `system.posix_acl_default`.
The dedicated candidate (`234ff8181ade84bf5c27c7c9d7cbdea0f041850912dfa0dbbe035a20fd7768b7`)
round-tripped the user xattr and its new file's access ACL matched the
parent directory's default ACL byte for byte. Without supplementary groups
or effective capabilities, UID 21001 could read but not write the file;
UID 21002 could do neither. The combined `features` Image (`775a57f7`)
also passed, but was not used as the candidate. These are guest filesystem
checks, not Android SELinux or app-access tests.

The dedicated Image differs from r1's embedded config only in
`CONFIG_TMPFS_XATTR=y` and `CONFIG_TMPFS_POSIX_ACL=y`. All 9,450 export
rows match r1 byte for byte. A separate boot of that Image loaded the four
stock modules without forcing them and passed the SUSFS v2.4.0/GKI probes.
The local AK3, standalone v4 boot image and arm64 `magiskboot` repack all
contain that Image. Nothing was flashed or published.

**TTL/HL rewrite control:** The [dedicated guest test](experimental/oos17-6.6.118/qemu/ttl-hl-run.sh)
booted r2-rc1 and the separate candidate with the same initramfs, no NIC and
only loopback. The sender kept its socket options fixed; the UDP receiver
read TTL or hop limit from ancillary data. These are results for legacy
`mangle/OUTPUT`, not Android tethering, forwarding, or carrier traffic.

| Image | IPv4 TTL seen before / after rule attempt / after deletion | IPv6 hop limit, same sequence |
| --- | --- | --- |
| r2-rc1 `c00a3728` | 61 / 61 / n/a (target absent, rule rejected) | 59 / 59 / n/a (target absent, rule rejected) |
| TTL-HL rc1 `11a54804` | 61 / 37 / 61 | 59 / 29 / 59 |

The only config differences from r2-rc1 are `IP_NF_TARGET_TTL=y`,
`IP6_NF_TARGET_HL=y` and their shared `NETFILTER_XT_TARGET_HL=y`.
The 9,450 exports match byte for byte. The four original module loads and
SUSFS v2.4.0/GKI probe passed. The local AK3, standalone boot image and
actual arm64 `magiskboot` repack contain the tested Image
`11a54804fc059c25bdf5c189f3f4135e7f49a158c250d20cc0b5851ae7f43354`.
This candidate has not been flashed or published.

**IP sets control:** The [paired guest test](experimental/oos17-6.6.118/qemu/xtables-run.sh)
(`ipset` mode) used the same initramfs for the phone-tested r2-rc1 control and
the independent IP sets candidate. On r2 the kernel protocol query returned
`ENOPROTOOPT` and creating `hash:ip` failed. The candidate reported protocol
7 and created/destroyed each of the 16 configured set types. For `hash:ip`,
adding, testing and removing a destination address changed the result of a
fixed counting-only `-m set --match-set ... dst` rule as follows:

| Loopback `OUTPUT` traffic | Before adding destination | With destination in set | After removing destination |
| --- | --- | --- | --- |
| IPv4 UDP | Delivered, 0 hits | Delivered, 1 hit | Delivered, still 1 hit |
| IPv6 UDP | Delivered, 0 hits | Delivered, 1 hit | Delivered, still 1 hit |

A different member stayed in the set throughout. Packet matching was tested
for `hash:ip`, not for every type or the uppercase `SET` target. Neither
Android userspace/SELinux, tethering nor forwarding was exercised.

Relative to r2, the [19 assignments](experimental/oos17-6.6.118/ipset.fragment)
enable the core, 16 types and `xt_set`, and use r37's default initial table
size of 256 (it can grow). The only other config text change exposes
`NET_EMATCH_IPSET` as **disabled**. No TTL/HL rewrite or IPv6 NAT was added.
All 9,450 exports matched r2 byte for byte; the four stock module loads and
SUSFS v2.4.0/GKI probe passed. Local AK3, standalone boot image and arm64
`magiskboot` repack carry the tested Image SHA-256
`b9daad54d963066c040cb283402451b2dea73499333c5454ea2dfb5bfcee6a65`.
Not flashed or published.

**IPv6 NAT control:** In the [NAT6 probe](experimental/oos17-6.6.118/qemu/nat6-init.go),
two endpoint namespaces connect via veth pairs to a router entirely inside
one VM with no external NIC. Both kernels routed unmodified IPv6 UDP in both
directions. On r2-rc1 the legacy `nat` table was absent and rule installation
failed. On the candidate, the server replied to the source it actually saw:

| Candidate phase | Source observed by server | Reply |
| --- | --- | --- |
| Before rule | Client `2001:db8:1::2` | Received by client |
| `POSTROUTING` MASQUERADE active | Router egress `2001:db8:2::1` | Received on the original client socket (`[2001:db8:1::2]:41002`) |
| Rule deleted, new flow | Client `2001:db8:1::2` | Received by client |

Each phase used a fresh source port to avoid reusing a conntrack entry.
Only `IP6_NF_NAT` and `IP6_NF_TARGET_MASQUERADE` were enabled relative to
r2-rc1; `IP6_NF_TARGET_NPT` became visible but stayed off. Generic NAT was
already built in. All 9,450 exports match r2 byte for byte. Four stock
modules loaded and SUSFS v2.4.0/GKI passed on the candidate. The AK3,
standalone boot image and arm64 `magiskboot` repack contain the tested Image
`6fc477c9d86541dfeeb8fe44d7da60555741db408b606d2538570b3f35377134`.
No real-device, Android tethering, carrier, or other NAT-mode test; no
flashing or publication. These three historical packages were sibling experiments;
their features were later combined in r3.

**Sources:** [A16 .600 target](configs/a16/OP13-6.6.118.json),
[experimental feature config](experimental/oos17-6.6.118/features.fragment),
[stock/candidate evidence and PIE run](OOS17-COMPATIBILITY.md),
[pinned root config](experimental/oos17-6.6.118/ksun-susfs.fragment).
CAKE results are on the independent local branch `oos17-202-cake-candidate`
at `0f3c798`. The r2-rc1 profile combines items 1-4; r3-rc1 and tagfix1
combine 1-7. Do not stack the historical single-feature packages.
