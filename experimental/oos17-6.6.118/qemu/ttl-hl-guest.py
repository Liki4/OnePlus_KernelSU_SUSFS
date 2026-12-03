"""Write a gen_init_cpio list for the legacy xtables test guest (not for Android)."""

import hashlib
import io
import sys
import tarfile
import urllib.request
from pathlib import Path


BASE = "https://dl-cdn.alpinelinux.org/alpine/v3.22/main/aarch64"
# Only these regular files from the pinned archives enter the initramfs.
PACKAGES = (
    ("musl-1.2.5-r13", "d616c430bcbe0bf452b7f6ea2669f2cad14e85644a7599f4f495115d021742ef",
     ("lib/ld-musl-aarch64.so.1",)),
    ("busybox-1.37.0-r21", "895c2730bdc4197fb3d1da33b8727bb03e9a9df898f73af72e249595930b6cd3",
     ("bin/busybox",)),
    ("iptables-legacy-1.8.11-r1", "8beced6a354697e50014e2cebe0dcea3dc65d2dbbb708006a149999b3b029919",
     ("usr/sbin/xtables-legacy-multi",)),
    ("iptables-1.8.11-r1", "0a10fe634e3525082a1219487cd044d987ac4a55ed5aa551bf758e81223e1cfb",
     ("usr/lib/xtables/libipt_TTL.so", "usr/lib/xtables/libip6t_HL.so", "usr/lib/xtables/libxt_udp.so")),
    ("libxtables-1.8.11-r1", "e84f0d6b69d4318f297056d00ccbe433e6c7d163fe6767405e373248c42e3e88",
     ("usr/lib/libxtables.so.12.7.0",)),
    ("libip4tc-1.8.11-r1", "6418c50ff5287f6aca02ba7d8baab7cfe729a898793c9a8856cf8975b3f759c2",
     ("usr/lib/libip4tc.so.2.0.0",)),
    ("libip6tc-1.8.11-r1", "48ec17436d0e6fd754c8eb50862b5604e86e80ac7d19d7c7a48f9f622f305306",
     ("usr/lib/libip6tc.so.2.0.0",)),
)


def main():
    work = Path(sys.argv[1])
    for directory in ("dev", "proc", "tmp", "run", "bin", "lib", "usr", "usr/sbin", "usr/lib", "usr/lib/xtables"):
        print(f"dir /{directory} 0755 0 0")
    print("nod /dev/console 0600 0 0 c 5 1")
    print("nod /dev/null 0666 0 0 c 1 3")
    print(f"file /init {work}/init 0755 0 0")
    for name, digest, members in PACKAGES:
        with urllib.request.urlopen(f"{BASE}/{name}.apk", timeout=45) as response:
            blob = response.read()
        if hashlib.sha256(blob).hexdigest() != digest:
            raise ValueError(f"APK checksum mismatch: {name}")
        with tarfile.open(fileobj=io.BytesIO(blob), ignore_zeros=True) as archive:
            for path in members:
                member = archive.getmember(path)
                if not member.isfile():
                    raise ValueError(f"expected a regular file: {path}")
                local = work / member.name.replace("/", "_")
                local.write_bytes(archive.extractfile(member).read())
                print(f"file /{path} {local} 0755 0 0")
    for directory, alias, target in (
        ("lib", "libc.musl-aarch64.so.1", "ld-musl-aarch64.so.1"),
        ("usr/sbin", "iptables-legacy", "xtables-legacy-multi"),
        ("usr/sbin", "ip6tables-legacy", "xtables-legacy-multi"),
        ("usr/lib", "libxtables.so.12", "libxtables.so.12.7.0"),
        ("usr/lib", "libip4tc.so.2", "libip4tc.so.2.0.0"),
        ("usr/lib", "libip6tc.so.2", "libip6tc.so.2.0.0"),
    ):
        print(f"slink /{directory}/{alias} {target} 0777 0 0")


if __name__ == "__main__":
    main()
