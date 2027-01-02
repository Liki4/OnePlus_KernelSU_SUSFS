"""Verify an experimental OP13 OOS 17 Image against Google build 16683816."""

import argparse
import gzip
import hashlib
import re
import ssl
from pathlib import Path


CERTS = (
    # r43 (.300 / build 16683816)
    "dcbd74f43c4c9847651f2939bd4f3613ef43277a149e645d08502e8977642846",
    # r37 (.202 / build 15863337)
    "35378257571909317a22f1a71edd672034b86e877874699cea1d317205353d6e",
)
FEATURES = Path(__file__).with_name("features.fragment")
KSUN_SUSFS = Path(__file__).with_name("ksun-susfs.fragment")
R2 = "ksun-susfs-r2-rc1"
TTL_HL = "ksun-susfs-r2-ttl-hl"
IPSET = "ksun-susfs-r2-ipset"
NAT6 = "ksun-susfs-r2-nat6"
R3 = "ksun-susfs-r3-rc1"
R4 = "ksun-susfs-r4-rc1"
R4_USERNS = R4 + "-userns"
R5 = "ksun-susfs-r5-rc1"
R6 = "ksun-susfs-r6-rc1"
R7 = "ksun-susfs-r7-rc1"
R2_PROFILES = (R2, TTL_HL, IPSET, NAT6, R3, R4)
NAT6_KEYS = {"CONFIG_IP6_NF_NAT", "CONFIG_IP6_NF_TARGET_MASQUERADE"}
TTL_HL_KEYS = {
    "CONFIG_IP_NF_TARGET_TTL",
    "CONFIG_IP6_NF_TARGET_HL",
    "CONFIG_NETFILTER_XT_TARGET_HL",
}
PIE_PROFILES = ("ksun-susfs-pie", "ksun-susfs-fq-pie") + R2_PROFILES
TMPFS_PROFILE = "ksun-susfs-tmpfs"
TMPFS_KEYS = {"CONFIG_TMPFS_XATTR", "CONFIG_TMPFS_POSIX_ACL"}
CAKE_ONLY = "ksun-susfs-cake"
ROOT_PROFILES = ("ksun-susfs", CAKE_ONLY, TMPFS_PROFILE) + PIE_PROFILES
PIE = "CONFIG_NET_SCH_PIE"
FQ_PIE = "CONFIG_NET_SCH_FQ_PIE"
PIE_REQUIRED = {
    PIE + "=y",
    "CONFIG_DEFAULT_CUBIC=y",
    'CONFIG_DEFAULT_TCP_CONG="cubic"',
    "# CONFIG_NET_SCH_DEFAULT is not set",
    "CONFIG_UNICODE=y",
    "CONFIG_TCP_CONG_BBR=y",
    "CONFIG_NET_SCH_FQ=y",
    "CONFIG_NET_SCH_FQ_CODEL=y",
}
PRESERVED_STOCK_FEATURES = {
    "CONFIG_TCP_CONG_BBR",
    "CONFIG_UNICODE",
    "CONFIG_NET_SCH_FQ",
    "CONFIG_NET_SCH_FQ_CODEL",
}
# All 9,468 official Module.symvers rows, including provider, GPL and namespace.
# Sorting tolerates link order differences but not additions, omissions or edits.
SYMVERS = "ab67374169d595cdcbe9591ee618d66f2458432b866f97d05568bd18a2958bae"
USERNS_EXPORTS = (
    b'0x174c41e4\tfrom_kgid\tvmlinux\tEXPORT_SYMBOL\t',
    b'0x17f5c17e\tmake_kuid\tvmlinux\tEXPORT_SYMBOL\t',
    b'0x890269f9\tfrom_kuid\tvmlinux\tEXPORT_SYMBOL\t',
    b'0xb677ccc8\tfrom_kuid_munged\tvmlinux\tEXPORT_SYMBOL\t',
    b'0xc28e258a\tfrom_kgid_munged\tvmlinux\tEXPORT_SYMBOL\t',
    b'0xcded12ca\tmake_kgid\tvmlinux\tEXPORT_SYMBOL\t',
)
REQUIRED = (
    "CONFIG_ARM64_4K_PAGES=y",
    "CONFIG_ARM64_ERRATUM_4118414=y",
    "CONFIG_ANDROID_VENDOR_HOOKS=y",
    "CONFIG_CFI_CLANG=y",
    "CONFIG_DEBUG_INFO_BTF=y",
    "CONFIG_DEBUG_INFO_BTF_MODULES=y",
    "CONFIG_CLANG_VERSION=180000",
    "CONFIG_LTO_NONE=y",
    "CONFIG_MODVERSIONS=y",
    "CONFIG_MODULE_SIG=y",
    "CONFIG_MODULE_SIG_ALL=y",
    "CONFIG_MODULE_SIG_PROTECT=y",
    "CONFIG_RFKILL=m",
    "CONFIG_CRYPTO_LIB_ARC4=m",
    "CONFIG_SECURITY_SELINUX=y",
    "CONFIG_SYSTEM_TRUSTED_KEYRING=y",
    "CONFIG_TRIM_UNUSED_KSYMS=y",
)
BASELINE_DISABLED = (
    "CONFIG_IP_SET", "CONFIG_IP6_NF_NAT", "CONFIG_NET_SCH_CAKE", "CONFIG_NET_SCH_PIE",
    "CONFIG_NTSYNC", "CONFIG_OPLUS_SDP_900MA", "CONFIG_TMPFS_XATTR", "CONFIG_TMPFS_POSIX_ACL",
)


def verify(image, symvers, profile="baseline", config_out=None):
    display_profile = profile
    # Both use the R4-on config, tag and exact 9,468 + 6 export gates.
    userns = profile in (R4_USERNS, R5, R6, R7)
    if userns:
        profile = R4
    binary = image.read_bytes()
    releases = set(re.findall(rb"Linux version ([0-9][^\s\x00]{1,127}) \(", binary))
    release = next(iter(releases), b"")
    if (binary[56:60] != b"ARMd" or len(releases) != 1 or
            not re.fullmatch(rb"6\.6\.118-android15-8(?:[-+][^\s]*)?", release)):
        raise ValueError("not a 6.6.118-android15-8 arm64 Image")
    tail = binary.partition(b"IKCFG_ST\x1f\x8b")[2]
    if not tail or b"IKCFG_ED" not in tail:
        raise ValueError("missing embedded kernel config")
    config = gzip.decompress(b"\x1f\x8b" + tail.split(b"IKCFG_ED", 1)[0]).decode()
    required = set(REQUIRED)
    if profile in ROOT_PROFILES:
        required.update(KSUN_SUSFS.read_text().splitlines())
    elif profile != "baseline":
        required.update(FEATURES.read_text().splitlines())
    if profile in PIE_PROFILES:
        required.update(PIE_REQUIRED)
    if profile in ("ksun-susfs-fq-pie",) + R2_PROFILES:
        required.add(FQ_PIE + "=y")
    if profile in (TMPFS_PROFILE,) + R2_PROFILES:
        required.update(PIE_REQUIRED - {PIE + "=y"})
        required.update(key + "=y" for key in TMPFS_KEYS)
    if profile == CAKE_ONLY:
        required.update(PIE_REQUIRED - {PIE + "=y"})
        if re.search(r"^CONFIG_NET_SCH_DEFAULT=[ym]$", config, re.M):
            raise ValueError("default qdisc override enabled in CAKE profile")
    if profile == CAKE_ONLY or profile in R2_PROFILES:
        required.add("CONFIG_NET_SCH_CAKE=y")
    if profile in (TTL_HL, R3, R4):
        required.update(key + "=y" for key in TTL_HL_KEYS)
    if profile in (NAT6, R3, R4):
        required.update(key + "=y" for key in NAT6_KEYS)
        required.update(("CONFIG_NF_NAT=y", "CONFIG_NETFILTER_XT_NAT=y", "CONFIG_NETFILTER_XT_TARGET_MASQUERADE=y"))
        if profile in (R3, R4):
            required.add("# CONFIG_NET_EMATCH_IPSET is not set")
    if profile in (IPSET, R3, R4):
        ipset_options = set(FEATURES.with_name("ipset.fragment").read_text().splitlines())
        if display_profile == R7:
            ipset_options.remove("CONFIG_IP_SET_MAX=256")
            ipset_options.add("CONFIG_IP_SET_MAX=65534")
            required.update(("CONFIG_USBADB_GATE=y", "CONFIG_USB_F_FS=y",
                             "CONFIG_MQ_IOSCHED_ADIOS=y", "CONFIG_MQ_IOSCHED_DEFAULT_ADIOS=y"))
        required.update(ipset_options)
    if profile == R4:
        r4_lines = FEATURES.with_name("r4.fragment").read_text().splitlines()
        if userns:
            r4_lines = ["CONFIG_USER_NS=y" if line == "# CONFIG_USER_NS is not set" else line for line in r4_lines]
        required.update(r4_lines)
        required.update((
            "CONFIG_SECCOMP_FILTER=y",
            "CONFIG_UTS_NS=y",
            "CONFIG_NET_NS=y",
            "CONFIG_MODULE_ALLOW_BTF_MISMATCH=y",
            "CONFIG_ANDROID_KABI_RESERVE=y",
            "CONFIG_STACKTRACE_BUILD_ID=y",
        ))
    if profile in ("baseline",) + ROOT_PROFILES:
        active = {k for k, v in re.findall(r"^(CONFIG_\w+)=([ym])$", config, re.M)}
        forbidden = set(BASELINE_DISABLED)
        feature_keys = {
            match.group(1)
            for line in FEATURES.read_text().splitlines()
            if (match := re.match(r"^(CONFIG_\w+)=[ym]$", line))
        }
        forbidden.update(feature_keys - PRESERVED_STOCK_FEATURES)
        forbidden.update(TTL_HL_KEYS)
        forbidden.update((
            "CONFIG_SYSVIPC", "CONFIG_POSIX_MQUEUE", "CONFIG_IPC_NS", "CONFIG_PID_NS",
            "CONFIG_USER_NS", "CONFIG_DEVTMPFS", "CONFIG_MACVLAN",
        ))
        if profile in (R3, R4):
            forbidden.add("CONFIG_NET_EMATCH_IPSET")
        if profile in (NAT6, R3, R4):
            forbidden.add("CONFIG_IP6_NF_TARGET_NPT")
        if profile in PIE_PROFILES:
            forbidden.discard(PIE)
        if profile in ("ksun-susfs-fq-pie",) + R2_PROFILES:
            forbidden.discard(FQ_PIE)
        if profile in (TMPFS_PROFILE,) + R2_PROFILES:
            forbidden.difference_update(TMPFS_KEYS)
        if profile == CAKE_ONLY or profile in R2_PROFILES:
            forbidden.discard("CONFIG_NET_SCH_CAKE")
        if profile in (TTL_HL, R3, R4):
            forbidden.difference_update(TTL_HL_KEYS)
        if profile in (IPSET, R3, R4):
            forbidden.difference_update(line.partition("=")[0] for line in ipset_options)
        if profile in (NAT6, R3, R4):
            forbidden.difference_update(NAT6_KEYS)
        if profile == R4:
            forbidden.difference_update(line.partition("=")[0] for line in r4_lines)
        if active.intersection(forbidden):
            raise ValueError("feature options enabled in stock-like profile")
    if display_profile in ("features-bbr3", R5, R6, R7):
        required.update(FEATURES.with_name("bbr3.fragment").read_text().splitlines())
    elif re.search(r"^CONFIG_TCP_CONG_BBR3=[ym]$", config, re.M):
        raise ValueError("unexpected BBRv3 in the stock-networking profile")
    if display_profile in (R5, R6, R7):
        required.add("CONFIG_HMBIRD_SCHED=y")
    compiler = "r510928"
    if display_profile in (R6, R7):
        compiler = "r547379"
        required.difference_update(("CONFIG_CLANG_VERSION=180000", "CONFIG_LTO_NONE=y",
                                    "CONFIG_DEFAULT_CUBIC=y", 'CONFIG_DEFAULT_TCP_CONG="cubic"'))
        required.update(("CONFIG_CLANG_VERSION=200000", "CONFIG_LTO_CLANG=y",
                         "CONFIG_LTO_CLANG_THIN=y", "CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE=y",
                         "CONFIG_DEFAULT_BBR3=y", 'CONFIG_DEFAULT_TCP_CONG="bbr3"',
                         "CONFIG_TCP_CONG_CUBIC=y"))
    if profile in ("features-guard", R4):
        required.update(FEATURES.with_name("guard.fragment").read_text().splitlines())
    elif "CONFIG_BBG=y" in config.splitlines():
        raise ValueError("unexpected Baseband Guard in non-guard profile")
    if profile not in ROOT_PROFILES and "CONFIG_KSU=y" in config.splitlines():
        raise ValueError("unexpected KernelSU in non-ksun profile")
    if userns and "# CONFIG_USER_NS is not set" in config.splitlines():
        raise ValueError("conflicting disabled CONFIG_USER_NS in USER_NS profile")
    missing = required - set(config.splitlines())
    if missing:
        raise ValueError("missing effective config: " + ", ".join(sorted(missing)))
    if profile != "baseline" and not release.endswith(b"-Liki4Kernel-4k"):
        raise ValueError("missing Liki4Kernel branding or 4K release suffix")
    if not re.search(rf'^CONFIG_CC_VERSION_TEXT="[^"\n]*\b{compiler}\b', config, re.M):
        raise ValueError(f"expected clang {compiler}")
    pem = Path(__file__).with_name("gki-module-signer.pem").read_text()
    blocks = re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", pem, re.S)
    ders = [ssl.PEM_cert_to_DER_cert(block) for block in blocks]
    if (tuple(hashlib.sha256(der).hexdigest() for der in ders) != CERTS or
            any(der not in binary for der in ders)):
        raise ValueError("stock GKI public module certificate missing or changed")
    lines = symvers.read_bytes().splitlines()
    if userns:
        remaining = list(lines)
        for row in USERNS_EXPORTS:
            if remaining.count(row) != 1:
                raise ValueError("pinned USER_NS export rows missing or duplicated")
            remaining.remove(row)
        lines = remaining
    fingerprint = hashlib.sha256(b"\n".join(sorted(lines)) + b"\n").hexdigest()
    if fingerprint != SYMVERS:
        raise ValueError(f"export table differs from build 16683816 ({fingerprint})")
    if profile in (R3, R4) and b'v3.4.2\0' not in binary:
        if display_profile in (R5, R6, R7):
            raise ValueError(f'missing KSUN v3.4.2 release tag in {display_profile} Image')
        if profile == R4:
            raise ValueError('missing KSUN v3.4.2 release tag in r4 Image')
        raise ValueError('missing KSUN v3.4.2 release tag in r3 Image')
    if config_out is not None:
        config_out.write_text(config)
    if userns:
        print(f"{display_profile}: arm64 4K, config, both GKI public certificates and {len(lines)} stock export rows match + 6 pinned USER_NS exports")
    else:
        print(f"{profile}: arm64 4K, config, both GKI public certificates and {len(lines)} export rows match")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("symvers", type=Path)
    parser.add_argument("--profile", choices=("baseline", "features", "features-guard", "features-bbr3") + ROOT_PROFILES + (R4_USERNS, R5, R6, R7), default="baseline")
    parser.add_argument("--config-out", type=Path)
    args = parser.parse_args()
    try:
        verify(args.image, args.symvers, args.profile, args.config_out)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{args.profile} verification failed: {exc}\n")
