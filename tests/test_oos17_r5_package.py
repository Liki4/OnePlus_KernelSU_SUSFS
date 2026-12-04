"""Offline checks; no kernel build, AK3 checkout, candidate package or device."""
import hashlib
import importlib.util
import os
import shutil
import struct
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / 'experimental/oos17-6.6.118'


class RefusalTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / 'build'
        self.image = self.out / 'arch/arm64/boot/Image'
        self.image.parent.mkdir(parents=True)
        self.image.write_bytes(b'candidate')
        (self.out / '.config').write_text('fixture\n')
        self.e = self.root / 'evidence'
        self.e.mkdir()
        self.control = self.root / 'gated Image'
        self.control.write_bytes(self.image.read_bytes())
        (self.e / 'image.sha256').write_text(
            hashlib.sha256(self.control.read_bytes()).hexdigest() + '  ' + str(self.control) + '\n')
        shutil.copyfile(self.e / 'image.sha256', self.e / 'hmbird.sha256')
        (self.e / 'BASE-GATES-PASSED').write_text('OP13-R5-BASE-GATES-PASSED\n')
        (self.e / 'kernel.config').write_text('fixture\n')
        self.stock = self.root / 'boot.img'
        self.stock.write_bytes(b'wrong stock')
        self.dest = self.root / 'dest'
        self.git_log = self.root / 'git-called'
        git = self.root / 'git'
        git.write_text('#!/bin/sh\n: > "$GIT_CALL_LOG"; exit 1\n')
        git.chmod(0o755)

    def refuses(self, error):
        env = dict(os.environ, PATH=str(self.root) + ':' + os.environ['PATH'],
                   GIT_CALL_LOG=str(self.git_log))
        proc = subprocess.run(['bash', TARGET / 'package-r5.sh', self.out, self.e,
                               self.stock, self.dest], capture_output=True, text=True, env=env)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn(error, proc.stderr)
        self.assertFalse(self.git_log.exists())
        if self.dest.is_dir():
            self.assertEqual(list(self.dest.iterdir()), [self.dest / 'original'])
        else:
            self.assertFalse(self.dest.exists())

    def test_valid_evidence_wrong_stock(self):
        self.refuses('stock boot SHA-256')

    def test_missing_terminal_evidence(self):
        (self.e / 'BASE-GATES-PASSED').unlink()
        self.refuses('BASE-GATES-PASSED')

    def test_hmbird_evidence_must_be_present_and_byte_identical(self):
        dispatch = self.e / 'hmbird.sha256'
        row = (self.e / 'image.sha256').read_text()
        dispatch.unlink()
        self.refuses('hmbird.sha256')
        for mismatch in ('0' * 64 + row[64:], row.replace(str(self.control), str(self.image)),
                         row + row, row.rstrip('\n')):
            with self.subTest(mismatch=mismatch):
                dispatch.write_text(mismatch)
                self.refuses('hmbird.sha256')

    def test_matching_multirow_evidence_is_not_a_single_image(self):
        row = (self.e / 'image.sha256').read_text()
        for filename in ('image.sha256', 'hmbird.sha256'):
            (self.e / filename).write_text(row + row)
        self.refuses('expected one gated Image')

    def test_passing_manifest_for_unrelated_image(self):
        self.image.write_bytes(b'not the gated Image')
        self.refuses('does not match gated Image')

    def test_manifest_itself_must_pass(self):
        self.control.write_bytes(b'changed after gates')
        self.refuses('image.sha256')

    def test_mismatched_config(self):
        (self.out / '.config').write_text('other config\n')
        self.refuses('does not match gated kernel.config')

    def test_dangling_destination_not_followed_or_removed(self):
        target = self.root / 'absent-target'
        self.dest.symlink_to(target)
        self.refuses('destination already exists')
        self.assertTrue(self.dest.is_symlink())
        self.assertFalse(target.exists())

    def test_existing_directory_untouched(self):
        self.dest.mkdir()
        previous = self.dest / 'original'
        previous.write_text('keep me\n')
        self.refuses('destination already exists')
        self.assertEqual(previous.read_text(), 'keep me\n')


class ReportHelperTest(unittest.TestCase):
    def test_default_stdin_stdout_and_hash_failure_before_adb(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            shutil.copy(TARGET / 'test-r5.sh', d)
            collector = d / 'adb-r5-report.sh'
            collector.write_text('fake collector input\n')
            (d / 'SHA256SUMS').write_text(hashlib.sha256(collector.read_bytes()).hexdigest()
                                          + '  adb-r5-report.sh\n')
            adb = d / 'adb'
            adb.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$ADB_ARGS"\ncat\n')
            adb.chmod(0o755)
            args = d / 'args'
            env = dict(os.environ, PATH=td + ':' + os.environ['PATH'], ADB_ARGS=str(args))
            for mode in ([], ['report']):
                run = subprocess.run(['bash', d / 'test-r5.sh', *mode], env=env,
                                     text=True, capture_output=True, check=True)
                self.assertEqual(run.stdout, collector.read_text())
                self.assertEqual(args.read_text().splitlines(), ['shell', '-T', 'su -c sh'])
                args.unlink()
            collector.write_text('changed\n')
            run = subprocess.run(['bash', d / 'test-r5.sh', 'report'], env=env, capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertFalse(args.exists())
            self.assertEqual(run.stdout, b'')


class ContentCheckTest(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('package_checks', TARGET / 'r5-package-check.py')
        self.check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.check)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_flags_are_from_the_actual_compile_command(self):
        config = ('CONFIG_CC_VERSION_TEXT="Android clang version 18.0.0 (based on r510928)"\n'
                  'CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE=y\nCONFIG_LTO_NONE=y\n')
        flags = '-O2 -mllvm -regalloc-enable-advisor=release'
        for path in ('kernel/sched/fair', 'mm/page_alloc', 'net/ipv4/tcp_input'):
            obj = Path(path)
            cmd = self.root / obj.with_name('.' + obj.name + '.o.cmd')
            cmd.parent.mkdir(parents=True)
            good = f'savedcmd_{obj}.o := clang --target=aarch64-linux-gnu {flags} -c -o {obj}.o {obj}.c\n'
            cmd.write_text(good)
        metadata = self.check.compiler_metadata(self.root, config)
        self.assertIn(flags, metadata)
        self.assertIn('mcpu=none (stock arm64 target)', metadata.splitlines())
        self.assertIn('compiler_prebuilt_expected_pin=62dc563017359bca29c4a08f5f27d8ecae763462'
                      ' (not independently rebuilt)', metadata.splitlines())
        for wrong in (flags + ' -O3', flags + ' -flto=thin', flags + ' -mcpu=oryon-1',
                      flags + ' -mcpu=cortex-a76', flags + ' -mcpu generic',
                      flags + ' -mllvm -regalloc-enable-advisor=default', '-O2'):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                cmd.write_text(good.replace(flags, wrong) + '# not compile flags: ' + flags + '\n')
                self.check.compiler_metadata(self.root, config)

    def test_readback_checks_both_payloads_and_boot_header(self):
        stock, image, ak3, boot = (self.root / n for n in ('stock', 'Image', 'ak3.zip', 'boot'))
        payload = b'fixture Image'
        image.write_bytes(payload)
        header = struct.pack('<8s9I1536sI', b'ANDROID!', len(payload), 0, 17, 1584,
                             0, 0, 0, 0, 4, b'cmdline', 0)
        for p in (stock, boot):
            with p.open('wb') as f:
                f.write(header)
                f.seek(4096)
                f.write(payload)
                f.truncate(96 * 1024 * 1024)
        with zipfile.ZipFile(ak3, 'w') as z:
            z.writestr('Image', payload)
        self.check.readback(stock, image, ak3, boot)
        with zipfile.ZipFile(ak3, 'w') as z:
            z.writestr('Image', b'wrong')
        with self.assertRaisesRegex(ValueError, 'ZIP'):
            self.check.readback(stock, image, ak3, boot)
        with zipfile.ZipFile(ak3, 'w') as z:
            z.writestr('Image', payload)
        for offset in (4096, 40):
            with self.subTest(offset=offset):
                with boot.open('r+b') as f:
                    f.seek(offset)
                    old = f.read(1)
                    f.seek(offset)
                    f.write(b'!')
                with self.assertRaisesRegex(ValueError, 'boot'):
                    self.check.readback(stock, image, ak3, boot)
                with boot.open('r+b') as f:
                    f.seek(offset)
                    f.write(old)
