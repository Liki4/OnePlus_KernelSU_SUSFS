import gzip
import hashlib
import importlib.util
import os
import re
import ssl
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TARGET = REPO / 'experimental/oos17-6.6.118'
VERIFY_PATH = TARGET / 'verify.py'
PACK_BOOT = TARGET / 'pack-boot.py'
PIN_KSUN = '11c5ff88ed5da6dde1ffef055335352a37c36ae6'
PIN_SUSFS = '27dd26e169d1ccec7b4d48bb2d157aaa90bb18a5'

KSUN_CONFIG = (
    'CONFIG_KSU=y',
    'CONFIG_KSU_SUSFS=y',
    'CONFIG_KSU_SUSFS_ENABLE_LOG=y',
    'CONFIG_KSU_SUSFS_HIDE_KSU_SUSFS_SYMBOLS=y',
    'CONFIG_KSU_SUSFS_OPEN_REDIRECT=y',
    'CONFIG_KSU_SUSFS_PRIORITY_UID_FILTER=y',
    'CONFIG_KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG=y',
    'CONFIG_KSU_SUSFS_SPOOF_UNAME=y',
    'CONFIG_KSU_SUSFS_SUS_KSTAT=y',
    'CONFIG_KSU_SUSFS_SUS_MAP=y',
    'CONFIG_KSU_SUSFS_SUS_MOUNT=y',
    'CONFIG_KSU_SUSFS_SUS_PATH=y',
)

CAKE_CONFIG = (
    'CONFIG_NET_SCH_CAKE=y',
    'CONFIG_DEFAULT_CUBIC=y',
    'CONFIG_DEFAULT_TCP_CONG="cubic"',
    '# CONFIG_NET_SCH_DEFAULT is not set',
    'CONFIG_TCP_CONG_BBR=y',
    'CONFIG_UNICODE=y',
    'CONFIG_NET_SCH_FQ=y',
    'CONFIG_NET_SCH_FQ_CODEL=y',
)


PIE_CONFIG = (
    'CONFIG_NET_SCH_PIE=y',
    'CONFIG_DEFAULT_CUBIC=y',
    'CONFIG_DEFAULT_TCP_CONG="cubic"',
    '# CONFIG_NET_SCH_DEFAULT is not set',
    'CONFIG_UNICODE=y',
    'CONFIG_TCP_CONG_BBR=y',
    'CONFIG_NET_SCH_FQ=y',
    'CONFIG_NET_SCH_FQ_CODEL=y',
)


def load_verify():
    spec = importlib.util.spec_from_file_location('oos17_verify', VERIFY_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def synthetic_image(config_text, release=b'6.6.118-android15-8-Liki4Kernel-4k', tag=b'v3.5.0\0', omit_cert_indices=()):
    pem = (TARGET / 'gki-module-signer.pem').read_text()
    blocks = re.findall(r'-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----', pem, re.S)
    ders = [ssl.PEM_cert_to_DER_cert(block) for i, block in enumerate(blocks) if i not in omit_cert_indices]
    body = bytearray(b'\0' * 8192)
    body[56:60] = b'ARMd'
    banner = b'Linux version ' + release + b' (builder@example) #1\n'
    body[256:256 + len(banner)] = banner
    blob = b'IKCFG_ST' + gzip.compress(config_text.encode()) + b'IKCFG_ED'
    body[1024:1024 + len(blob)] = blob
    pos = 3072
    for der in ders:
        body[pos:pos + len(der)] = der
        pos += len(der)
    return bytes(body) + tag


def valid_config(verify_mod, extra=(), omit=()):
    lines = list(verify_mod.REQUIRED) + list(KSUN_CONFIG) + [
        'CONFIG_CC_VERSION_TEXT="clang version 18.0.0 r510928"',
    ] + list(extra)
    return '\n'.join(line for line in lines if line not in omit) + '\n'


def symvers_file(directory, verify_mod, rows=('0x00000000\talpha\tvmlinux\tEXPORT_SYMBOL\tcore',)):
    path = Path(directory) / 'Module.symvers'
    data = ('\n'.join(rows) + '\n').encode()
    path.write_bytes(data)
    lines = data.splitlines()
    verify_mod.SYMVERS = hashlib.sha256(b'\n'.join(sorted(lines)) + b'\n').hexdigest()
    return path


class VerifyKsunSusfsTest(unittest.TestCase):
    def setUp(self):
        self.verify_mod = load_verify()

    def run_verify(self, config, profile='ksun-susfs', rows=None, append_rows=None, tag=b'v3.5.0\0'):
        with tempfile.TemporaryDirectory() as td:
            image = Path(td) / 'Image'
            image.write_bytes(synthetic_image(config, tag=tag))
            if rows is None:
                symvers = symvers_file(td, self.verify_mod)
            else:
                symvers = symvers_file(td, self.verify_mod, rows=rows)
            if append_rows is not None:
                with symvers.open('ab') as fh:
                    fh.write(('\n'.join(append_rows) + '\n').encode())
            self.verify_mod.verify(image, symvers, profile, Path(td) / 'kernel.config')

    def test_valid_ksun_susfs_image_passes(self):
        self.run_verify(valid_config(self.verify_mod))

    def test_previous_release_image_cannot_be_repackaged(self):
        with self.assertRaisesRegex(ValueError, 'missing KSUN v3.5.0 release tag'):
            self.run_verify(valid_config(self.verify_mod), tag=b'v3.4.2\0')

    def test_missing_either_gki_signer_cert_fails(self):
        for omit in ((0,), (1,)):
            with self.subTest(omit_cert_indices=omit):
                with tempfile.TemporaryDirectory() as td:
                    image = Path(td) / 'Image'
                    image.write_bytes(synthetic_image(valid_config(self.verify_mod), omit_cert_indices=omit))
                    symvers = symvers_file(td, self.verify_mod)
                    with self.assertRaisesRegex(ValueError, 'stock GKI public module certificate missing or changed'):
                        self.verify_mod.verify(image, symvers, 'ksun-susfs', None)

    def test_baseline_rejects_kernelSU(self):
        config = '\n'.join(list(self.verify_mod.REQUIRED) + [
            'CONFIG_CC_VERSION_TEXT="clang version 18.0.0 r510928"',
            'CONFIG_KSU=y',
        ]) + '\n'
        with tempfile.TemporaryDirectory() as td:
            image = Path(td) / 'Image'
            image.write_bytes(synthetic_image(config, release=b'6.6.118-android15-8'))
            symvers = symvers_file(td, self.verify_mod)
            with self.assertRaisesRegex(ValueError, 'unexpected KernelSU'):
                self.verify_mod.verify(image, symvers, 'baseline', None)

    def test_missing_ksu_or_priority_uid_filter_fails(self):
        for missing in ('CONFIG_KSU=y', 'CONFIG_KSU_SUSFS_PRIORITY_UID_FILTER=y'):
            with self.subTest(missing=missing):
                with self.assertRaisesRegex(ValueError, 'missing effective config'):
                    self.run_verify(valid_config(self.verify_mod, omit=(missing,)))

    def test_baseline_disabled_bbg_and_bbr3_are_rejected(self):
        forbidden = ('CONFIG_NTSYNC=y', 'CONFIG_BBG=y', 'CONFIG_TCP_CONG_BBR3=y')
        for option in forbidden:
            with self.subTest(option=option):
                with self.assertRaises(ValueError):
                    self.run_verify(valid_config(self.verify_mod, extra=(option,)))

    def cake_config(self, extra=(), omit=()):
        return valid_config(self.verify_mod, extra=list(CAKE_CONFIG) + list(extra), omit=omit)

    def test_valid_ksun_susfs_cake_image_passes(self):
        self.run_verify(self.cake_config(), profile='ksun-susfs-cake')

    def test_cake_profile_rejects_missing_or_module_cake(self):
        with self.assertRaisesRegex(ValueError, 'missing effective config'):
            self.run_verify(self.cake_config(omit=('CONFIG_NET_SCH_CAKE=y',)), profile='ksun-susfs-cake')
        module_config = self.cake_config(omit=('CONFIG_NET_SCH_CAKE=y',), extra=('CONFIG_NET_SCH_CAKE=m',))
        with self.assertRaises(ValueError):
            self.run_verify(module_config, profile='ksun-susfs-cake')

    def test_cake_profile_rejects_missing_ksu(self):
        with self.assertRaisesRegex(ValueError, 'missing effective config'):
            self.run_verify(self.cake_config(omit=('CONFIG_KSU=y',)), profile='ksun-susfs-cake')

    def test_cake_profile_rejects_changed_tcp_default(self):
        config = self.cake_config(
            omit=('CONFIG_DEFAULT_TCP_CONG="cubic"',),
            extra=('CONFIG_DEFAULT_TCP_CONG="bbr"',),
        )
        with self.assertRaises(ValueError):
            self.run_verify(config, profile='ksun-susfs-cake')

    def test_cake_profile_rejects_net_sch_default(self):
        config = self.cake_config(omit=('# CONFIG_NET_SCH_DEFAULT is not set',), extra=('CONFIG_NET_SCH_DEFAULT=y',))
        with self.assertRaises(ValueError):
            self.run_verify(config, profile='ksun-susfs-cake')

    def test_cake_profile_rejects_unapproved_feature_options(self):
        forbidden = (
            'CONFIG_NET_SCH_PIE=y',
            'CONFIG_IP_NF_TARGET_TTL=y',
            'CONFIG_IP_SET=y',
            'CONFIG_NTSYNC=y',
        )
        for option in forbidden:
            with self.subTest(option=option):
                with self.assertRaises(ValueError):
                    self.run_verify(self.cake_config(extra=(option,)), profile='ksun-susfs-cake')

    def test_plain_ksun_susfs_rejects_cake(self):
        with self.assertRaises(ValueError):
            self.run_verify(valid_config(self.verify_mod, extra=('CONFIG_NET_SCH_CAKE=y',)))

    def pie_config(self, extra=(), omit=()):
        return valid_config(self.verify_mod, extra=list(PIE_CONFIG) + list(extra), omit=omit)

    def test_valid_ksun_susfs_pie_image_passes(self):
        self.run_verify(self.pie_config(), profile='ksun-susfs-pie')

    def test_pie_profile_rejects_missing_or_module_pie(self):
        with self.assertRaisesRegex(ValueError, 'missing effective config'):
            self.run_verify(self.pie_config(omit=('CONFIG_NET_SCH_PIE=y',)), profile='ksun-susfs-pie')
        config = self.pie_config(omit=('CONFIG_NET_SCH_PIE=y',), extra=('CONFIG_NET_SCH_PIE=m',))
        with self.assertRaises(ValueError):
            self.run_verify(config, profile='ksun-susfs-pie')

    def test_pie_profile_rejects_missing_ksu(self):
        with self.assertRaisesRegex(ValueError, 'missing effective config'):
            self.run_verify(self.pie_config(omit=('CONFIG_KSU=y',)), profile='ksun-susfs-pie')

    def test_pie_profile_rejects_changed_tcp_default(self):
        config = self.pie_config(
            omit=('CONFIG_DEFAULT_TCP_CONG="cubic"',),
            extra=('CONFIG_DEFAULT_TCP_CONG="bbr"',),
        )
        with self.assertRaises(ValueError):
            self.run_verify(config, profile='ksun-susfs-pie')

    def test_pie_profile_rejects_net_sch_default(self):
        config = self.pie_config(
            omit=('# CONFIG_NET_SCH_DEFAULT is not set',),
            extra=('CONFIG_NET_SCH_DEFAULT=y',),
        )
        with self.assertRaises(ValueError):
            self.run_verify(config, profile='ksun-susfs-pie')

    def test_pie_profile_rejects_additional_feature_options(self):
        for option in ('CONFIG_NET_SCH_CAKE=y', 'CONFIG_NET_SCH_FQ_PIE=y', 'CONFIG_IP_SET=y'):
            with self.subTest(option=option):
                with self.assertRaises(ValueError):
                    self.run_verify(self.pie_config(extra=(option,)), profile='ksun-susfs-pie')

    def fq_pie_config(self, extra=(), omit=()):
        return self.pie_config(extra=('CONFIG_NET_SCH_FQ_PIE=y',) + tuple(extra), omit=omit)

    def test_valid_ksun_susfs_fq_pie_image_passes(self):
        self.run_verify(self.fq_pie_config(), profile='ksun-susfs-fq-pie')

    def test_fq_pie_profile_rejects_missing_or_module_fq_pie(self):
        with self.assertRaisesRegex(ValueError, 'missing effective config'):
            self.run_verify(self.fq_pie_config(omit=('CONFIG_NET_SCH_FQ_PIE=y',)), profile='ksun-susfs-fq-pie')
        config = self.fq_pie_config(omit=('CONFIG_NET_SCH_FQ_PIE=y',), extra=('CONFIG_NET_SCH_FQ_PIE=m',))
        with self.assertRaises(ValueError):
            self.run_verify(config, profile='ksun-susfs-fq-pie')

    def test_fq_pie_profile_rejects_missing_pie(self):
        with self.assertRaisesRegex(ValueError, 'missing effective config'):
            self.run_verify(self.fq_pie_config(omit=('CONFIG_NET_SCH_PIE=y',)), profile='ksun-susfs-fq-pie')

    def test_fq_pie_profile_rejects_cake(self):
        with self.assertRaises(ValueError):
            self.run_verify(self.fq_pie_config(extra=('CONFIG_NET_SCH_CAKE=y',)), profile='ksun-susfs-fq-pie')

    def test_pie_profile_rejects_fq_pie_image(self):
        with self.assertRaises(ValueError):
            self.run_verify(self.fq_pie_config(), profile='ksun-susfs-pie')

    def test_plain_ksun_susfs_rejects_pie(self):
        with self.assertRaises(ValueError):
            self.run_verify(valid_config(self.verify_mod, extra=('CONFIG_NET_SCH_PIE=y',)))

    def tmpfs_config(self, extra=(), omit=()):
        base = tuple(x for x in PIE_CONFIG if x != 'CONFIG_NET_SCH_PIE=y')
        two = ('CONFIG_TMPFS_XATTR=y', 'CONFIG_TMPFS_POSIX_ACL=y')
        return valid_config(self.verify_mod, extra=base + two + tuple(extra), omit=omit)

    def test_valid_ksun_susfs_tmpfs_image_passes(self):
        self.run_verify(self.tmpfs_config(), profile='ksun-susfs-tmpfs')

    def test_tmpfs_profile_rejects_missing_settings_or_ksu(self):
        for missing in ('CONFIG_TMPFS_XATTR=y', 'CONFIG_TMPFS_POSIX_ACL=y', 'CONFIG_KSU=y'):
            with self.subTest(missing=missing):
                with self.assertRaises(ValueError):
                    self.run_verify(self.tmpfs_config(omit=(missing,)), profile='ksun-susfs-tmpfs')

    def test_tmpfs_profile_rejects_feature_leakage(self):
        for option in ('CONFIG_NET_SCH_PIE=y', 'CONFIG_NET_SCH_FQ_PIE=y', 'CONFIG_NET_SCH_CAKE=y', 'CONFIG_IP_SET=y'):
            with self.subTest(option=option):
                with self.assertRaises(ValueError):
                    self.run_verify(self.tmpfs_config(extra=(option,)), profile='ksun-susfs-tmpfs')

    def test_plain_ksun_susfs_rejects_tmpfs_candidate_config(self):
        with self.assertRaises(ValueError):
            self.run_verify(self.tmpfs_config(), profile='ksun-susfs')

    def r2_config(self, extra=(), omit=()):
        r2options = ('CONFIG_NET_SCH_CAKE=y', 'CONFIG_TMPFS_XATTR=y', 'CONFIG_TMPFS_POSIX_ACL=y')
        return self.fq_pie_config(extra=r2options + tuple(extra), omit=omit)

    def test_valid_ksun_susfs_r2_rc1_image_passes(self):
        self.run_verify(self.r2_config(), profile='ksun-susfs-r2-rc1')

    def test_r2_profile_rejects_missing_settings_or_ksu(self):
        missing_options = (
            'CONFIG_NET_SCH_CAKE=y',
            'CONFIG_NET_SCH_PIE=y',
            'CONFIG_NET_SCH_FQ_PIE=y',
            'CONFIG_TMPFS_XATTR=y',
            'CONFIG_TMPFS_POSIX_ACL=y',
            'CONFIG_KSU=y',
        )
        for missing in missing_options:
            with self.subTest(missing=missing):
                with self.assertRaises(ValueError):
                    self.run_verify(self.r2_config(omit=(missing,)), profile='ksun-susfs-r2-rc1')

    def test_r2_profile_rejects_feature_leakage(self):
        with self.assertRaises(ValueError):
            self.run_verify(self.r2_config(extra=('CONFIG_IP_NF_TARGET_TTL=y',)), profile='ksun-susfs-r2-rc1')

    def test_r2_profile_rejects_changed_tcp_default(self):
        config = self.r2_config(
            omit=('CONFIG_DEFAULT_TCP_CONG="cubic"',),
            extra=('CONFIG_DEFAULT_TCP_CONG="bbr"',),
        )
        with self.assertRaises(ValueError):
            self.run_verify(config, profile='ksun-susfs-r2-rc1')

    def test_other_root_profiles_reject_r2_candidate_config(self):
        for profile in ('ksun-susfs', 'ksun-susfs-pie', 'ksun-susfs-fq-pie', 'ksun-susfs-tmpfs'):
            with self.subTest(profile=profile):
                with self.assertRaises(ValueError):
                    self.run_verify(self.r2_config(), profile=profile)

    def ttl_hl_config(self, extra=(), omit=()):
        three_on = (
            'CONFIG_IP_NF_TARGET_TTL=y',
            'CONFIG_IP6_NF_TARGET_HL=y',
            'CONFIG_NETFILTER_XT_TARGET_HL=y',
        )
        return self.r2_config(extra=three_on + tuple(extra), omit=omit)

    def test_valid_ksun_susfs_r2_ttl_hl_image_passes(self):
        self.run_verify(self.ttl_hl_config(), profile='ksun-susfs-r2-ttl-hl')

    def test_ttl_hl_profile_rejects_missing_settings_or_cake(self):
        missing_options = (
            'CONFIG_IP_NF_TARGET_TTL=y',
            'CONFIG_IP6_NF_TARGET_HL=y',
            'CONFIG_NETFILTER_XT_TARGET_HL=y',
            'CONFIG_NET_SCH_CAKE=y',
        )
        for missing in missing_options:
            with self.subTest(missing=missing):
                with self.assertRaises(ValueError):
                    self.run_verify(self.ttl_hl_config(omit=(missing,)), profile='ksun-susfs-r2-ttl-hl')

    def test_ttl_hl_profile_rejects_ip_set_leakage(self):
        with self.assertRaises(ValueError):
            self.run_verify(self.ttl_hl_config(extra=('CONFIG_IP_SET=y',)), profile='ksun-susfs-r2-ttl-hl')

    def test_r2_rejects_each_ttl_hl_switch_individually(self):
        for option in (
            'CONFIG_IP_NF_TARGET_TTL=y',
            'CONFIG_IP6_NF_TARGET_HL=y',
            'CONFIG_NETFILTER_XT_TARGET_HL=y',
        ):
            with self.subTest(option=option):
                with self.assertRaises(ValueError):
                    self.run_verify(self.r2_config(extra=(option,)), profile='ksun-susfs-r2-rc1')

    def ipset_lines(self):
        lines = [
            line for line in (TARGET / 'features.fragment').read_text().splitlines()
            if line.startswith(('CONFIG_IP_SET', 'CONFIG_NETFILTER_XT_SET'))
        ]
        return tuple('CONFIG_IP_SET_MAX=256' if line == 'CONFIG_IP_SET_MAX=65534' else line for line in lines)

    def ipset_config(self, extra=(), omit=()):
        return self.r2_config(extra=self.ipset_lines() + tuple(extra), omit=omit)

    def test_valid_ksun_susfs_r2_ipset_image_passes(self):
        self.assertEqual(len(self.ipset_lines()), 19)
        self.run_verify(self.ipset_config(), profile='ksun-susfs-r2-ipset')

    def test_ipset_profile_rejects_missing_representative_settings_or_cake(self):
        missing_options = (
            'CONFIG_IP_SET_BITMAP_IP=y',
            'CONFIG_IP_SET_HASH_IP=y',
            'CONFIG_IP_SET_LIST_SET=y',
            'CONFIG_NETFILTER_XT_SET=y',
            'CONFIG_NET_SCH_CAKE=y',
        )
        for missing in missing_options:
            with self.subTest(missing=missing):
                with self.assertRaises(ValueError):
                    self.run_verify(self.ipset_config(omit=(missing,)), profile='ksun-susfs-r2-ipset')

    def test_ipset_profile_rejects_wrong_initial_limit(self):
        for wrong in ('CONFIG_IP_SET_MAX=65534', 'CONFIG_IP_SET_MAX=512'):
            with self.subTest(wrong=wrong):
                config = self.ipset_config(
                    omit=('CONFIG_IP_SET_MAX=256',),
                    extra=(wrong,),
                )
                with self.assertRaises(ValueError):
                    self.run_verify(config, profile='ksun-susfs-r2-ipset')

    def test_ipset_profile_rejects_unrelated_netfilter_options(self):
        for option in (
            'CONFIG_IP_NF_TARGET_TTL=y',
            'CONFIG_NETFILTER_XT_TARGET_HL=y',
            'CONFIG_IP6_NF_NAT=y',
            'CONFIG_NETFILTER_XT_MATCH_ADDRTYPE=y',
        ):
            with self.subTest(option=option):
                with self.assertRaises(ValueError):
                    self.run_verify(self.ipset_config(extra=(option,)), profile='ksun-susfs-r2-ipset')

    def test_r2_and_ttl_profiles_reject_ipset(self):
        for profile, config in (
            ('ksun-susfs-r2-rc1', self.r2_config(extra=('CONFIG_IP_SET=y',))),
            ('ksun-susfs-r2-ttl-hl', self.ttl_hl_config(extra=('CONFIG_IP_SET=y',))),
        ):
            with self.subTest(profile=profile):
                with self.assertRaises(ValueError):
                    self.run_verify(config, profile=profile)


    def nat6_config(self, extra=(), omit=()):
        five = (
            'CONFIG_NF_NAT=y',
            'CONFIG_NETFILTER_XT_NAT=y',
            'CONFIG_NETFILTER_XT_TARGET_MASQUERADE=y',
            'CONFIG_IP6_NF_NAT=y',
            'CONFIG_IP6_NF_TARGET_MASQUERADE=y',
        )
        return self.r2_config(extra=five + tuple(extra), omit=omit)

    def test_valid_ksun_susfs_r2_nat6_image_passes(self):
        self.run_verify(self.nat6_config(), profile='ksun-susfs-r2-nat6')

    def test_nat6_profile_rejects_missing_nat_root_or_cake(self):
        missing_options = (
            'CONFIG_NF_NAT=y',
            'CONFIG_NETFILTER_XT_NAT=y',
            'CONFIG_NETFILTER_XT_TARGET_MASQUERADE=y',
            'CONFIG_IP6_NF_NAT=y',
            'CONFIG_IP6_NF_TARGET_MASQUERADE=y',
            'CONFIG_KSU=y',
            'CONFIG_NET_SCH_CAKE=y',
        )
        for missing in missing_options:
            with self.subTest(missing=missing):
                with self.assertRaises(ValueError):
                    self.run_verify(self.nat6_config(omit=(missing,)), profile='ksun-susfs-r2-nat6')

    def test_nat6_profile_rejects_unrelated_options(self):
        for option in (
            'CONFIG_IP_NF_TARGET_TTL=y',
            'CONFIG_NETFILTER_XT_TARGET_HL=y',
            'CONFIG_IP_SET=y',
            'CONFIG_IP6_NF_TARGET_NPT=y',
        ):
            with self.subTest(option=option):
                with self.assertRaises(ValueError):
                    self.run_verify(self.nat6_config(extra=(option,)), profile='ksun-susfs-r2-nat6')

    def test_r2_ttl_ipset_profiles_reject_nat6(self):
        nat_flag = ('CONFIG_IP6_NF_NAT=y',)
        for profile, config in (
            ('ksun-susfs-r2-rc1', self.r2_config(extra=nat_flag)),
            ('ksun-susfs-r2-ttl-hl', self.ttl_hl_config(extra=nat_flag)),
            ('ksun-susfs-r2-ipset', self.ipset_config(extra=nat_flag)),
        ):
            with self.subTest(profile=profile):
                with self.assertRaises(ValueError):
                    self.run_verify(config, profile=profile)


    def r3_config(self, extra=(), omit=()):
        ttl = ('CONFIG_IP_NF_TARGET_TTL=y','CONFIG_IP6_NF_TARGET_HL=y','CONFIG_NETFILTER_XT_TARGET_HL=y')
        nat = ('CONFIG_NF_NAT=y','CONFIG_NETFILTER_XT_NAT=y','CONFIG_NETFILTER_XT_TARGET_MASQUERADE=y','CONFIG_IP6_NF_NAT=y','CONFIG_IP6_NF_TARGET_MASQUERADE=y')
        base=self.ipset_lines()+ttl+nat+('# CONFIG_NET_EMATCH_IPSET is not set',)
        return self.r2_config(extra=base+tuple(extra), omit=omit)

    def test_valid_r3_combination_passes(self):
        self.run_verify(self.r3_config(), profile='ksun-susfs-r3-rc1')

    def test_r3_rejects_legacy_manager_tag(self):
        with tempfile.TemporaryDirectory() as td:
            image = Path(td) / 'Image'
            image.write_bytes(synthetic_image(self.r3_config()).replace(b'v3.5.0\0', b'v0.0.1\0'))
            symvers = symvers_file(td, self.verify_mod)
            with self.assertRaisesRegex(ValueError, 'missing KSUN v3.5.0 release tag in r3 Image'):
                self.verify_mod.verify(image, symvers, 'ksun-susfs-r3-rc1', Path(td) / 'kernel.config')

    def test_r3_rejects_missing_required_flags(self):
        flags=tuple(x for x in self.r3_config().splitlines() if x.startswith(('CONFIG_IP_SET','CONFIG_NETFILTER_XT_SET','CONFIG_IP_NF_TARGET_TTL','CONFIG_IP6_NF_TARGET_HL','CONFIG_NETFILTER_XT_TARGET_HL','CONFIG_NF_NAT','CONFIG_NETFILTER_XT_NAT','CONFIG_NETFILTER_XT_TARGET_MASQUERADE','CONFIG_IP6_NF_','CONFIG_NET_SCH_','CONFIG_TMPFS_','CONFIG_KSU=')))
        for missing in flags:
            with self.subTest(missing=missing):
                with self.assertRaises(ValueError):
                    self.run_verify(self.r3_config(omit=(missing,)),profile='ksun-susfs-r3-rc1')

    def test_r3_rejects_later_or_unrelated_features(self):
        for option in ('CONFIG_IP6_NF_TARGET_NPT=y','CONFIG_NTSYNC=y','CONFIG_NETFILTER_XT_MATCH_ADDRTYPE=y','CONFIG_NET_EMATCH_IPSET=y'):
            with self.subTest(option=option):
                with self.assertRaises(ValueError):
                    self.run_verify(self.r3_config(extra=(option,)),profile='ksun-susfs-r3-rc1')

    def test_prior_profiles_reject_r3_combination(self):
        for profile in ('ksun-susfs-r2-rc1','ksun-susfs-r2-ttl-hl','ksun-susfs-r2-ipset','ksun-susfs-r2-nat6'):
            with self.subTest(profile=profile):
                with self.assertRaises(ValueError):
                    self.run_verify(self.r3_config(),profile=profile)

    def r4_config(self, extra=(), omit=()):
        intended = (
            'CONFIG_NTSYNC=y',
            'CONFIG_OPLUS_SDP_900MA=y',
            'CONFIG_SYSVIPC=y',
            'CONFIG_POSIX_MQUEUE=y',
            'CONFIG_IPC_NS=y',
            'CONFIG_PID_NS=y',
            '# CONFIG_USER_NS is not set',
            'CONFIG_DEVTMPFS=y',
            'CONFIG_NETFILTER_XT_MATCH_ADDRTYPE=y',
            'CONFIG_IP_NF_TARGET_REJECT=y',
            'CONFIG_IP6_NF_TARGET_REJECT=y',
            'CONFIG_NETFILTER_XT_TARGET_LOG=y',
            'CONFIG_NETFILTER_XT_MATCH_RECENT=y',
            'CONFIG_MACVLAN=y',
        )
        guard = tuple((TARGET / 'guard.fragment').read_text().splitlines())
        required = intended + guard + (
            'CONFIG_SECCOMP_FILTER=y',
            'CONFIG_UTS_NS=y',
            'CONFIG_NET_NS=y',
            'CONFIG_MODULE_ALLOW_BTF_MISMATCH=y',
            'CONFIG_ANDROID_KABI_RESERVE=y',
            'CONFIG_STACKTRACE_BUILD_ID=y',
        )
        return self.r3_config(extra=required + tuple(extra), omit=omit)

    def test_valid_r4_combination_passes(self):
        self.run_verify(self.r4_config(), profile='ksun-susfs-r4-rc1')

    def test_r4_rejects_missing_one_requirement_from_each_feature_group(self):
        for missing in ('CONFIG_NTSYNC=y', 'CONFIG_BBG=y', 'CONFIG_OPLUS_SDP_900MA=y', 'CONFIG_SYSVIPC=y'):
            with self.subTest(missing=missing):
                with self.assertRaises(ValueError):
                    self.run_verify(self.r4_config(omit=(missing,)), profile='ksun-susfs-r4-rc1')

    def test_r4_rejects_missing_r3_cake_or_root(self):
        for missing in ('CONFIG_NET_SCH_CAKE=y', 'CONFIG_KSU=y'):
            with self.subTest(missing=missing):
                with self.assertRaises(ValueError):
                    self.run_verify(self.r4_config(omit=(missing,)), profile='ksun-susfs-r4-rc1')

    def test_r4_rejects_changed_guard_lsm_or_boot_protection(self):
        for missing in ('# CONFIG_BBG_BLOCK_BOOT is not set', 'CONFIG_LSM="landlock,lockdown,yama,loadpin,safesetid,selinux,smack,tomoyo,apparmor,bpf,baseband_guard"'):
            with self.subTest(missing=missing):
                with self.assertRaises(ValueError):
                    self.run_verify(self.r4_config(omit=(missing,)), profile='ksun-susfs-r4-rc1')

    def test_r4_rejects_legacy_manager_tag(self):
        with tempfile.TemporaryDirectory() as td:
            image = Path(td) / 'Image'
            image.write_bytes(synthetic_image(self.r4_config()).replace(b'v3.5.0\0', b'v0.0.1\0'))
            symvers = symvers_file(td, self.verify_mod)
            with self.assertRaisesRegex(ValueError, 'missing KSUN v3.5.0 release tag'):
                self.verify_mod.verify(image, symvers, 'ksun-susfs-r4-rc1', Path(td) / 'kernel.config')

    def test_r4_rejects_bbr3(self):
        with self.assertRaises(ValueError):
            self.run_verify(self.r4_config(extra=('CONFIG_TCP_CONG_BBR3=y',)), profile='ksun-susfs-r4-rc1')

    def test_r3_rejects_r4_combination(self):
        with self.assertRaises(ValueError):
            self.run_verify(self.r4_config(), profile='ksun-susfs-r3-rc1')

    def test_r4_rejects_enabled_user_ns(self):
        with self.assertRaises(ValueError):
            self.run_verify(self.r4_config(extra=('CONFIG_USER_NS=y',)), profile='ksun-susfs-r4-rc1')

    USERNS_ROWS = (
        '0x174c41e4\tfrom_kgid\tvmlinux\tEXPORT_SYMBOL\t',
        '0x17f5c17e\tmake_kuid\tvmlinux\tEXPORT_SYMBOL\t',
        '0x890269f9\tfrom_kuid\tvmlinux\tEXPORT_SYMBOL\t',
        '0xb677ccc8\tfrom_kuid_munged\tvmlinux\tEXPORT_SYMBOL\t',
        '0xc28e258a\tfrom_kgid_munged\tvmlinux\tEXPORT_SYMBOL\t',
        '0xcded12ca\tmake_kgid\tvmlinux\tEXPORT_SYMBOL\t',
    )

    def userns_config(self, extra=(), omit=()):
        return self.r4_config(
            extra=('CONFIG_USER_NS=y',) + tuple(extra),
            omit=('# CONFIG_USER_NS is not set',) + tuple(omit))

    def userns_rows(self, rows=None):
        return tuple(self.USERNS_ROWS if rows is None else rows)

    def test_userns_valid_config_and_exports_pass(self):
        self.run_verify(self.userns_config(), profile='ksun-susfs-r4-rc1-userns', append_rows=self.userns_rows())

    def test_userns_rejects_missing_export_row(self):
        rows = self.userns_rows(rows=self.USERNS_ROWS[1:])
        with self.assertRaises(ValueError):
            self.run_verify(self.userns_config(), profile='ksun-susfs-r4-rc1-userns', append_rows=rows)

    def test_userns_rejects_changed_crc_provider_or_namespace(self):
        variants = (
            self.USERNS_ROWS[0].replace('0x174c41e4', '0x174c41e5'),
            self.USERNS_ROWS[0].replace('\tvmlinux\t', '\tother\t'),
            self.USERNS_ROWS[0] + 'ns',
        )
        for wrong in variants:
            rows = (wrong,) + self.USERNS_ROWS[1:]
            with self.subTest(wrong=wrong):
                with self.assertRaises(ValueError):
                    self.run_verify(self.userns_config(), profile='ksun-susfs-r4-rc1-userns', append_rows=self.userns_rows(rows=rows))

    def test_userns_rejects_duplicate_or_additional_export(self):
        for rows in (
            self.USERNS_ROWS + (self.USERNS_ROWS[0],),
            self.USERNS_ROWS + ('0xdeadbeef\textra\tvmlinux\tEXPORT_SYMBOL\t',),
        ):
            with self.subTest(rows=len(rows)):
                with self.assertRaises(ValueError):
                    self.run_verify(self.userns_config(), profile='ksun-susfs-r4-rc1-userns', append_rows=self.userns_rows(rows=rows))

    def test_userns_rejects_altered_core_row(self):
        with tempfile.TemporaryDirectory() as td:
            image = Path(td) / 'Image'
            image.write_bytes(synthetic_image(self.userns_config()))
            symvers = symvers_file(td, self.verify_mod)
            rows = ['0x00000001\talpha\tvmlinux\tEXPORT_SYMBOL\tcore'] + list(self.USERNS_ROWS)
            symvers.write_text('\n'.join(rows) + '\n')
            with self.assertRaises(ValueError):
                self.verify_mod.verify(image, symvers, 'ksun-susfs-r4-rc1-userns', Path(td) / 'kernel.config')

    def test_userns_rejects_r4_off_config(self):
        with self.assertRaises(ValueError):
            self.run_verify(self.r4_config(), profile='ksun-susfs-r4-rc1-userns', append_rows=self.userns_rows())

    def test_userns_rejects_conflicting_disabled_user_ns(self):
        config = self.userns_config() + '# CONFIG_USER_NS is not set\n'
        with self.assertRaises(ValueError):
            self.run_verify(config, profile='ksun-susfs-r4-rc1-userns', append_rows=self.userns_rows())

    def test_r4_rejects_userns_config(self):
        with self.assertRaises(ValueError):
            self.run_verify(self.userns_config(), profile='ksun-susfs-r4-rc1', append_rows=self.userns_rows())

    R5 = 'ksun-susfs-r5-rc1'

    def r5_config(self):
        return self.userns_config(extra=('CONFIG_HMBIRD_SCHED=y', 'CONFIG_TCP_CONG_BBR3=y'))

    def test_r5_only_accepts_integrated_candidate(self):
        config = self.r5_config()
        self.run_verify(config, profile=self.R5, append_rows=self.USERNS_ROWS)
        with self.assertRaisesRegex(ValueError, 'CONFIG_HMBIRD_SCHED'):
            self.run_verify(self.userns_config(), profile=self.R5, append_rows=self.USERNS_ROWS)
        older = ('baseline', 'features', 'features-guard', 'features-bbr3',
                 'ksun-susfs-r4-rc1-userns') + self.verify_mod.ROOT_PROFILES
        for profile in older:
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                self.run_verify(config, profile=profile, append_rows=self.USERNS_ROWS)

    def r6_config(self):
        cfg = self.r5_config().replace('180000', '200000').replace(
            '18.0.0 r510928', '20.0.0 r547379').replace(
            'CONFIG_LTO_NONE=y', 'CONFIG_LTO_CLANG_THIN=y').replace(
            'CONFIG_DEFAULT_CUBIC=y', 'CONFIG_DEFAULT_BBR3=y').replace(
            'CONFIG_DEFAULT_TCP_CONG="cubic"', 'CONFIG_DEFAULT_TCP_CONG="bbr3"')
        cfg += 'CONFIG_TCP_CONG_CUBIC=y\nCONFIG_LTO_CLANG=y\nCONFIG_CC_OPTIMIZE_FOR_PERFORMANCE=y\n'
        return cfg

    def test_r7_requires_all_defaults_and_preserves_r6_gates(self):
        profile = 'ksun-susfs-r7-rc1'
        cfg = self.r6_config().replace('CONFIG_IP_SET_MAX=256', 'CONFIG_IP_SET_MAX=65534')
        added = ('CONFIG_USBADB_GATE=y', 'CONFIG_USB_F_FS=y', 'CONFIG_MQ_IOSCHED_ADIOS=y',
                 'CONFIG_MQ_IOSCHED_DEFAULT_ADIOS=y')
        cfg += '\n'.join(added) + '\n'
        self.run_verify(cfg, profile=profile, append_rows=self.USERNS_ROWS)
        for item in added + ('CONFIG_DEFAULT_BBR3=y', 'CONFIG_MODULE_SIG_PROTECT=y',
                             'CONFIG_HMBIRD_SCHED=y', 'CONFIG_IP_SET_MAX=65534',
                             'CONFIG_OPLUS_SDP_900MA=y', 'CONFIG_ARM64_ERRATUM_4118414=y'):
            with self.subTest(item=item), self.assertRaises(ValueError):
                self.run_verify(cfg.replace(item, ''), profile=profile, append_rows=self.USERNS_ROWS)
        with self.assertRaises(ValueError):
            self.run_verify(self.r6_config(), profile=profile, append_rows=self.USERNS_ROWS)
        with self.assertRaises(ValueError):
            self.run_verify(cfg, profile='ksun-susfs-r6-rc1', append_rows=self.USERNS_ROWS)

    def test_r6_is_not_interchangeable_with_phone_tested_r5(self):
        profile = 'ksun-susfs-r6-rc1'
        cfg = self.r6_config()
        self.run_verify(cfg, profile=profile, append_rows=self.USERNS_ROWS)
        for bad in (self.r5_config(), cfg.replace('r547379', 'r510928'),
                    cfg.replace('CONFIG_CFI_CLANG=y', ''), cfg.replace('CLANG_THIN=y', 'CLANG_FULL=y'),
                    cfg.replace('"bbr3"', '"cubic"'), cfg.replace('CONFIG_TCP_CONG_CUBIC=y', ''),
                    cfg.replace('CONFIG_LTO_CLANG=y\n', ''),
                    cfg.replace('CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE=y\n', ''),
                    cfg.replace('CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE=y', 'CONFIG_CC_OPTIMIZE_FOR_SIZE=y')):
            with self.subTest(bad=bad[-60:]), self.assertRaises(ValueError):
                self.run_verify(bad, profile=profile, append_rows=self.USERNS_ROWS)
        with self.assertRaises(ValueError):
            self.run_verify(cfg, profile=self.R5, append_rows=self.USERNS_ROWS)

    def test_r5_rejects_missing_or_changed_config(self):
        config = self.r5_config()
        for required, replacement in (
            ('CONFIG_HMBIRD_SCHED=y', ''),
            ('CONFIG_HMBIRD_SCHED=y', '# CONFIG_HMBIRD_SCHED is not set'),
            ('CONFIG_HMBIRD_SCHED=y', 'CONFIG_HMBIRD_SCHED=m'),
            ('CONFIG_TCP_CONG_BBR3=y', ''),
            ('CONFIG_TCP_CONG_BBR3=y', 'CONFIG_TCP_CONG_BBR3=m'),
            ('CONFIG_USER_NS=y', '# CONFIG_USER_NS is not set'),
            ('CONFIG_DEFAULT_TCP_CONG="cubic"', 'CONFIG_DEFAULT_TCP_CONG="bbr3"'),
            ('CONFIG_TCP_CONG_BBR=y', '# CONFIG_TCP_CONG_BBR is not set'),
            ('CONFIG_LTO_NONE=y', 'CONFIG_LTO_CLANG_THIN=y'),
        ):
            with self.subTest(required=required, replacement=replacement):
                with self.assertRaisesRegex(ValueError, required.partition('=')[0]):
                    self.run_verify(config.replace(required, replacement), profile=self.R5,
                                    append_rows=self.USERNS_ROWS)

    def test_r5_preserves_export_table_and_tag_gates(self):
        config = self.r5_config()
        for rows, error in (
            (self.USERNS_ROWS[1:], 'USER_NS export'),
            (self.USERNS_ROWS + self.USERNS_ROWS[:1], 'USER_NS export'),
            (self.USERNS_ROWS + ('0x00000001\textra\tvmlinux\tEXPORT_SYMBOL\t',), 'export table'),
        ):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, error):
                self.run_verify(config, profile=self.R5, append_rows=rows)
        with self.assertRaisesRegex(ValueError, 'missing KSUN v3.5.0 release tag'):
            self.run_verify(config, profile=self.R5, append_rows=self.USERNS_ROWS, tag=b'v0.0.1\0')

    def test_r5_cli_name_and_local_packager_allowlist(self):
        help_text = subprocess.check_output(['python3', str(VERIFY_PATH), '--help'], text=True)
        self.assertIn(self.R5, help_text)
        # Missing input: reach the Image check but never fetch sources or package anything.
        with tempfile.TemporaryDirectory() as td:
            result = subprocess.run(['bash', str(TARGET / 'pack-ak3.sh'), td + '/Image',
                                     td + '/out.zip', self.R5], text=True, capture_output=True)
        self.assertIn('Image not found', result.stderr)

    def test_r6_packager_recognizes_distinct_profile(self):
        with tempfile.TemporaryDirectory() as td:
            result = subprocess.run(['bash', str(TARGET / 'pack-ak3.sh'), td + '/Image',
                                     td + '/new.zip', 'ksun-susfs-r6-rc1'], text=True, capture_output=True)
        self.assertIn('Image not found', result.stderr)

    def test_workflow_fragment_composition(self):
        text=(REPO/'.github/workflows/oos17-baseline.yml').read_text()
        for needle in ('"$PROFILE" == ksun-susfs-r3-rc1','cat "$target/ttl-hl.fragment"','cat "$target/ipset.fragment"','cat "$target/nat6.fragment"','_r3-rc1.zip'):
            self.assertIn(needle,text)
        with tempfile.TemporaryDirectory() as td:
            lines=[]
            for name in ('ksun-susfs','pie','fq-pie','tmpfs','cake','ttl-hl','ipset','nat6'):
                lines += (TARGET/(name+'.fragment')).read_text().splitlines()
            lines=['CONFIG_SYSTEM_TRUSTED_KEYS="certs/op13-r43.pem"']+lines+['CONFIG_LOCALVERSION="-Liki4Kernel-4k"']
            self.assertEqual(len(lines),len(set(lines)))
            for needle in ('CONFIG_NET_SCH_CAKE=y','CONFIG_IP_NF_TARGET_TTL=y','CONFIG_IP_SET_MAX=256','CONFIG_IP6_NF_TARGET_MASQUERADE=y'):
                self.assertIn(needle,lines)

BOOT_HDR = struct.Struct('<8s9I1536sI')


def make_stock_boot(path, total_size, kernel=b'old-kernel', os_version=0x0F010202,
                    cmdline=b'androidboot.hardware=qcom testcmd=1', header_version=4,
                    ramdisk_size=0):
    header_size = 1584
    cmd = cmdline + b'\0' * (1536 - len(cmdline))
    hdr = BOOT_HDR.pack(b'ANDROID!', len(kernel), ramdisk_size, os_version, header_size,
                        0, 0, 0, 0, header_version, cmd, 4096)
    data = bytearray(total_size)
    data[:len(hdr)] = hdr
    data[4096:4096 + len(kernel)] = kernel
    avb0 = 4096 + ((len(kernel) + 4095) // 4096) * 4096
    data[avb0:avb0 + 4] = b'AVB0'
    data[-64:-60] = b'AVBf'
    path.write_bytes(data)
    return bytes(data)


def parse_v4_header(data):
    fields = BOOT_HDR.unpack(data[:BOOT_HDR.size])
    return {
        'magic': fields[0], 'kernel_size': fields[1], 'ramdisk_size': fields[2],
        'os_version': fields[3], 'header_size': fields[4], 'header_version': fields[9],
        'cmdline': fields[10].split(b'\0', 1)[0], 'signature_size': fields[11],
    }


class PackBootTest(unittest.TestCase):
    def run_pack(self, stock, image, out):
        return subprocess.run(['python3', str(PACK_BOOT), str(stock), str(image), str(out)],
                              text=True, capture_output=True)

    def test_repacks_v4_boot_and_strips_stale_avb_records(self):
        with tempfile.TemporaryDirectory() as td:
            stock = Path(td) / 'stock.img'
            image = Path(td) / 'Image'
            out = Path(td) / 'out.img'
            original = make_stock_boot(stock, 96 * 1024 * 1024)
            replacement = b'NEW-KSUN-IMAGE' * 517
            image.write_bytes(replacement)
            result = self.run_pack(stock, image, out)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = out.read_bytes()
            self.assertEqual(len(data), len(original))
            hdr = parse_v4_header(data)
            self.assertEqual(hdr['magic'], b'ANDROID!')
            self.assertEqual(hdr['header_version'], 4)
            self.assertEqual(hdr['header_size'], 1584)
            self.assertEqual(hdr['ramdisk_size'], 0)
            self.assertEqual(hdr['signature_size'], 0)
            self.assertEqual(hdr['os_version'], 0x0F010202)
            self.assertEqual(hdr['cmdline'], b'androidboot.hardware=qcom testcmd=1')
            self.assertEqual(hdr['kernel_size'], len(replacement))
            self.assertEqual(data[4096:4096 + len(replacement)], replacement)
            outside = data[:4096] + data[4096 + len(replacement):]
            self.assertNotIn(b'AVB0', outside)
            self.assertNotIn(b'AVBf', outside)

    def test_rejects_non_v4_ramdisk_and_oversized_image(self):
        with tempfile.TemporaryDirectory() as td:
            stock = Path(td) / 'stock.img'
            image = Path(td) / 'Image'
            out = Path(td) / 'out.img'
            make_stock_boot(stock, 16384, header_version=3)
            image.write_bytes(b'x')
            self.assertNotEqual(self.run_pack(stock, image, out).returncode, 0)
            make_stock_boot(stock, 16384, ramdisk_size=1)
            self.assertNotEqual(self.run_pack(stock, image, out).returncode, 0)
            make_stock_boot(stock, 8192)
            image.write_bytes(b'x' * 8192)
            self.assertNotEqual(self.run_pack(stock, image, out).returncode, 0)


class PipelineStaticTest(unittest.TestCase):
    def test_workflow_exposes_and_uses_ksun_susfs_profile(self):
        text = (REPO / '.github/workflows/oos17-baseline.yml').read_text()
        self.assertIn('ksun-susfs', text)
        self.assertIn('apply-ksun-susfs.sh', text)
        self.assertIn('ksun-susfs.fragment', text)
        self.assertIn('--profile "$PROFILE"', text)
        self.assertIn('pack-ak3.sh', text)
        self.assertIn('manifest_16683816.xml', text)
        self.assertIn('cfe96e1b603c6dbc4e916e54e30ef4b984326e0a', text)
        self.assertIn('Liki4Kernel_OP13_A17_300_android15-6.6.118_KSUN_33808_SuSFS_v2.4.0.zip', text)

    def test_cake_is_diagnostic_and_not_routed_to_zip_or_feature_patches(self):
        text = (REPO / '.github/workflows/oos17-baseline.yml').read_text()
        self.assertIn("if: ${{ inputs.profile != 'baseline' && !startsWith(inputs.profile, 'ksun-susfs') }}", text)
        self.assertIn('if [[ "$PROFILE" == ksun-susfs* && "$PROFILE" != ksun-susfs-cake ]]; then\n            zip_name=', text)
        self.assertNotIn('zip_name=${zip_name%.zip}_CAKE_rc1.zip', text)
        self.assertIn("if: ${{ !startsWith(inputs.profile, 'ksun-susfs') || inputs.profile == 'ksun-susfs-cake' }}\n        with:", text)
        self.assertIn("if: startsWith(inputs.profile, 'ksun-susfs') && inputs.profile != 'ksun-susfs-cake'\n        with:", text)
        self.assertNotIn('SuSFS_v2.4.0*.zip', text)

    def test_apply_script_pins_and_zero_reject_integration(self):
        text = (TARGET / 'apply-ksun-susfs.sh').read_text()
        for needle in (PIN_KSUN, PIN_SUSFS, 'f8c9af19332c8a8eccce14dee8f364cefcea7c0165d96424026a1d8bdc1f07fe',
                       'd886c2647981a3afe92e2200feb43f2e644675235786fae6e6c2309605e247ad',
                       'patches/ksun-33808-susfs-v2.4.0.patch', '--fuzz=0', '--fuzz=1',
                       'KSU_VERSION_FALLBACK := 33808', 'KSU_VERSION_TAG_FALLBACK := v3.5.0'):
            self.assertIn(needle, text)

    def test_fragment_contains_only_effective_ksu_config_lines(self):
        lines = (TARGET / 'ksun-susfs.fragment').read_text().splitlines()
        self.assertEqual(set(lines), set(KSUN_CONFIG))
        self.assertEqual(len(lines), len(KSUN_CONFIG))

    def test_tmpfs_fragment_exact_lines(self):
        self.assertEqual((TARGET / 'tmpfs.fragment').read_text().splitlines(),
                         ['CONFIG_TMPFS_XATTR=y', 'CONFIG_TMPFS_POSIX_ACL=y'])

    def test_ttl_hl_fragment_exact_lines(self):
        self.assertEqual((TARGET / 'ttl-hl.fragment').read_text().splitlines(),
                         ['CONFIG_IP_NF_TARGET_TTL=y', 'CONFIG_IP6_NF_TARGET_HL=y'])

    def test_nat6_fragment_exact_lines(self):
        self.assertEqual((TARGET / 'nat6.fragment').read_text().splitlines(), ['CONFIG_IP6_NF_NAT=y', 'CONFIG_IP6_NF_TARGET_MASQUERADE=y'])

    def test_ipset_fragment_exact_entries_and_limit(self):
        lines = [
            line for line in (TARGET / 'features.fragment').read_text().splitlines()
            if line.startswith(('CONFIG_IP_SET', 'CONFIG_NETFILTER_XT_SET'))
        ]
        expected = ['CONFIG_IP_SET_MAX=256' if line == 'CONFIG_IP_SET_MAX=65534' else line for line in lines]
        self.assertEqual(len(expected), 19)
        self.assertEqual((TARGET / 'ipset.fragment').read_text().splitlines(), expected)

    def test_qemu_ksun_probe_and_packaging_scripts_exist(self):
        qemu = (TARGET / 'qemu/ksun-init.c').read_text()
        run = (TARGET / 'qemu/run.sh').read_text()
        ak3 = (TARGET / 'pack-ak3.sh').read_text()
        self.assertIn('CMD_SUSFS_SHOW_VERSION', qemu)
        self.assertIn('0xDEADBEEF', qemu)
        self.assertIn('0xFAFAFAFA', qemu)
        self.assertIn('OP13-KSUN-SUSFS-PASSED', qemu)
        self.assertIn('{smoke|btf|ksun|pie|fq-pie|tmpfs|cake}', run)
        self.assertIn('OP13-KSUN-SUSFS-PASSED', run)
        self.assertIn('e1e9dce98430c5c6f231f7094a8c7f4ecaf50948', ak3)
        self.assertIn('OP13-6.6.118_A17_300.txt', ak3)
        self.assertIn('zipfile', ak3)


if __name__ == '__main__':
    unittest.main()


class WorkflowZipNamingTest(unittest.TestCase):
    """Evaluate the workflow's zip naming elif chain in order, like bash does."""

    def zip_suffix(self, profile):
        text = (REPO / '.github/workflows/oos17-baseline.yml').read_text()
        chain = re.findall(
            r'(?:if|elif) \[\[ ([^\]]*?) \]\]; then\n\s+zip_name=\$\{zip_name%\.zip\}(_[^\s]+\.zip)',
            text)
        self.assertTrue(chain, 'naming chain not found')
        for condition, suffix in chain:
            names = re.findall(r'\$PROFILE" == ([\w.-]+)', condition)
            if profile in names or (profile.startswith('ksun-susfs') and 'ksun-susfs*' in condition):
                return suffix
        return None

    def test_r4_workflow_zip_suffix(self):
        self.assertEqual(self.zip_suffix('ksun-susfs-r4-rc1'), '_r4-rc1.zip')

    def test_userns_workflow_zip_suffix(self):
        self.assertEqual(self.zip_suffix('ksun-susfs-r4-rc1-userns'), '_r4-rc1-userns.zip')

    def test_each_profile_gets_its_own_zip_name(self):
        expected = {
            'ksun-susfs-pie': '_PIE_rc1.zip',
            'ksun-susfs-fq-pie': '_FQ-PIE_rc1.zip',
            'ksun-susfs-tmpfs': '_TMPFS_rc1.zip',
            'ksun-susfs-r2-rc1': '_r2-rc1.zip',
            'ksun-susfs-r2-ttl-hl': '_r2-TTL-HL_rc1.zip',
            'ksun-susfs-r2-ipset': '_r2-IPSET_rc1.zip',
            'ksun-susfs-r2-nat6': '_r2-NAT6_rc1.zip',
            'ksun-susfs-r3-rc1': '_r3-rc1.zip',
        }
        for profile, suffix in expected.items():
            with self.subTest(profile=profile):
                self.assertEqual(self.zip_suffix(profile), suffix)
