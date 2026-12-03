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
    ("libxtables-1.8.11-r1", "e84f0d6b69d4318f297056d00ccbe433e6c7d163fe6767405e373248c42e3e88",
     ("usr/lib/libxtables.so.12.7.0",)),
    ("libip4tc-1.8.11-r1", "6418c50ff5287f6aca02ba7d8baab7cfe729a898793c9a8856cf8975b3f759c2",
     ("usr/lib/libip4tc.so.2.0.0",)),
    ("libip6tc-1.8.11-r1", "48ec17436d0e6fd754c8eb50862b5604e86e80ac7d19d7c7a48f9f622f305306",
     ("usr/lib/libip6tc.so.2.0.0",)),
)
IPSET_PACKAGES = (
    ("ipset-7.24-r0", "e96ef423dd7f5def2c3eafa17cdac9e844577a4dd4b0ea5bc88f1f761c126b43",
     ("usr/sbin/ipset", "usr/lib/libipset.so.13.4.0")),
    ("libmnl-1.0.5-r2", "213a7e87553bed3d9159b2e74d2627885c259883e61714b357949ca806eb1f8d",
     ("usr/lib/libmnl.so.0.2.0",)),
)


def main():
    work = Path(sys.argv[1])
    feature = sys.argv[2]
    extensions = {"ttl-hl": ("libipt_TTL.so", "libip6t_HL.so"), "ipset": ("libxt_set.so", "libxt_standard.so")}
    plugins = tuple("usr/lib/xtables/" + name for name in ("libxt_udp.so",) + extensions[feature])
    packages = PACKAGES + (("iptables-1.8.11-r1",
                            "0a10fe634e3525082a1219487cd044d987ac4a55ed5aa551bf758e81223e1cfb", plugins),)
    if feature == "ipset":
        packages += IPSET_PACKAGES
    for directory in ("dev", "proc", "tmp", "run", "bin", "lib", "usr", "usr/sbin", "usr/lib", "usr/lib/xtables"):
        print(f"dir /{directory} 0755 0 0")
    print("nod /dev/console 0600 0 0 c 5 1")
    print("nod /dev/null 0666 0 0 c 1 3")
    print(f"file /init {work}/init 0755 0 0")
    for name, digest, members in packages:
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
    if feature == "ipset":
        print("slink /usr/lib/libipset.so.13 libipset.so.13.4.0 0777 0 0")
        print("slink /usr/lib/libmnl.so.0 libmnl.so.0.2.0 0777 0 0")


if __name__ == "__main__":
    main()
