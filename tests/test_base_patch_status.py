import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / '.github/actions/build-kernel/apply-base-with-rejects.sh'
CLEAN_PATCH = '--- a/file\n+++ b/file\n@@ -1 +1 @@\n-old\n+new\n'


def run_wrapper(patch_text, files=None):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, content in (files or {}).items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        patch_file = root / 'input.patch'
        patch_file.write_text(patch_text)
        proc = subprocess.run(
            ['bash', str(SCRIPT), str(patch_file.resolve())],
            cwd=root,
            text=True,
            capture_output=True,
        )
        remaining = {
            path.relative_to(root).as_posix(): path.read_text()
            for path in root.rglob('*')
            if path.is_file() and path != patch_file
        }
        return proc, remaining


class BasePatchStatusTest(unittest.TestCase):
    def test_clean_text_hunk_applies(self):
        proc, files = run_wrapper(CLEAN_PATCH, {'file': 'old\n'})
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertEqual(files['file'], 'new\n')

    def test_ordinary_reject_is_allowed_for_existing_repair_flow(self):
        proc, files = run_wrapper(CLEAN_PATCH, {'file': 'different\n'})
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertEqual(files['file'], 'different\n')
        self.assertIn('file.rej', files)

    def test_missing_target_is_fatal_even_when_another_file_rejects(self):
        patch = (
            '--- a/missing\n+++ b/missing\n@@ -1 +1 @@\n-old\n+new\n'
            '--- a/file\n+++ b/file\n@@ -1 +1 @@\n-old\n+new\n'
        )
        proc, files = run_wrapper(patch, {'file': 'different\n'})
        self.assertNotEqual(proc.returncode, 0)
        combined = proc.stdout + proc.stderr
        self.assertIn('missing target file', combined)
        self.assertIn('a/missing', combined)
        self.assertIn('file.rej', files)

    def test_malformed_patch_is_fatal_before_repairs(self):
        proc, _ = run_wrapper('--- a/file\n+++ b/file\n@@ -1 +1 @@\n', {'file': 'old\n'})
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('refusing to run hunk repairs', proc.stderr)


if __name__ == '__main__':
    unittest.main()
