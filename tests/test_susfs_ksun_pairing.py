import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PIN = 'ebf876ee4ec4761989b30bc9d545d8e2b85c2270'
COMPAT_DIR = REPO / '.github/actions/build-kernel/ksun-v3.4.2-susfs-v2.3.0'


class SusfsKsunPairingTest(unittest.TestCase):
    def test_android15_66_defaults_to_immutable_pre_preinit_susfs_commit(self):
        workflow = (REPO / '.github/workflows/build-kernel-release.yml').read_text()
        action = (REPO / '.github/actions/build-kernel/action.yml').read_text()
        self.assertIn(f'default: \'{PIN}\'', workflow)
        self.assertIn(f'["android15-6.6"]="{PIN}"', workflow)
        self.assertIn(f'required_susfs_commit={PIN}', workflow)
        self.assertIn(f'["android15-6.6"]="{PIN}"', action)

    def test_33355_compat_patches_exist_and_avoid_newer_preinit_api(self):
        action = (REPO / '.github/actions/build-kernel/action.yml').read_text()
        self.assertIn('ksun-v3.4.2-susfs-v2.3.0', action)
        self.assertIn('[ "$KSUVER" = "33355" ] && [ "$susfs_version" = "v2.3.0" ]', action)
        for name in ('fix_init.c.patch', 'fix_setuid_hook.c.patch', 'fix_dispatch.c.patch'):
            text = (COMPAT_DIR / name).read_text()
            self.assertTrue(text.startswith('--- a/kernel/'), name)
            self.assertNotIn('ksu_preinit', text, name)

    def test_init_compat_preserves_33355_symbol_resolver(self):
        text = (COMPAT_DIR / 'fix_init.c.patch').read_text()
        self.assertNotIn('-#include "infra/symbol_resolver.h"', text)
        self.assertNotIn('-\tksu_init_symbol_resolver();', text)
        self.assertIn('+\tsusfs_init();', text)
        self.assertIn('+\tksu_sucompat_init();', text)
        self.assertIn('+\tksu_setuid_hook_init();', text)


if __name__ == '__main__':
    unittest.main()
