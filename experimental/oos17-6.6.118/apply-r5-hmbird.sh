#!/usr/bin/env bash
# Isolated #11 candidate only. Does not select a build profile or edit config.
# --check SOURCE | --create SOURCE NEW_PRIVATE_TREE | --apply PRIVATE_TREE
# Configure/build in a separate O= directory with r5-hmbird.fragment.
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
patchfile=$here/r5-hmbird-ogki.patch
digest=51750b47c0c5a7a6978b1a02bf971a2b72b80c3904dc299505ad2b16950d9fe9
printf '%s  %s\n' "$digest" "$patchfile" | sha256sum --check --status

python3 - "$patchfile" "$@" <<'PY'
import hashlib, os, re, subprocess, sys
from pathlib import Path

patch = Path(sys.argv[1])
args = sys.argv[2:]
if len(args) not in (2,3) or args[0] not in ('--create','--apply','--check') or (args[0]=='--create') != (len(args)==3):
    sys.exit('usage: --check SOURCE | --create SOURCE NEW_PRIVATE_TREE | --apply PRIVATE_TREE')
mode, arg = args[:2]
root = Path(arg).resolve(strict=True)
text = patch.read_text()
items = re.findall(r'^diff --git a/(\S+) b/\1\n(?:new file mode 100644\n)?index ([0-9a-f]{40})\.\.([0-9a-f]{40})$', text, re.M)
if len(items)!=29: sys.exit('unexpected patch manifest')
baseline = Path('/tmp/liki4-r4-build/src').resolve()

def verify(post=False, private=False):
    for rel, old, new in items:
        p = root / rel
        if p.parent.resolve() != p.parent:
            sys.exit(f'refusing symlinked parent: {p}')
        if not post and old == '0'*40:
            if os.path.lexists(p): sys.exit(f'expected absent: {p}')
            continue
        if not p.is_file() or (private and (p.is_symlink() or p.stat().st_nlink != 1)):
            sys.exit(f'missing or not private: {p}')
        data = p.read_bytes()
        oid = hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        if oid != (new if post else old): sys.exit(f'unsupported file content: {p}')

def dry_or_apply(dry):
    subprocess.run(['patch','--batch','--forward','--fuzz=0','--no-backup-if-mismatch',
                    '-p1','-i',patch]+(['--dry-run'] if dry else []),cwd=root,check=True)

verify()
if mode=='--check':
    print('All expected preimages verified.')
    sys.exit(0)
if mode=='--create':
    target = Path(args[2]).absolute()
    if (target.parent.resolve(strict=True)!=target.parent or target.is_relative_to(root)
            or target.is_relative_to(baseline) or os.path.lexists(target)):
        sys.exit('destination must be new, outside source, with a real parent')
    target.mkdir(mode=0o700)
    # No hardlink or symlink farm. Needs space for a copy on non-CoW filesystems.
    subprocess.run(['cp','-a','--reflink=auto','--',str(root)+'/.',target],check=True)
    root = target.resolve()
elif root.is_relative_to(baseline) or baseline.is_relative_to(root):
    sys.exit('refusing to alter the r4 baseline')
verify(private=True)
dry_or_apply(True)
dry_or_apply(False)
verify(post=True,private=True)
print(f'Applied and verified all 29 postimages in {root}. No config changed.')
PY
