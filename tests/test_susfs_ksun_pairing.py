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
