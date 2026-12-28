"""Verify an experimental OP13 OOS 17 Image against Google build 16683816 (.300 / .202)."""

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
ROOT_PROFILES = ("ksun-susfs", "ksun-susfs-cake")
CAKE = "CONFIG_NET_SCH_CAKE"
CAKE_REQUIRED = {
    CAKE + "=y",
    "CONFIG_DEFAULT_CUBIC=y",
    'CONFIG_DEFAULT_TCP_CONG="cubic"',
    "# CONFIG_NET_SCH_DEFAULT is not set",
    "CONFIG_TCP_CONG_BBR=y",
    "CONFIG_UNICODE=y",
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
    if profile == "ksun-susfs-cake":
        required.update(CAKE_REQUIRED)
        if re.search(r"^CONFIG_NET_SCH_DEFAULT=[ym]$", config, re.M):
            raise ValueError("default qdisc override enabled in CAKE profile")
    if profile in ("baseline",) + ROOT_PROFILES:
        active = {k for k, v in re.findall(r"^(CONFIG_\w+)=([ym])$", config, re.M)}
        forbidden = set(BASELINE_DISABLED)
        if profile == "ksun-susfs-cake":
            feature_keys = {
                match.group(1)
                for line in FEATURES.read_text().splitlines()
                if (match := re.match(r"^(CONFIG_\w+)=[ym]$", line))
            }
            forbidden.update(feature_keys - PRESERVED_STOCK_FEATURES)
            forbidden.discard(CAKE)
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
    blocks = re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", pem, re.S)
    ders = [ssl.PEM_cert_to_DER_cert(block) for block in blocks]
    if (tuple(hashlib.sha256(der).hexdigest() for der in ders) != CERTS or
            any(der not in binary for der in ders)):
        raise ValueError("stock GKI public module certificate missing or changed")
    lines = symvers.read_bytes().splitlines()
    fingerprint = hashlib.sha256(b"\n".join(sorted(lines)) + b"\n").hexdigest()
    if fingerprint != SYMVERS:
        raise ValueError(f"export table differs from build 16683816 ({fingerprint})")
    if config_out is not None:
        config_out.write_text(config)
    print(f"{profile}: arm64 4K, config, {len(ders)} stock GKI public certificates and {len(lines)} export rows match")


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
