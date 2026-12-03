"""Check one known split-BTF reference in the *unchanged* .202 libarc4 module."""

import argparse
import hashlib
import re
import struct
import subprocess
from pathlib import Path


HEADER = struct.Struct("<HBB5I")
ARC4 = "a42ec877940adac5065136eb9b121b426cff9f3ad103d790b62c4b20010136f3"


def sections(blob):
    magic, ver, flags, size, toff, tsize, soff, ssize = HEADER.unpack_from(blob)
    if ((magic, ver, flags, size, toff, soff) != (0xEB9F, 1, 0, HEADER.size, 0, tsize)
            or size + soff + ssize > len(blob)):
        raise ValueError("unsupported BTF section layout")
    return blob[size:size + tsize], blob[size + soff:size + soff + ssize]


def records(types):
    # Payload sizes per BTF kind from r37 include/uapi/linux/btf.h.
    fixed = {1: 4, 3: 12, 14: 4, 17: 4}
    per_item = {4: 12, 5: 12, 6: 8, 13: 8, 15: 12, 19: 12}
    result = []
    pos = 0
    while pos < len(types):
        name, info, value = struct.unpack_from("<III", types, pos)
        kind, vlen = (info >> 24) & 31, info & 0xFFFF
        if not 1 <= kind <= 19:
            raise ValueError(f"unknown BTF kind {kind}")
        result.append((kind, name, value))
        pos += 12 + fixed.get(kind, 0) + vlen * per_item.get(kind, 0)
    if pos != len(types):
        raise ValueError("truncated BTF payload")
    return result


def check(image, module):
    elf = module.read_bytes()
    if hashlib.sha256(elf).hexdigest() != ARC4:
        raise ValueError("not the pinned stock .202 libarc4.ko")
    listing = subprocess.check_output(["readelf", "-SW", module], text=True)
    match = re.search(r"\]\s+\.BTF\s+PROGBITS\s+\w+\s+(\w+)\s+(\w+)", listing)
    if not match:
        raise ValueError("missing module .BTF section")
    off, length = (int(s, 16) for s in match.groups())
    types, strings = sections(elf[off:off + length])
    split = records(types)

    binary = image.read_bytes()
    prefix = struct.pack("<HBBII", 0xEB9F, 1, 0, HEADER.size, 0)
    if binary.count(prefix) != 1:
        raise ValueError("expected one embedded base BTF in this .202 Image")
    base_types, base_strings = sections(binary[binary.index(prefix):])
    base = records(base_types)
    combined = base_strings + strings

    def name(offset):
        return combined[offset:combined.index(b"\0", offset)].decode("ascii")

    # The stock module's first local type is a pointer to its second,
    # `struct arc4_ctx`. Both the type ID and the name offset use the base.
    target = split[0][2]
    resolved_kind, resolved_off, _ = (base + split)[target - 1]
    struct_name = name(split[1][1])
    print(f"base types={len(base)}; module struct name={struct_name!r}; "
          f"pointer target={target}, kind={resolved_kind}, name={name(resolved_off)!r}")
    if (target != len(base) + 2 or resolved_kind != 4 or struct_name != "arc4_ctx"):
        raise ValueError("libarc4 split BTF does not resolve to its own struct arc4_ctx")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("libarc4", type=Path)
    args = parser.parse_args()
    try:
        check(args.image, args.libarc4)
    except (IndexError, OSError, ValueError, struct.error, subprocess.CalledProcessError) as e:
        parser.exit(1, f"module BTF check failed: {e}\n")
