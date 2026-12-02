#!/usr/bin/env python3
"""Resolve a published KernelSU-Next stable release and its official APK digests."""

import json
import re
import subprocess
import sys
import urllib.parse

REPO = 'KernelSU-Next/KernelSU-Next'


def api(path):
    return json.loads(subprocess.check_output(['gh','api',f'repos/{REPO}/{path}']))


def resolve(selector='release'):
    pattern = r'v[0-9]+\.[0-9]+\.[0-9]+'
    if selector != 'release' and not re.fullmatch(pattern, selector):
        raise ValueError('KSUN requires a published stable release tag')
    obj = api('releases/latest' if selector == 'release' else 'releases/tags/'+selector)
    tag = obj['tag_name']
    if obj['draft'] or obj['prerelease'] or not obj.get('published_at') or not re.fullmatch(pattern, tag) or selector not in ('release', tag):
        raise ValueError('not the requested stable release')
    sha = api('commits/'+urllib.parse.quote('refs/tags/'+tag, safe=''))['sha']
    if not re.fullmatch('[0-9a-f]{40}', sha):
        raise ValueError('invalid release commit')
    out = {}
    codes = set()
    for a in obj['assets']:
        m = re.fullmatch('KernelSU_Next_'+re.escape(tag)+r'(-spoofed)?_([0-9]+)-release\.apk', a['name'])
        if not m:
            continue
        key = 'ksun_spoofed.apk' if m[1] else 'ksun.apk'
        if key in out or not re.fullmatch(r'sha256:[0-9a-f]{64}', a.get('digest') or ''):
            raise ValueError('missing or ambiguous official APK digest')
        out[key] = {'name': a['name'], 'sha256': a['digest'][7:]}
        codes.add(m[2])
    if set(out) != {'ksun.apk','ksun_spoofed.apk'} or len(codes) != 1:
        raise ValueError('missing or inconsistent stable manager APKs')
    return {'tag': tag, 'sha': sha, 'code': codes.pop(), 'assets': out}


def main(argv):
    selector = argv[1] if len(argv) > 1 else 'release'
    print(json.dumps(resolve(selector), separators=(',', ':')))


if __name__ == '__main__':
    main(sys.argv)
