"""在 report.py 相同的 uv 环境中运行。无需联网。"""
import unittest
from pathlib import Path
from unittest.mock import patch

import report


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.rows = {
            "neck:12": dict(name_cn="【待标】", source_type="other", internal_name="Shared"),
            "body:12": dict(name_cn="裙子", source_type="season", internal_name="Shared"),
        }

    def prepare(self, *entries):
        spec = dict(title="校对", summary="复核", groups=[dict(name="分组", items=entries)])
        images = {"neck:12": [Path("assets/cosmetic/image/neck/12_带 #号.png")]}
        with patch.object(report, "git", return_value=b"bytes"), patch.object(report, "thumb", return_value="pic"):
            raw = report.prepare(spec, self.rows, images, {}, "owner/repo", "a" * 40)
        return spec, raw

    def test_disjoint_keys_and_raw_paths(self):
        spec, raw = self.prepare(dict(key="neck:12", primary="body", proposal="候选|名称"),
                                 dict(key="body:12"))
        self.assertEqual(len(raw), 1)
        url = next(iter(raw))
        self.assertIn("/" + "a" * 40 + "/assets/cosmetic/image/neck/12_", url)
        self.assertIn("%20%23", url)
        notes = report.markdown(spec, "owner/repo", "a" * 40, "test", "time")
        self.assertIn("身体 · 裙子", notes)
        self.assertIn(r"候选\|名称", notes)
        self.assertIn("缺图", notes)
        self.assertEqual(notes.count("<img "), 1)
        self.assertNotIn("data:image", notes)

    def test_reject_invalid_evidence_and_stale_keys(self):
        for entries in [
            [dict(key="neck:12", name="已经改名")],
            [dict(key="body:1")],
            [dict(key="body:12"), dict(key="body:12")],
            [dict(key="body:12", links=[["本地", "file:///private"]])],
            [dict(key="body:12", primary="body")],
        ]:
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                self.prepare(*entries)

    def test_reject_unrelated_primary(self):
        self.rows["body:12"]["internal_name"] = "Different"
        with self.assertRaises(ValueError):
            self.prepare(dict(key="neck:12", primary="body"))


if __name__ == "__main__":
    unittest.main()
