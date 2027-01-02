"""Offline tests for the OOS 17 AK3 release pipeline pieces.

No network, no large binaries: the gh CLI is stubbed with deterministic
small fixture content so the real publication script logic runs end to end.
"""
import hashlib
import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
T = REPO / 'experimental' / 'oos17-6.6.118'
RELEASE_SCRIPT = REPO / 'scripts' / 'release-oos17-ak3.sh'
BUILD_SCRIPT = T / 'build-release-ak3.sh'

NEW_NAME = 'Liki4Kernel_OP13_A17_300_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0_r7-rc1.zip'
OLD_NAMES = [
    'Liki4Kernel_OP13-CPH_A15_android15-6.6.56_KSUN_33355_SuSFS_v2.4.0.zip',
    'Liki4Kernel_OP13-CPH_A15_android15-6.6.89_KSUN_33355_SuSFS_v2.4.0.zip',
    'Liki4Kernel_OP13_A15_android15-6.6.30_KSUN_33355_SuSFS_v2.4.0.zip',
    'Liki4Kernel_OP13_A16_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0.zip',
    'Liki4Kernel_OP13_A16_android15-6.6.89_KSUN_33355_SuSFS_v2.4.0.zip',
]

GH_STUB = r'''#!/usr/bin/env bash
# Offline gh stub: records every invocation, serves canned API responses and
# writes deterministic small asset content on release download.
set -u
echo "$@" >> "$GH_STUB_LOG"
cmd=$1; shift || true
case "$cmd" in
  api)
    echo '[]'
    exit 0
    ;;
  release)
    sub=$1; shift || true
    case "$sub" in
      view)
        tag=$1
        if [[ " $* " == *' --json '* ]]; then
          if [[ -f $GH_STUB_STATE/created ]]; then
            jqexpr=
            prev=
            for a in "$@"; do
              if [[ $prev == --jq ]]; then jqexpr=$a; fi
              prev=$a
            done
            if [[ -n $jqexpr ]]; then
              jq -r "$jqexpr" "$GH_STUB_STATE/view.json"
            else
              cat "$GH_STUB_STATE/view.json"
            fi
          else
            exit 1
          fi
        else
          # existence probe before creation must fail (no clobber)
          test -f "$GH_STUB_STATE/created"
          exit $?
        fi
        ;;
      download)
        while [[ $# -gt 0 ]]; do
          case $1 in
            --pattern) pattern=$2; shift 2;;
            --dir) dir=$2; shift 2;;
            *) shift;;
          esac
        done
        printf 'offline-fixture-content:%s\n' "$pattern" > "$dir/$pattern"
        ;;
      create)
        touch "$GH_STUB_STATE/created"
        # record uploaded asset paths (trailing args after the options)
        for a in "$@"; do case $a in /*.zip) basename "$a" >> "$GH_STUB_STATE/uploads";; esac; done
        ;;
      edit)
        echo "edited" > "$GH_STUB_STATE/edited"
        ;;
    esac
    exit 0
    ;;
esac
exit 0
'''


def write_executable(path, text):
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


class ReleasePublicationTest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = root = Path(td.name)
        # mirror the repo layout the script derives its pinned sums file from
        self.scripts = root / 'scripts'
        self.scripts.mkdir()
        self.script = self.scripts / 'release-oos17-ak3.sh'
        shutil.copy(RELEASE_SCRIPT, self.script)
        self.exp = root / 'experimental' / 'oos17-6.6.118'
        self.exp.mkdir(parents=True)
        # deterministic fixture content -> matching pinned sums file
        rows = []
        for name in OLD_NAMES:
            content = f'offline-fixture-content:{name}\n'.encode()
            rows.append(f'{hashlib.sha256(content).hexdigest()}  {name}')
        (self.exp / 'v2.4.0-r4-ak3.sha256').write_text('\n'.join(rows) + '\n')
        # dist dir with the new candidate zip (small dummy payload)
        self.dist = root / 'dist'
        self.dist.mkdir()
        (self.dist / NEW_NAME).write_bytes(b'offline-r7-payload')
        # gh stub on PATH
        self.bin = root / 'bin'
        self.bin.mkdir()
        self.state = root / 'gh-state'
        self.state.mkdir()
        self.log = root / 'gh-calls.log'
        write_executable(self.bin / 'gh', GH_STUB)

    def run_release(self, digest_override=None, drop_asset=None):
        # canned draft view matching the six expected asset names+digests
        rows = (self.exp / 'v2.4.0-r4-ak3.sha256').read_text().splitlines()
        new_digest = hashlib.sha256((self.dist / NEW_NAME).read_bytes()).hexdigest()
        rows.append(f'{new_digest}  {NEW_NAME}')
        assets = []
        for row in rows:
            digest, name = row.split('  ')
            if digest_override and name in digest_override:
                digest = digest_override[name]
            if drop_asset and name == drop_asset:
                continue
            assets.append({'name': name, 'digest': 'sha256:' + digest})
        (self.state / 'view.json').write_text(
            json.dumps({'isDraft': True, 'assets': assets}))
        env = dict(os.environ)
        env.update({
            'PATH': f'{self.bin}:{os.environ["PATH"]}',
            'GH_TOKEN': 'offline-token',
            'GH_REPO': 'offline/repo',
            'GITHUB_SHA': 'offline-sha',
            'GH_STUB_LOG': str(self.log),
            'GH_STUB_STATE': str(self.state),
        })
        return subprocess.run(['bash', str(self.script), str(self.dist)],
                              text=True, capture_output=True, env=env)

    def download_patterns(self):
        patterns = []
        for line in self.log.read_text().splitlines():
            parts = line.split()
            if parts[:2] == ['release', 'download']:
                patterns.append(parts[parts.index('--pattern') + 1])
        return patterns

    def test_happy_path_downloads_exact_five_names_and_publishes(self):
        result = self.run_release()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sorted(self.download_patterns()), sorted(OLD_NAMES))
        # exactly six assets uploaded, explicit names only
        uploads = sorted((self.state / 'uploads').read_text().splitlines())
        self.assertEqual(uploads, sorted(OLD_NAMES + [NEW_NAME]))
        self.assertTrue((self.state / 'edited').exists(), 'gh release edit was not called')
        self.assertIn('published v2.4.0-r5', result.stdout)

    def test_digest_mismatch_never_publishes(self):
        result = self.run_release(digest_override={NEW_NAME: '0' * 64})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('leaving draft', result.stderr)
        # fail closed: release edit must never have been invoked
        self.assertFalse((self.state / 'edited').exists())
        self.assertNotIn('release edit', self.log.read_text())

    def test_missing_asset_never_publishes(self):
        result = self.run_release(drop_asset=NEW_NAME)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('release edit', self.log.read_text())

    def test_existing_tag_aborts_before_any_download(self):
        # stubbed api returns a matching ref: jq all() fails -> script exits
        (self.bin / 'gh').write_text((self.bin / 'gh').read_text().replace(
            "echo '[]'", "echo '[{\"ref\": \"refs/tags/v2.4.0-r5\"}]'"))
        result = self.run_release()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('refusing to clobber', result.stderr)
        self.assertEqual(self.download_patterns(), [])


class BuildScriptOfflineTest(unittest.TestCase):
    def test_refuses_existing_directories(self):
        with tempfile.TemporaryDirectory() as td:
            result = subprocess.run(['bash', str(BUILD_SCRIPT), td, td + '-dist'],
                                    text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('refusing existing', result.stderr)

    def test_refuses_identical_nested_relative_and_dangling_inputs_without_side_effects(self):
        with tempfile.TemporaryDirectory() as td:
            fresh_a = td + '/fresh-a'
            fresh_b = td + '/fresh-a/nested'
            cases = {
                'identical': (td + '/x', td + '/x'),
                'nested': (fresh_a, fresh_b),
                'nested-reverse': (fresh_b, fresh_a),
                'relative': ('relative-work', td + '/ok-dist'),
                'relative-dist': (td + '/ok-work', 'rel-dist'),
            }
            for name, (w, d) in cases.items():
                with self.subTest(case=name):
                    result = subprocess.run(['bash', str(BUILD_SCRIPT), w, d],
                                            text=True, capture_output=True, cwd=td)
                    self.assertNotEqual(result.returncode, 0)
            # dangling symlink inputs rejected as non-symlink-path violations
            dangling = td + '/dangling'
            os.symlink(td + '/nonexistent-target', dangling)
            for w, d in ((dangling, td + '/ok-dist'), (td + '/ok-work', dangling)):
                with self.subTest(case='dangling'):
                    result = subprocess.run(['bash', str(BUILD_SCRIPT), w, d],
                                            text=True, capture_output=True)
                    self.assertEqual(result.returncode, 2)
            # nothing created anywhere: no fetch, no dirs, no side effects
            self.assertFalse(os.path.exists(fresh_a))
            self.assertFalse(os.path.exists(td + '/x'))
            self.assertFalse(os.path.exists(td + '/ok-dist'))
            self.assertFalse(os.path.exists(td + '/ok-work'))

    def test_input_pin_hashes_match_committed_files(self):
        config = hashlib.sha256((T / 'r5-base.config').read_bytes()).hexdigest()
        symbols = hashlib.sha256((T / 'r37-abi-symbols.raw').read_bytes()).hexdigest()
        self.assertEqual(config, '052cfa419ef7bca031efd0fd861fe9d09f9835ed0bbe7bc923917a4c42c80bd6')
        self.assertEqual(symbols, 'f5e0b0e62e82c6e2e9b26e41ea745fc36a98320af05af07909d68bedff5bc3e3')

    def test_r43_abi_is_the_pinned_additive_update(self):
        old = set((T / 'r37-abi-symbols.raw').read_bytes().splitlines())
        delta = (T / 'r43-abi-additions.raw').read_bytes().splitlines()
        self.assertEqual(len(delta), 18)
        current = b'\n'.join(sorted(old.union(delta))) + b'\n'
        digest = hashlib.sha256(current).hexdigest()
        self.assertEqual(digest, '9c37a73f2ce5e1cfb03502563be97ac25ce9d7e055343bee5a6178a107e04edd')
        self.assertIn(digest, BUILD_SCRIPT.read_text())
        self.assertIn(NEW_NAME, BUILD_SCRIPT.read_text())

    def test_r7_is_default_and_r6_remains_available(self):
        script = BUILD_SCRIPT.read_text()
        self.assertIn('version=${3:-r7}', script)
        workflow = (REPO / '.github/workflows/oos17-ak3-release.yml').read_text()
        self.assertIn('"$RUNNER_TEMP/r7-dist" r7', workflow)
        self.assertEqual(workflow.count('name: oos17-r7-ak3'), 2)
        self.assertIn('if: inputs.publish &&', workflow)

    def test_r6_ak3_embeds_active_slot_guard_before_boot_access(self):
        self.check_ak3_guard('r6')

    def test_r7_ak3_embeds_active_slot_guard_before_boot_access(self):
        self.check_ak3_guard('r7')

    def check_ak3_guard(self, version):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / 'ak3'
            for rel in ('tools/ak3-core.sh', 'tools/magiskboot',
                        'META-INF/com/google/android/update-binary'):
                (src / rel).parent.mkdir(parents=True, exist_ok=True)
                write_executable(src / rel, 'exit 1\n')
            script = src / 'anykernel.sh'
            script.write_text("properties() { '\nkernel.string=original\ndo.devicecheck=0\n"
                              "device.name1=\ndo.check_boot_version=0\n'; }\nblock=boot\n"
                              "is_slot_device=auto\n. tools/ak3-core.sh\nsplit_boot\n")
            image = root / 'Image'
            image.write_bytes(b'fixture-image')
            output = root / NEW_NAME.replace('r7-rc1', f'{version}-rc1')
            cmd = ['bash', str(T / 'pack-ak3.sh'), str(image), str(output), f'ksun-susfs-{version}-rc1']
            env = dict(os.environ, AK3_SRC=str(src))
            subprocess.run(cmd, env=env, capture_output=True, check=True)
            with zipfile.ZipFile(output) as archive:
                self.assertEqual(archive.read('Image'), image.read_bytes())
                self.assertEqual(archive.getinfo('Image').external_attr >> 16, 0o100755)
                ak = archive.read('anykernel.sh').decode()
                self.assertIn('do.devicecheck=1', ak)
                self.assertIn('device.name1=OP5D55L1', ak)
                self.assertEqual(ak.count('. tools/ak3-core.sh'), 1)
                guard = (T / 'ak3-active-slot.sh').read_text().strip()
                self.assertIn(guard, ak[:ak.index('split_boot')])
                subprocess.run(['sh', '-n'], input=ak, text=True, check=True)
                info = archive.read('OP13-6.6.118_A17_300.txt').decode()
                self.assertIn(f'profile=ksun-susfs-{version}-rc1', info)
                self.assertIn('module_signers=r43,r37', info)
                self.assertIn('slot=active-only', info)
            # A changed upstream template must never produce an unguarded ZIP.
            script.write_text('split_boot\n')
            cmd[3] = str(root / 'unsafe.zip')
            bad = subprocess.run(cmd, env=env, capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn('unexpected AK3 setup entry point', bad.stderr)
            self.assertFalse((root / 'unsafe.zip').exists())

    def test_counted_by_patch_applies_zero_fuzz_and_rejects_altered_preimage(self):
        patch = T / 'r6-counted-by-genksyms.patch'
        preimage = (
            ' * __bdos on clang < 19.1.3 can be off by 4:\n'
            ' * https://github.com/llvm/llvm-project/pull/112636\n'
            ' */\n'
            '#ifdef CONFIG_CC_HAS_COUNTED_BY\n'
            '# define __counted_by(member)\t\t__attribute__((__counted_by__(member)))\n'
            '#else\n'
            '# define __counted_by(member)\n'
        )
        # the committed patch context must be exactly the stock preimage lines
        text = patch.read_text()
        self.assertIn('-#ifdef CONFIG_CC_HAS_COUNTED_BY\n', text)
        self.assertIn('+/* This annotation affects compiler bounds checks, not the module ABI. */\n', text)
        self.assertIn('+#if defined(CONFIG_CC_HAS_COUNTED_BY) && !defined(__GENKSYMS__)\n', text)
        self.assertIn(' # define __counted_by(member)\t\t__attribute__((__counted_by__(member)))\n', text)
        self.assertIn(' #else\n', text)
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / 'include' / 'linux'
            target.mkdir(parents=True)
            # pristine stock preimage applies cleanly with zero fuzz
            (target / 'compiler_types.h').write_text(preimage)
            ok = subprocess.run(['patch', '-d', td, '-p1', '--forward', '--batch', '--fuzz=0',
                                 '-i', str(patch)], capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            out = (target / 'compiler_types.h').read_text()
            self.assertIn('#if defined(CONFIG_CC_HAS_COUNTED_BY) && !defined(__GENKSYMS__)', out)
            self.assertIn('# define __counted_by(member)\t\t__attribute__((__counted_by__(member)))', out)
            # altered preimage must fail: the guard is fuzz=0 exact matching
            (target / 'compiler_types.h').write_text(preimage.replace('#else', '#else /*drift*/'))
            bad = subprocess.run(['patch', '-d', td, '-p1', '--forward', '--batch', '--fuzz=0',
                                  '-i', str(patch)], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)



if __name__ == '__main__':
    unittest.main()
