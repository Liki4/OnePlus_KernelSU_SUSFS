"""Compare a .202 boot partition readback with the checksum-verified r3 AK3."""

import argparse
from pathlib import Path
import struct
import zipfile


PARTITION_SIZE = 100663296
PAGE = 4096
META = "OP13-6.6.118_A17_202.txt"


def verify(package, readback):
    with zipfile.ZipFile(package) as z, Path(readback).open("rb") as boot:
        if b"profile=ksun-susfs-r3-rc1" not in z.read(META).splitlines():
            raise ValueError("not the .202 r3-rc1 reference ZIP")
        if boot.seek(0, 2) != PARTITION_SIZE:
            raise ValueError("not a complete .202 boot partition readback")
        boot.seek(0)
        header = boot.read(PAGE)
        size, ramdisk = struct.unpack_from("<II", header, 8)
        if (header[:8] != b"ANDROID!" or struct.unpack_from("<I", header, 40)[0] != 4
                or struct.unpack_from("<I", header, 20)[0] != 1584 or ramdisk != 0
                or not 0 < size <= PARTITION_SIZE - PAGE or size != z.getinfo("Image").file_size):
            raise ValueError("unexpected boot header or kernel length")
        if boot.read(size) != z.read("Image"):
            raise ValueError("kernel bytes differ from the verified r3 ZIP")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", help="r3-rc1 AK3 ZIP, already checked against SHA256SUMS")
    parser.add_argument("readback", help="complete recorded-slot boot partition readback")
    args = parser.parse_args()
    try:
        verify(args.package, args.readback)
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"Readback failed: {exc}. Do not reboot into this install.\n")
    print("Verified .202 r3-rc1 kernel payload.")
