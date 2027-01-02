import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PIN = '27dd26e169d1ccec7b4d48bb2d157aaa90bb18a5'
OLD_PIN = 'ebf876' + 'ee4ec4761989b30bc9d545d8e2b85c2270'
OLD_COMPAT = 'ksun-v3.4.2-susfs-' + 'v2.3' + '.0'


class SusfsKsunPairingTest(unittest.TestCase):
    def read_pairing_files(self):
        workflow = (REPO / '.github/workflows/build-kernel-release.yml').read_text()
        action = (REPO / '.github/actions/build-kernel/action.yml').read_text()
        return workflow, action

    def test_android15_66_defaults_to_immutable_v240_susfs_commit(self):
        workflow, action = self.read_pairing_files()
        self.assertGreaterEqual(workflow.count(f"default: '{PIN}'"), 2)
        self.assertIn(f'["android15-6.6"]="{PIN}"', workflow)
        self.assertIn('required_susfs_version=v2.4.0', workflow)
        self.assertIn(f'required_susfs_commit={PIN}', workflow)
        self.assertIn(f'["android15-6.6"]="{PIN}"', action)
        self.assertIn(f':-{PIN}', action)

    def test_33808_uses_verified_port_and_builds_preinit(self):
        import hashlib
        workflow, action = self.read_pairing_files()
        self.assertIn('$ksu_ref == v3.5.0', workflow)
        self.assertIn('11c5ff88ed5da6dde1ffef055335352a37c36ae6', workflow)
        name = 'patches/ksun-33808-susfs-v2.4.0.patch'
        self.assertIn(name, action)
        port = (REPO / name).read_bytes()
        for interface in (b'ksu_handle_toolkit_reboot', b'Inline (SuSFS)', b'ksu_setup_preinit_file'):
            self.assertIn(interface, port)
        self.assertEqual(hashlib.sha256(port).hexdigest(),
                         '042f3f875306daf8ff01e381564e3c90871f19b19e2701f9ee9111196fa5c85c')
        target = REPO / 'experimental/oos17-6.6.118'
        self.assertNotIn('KSU_NO_PREINIT', (target / 'apply-ksun-susfs.sh').read_text())
        self.assertIn('O="$OUT" headers\n', action)
        self.assertIn('"${k[@]}" headers\n', (target / 'build-release-ak3.sh').read_text())

    def test_build_rejects_wrong_compiler_version_before_packaging(self):
        import subprocess
        import tempfile
        _, action = self.read_pairing_files()
        self.assertLess(action.index('scripts/verify-ksun-image.py'), action.index('cp "$IMAGE_PATH"'))
        with tempfile.TemporaryDirectory() as td:
            image = Path(td) / 'Image'
            cmd = Path(td) / '.dispatch.o.cmd'
            image.write_bytes(b'arm64-v3.5.0\0')
            for version, tag, valid in [('33808', 'v3.5.0', True), ('33355', 'v3.5.0', False),
                                        ('33808', 'v3.4.2', False)]:
                cmd.write_text(rf'clang -DKSU_VERSION={version} -DKSU_VERSION_TAG=\"{tag}\" -c dispatch.c')
                result = subprocess.run(['python3', '-I', REPO / 'scripts/verify-ksun-image.py', image, cmd],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode == 0, valid, result.stderr)

    def test_33355_v240_uses_zero_fuzz_direct_patch(self):
        _, action = self.read_pairing_files()
        self.assertIn('[ "$KSUVER" = "33355" ] && [ "$susfs_version" = "v2.4.0" ]', action)
        self.assertIn('patches/ksun-33355-susfs-v2.4.0.patch', action)
        self.assertIn('patch -p1 --forward --batch --fuzz=0 < "$DIRECT_PATCH"', action)
        self.assertIn('Unresolved SUSFS patch rejects remain after direct patch', action)

    def test_33355_disables_preinit_in_exec_compile(self):
        _, action = self.read_pairing_files()
        self.assertIn('[ "${{ inputs.ksu_type }}" = "KSUN" ] && [ "$KSUVER" = "33355" ]', action)
        self.assertIn("grep -qxF 'CFLAGS_exec.o += -DKSU_NO_PREINIT' fs/Makefile", action)
        self.assertIn("printf '\\nCFLAGS_exec.o += -DKSU_NO_PREINIT\\n' >> fs/Makefile", action)

    def test_retired_v230_compat_is_removed_and_unreferenced(self):
        workflow, action = self.read_pairing_files()
        self.assertFalse((REPO / '.github/actions/build-kernel' / OLD_COMPAT).exists())
        self.assertNotIn(OLD_PIN, workflow)
        self.assertNotIn(OLD_PIN, action)
        self.assertNotIn(OLD_COMPAT, workflow)
        self.assertNotIn(OLD_COMPAT, action)


if __name__ == '__main__':
    unittest.main()
