#!/usr/bin/env python3
"""Reject mislabeled 33808 kernels before creating an AK3 artifact."""
import argparse
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('image', type=Path)
parser.add_argument('dispatch_cmd', type=Path, nargs='?')
args = parser.parse_args()
if b'v3.5.0\0' not in args.image.read_bytes():
    parser.error(f'{args.image}: missing KSUN v3.5.0 release tag')
if args.dispatch_cmd:
    flags = args.dispatch_cmd.read_text().split()
    if '-DKSU_VERSION=33808' not in flags or r'-DKSU_VERSION_TAG=\"v3.5.0\"' not in flags:
        parser.error(f'{args.dispatch_cmd}: expected KSUN 33808 / v3.5.0 compiler flags')
