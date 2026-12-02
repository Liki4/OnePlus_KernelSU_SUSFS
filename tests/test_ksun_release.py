import unittest
from unittest.mock import patch

from scripts.ksun_release import resolve

SHA = '4c706b5938665866ebe16944a481a7b91e3396af'
D1 = 'a' * 64
D2 = 'b' * 64
TAG = 'v3.4.2'


def asset(name, digest):
    return {'name': name, 'digest': digest}


def release_obj(tag=TAG, draft=False, prerelease=False, assets=None):
    return {
        'tag_name': tag,
        'draft': draft,
        'prerelease': prerelease,
        'published_at': '2026-01-01T00:00:00Z',
        'assets': assets if assets is not None else [
            asset(f'KernelSU_Next_{tag}_33355-release.apk', 'sha256:' + D1),
            asset(f'KernelSU_Next_{tag}-spoofed_33355-release.apk', 'sha256:' + D2),
        ],
    }


def fake_api_factory(release):
    calls = []
    def fake_api(path):
        calls.append(path)
        if path.startswith('commits/'):
            return {'sha': SHA}
        return release
    return fake_api, calls


class KernelSUNextReleaseTest(unittest.TestCase):
    def test_latest_release_assets_code_and_qualified_ref(self):
        fake, calls = fake_api_factory(release_obj())
        with patch('scripts.ksun_release.api', fake):
            got = resolve()
        self.assertEqual(got['tag'], TAG)
        self.assertEqual(got['sha'], SHA)
        self.assertEqual(got['code'], '33355')
        self.assertEqual(set(got['assets']), {'ksun.apk', 'ksun_spoofed.apk'})
        self.assertEqual(got['assets']['ksun.apk']['sha256'], D1)
        self.assertIn('commits/refs%2Ftags%2Fv3.4.2', calls)

    def test_explicit_tag(self):
        fake, calls = fake_api_factory(release_obj())
        with patch('scripts.ksun_release.api', fake):
            got = resolve(TAG)
        self.assertEqual(got['tag'], TAG)
        self.assertEqual(calls[0], 'releases/tags/v3.4.2')

    def test_reject_non_stable_selector_without_api(self):
        with patch('scripts.ksun_release.api', side_effect=AssertionError('api called')):
            for selector in ('dev', 'v3.4.2-rc1', 'main'):
                with self.assertRaises(ValueError):
                    resolve(selector)

    def test_reject_draft_and_prerelease(self):
        for kwargs in ({'draft': True}, {'prerelease': True}):
            fake, _ = fake_api_factory(release_obj(**kwargs))
            with patch('scripts.ksun_release.api', fake), self.assertRaises(ValueError):
                resolve()

    def test_reject_missing_sha256(self):
        obj = release_obj()
        obj['assets'][0]['digest'] = None
        fake, _ = fake_api_factory(obj)
        with patch('scripts.ksun_release.api', fake), self.assertRaises(ValueError):
            resolve()

    def test_reject_ambiguous_versions(self):
        obj = release_obj()
        obj['assets'][1]['name'] = obj['assets'][1]['name'].replace('33355', '33356')
        fake, _ = fake_api_factory(obj)
        with patch('scripts.ksun_release.api', fake), self.assertRaises(ValueError):
            resolve()

    def test_reject_missing_apk(self):
        obj = release_obj(assets=[asset(f'KernelSU_Next_{TAG}_33355-release.apk', 'sha256:' + D1)])
        fake, _ = fake_api_factory(obj)
        with patch('scripts.ksun_release.api', fake), self.assertRaises(ValueError):
            resolve()


if __name__ == '__main__':
    unittest.main()
