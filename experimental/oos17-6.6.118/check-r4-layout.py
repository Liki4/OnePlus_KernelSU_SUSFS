"""Compare selected compiled arm64 layouts, not vendor split-BTF type IDs."""
import argparse
import struct
from pathlib import Path


STRUCTS = ("task_struct", "signal_struct", "cred", "mm_struct", "nsproxy", "pid",
           "pid_namespace", "user_namespace", "ucounts", "user_struct", "net",
           "net_device", "super_block", "file", "cgroup", "sched_entity")
HEADER = struct.Struct("<HBB5I")
MAGIC = struct.pack("<HBBII", 0xeb9f, 1, 0, HEADER.size, 0)


def layouts(path, names=STRUCTS, nested=()):
    image = path.read_bytes()
    if image.count(MAGIC) != 1:
        raise ValueError(f"{path}: expected a single base BTF header")
    start = image.index(MAGIC)
    _, _, _, hlen, toff, tlen, soff, slen = HEADER.unpack_from(image, start)
    base = start + hlen
    if toff or soff != tlen or base + soff + slen > len(image):
        raise ValueError("unexpected base BTF section bounds")
    strings = image[base + soff:base + soff + slen]
    types = memoryview(image)[base:base + tlen]
    records = [None]
    at = 0
    while at < len(types):
        name, info, value = struct.unpack_from("<III", types, at)
        kind, count = (info >> 24) & 31, info & 65535
        if not 1 <= kind <= 19:
            raise ValueError(f"unknown BTF kind {kind}")
        payload = at + 12
        records.append((name, kind, value, count, info >> 31, payload))
        fixed = {1: 4, 3: 12, 14: 4, 17: 4}
        per = {4: 12, 5: 12, 6: 8, 13: 8, 15: 12, 19: 12}
        at = payload + fixed.get(kind, 0) + count * per.get(kind, 0)
    if at != len(types):
        raise ValueError("truncated BTF type table")

    def text(off):
        return strings[off:strings.index(b"\0", off)].decode()

    def bits(tid):
        _, kind, val, _, _, data = records[tid]
        if kind == 2:
            return 64
        if kind in (1, 4, 5, 6, 16, 19):
            return val * 8
        if kind in (8, 9, 10, 11, 18):
            return bits(val)
        if kind == 3:
            elem, _, nr = struct.unpack_from("<III", types, data)
            return nr * bits(elem)
        raise ValueError(f"unsupported member kind {kind}")

    def members(rec, stem=0, prefix=""):
        _, _, _, count, flag, data = rec
        result = {}
        for i in range(count):
            name, tid, loc = struct.unpack_from("<III", types, data + 12*i)
            width = loc >> 24 if flag else 0
            offset = stem + ((loc & 0xffffff) if flag else loc)
            if name:
                key = prefix + text(name)
                result[key] = (offset, width or bits(tid))
                if key in nested and records[tid][1] in (4, 5):
                    result.update(members(records[tid], offset, key + "."))
            elif records[tid][1] in (4, 5):
                result.update(members(records[tid], offset, prefix))
        return result

    out = {}
    for rec in records[1:]:
        if rec[1] in (4, 5) and text(rec[0]) in names:
            name = text(rec[0])
            layout = rec[2], members(rec)
            if name in out and out[name] != layout:
                raise ValueError(f"ambiguous definition: {name}")
            out[name] = layout
    if set(out) != set(names):
        raise ValueError(f"missing compiled types: {set(names)-set(out)}")
    return out


def check(before, after):
    old, new = layouts(before), layouts(after)
    for name in STRUCTS:
        size, fields = old[name]
        actual, got = new[name]
        moved = [k for k, v in fields.items() if got.get(k) != v]
        if size != actual or moved:
            raise ValueError(f"{name}: bytes {size}->{actual}; changed existing fields {moved}")
        print(f"{name}: {size} bytes, {len(fields)} prior field offsets/widths match")
    f = new["task_struct"][1]
    for field, slot, width in (("sysvsem", 6, 64), ("sysvshm", 7, 128)):
        offset = old["task_struct"][1][f"android_kabi_reserved{slot}"][0]
        if f.get(field) != (offset, width):
            raise ValueError(f"{field}: not in the selected ABI reserve")
    print("SYSVIPC task fields occupy the old slots 6 and 7-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tagfix1", type=Path)
    parser.add_argument("r4", type=Path)
    args = parser.parse_args()
    try:
        check(args.tagfix1, args.r4)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"layout check failed: {exc}\n")
