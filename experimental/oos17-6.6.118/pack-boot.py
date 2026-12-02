#!/usr/bin/env python3
"""Replace the kernel in a v4 Android boot image without retaining stale AVB data."""

import os
import struct
import sys
import tempfile
from pathlib import Path

BOOT_MAGIC = b"ANDROID!"
PAGE_SIZE = 4096
HEADER_V4_SIZE = 1584
HEADER = struct.Struct("<8s9I1536sI")


def fail(message):
    raise ValueError(message)


def parse_header(data):
    if len(data) < HEADER_V4_SIZE:
        fail("boot image is smaller than the v4 header")
    fields = HEADER.unpack(data[:HEADER.size])
    magic, kernel_size, ramdisk_size, os_version, header_size = fields[:5]
    reserved = fields[5:9]
    header_version, cmdline, signature_size = fields[9], fields[10], fields[11]
    if magic != BOOT_MAGIC:
        fail("not an Android boot image")
    if header_version != 4 or header_size != HEADER_V4_SIZE:
        fail("only boot header v4 with header_size 1584 is supported")
    if ramdisk_size:
        fail("ramdisk-bearing boot images are not supported; use a kernel-only .202 boot image")
    if len(data) < PAGE_SIZE or len(data) % PAGE_SIZE:
        fail("boot image size must be positive and page-aligned")
    return {
        "kernel_size": kernel_size,
        "os_version": os_version,
        "reserved": reserved,
        "cmdline": cmdline,
    }


def pack_boot(stock_path, image_path, out_path):
    stock = stock_path.read_bytes()
    header = parse_header(stock)
    image = image_path.read_bytes()
    if not image:
        fail("replacement Image is empty")
    if PAGE_SIZE + len(image) > len(stock):
        fail("replacement Image does not fit in the stock boot partition")

    out = bytearray(len(stock))
    cmdline = header["cmdline"]
    new_header = HEADER.pack(
        BOOT_MAGIC,
        len(image),
        0,
        header["os_version"],
        HEADER_V4_SIZE,
        *header["reserved"],
        4,
        cmdline,
        0,
    )
    out[:len(new_header)] = new_header
    out[PAGE_SIZE:PAGE_SIZE + len(image)] = image

    payload_end = PAGE_SIZE + len(image)
    outside = bytes(out[:PAGE_SIZE]) + bytes(out[payload_end:])
    if b"AVB0" in outside or b"AVBf" in outside:
        fail("internal error: stale AVB record remains outside the replacement Image")
    if len(out) != len(stock) or out[PAGE_SIZE:payload_end] != image:
        fail("internal error: output size or kernel payload mismatch")

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=out_path.name + ".", dir=str(out_path.parent))
    try:
        with os.fdopen(fd, "wb") as tmp:
            tmp.write(out)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp_name, out_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except FileNotFoundError:
            pass
        raise

    readback = out_path.read_bytes()
    check = parse_header(readback)
    if check["kernel_size"] != len(image):
        fail("read-back kernel_size mismatch")
    if readback[PAGE_SIZE:PAGE_SIZE + len(image)] != image:
        fail("read-back kernel payload mismatch")
    outside = readback[:PAGE_SIZE] + readback[PAGE_SIZE + len(image):]
    if b"AVB0" in outside or b"AVBf" in outside:
        fail("read-back stale AVB record found")
    print(f"wrote {out_path} ({len(readback)} bytes, kernel {len(image)} bytes, AVB records stripped)")


def main(argv):
    if len(argv) != 4:
        print(f"Usage: python3 {argv[0]} <stock-boot.img> <Image> <out-boot.img>", file=sys.stderr)
        return 2
    try:
        pack_boot(Path(argv[1]), Path(argv[2]), Path(argv[3]))
    except (OSError, ValueError, struct.error) as exc:
        print(f"pack-boot failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
