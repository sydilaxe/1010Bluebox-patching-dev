"""Tests for the patch table and the command-line patcher.

    python3 -m unittest discover -s tests -v
    BLUEBOX_BIN=/path/to/official/BLUEBOX.BIN python3 -m unittest discover -s tests -v

Without BLUEBOX_BIN the firmware tests are skipped: everything else runs on synthetic data. Capstone
(pip install capstone) checks that every code edit decodes to the instruction patches.json says.
"""
import hashlib
import json
import os
import random
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import patch_bluebox as pb  # noqa: E402

M = pb.load_manifest()
BASE = int(M["base"], 16)
FIRMWARE = os.environ.get("BLUEBOX_BIN")

try:
    import capstone
except ImportError:  # the decode test says so rather than passing quietly
    capstone = None


def sites():
    for p in M["patches"]:
        a = int(p["address"], 16)
        yield a, bytes.fromhex(p["old"]), bytes.fromhex(p["new"]), p


class Table(unittest.TestCase):
    def test_each_site_is_well_formed(self):
        for a, old, new, p in sites():
            with self.subTest(p["address"]):
                self.assertEqual(len(old), len(new))
                self.assertNotEqual(old, new)
                self.assertGreaterEqual(a, BASE)
                self.assertLessEqual(a - BASE + len(old), M["size"])
                self.assertTrue(p["what"].strip())
                if "asm_old" in p:
                    self.assertEqual(a % 2, 0, "Thumb code is on 2-byte steps")

    def test_no_two_sites_overlap(self):
        spans = sorted((a, a + len(old)) for a, old, _, _ in sites())
        for (a0, e0), (a1, _) in zip(spans, spans[1:]):
            self.assertLessEqual(e0, a1, "%#x overlaps %#x" % (a0, a1))

    def test_code_edits_decode_as_stated(self):
        if capstone is None:
            self.skipTest("capstone not installed")
        md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB | capstone.CS_MODE_MCLASS)
        norm = lambda s: " ".join(s.replace(",", ", ").split())  # noqa: E731
        for a, old, new, p in sites():
            if "asm_old" not in p:
                continue
            for code, want in ((old, p["asm_old"]), (new, p["asm_new"])):
                with self.subTest(p["address"], want=want):
                    ins = list(md.disasm(code, a))
                    self.assertEqual(len(ins), 1)
                    self.assertEqual(sum(i.size for i in ins), len(code))
                    self.assertEqual(norm(ins[0].mnemonic + " " + ins[0].op_str), norm(want))

    def test_version_labels_point_at_the_new_text(self):
        text = [p for p in M["patches"] if bytes.fromhex(p["new"]).startswith(M["shows"].encode() + b"\0")]
        self.assertEqual(len(text), 1, "one site writes the shown version, NUL-terminated")
        where = int(text[0]["address"], 16)
        self.assertEqual(bytes.fromhex(text[0]["old"]), b"\0" * len(bytes.fromhex(text[0]["old"])),
                         "the text goes only where the official file has nothing")
        labels = [p for p in M["patches"] if p["group"] == "Version" and p is not text[0]]
        self.assertEqual(len(labels), 3)
        for p in labels:
            self.assertEqual(int.from_bytes(bytes.fromhex(p["new"]), "little"), where)
            self.assertEqual(int.from_bytes(bytes.fromhex(p["old"]), "little"), 0x08146BD0,
                             "each label pointed at the official \"1.5.2\"")

    def test_the_official_version_string_is_left_alone(self):
        # its last byte is also the "2" in option lists and a keypad (linker tail merging)
        for a, old, _, p in sites():
            with self.subTest(p["address"]):
                self.assertFalse(a < 0x08146BD6 and a + len(old) > 0x08146BD0)

    def test_patcher_html_matches_the_table(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build_html.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


def synthetic():
    """A random file with the official bytes at every site, and a manifest naming its hash."""
    rnd = random.Random(1)
    data = bytearray(rnd.getrandbits(8) for _ in range(M["size"]))
    for a, old, _, _ in sites():
        data[a - BASE:a - BASE + len(old)] = old
    m = dict(M, stock_sha256=hashlib.sha256(data).hexdigest())
    return bytes(data), m


class Patcher(unittest.TestCase):
    def test_patch_then_restore_gives_the_original(self):
        data, m = synthetic()
        self.assertEqual(pb.identify(data, m), "stock")
        out = pb.convert(data, m, restore=False)
        self.assertEqual(pb.identify(out, m), "patched")
        self.assertEqual(sum(x != y for x, y in zip(data, out)),
                         sum(sum(o != n for o, n in zip(old, new)) for _, old, new, _ in sites()))
        self.assertEqual(pb.convert(out, m, restore=True), data)

    def test_refuses_what_it_shouldnt_touch(self):
        data, m = synthetic()
        out = pb.convert(data, m, restore=False)
        with self.assertRaises(ValueError):
            pb.convert(data, m, restore=True)        # official: nothing to restore
        with self.assertRaises(ValueError):
            pb.convert(out, m, restore=False)        # already patched
        other = bytearray(data)
        other[12345] ^= 0xFF
        self.assertIsNone(pb.identify(bytes(other), m))
        with self.assertRaises(ValueError):
            pb.convert(bytes(other), m, restore=False)
        self.assertIsNone(pb.identify(data[:-1], m))
        # patched, then changed elsewhere: not this patch's output any more
        changed = bytearray(out)
        changed[54321] ^= 0xFF
        self.assertIsNone(pb.identify(bytes(changed), m))


@unittest.skipUnless(FIRMWARE, "set BLUEBOX_BIN to the official desktop 1.5.2 BLUEBOX.BIN")
class RealFirmware(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(FIRMWARE, "rb") as f:
            cls.data = f.read()

    def test_it_is_the_official_file(self):
        self.assertEqual(pb.identify(self.data, M), "stock")

    def test_round_trip(self):
        out = pb.convert(self.data, M, restore=False)
        self.assertEqual(pb.identify(out, M), "patched")
        self.assertEqual(pb.convert(out, M, restore=True), self.data)

    def test_screens_read_the_new_version_and_the_lists_keep_their_2(self):
        out = pb.convert(self.data, M, restore=False)

        def u32(a):
            return int.from_bytes(out[a - BASE:a - BASE + 4], "little")

        def cstr(a):
            o = a - BASE
            return out[o:out.index(b"\0", o)].decode()

        for lit in (0x081315A0, 0x0813A1F4, 0x08141AB4):
            self.assertEqual(cstr(u32(lit)), M["shows"])
        self.assertEqual(cstr(0x08146BD0), "1.5.2")
        for table in (0x0814BF54, 0x0814C790):   # option lists / keypad: "1", "2", "3", ...
            self.assertEqual([cstr(u32(table + 4 * k)) for k in (-1, 0, 1)], ["1", "2", "3"])

    def test_the_gap_for_the_text_is_empty_and_unreferenced(self):
        text = next(p for p in M["patches"] if p["group"] == "Version" and "asm_old" not in p
                    and bytes.fromhex(p["new"]).startswith(M["shows"].encode()))
        a = int(text["address"], 16)
        self.assertFalse(any(self.data[0x0808A0D0 - BASE:0x080E0000 - BASE]))
        for o in range(0, len(self.data) - 3, 4):   # aligned words: literal pools and tables
            v = int.from_bytes(self.data[o:o + 4], "little")
            self.assertFalse(a <= v < a + 8, "something at %#x points into the text's place" % (o + BASE))


if __name__ == "__main__":
    unittest.main()
