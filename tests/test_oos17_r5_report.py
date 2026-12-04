"""Host-only collector tests. All device reads are replaced by fixtures."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

EXTRA = Path(__file__).resolve().parents[1] / 'experimental/oos17-6.6.118/adb-r5-extra.sh'


class R5ObservationTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        (self.directory / 'awk').symlink_to(shutil.which('awk'))
        self.stub('cat', '''
case "$1" in
    /proc/self/sched) printf '%s\\n' "$SCHED"; exit "$PROC_STATUS" ;;
    "$FIXTURES/denied") echo "$1: Permission denied" >&2; exit 1 ;;
    "$FIXTURES/not-permitted") echo "$1: Operation not permitted" >&2; exit 1 ;;
    "$FIXTURES/error") echo "$1: Input/output error" >&2; exit 1 ;;
    "$FIXTURES/"*) exec /bin/cat "$1" ;;
    *) echo "$1: No such file or directory" >&2; exit 1 ;;
esac''')
        self.stub('dmesg', 'printf "%s\\n" "$MESSAGES"; exit "$READ_STATUS"')
        self.stub('gzip', '''[ "$*" = "-dc /proc/config.gz" ] || exit 2
printf '%s\\n' "$CONFIG"; exit "$PROC_STATUS"''')

    def stub(self, name, body):
        path = self.directory / name
        path.write_text('#!/bin/sh\n' + body + '\n')
        path.chmod(0o755)

    def run_fragment(self, *args, messages='', status=0, sched='', config='', proc_status=0):
        env = dict(os.environ, PATH=str(self.directory), FIXTURES=str(self.directory),
                   MESSAGES=messages, READ_STATUS=str(status), SCHED=sched, CONFIG=config,
                   PROC_STATUS=str(proc_status))
        script = '. "$1"\nif [ "$#" -gt 1 ]; then r5_value probe "$2"; fi'
        return subprocess.check_output(['/bin/sh', '-ec', script, 'test', str(EXTRA), *args],
                                       text=True, env=env).splitlines()

    def test_r5_value_reports_scalar_and_classifies_read_failures(self):
        for name, content, expected in (
            ('number', b'1\n', '1'), ('empty', b'', '<empty>'),
            ('dt', b'HMBIRD_OGKI\0', 'HMBIRD_OGKI'),
            ('missing', None, 'missing'), ('denied', None, 'denied'),
            ('not-permitted', None, 'denied'), ('error', None, 'read-error'),
            ('private', b'0xffffff0012345678 /private/path\n', 'unexpected-value'),
            ('multi', b'1\n2\n', 'unexpected-value'), ('long', b'1' * 100, 'unexpected-value'),
        ):
            with self.subTest(name=name):
                path = self.directory / name
                if content is not None:
                    path.write_bytes(content)
                lines = self.run_fragment(str(path))
                tail = lines[lines.index('OP13-R5-REPORT-DONE') + 1:]
                self.assertEqual(tail, ['probe=' + expected])

    def test_r5_dmesg_distinguishes_literal_observations_from_read_failure(self):
        for msg, status, minidump, scx in (
            ('', 0, 'not-observed', 'not-observed'),
            ('hmbird_minidump_init; not_scx_init', 0, 'observed', 'not-observed'),
            ('[module] scx_init+0x01', 0, 'not-observed', 'observed'),
            ('partial: hmbird_minidump_init, scx_init', 1, 'read-error', 'read-error'),
        ):
            with self.subTest(msg=msg, status=status):
                lines = self.run_fragment(messages=msg + '\nSECRET LINE', status=status)
                self.assertIn('OP13-R5-REPORT v1', lines)
                self.assertEqual(lines[-1], 'OP13-R5-REPORT-DONE')
                self.assertIn('r5_dmesg_hmbird_minidump_init=' + minidump, lines)
                self.assertIn('r5_dmesg_scx_init=' + scx, lines)
                self.assertNotIn('SECRET LINE', '\n'.join(lines))

    def test_r5_exact_config_and_reader_class_scalars(self):
        for config, sched, rc, want_config, want_class in (
            ('CONFIG_HMBIRD_SCHED=y', 'hmbird.enabled                           :     1', 0, 'y', '1'),
            ('# CONFIG_HMBIRD_SCHED is not set', 'hmbird.enabled : 0', 0, 'n', '0'),
            ('CONFIG_HMBIRD_SCHED=m', '', 0, 'm', 'not-listed'),
            ('CONFIG_HMBIRD_SCHED_EXTRA=y', 'hmbird.enabled_extra : 1', 0, 'not-listed', 'not-listed'),
            ('CONFIG_HMBIRD_SCHED=y', 'hmbird.enabled : 1', 1, 'read-error', 'read-error'),
            ('CONFIG_HMBIRD_SCHED=PRIVATE', 'hmbird.enabled : 1 PRIVATE', 0, 'read-error', 'read-error'),
        ):
            with self.subTest(config=config, sched=sched, rc=rc):
                lines = self.run_fragment(sched='PRIVATE task (pid=123)\n' + sched,
                                          config='CONFIG_PRIVATE=y\n' + config, proc_status=rc)
                self.assertIn('CONFIG_HMBIRD_SCHED=' + want_config, lines)
                self.assertIn('r5_self_hmbird_enabled=' + want_class, lines)
                self.assertNotIn('PRIVATE', '\n'.join(lines))
                self.assertEqual(lines[-1], 'OP13-R5-REPORT-DONE')

    def test_r5_thermal_status_only_exposes_enum_on_complete_read(self):
        self.stub('dumpsys', 'printf "%s\\n" "$MESSAGES"; exit "$READ_STATUS"')
        for status, rc, expected in [('0', 0, '0'), ('10', 0, 'unavailable'), ('5', 1, 'unavailable')]:
            with self.subTest(status=status, rc=rc):
                lines = self.run_fragment(messages='private-temp-label\nThermal Status: ' + status,
                                          status=rc)
                self.assertIn('r5_thermal_status_enum=' + expected, lines)
                self.assertNotIn('private-temp-label', '\n'.join(lines))


if __name__ == '__main__':
    unittest.main()
