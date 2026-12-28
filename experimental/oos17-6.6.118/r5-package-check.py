"""Validate local R5 handoff metadata and independently read both install formats."""
import hashlib
import re
import shlex
import struct
import sys
import zipfile
from pathlib import Path

SAMPLES = ('kernel/sched/fair', 'mm/page_alloc', 'net/ipv4/tcp_input')
ADVISOR = '-regalloc-enable-advisor=release'
BOOT_HEADER = struct.Struct('<8s9I1536sI')
PARTITION_SIZE = 96 * 1024 * 1024


def compiler_metadata(out, config):
    cc = re.search(r'^CONFIG_CC_VERSION_TEXT="([^"\n]+)"$', config, re.M)
    if not cc or not re.search(r'\br510928\b', cc[1]) or 'clang version 18.0.0' not in cc[1]:
        raise ValueError('expected embedded clang 18.0.0 r510928')
    if not {'CONFIG_LTO_NONE=y', 'CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE=y'} <= set(config.splitlines()):
        raise ValueError('expected LTO_NONE and optimization for performance')
    rows = ['compiler=' + cc[1], 'CONFIG_LTO_NONE=y']
    for stem in SAMPLES:
        obj = Path(stem)
        rel = obj.with_name('.' + obj.name + '.o.cmd')
        data = (out / rel).read_bytes()
        prefix = f'savedcmd_{stem}.o := '
        commands = [s[len(prefix):] for s in data.decode().splitlines() if s.startswith(prefix)]
        if len(commands) != 1:
            raise ValueError(f'{rel}: expected a saved compile command')
        lexer = shlex.shlex(commands[0], posix=True, punctuation_chars=';&|')
        lexer.whitespace_split = True
        args = []
        for arg in lexer:
            if arg in (';', '&', '&&', '|', '||'):
                break
            args.append(arg)
        if (not args or Path(args[0]).name != 'clang' or '--target=aarch64-linux-gnu' not in args
                or '-c' not in args or ('-o', stem + '.o') not in zip(args, args[1:])):
            raise ValueError(f'{rel}: not a clang arm64 compile of {stem}.o')
        opt = {a for a in args if a.startswith('-O')}
        advisors = [a for a in args if a.startswith('-regalloc-enable-advisor')]
        if (opt != {'-O2'} or advisors != [ADVISOR] or ('-mllvm', ADVISOR) not in zip(args, args[1:])
                or any(a.startswith(('-flto', '@')) or 'oryon' in a.lower() for a in args)):
            raise ValueError(f'{rel}: expected -O2, release MLGO, no LTO or Oryon target')
        if any(a == '-mcpu' or a.startswith('-mcpu=') for a in args):
            raise ValueError(f'{rel}: expected stock arm64 target without an -mcpu override')
        rows += [f'{rel}: clang --target=aarch64-linux-gnu -O2 -mllvm {ADVISOR}; no -flto or Oryon',
                 f'{rel} sha256={hashlib.sha256(data).hexdigest()}']
    rows += ['mcpu=none (stock arm64 target)',
             'compiler_prebuilt_expected_pin=62dc563017359bca29c4a08f5f27d8ecae763462'
             ' (not independently rebuilt)']
    return '\n'.join(rows)


def metadata(out, stage):
    # Reject a stale vmlinux or kernel.release before handing out identity files.
    notes = (stage / 'kernel.notes').read_bytes()
    image = (stage / 'Image').read_bytes()
    if not notes or image.count(notes) != 1:
        raise ValueError('extracted vmlinux notes do not uniquely match the gated Image')
    release = (stage / 'kernel.release').read_bytes().strip()
    if release != b'6.6.118-android15-8-Liki4Kernel-4k' or b'Linux version ' + release + b' (' not in image:
        raise ValueError('kernel.release differs from expected gated Image banner')
    print(compiler_metadata(out, (stage / 'kernel.config').read_text()))


def readback(stock, image, ak3, boot):
    payload = image.read_bytes()
    with zipfile.ZipFile(ak3) as zf:
        if zf.namelist().count('Image') != 1 or zf.read('Image') != payload:
            raise ValueError('ZIP Image readback mismatch')
    if boot.stat().st_size != PARTITION_SIZE or stock.stat().st_size != PARTITION_SIZE:
        raise ValueError('expected 96 MiB .202 boot partition')
    with stock.open('rb') as src, boot.open('rb') as output:
        expected = list(BOOT_HEADER.unpack(src.read(BOOT_HEADER.size)))
        if expected[0] != b'ANDROID!' or expected[2] != 0 or expected[4] != 1584 or expected[9] != 4:
            raise ValueError('expected kernel-only v4 stock boot header')
        expected[1], expected[11] = len(payload), 0  # kernel_size, signature_size
        if output.read(BOOT_HEADER.size) != BOOT_HEADER.pack(*expected):
            raise ValueError('boot header readback mismatch')
        output.seek(4096)
        if not payload or output.read(len(payload)) != payload:
            raise ValueError('boot Image readback mismatch')


if __name__ == '__main__':
    try:
        if len(sys.argv) == 4 and sys.argv[1] == 'metadata':
            metadata(*map(Path, sys.argv[2:]))
        elif len(sys.argv) == 6 and sys.argv[1] == 'readback':
            readback(*map(Path, sys.argv[2:]))
        else:
            sys.exit('usage: r5-package-check.py metadata OUT STAGE | readback STOCK IMAGE ZIP BOOT')
    except (OSError, ValueError, zipfile.BadZipFile, struct.error) as exc:
        sys.exit(f'r5 package check failed: {exc}')
