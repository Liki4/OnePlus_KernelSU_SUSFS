"""Check selected compiled r4-on/r5 ABI layouts, including TCP's nested TX block."""
import argparse
import runpy
from pathlib import Path

r4 = runpy.run_path(str(Path(__file__).with_name("check-r4-layout.py")))
TYPES = r4["STRUCTS"] + ("rq", "sched_class", "sk_buff", "tcp_sock", "inet_connection_sock",
                         "rate_sample", "tcp_skb_cb", "tcp_congestion_ops",
                         "tcp_bbr_info", "tcp_cc_info")


def check(before, after):
    old, new = (r4["layouts"](p, TYPES, nested=("tx",)) for p in (before, after))
    for name, (size, fields) in old.items():
        new_size, current = new[name]
        changed = [k for k, v in fields.items() if current.get(k) != v]
        if size != new_size or changed:
            raise ValueError(f"{name}: bytes {size}->{new_size}, changed fields {changed}")
        print(f"{name}: {size} bytes, {len(fields)} existing field offsets/widths match")
    for k in ("tx.first_tx_mstamp", "tx.delivered_mstamp"):
        if new["tcp_skb_cb"][1][k][1] != 64:
            raise ValueError(f"{k}: expected 64 bits")
    print("OP13-R5-LAYOUT-PASSED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("r4_on", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    try:
        check(args.r4_on, args.candidate)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f"R5 layout verification failed: {exc}\n")
