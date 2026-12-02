import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PATCH = REPO / 'patches/ksun-33355-susfs-v2.4.0.patch'

REQUIRED_SYMBOLS = (
    'ksu_handle_post_execveat_sucompat',
    'susfs_set_current_proc_no_su',
    'susfs_set_sus_path_uid_filter',
    'susfs_set_priority_uid_filter',
    'susfs_parse_priority_app_strings',
    'susfs_parse_sus_path_app_strings',
    'ksu_handle_sys_reboot',
    'ksu_handle_setresuid',
    'ksu_handle_execveat_sucompat',
    'ksu_handle_faccessat',
    'ksu_handle_stat',
    'ksu_handle_sys_read',
    'ksu_handle_vfs_fstat',
    'ksu_handle_input_handle_event',
    'ksu_selinux_hide_running',
    'ksu_selinux_hide_enabled',
    'Inline (SuSFS)',
    'ksu_handle_toolkit_reboot',
)


class Ksun33355SusfsV240PatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = PATCH.read_text()

    def test_patch_exists_and_targets_only_kernel_paths(self):
        self.assertTrue(PATCH.is_file())
        headers = re.findall(r'^diff --git a/(\S+) b/(\S+)$', self.text, re.M)
        self.assertTrue(headers, 'patch has no git diff headers')
        for old, new in headers:
            self.assertTrue(old.startswith('kernel/'), old)
            self.assertTrue(new.startswith('kernel/'), new)
        self.assertIn('--- a/kernel/', self.text)
        self.assertIn('+++ b/kernel/', self.text)

    def test_patch_has_no_preinit_content(self):
        file_headers = re.findall(r'^(?:---|\+\+\+) [ab]/(\S+)', self.text, re.M)
        self.assertFalse([path for path in file_headers if path.startswith('kernel/preinit/')])
        self.assertNotIn('ksu_preinit', self.text)

    def test_required_v240_and_toolkit_symbols_are_present(self):
        for symbol in REQUIRED_SYMBOLS:
            with self.subTest(symbol=symbol):
                self.assertIn(symbol, self.text)

    def test_33355_symbol_resolver_invariants_are_preserved(self):
        init_sections = re.findall(r'^diff --git a/kernel/core/init.c b/kernel/core/init.c\n(.*?)(?=^diff --git |\Z)', self.text, re.M | re.S)
        self.assertTrue(init_sections, 'missing kernel/core/init.c diff')
        init = '\n'.join(init_sections)
        self.assertNotIn('-#include "infra/symbol_resolver.h"', init)
        self.assertNotIn('-\tksu_init_symbol_resolver();', init)
        self.assertNotIn('-        ksu_init_symbol_resolver();', init)

    def test_setuid_hook_keeps_workqueue_include(self):
        self.assertIn('+#include <linux/workqueue.h>', self.text)

    def test_kbuild_excludes_bundled_susfs_and_unused_hook_objects(self):
        self.assertIn('CONFIG_KSU_SUSFS', self.text)
        kbuild_sections = re.findall(r'^diff --git a/kernel/Kbuild b/kernel/Kbuild\n(.*?)(?=^diff --git |\Z)', self.text, re.M | re.S)
        self.assertTrue(kbuild_sections, 'missing kernel/Kbuild diff')
        kbuild = '\n'.join(kbuild_sections)
        self.assertIn('susfs/', kbuild)
        self.assertRegex(kbuild, r'(?m)^[+-].*(kprobe|syscall)', 'Kbuild must disable unused hook objects')
        self.assertNotIn('-obj-y += susfs/\n', kbuild)


if __name__ == '__main__':
    unittest.main()
