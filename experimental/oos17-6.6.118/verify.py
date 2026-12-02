"""Verify a non-flashable OP13 17.0.0.102 baseline against Google build 15863337."""

import argparse
import gzip
import hashlib
import re
import ssl
from pathlib import Path


CERT = "35378257571909317a22f1a71edd672034b86e877874699cea1d317205353d6e"
# All 9,450 official Module.symvers rows, including provider, GPL and namespace.
# Sorting tolerates link order differences but not additions, omissions or edits.
SYMVERS = "f52ef636c4986508550735a5e29b872268179d0623ec0a687ca9a0038a38a2bf"
REQUIRED = (
    "CONFIG_ARM64_4K_PAGES=y",
    "CONFIG_CFI_CLANG=y",
    "CONFIG_CLANG_VERSION=180000",
    "CONFIG_LTO_NONE=y",
    "CONFIG_MODVERSIONS=y",
    "CONFIG_MODULE_SIG=y",
    "CONFIG_MODULE_SIG_PROTECT=y",
    "CONFIG_SYSTEM_TRUSTED_KEYRING=y",
    "CONFIG_TRIM_UNUSED_KSYMS=y",
)


def verify(image, symvers):
    binary = image.read_bytes()
    releases = set(re.findall(rb"Linux version ([0-9][^\s\x00]{1,127}) \(", binary))
    if (binary[56:60] != b"ARMd" or len(releases) != 1 or
            not re.fullmatch(rb"6\.6\.118-android15-8(?:[-+][^\s]*)?", releases.pop())):
        raise ValueError("not a 6.6.118-android15-8 arm64 Image")
    tail = binary.partition(b"IKCFG_ST\x1f\x8b")[2]
    if not tail or b"IKCFG_ED" not in tail:
        raise ValueError("missing embedded kernel config")
    config = gzip.decompress(b"\x1f\x8b" + tail.split(b"IKCFG_ED", 1)[0]).decode()
    missing = set(REQUIRED) - set(config.splitlines())
    if missing:
        raise ValueError("missing effective config: " + ", ".join(sorted(missing)))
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
    print(f"arm64 4K, config, stock GKI public certificate and {len(lines)} export rows match")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("symvers", type=Path)
    args = parser.parse_args()
    try:
        verify(args.image, args.symvers)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"baseline verification failed: {exc}\n")
