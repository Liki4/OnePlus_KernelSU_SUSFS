"""Verify an experimental OP13 OOS 17 Image against Google build 15863337."""

import argparse
import gzip
import hashlib
import re
import ssl
from pathlib import Path


CERT = "35378257571909317a22f1a71edd672034b86e877874699cea1d317205353d6e"
FEATURES = Path(__file__).with_name("features.fragment")
KSUN_SUSFS = Path(__file__).with_name("ksun-susfs.fragment")
R2 = "ksun-susfs-r2-rc1"
TTL_HL = "ksun-susfs-r2-ttl-hl"
IPSET = "ksun-susfs-r2-ipset"
NAT6 = "ksun-susfs-r2-nat6"
R3 = "ksun-susfs-r3-rc1"
R2_PROFILES = (R2, TTL_HL, IPSET, NAT6, R3)
NAT6_KEYS = {"CONFIG_IP6_NF_NAT", "CONFIG_IP6_NF_TARGET_MASQUERADE"}
TTL_HL_KEYS = {
    "CONFIG_IP_NF_TARGET_TTL",
    "CONFIG_IP6_NF_TARGET_HL",
    "CONFIG_NETFILTER_XT_TARGET_HL",
}
PIE_PROFILES = ("ksun-susfs-pie", "ksun-susfs-fq-pie") + R2_PROFILES
TMPFS_PROFILE = "ksun-susfs-tmpfs"
TMPFS_KEYS = {"CONFIG_TMPFS_XATTR", "CONFIG_TMPFS_POSIX_ACL"}
ROOT_PROFILES = ("ksun-susfs", TMPFS_PROFILE) + PIE_PROFILES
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
# All 9,450 official Module.symvers rows, including provider, GPL and namespace.
# Sorting tolerates link order differences but not additions, omissions or edits.
SYMVERS = "f52ef636c4986508550735a5e29b872268179d0623ec0a687ca9a0038a38a2bf"
REQUIRED = (
    "CONFIG_ARM64_4K_PAGES=y",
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
    if profile in R2_PROFILES:
        required.add("CONFIG_NET_SCH_CAKE=y")
    if profile in (TTL_HL, R3):
        required.update(key + "=y" for key in TTL_HL_KEYS)
    if profile in (NAT6, R3):
        required.update(key + "=y" for key in NAT6_KEYS)
        required.update(("CONFIG_NF_NAT=y", "CONFIG_NETFILTER_XT_NAT=y", "CONFIG_NETFILTER_XT_TARGET_MASQUERADE=y"))
        if profile == R3:
            required.add("# CONFIG_NET_EMATCH_IPSET is not set")
    if profile in (IPSET, R3):
        ipset_options = set(FEATURES.with_name("ipset.fragment").read_text().splitlines())
        required.update(ipset_options)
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
        if profile == R3:
            forbidden.add("CONFIG_NET_EMATCH_IPSET")
        if profile in (NAT6, R3):
            forbidden.add("CONFIG_IP6_NF_TARGET_NPT")
        if profile in PIE_PROFILES:
            forbidden.discard(PIE)
        if profile in ("ksun-susfs-fq-pie",) + R2_PROFILES:
            forbidden.discard(FQ_PIE)
        if profile in (TMPFS_PROFILE,) + R2_PROFILES:
            forbidden.difference_update(TMPFS_KEYS)
        if profile in R2_PROFILES:
            forbidden.discard("CONFIG_NET_SCH_CAKE")
        if profile in (TTL_HL, R3):
            forbidden.difference_update(TTL_HL_KEYS)
        if profile in (IPSET, R3):
            forbidden.difference_update(line.partition("=")[0] for line in ipset_options)
        if profile in (NAT6, R3):
            forbidden.difference_update(NAT6_KEYS)
        if active.intersection(forbidden):
            raise ValueError("feature options enabled in stock-like profile")
    if profile == "features-bbr3":
        required.update(FEATURES.with_name("bbr3.fragment").read_text().splitlines())
    elif re.search(r"^CONFIG_TCP_CONG_BBR3=[ym]$", config, re.M):
        raise ValueError("unexpected BBRv3 in the stock-networking profile")
    if profile == "features-guard":
        required.update(FEATURES.with_name("guard.fragment").read_text().splitlines())
    elif "CONFIG_BBG=y" in config.splitlines():
        raise ValueError("unexpected Baseband Guard in non-guard profile")
    if profile not in ROOT_PROFILES and "CONFIG_KSU=y" in config.splitlines():
        raise ValueError("unexpected KernelSU in non-ksun profile")
    missing = required - set(config.splitlines())
    if missing:
        raise ValueError("missing effective config: " + ", ".join(sorted(missing)))
    if profile != "baseline" and not release.endswith(b"-Liki4Kernel-4k"):
        raise ValueError("missing Liki4Kernel branding or 4K release suffix")
    if not re.search(r'^CONFIG_CC_VERSION_TEXT="[^"\n]*r510928\b', config, re.M):
        raise ValueError("expected clang r510928")
    pem = Path(__file__).with_name("gki-module-signer.pem").read_text()
    der = ssl.PEM_cert_to_DER_cert(pem)
    if hashlib.sha256(der).hexdigest() != CERT or der not in binary:
        raise ValueError("stock GKI public module certificate missing or changed")
    lines = symvers.read_bytes().splitlines()
    fingerprint = hashlib.sha256(b"\n".join(sorted(lines)) + b"\n").hexdigest()
    if fingerprint != SYMVERS:
        raise ValueError(f"export table differs from build 15863337 ({fingerprint})")
    if config_out is not None:
        config_out.write_text(config)
    print(f"{profile}: arm64 4K, config, stock GKI public certificate and {len(lines)} export rows match")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("symvers", type=Path)
    parser.add_argument("--profile", choices=("baseline", "features", "features-guard", "features-bbr3") + ROOT_PROFILES, default="baseline")
    parser.add_argument("--config-out", type=Path)
    args = parser.parse_args()
    try:
        verify(args.image, args.symvers, args.profile, args.config_out)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{args.profile} verification failed: {exc}\n")
