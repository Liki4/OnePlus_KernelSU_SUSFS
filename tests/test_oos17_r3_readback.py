import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile


CHECK = Path(__file__).resolve().parents[1] / "experimental/oos17-6.6.118/check-r3-readback.py"


class PhoneReadbackTest(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("check_r3_readback", CHECK)
        self.check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.check)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.boot = Path(tmp.name) / "boot.img"
        self.zip = Path(tmp.name) / "package.zip"
        self.image = b"tested payload"
        self.make_zip("ksun-susfs-r3-rc1")
        header = bytearray(4096)
        header[:8] = b"ANDROID!"
        struct.pack_into("<I", header, 8, len(self.image))
        struct.pack_into("<I", header, 20, 1584)
        struct.pack_into("<I", header, 40, 4)
        with self.boot.open("wb") as f:
            f.write(header + self.image + b"different container padding")
            f.truncate(100663296)

    def make_zip(self, profile):
        with zipfile.ZipFile(self.zip, "w") as pkg:
            pkg.writestr("OP13-6.6.118_A17_202.txt", f"profile={profile}\n")
            pkg.writestr("Image", self.image)

    def test_repacked_container_can_differ_but_kernel_must_match(self):
        self.check.verify(self.zip, self.boot)
        with self.boot.open("r+b") as f:
            f.seek(4096)
            f.write(b"x")
        with self.assertRaises(ValueError):
            self.check.verify(self.zip, self.boot)

    def test_sibling_reference_rejected_even_if_payload_matches(self):
        self.make_zip("ksun-susfs-r2-nat6")
        with self.assertRaises(ValueError):
            self.check.verify(self.zip, self.boot)

    def test_truncated_partition_rejected_even_if_kernel_present(self):
        with self.boot.open("r+b") as f:
            f.truncate(8192)
        with self.assertRaises(ValueError):
            self.check.verify(self.zip, self.boot)

    def test_wrong_header_version_rejected(self):
        with self.boot.open("r+b") as f:
            f.seek(40)
            f.write(struct.pack("<I", 3))
        with self.assertRaises(ValueError):
            self.check.verify(self.zip, self.boot)
