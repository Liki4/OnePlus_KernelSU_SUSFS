# OnePlus 13 CPH2653 GLO: OxygenOS 17.0.1.202 feature matrix

Scope: user-visible features in the A15/A16 project README and `.600`
build profile, compared to the `.202` stock Image and the **published**
[`ksun-susfs` r1](https://github.com/Liki4/OnePlus_KernelSU_SUSFS/releases/tag/oos17-17.0.1.202-r1).
The `.202` **r2-rc1** hardware-test profile combines items 1-4; it is not
the broad `features` profile. The published r1 remains the device-tested
rollback. No r1 hardware result is attributed to r2-rc1. The remaining
queue is not a promise to ship every patch.

**Latest device-test build: `r3-rc1` (phone test pending).** The cumulative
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
arm64 `magiskboot` repack reproduced it exactly. **Not yet booted on the
phone** — r2-rc1 remains the device-tested rollback. See the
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

| Order | Capability | In published r1 | Phone or single-feature evidence / next action (see shared QEMU run above for items 1-7) |
| --- | --- | --- | --- |
| 0a | KernelSU-Next 3.4.2 (33355), SUSFS 2.4.0, root isolation | Yes, device-tested | Tester also reports enforcing SELinux, working Wi-Fi, mobile data, Bluetooth and storage. Not a guarantee about every app's root detection. |
| 0b | Stock BBR, FQ and FQ-CoDel | Built in; BBR available, live default CUBIC | On the r1 phone, available TCP algorithms were `reno bbr cubic`; FQ and FQ-CoDel were not attached in this snapshot. Preserve vendor queue choices. |
| 0c | Unicode normalization vs. A16 Unicode bypass patch | Stock normalization yes; bypass patch deliberately omitted | Stock length/cursor agreed for the tested zero-width-space input. The proposed patch made them disagree; do not port it. |
| 1 | CAKE | No | Included as an optional queue in r2-rc1, not selected by default. The original CAKE-only rc1 is not the phone test package. |
| 2 | PIE | No | Included as an optional queue in r2-rc1. The PIE-only control (`cc53931`) delivered 8 packets and `packets_in` advanced by 8; r1 rejected the attach. |
| 3 | FQ-PIE (requires PIE) | No | Included alongside PIE in r2-rc1. The prior FQ-PIE candidate advanced its enqueue and flow-activation counters; the PIE-only control rejected `fq_pie`. |
| 4 | tmpfs xattrs and POSIX ACLs | Basic tmpfs yes; these extensions no | Both options are included in r2-rc1. The earlier tmpfs-only candidate demonstrated inheritance and two-UID access in QEMU, not Android policy. |
| 5 | IPv4 TTL / IPv6 hop-limit | Match yes; rewrite targets no (also absent in r2-rc1) | Separate `ksun-susfs-r2-ttl-hl` candidate passed IPv4/IPv6 receiver checks with and without a rule. Local AK3 + boot; no phone or forwarding test. |
| 6 | Legacy IP sets (ipset/xt_set) | No (also absent in r2-rc1) | Separate `ksun-susfs-r2-ipset` candidate: all 16 types created/destroyed; `hash:ip` membership controlled actual IPv4/IPv6 UDP rule hits. QEMU only. |
| 7 | Legacy IPv6 NAT and masquerade | Generic NAT yes; `ip6tables` NAT no (also absent in r2-rc1) | Separate `ksun-susfs-r2-nat6` candidate: receiver observed translated IPv6 source; UDP reply reached original sender. QEMU only, not Android tethering. |
| 8 (next) | NTSync (Wine/compatibility runtimes) | No | Upstream backport + config. Non-root `features-guard` QEMU created/read a semaphore. Check wait/wake and access from the intended Android client under enforcing SELinux. |
| 9 | Baseband Guard | No | In `features-guard` the LSM registered beside SELinux; enforcement is not established. Test policy against disposable virtual devices, not phone partitions. |
| 10 | USB SDP 900 mA override | No project override | Experimental opt-in switch verified **off** by default. Actual USB port/current negotiation needs suitable hardware before promotion. |
| 11 | HMBIRD / Fengchi SCX scheduling | Vendor module present; live DT selects `HMBIRD_OGKI`; active scheduling unverified | The stock module's OGKI init branch calls `hmbird_minidump_init`, not the GKI branch's `scx_init`. The three probed state nodes were unavailable. Preserve vendor behavior; do not port A16 or force GKI on this evidence. |
| 12 | Droidspaces container support | Partial prerequisites only | UTS/net namespaces present; user/PID namespaces, SysV IPC and POSIX mqueues disabled. Test a real container and vendor ABI before claiming support. |
| 13 | BBRv3 (distinct from stock BBR) | No | Diagnostic backport changes TCP data layouts (`rate_sample` 72 to 88 bytes). Current port excluded; revisit only with a stock-layout-compatible approach. |
| 14 | ThinLTO / project MLGO flags / Oryon-1 tuning | A16 tuning profile not adopted | Keep r37 clang r510928 and `LTO_NONE`; require performance, thermal, battery and compatibility comparisons before changing the compiler profile. |
| 15 | General optimization patches | A16 patch set not integrated | Memory/string ops, scheduler/wakeup, filesystem writeback and network tweaks are separate hypotheses. Benchmark individually; no blanket performance claim. |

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
adb shell -T 'su -c sh' < experimental/oos17-6.6.118/adb-baseline.sh > oos17-r1-report.txt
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
flashing or publication. Items 5, 6 and 7 are sibling candidates, not a
cumulative upgrade to r2-rc1.

**Sources:** [A16 .600 target](configs/a16/OP13-6.6.118.json),
[experimental feature config](experimental/oos17-6.6.118/features.fragment),
[stock/candidate evidence and PIE run](OOS17-COMPATIBILITY.md),
[pinned root config](experimental/oos17-6.6.118/ksun-susfs.fragment).
CAKE results are on the independent local branch `oos17-202-cake-candidate`
at `0f3c798`. Only the named `ksun-susfs-r2-rc1` profile combines items
1-4 for this phone test; do not stack the individual candidate packages.
