"""校验多图保留、来源索引与跨部位冲突。"""
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cli.commands.clean_icons import handle_clean_icons
from core.audit import audit
from core.sources import index_sources, SOURCES


class AuditTests(unittest.TestCase):
    def test_clean_only_identical_pending(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "hair").mkdir()
            for number in ("1", "2"):
                (root / "hair" / f"{number}_正式.png").write_bytes(b"1")
                (root / "hair" / f"{number}_【待标】.png").write_bytes(number.encode())
            (root / "hair/1_【待标】_2.png").write_bytes(b"1")
            args = Namespace(image_dir=root, json=root / "cosmetic.json", dry_run=False)
            with redirect_stdout(StringIO()):
                self.assertEqual(handle_clean_icons(args), 0)
            self.assertFalse((root / "hair/1_【待标】.png").exists())
            self.assertTrue((root / "hair/2_【待标】.png").exists())
            rows = [{"id": 2, "name_cn": "正式"}]
            issues = audit({"hair": rows, "feet": rows}, root)["issues"]
            self.assertEqual(issues["variants"], ["hair:2"])
            self.assertEqual(issues["missing"], ["feet:2"])
            self.assertEqual(set(issues["cross"]), {"hair:2", "feet:2"})
            self.assertEqual(issues["orphans"], ["hair:1"])

    def test_sources_are_unambiguous(self):
        group = dict(type="event", display_cn="彩虹日", keywords_cn=["彩虹日", "彩虹"], keys=["color_23"])
        with self.assertRaises(ValueError):
            index_sources({"first": group, "second": group})
        self.assertEqual(SOURCES["rainbow_23"], SOURCES["color_23"])
        self.assertEqual(SOURCES["color_26"], SOURCES["color_21"])
