"""在 report.py 相同的 uv 环境中运行。无需联网。"""
import unittest
from pathlib import Path
from types import SimpleNamespace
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
        with patch.object(report, "read_icons", return_value={images["neck:12"][0].as_posix(): b"bytes"}), \
                patch.object(report, "thumb", return_value="pic"):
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

    def test_snapshot_logo_precedence_and_fallback(self):
        with patch.object(report, "git", return_value=b"logo") as read:
            self.assertEqual(report.snapshot_logo("sha", {report.OLD_LOGO}), b"logo")
            read.assert_called_with("show", "sha:cli/review/logo.png")
            report.snapshot_logo("sha", {report.LOGO, report.OLD_LOGO})
            read.assert_called_with("show", "sha:assets/logo/project/logo.png")
            self.assertEqual(report.snapshot_logo("sha", set()), report.PROJECT_LOGO.read_bytes())

    def test_old_catalog_and_legacy_icon_preference(self):
        self.assertEqual(report.catalog_path({report.OLD_CATALOG}), report.OLD_CATALOG)
        self.assertEqual(report.catalog_path({report.CATALOG, report.OLD_CATALOG}), report.CATALOG)
        with self.assertRaises(ValueError):
            report.catalog_path(set())
        entry = {"key": "body:12"}
        spec = dict(title="迁移", summary="摘要", groups=[dict(name="分组", items=[entry])])
        paths = [Path("12_裙子.png"), Path("12_长袍.png")]
        self.rows["body:12"]["source_type"] = ""
        old = {"body:12": {"name_cn": "原名", "name_en": ""}}
        with patch.object(report, "read_icons", return_value={paths[1].name: b"bytes"}), \
                patch.object(report, "thumb", return_value="pic"):
            report.prepare(spec, self.rows, {"body:12": paths}, old, "owner/repo", "a" * 40,
                           preferences={"body:12": "长袍"}, fields=True)
        self.assertEqual(entry["source"], "未定")
        self.assertEqual(entry["old"], "原名")
        self.assertIn(("name_en", '""', "无此字段"), entry["changes"])
        self.assertIn(("source_type", "无此字段", '""'), entry["changes"])
        notes = report.markdown(spec, "owner/repo", "a" * 40, "v", "时间", path=report.OLD_CATALOG,
                                generated="生成时间")
        self.assertIn(report.OLD_CATALOG, notes)
        self.assertIn("报告生成 生成时间", notes)
        self.assertIn("<code>source_type</code>", notes)

    def test_field_only_changes(self):
        args = SimpleNamespace(review=None, since="baseline", fields=True)
        old = {**self.rows, "neck:12": {**self.rows["neck:12"], "source_type": ""}}
        with patch.object(report, "revision"), patch.object(report, "catalog", return_value=old):
            spec, _ = report.select(args, self.rows, {})
            self.assertEqual(spec["groups"][0]["items"], [{"key": "neck:12"}])
            args.fields = False
            spec, _ = report.select(args, self.rows, {})
            self.assertEqual(spec["groups"][0]["items"], [])

    def test_release_summary_uses_representative_image(self):
        spec, _ = self.prepare(dict(key="body:12"), dict(key="neck:12"))
        notes = report.markdown(spec, "owner/repo", "a" * 40, "v", "time", brief=True)
        self.assertIn("完整 **2 条**", notes)
        self.assertIn("neck:12", notes)
        self.assertNotIn("body:12", notes)

    def test_batch_binary_and_invalid_object(self):
        with patch.object(report.subprocess, "check_output", return_value=b"id blob 3\nx\ny\nid blob 1\nz\n"):
            self.assertEqual(report.read_icons("a", ["1", "2"]), {"1": b"x\ny", "2": b"z"})
        for invalid in (b"path missing\n", b"id blob 3\nx\n"):
            with patch.object(report.subprocess, "check_output", return_value=invalid), self.assertRaises(ValueError):
                report.read_icons("a", ["path"])

    def test_timestamp_uses_committer_and_beijing(self):
        with patch.object(report, "git", return_value=b"57601\n") as read:
            self.assertEqual(report.snapshot_time("sha").strftime("%Y%m%d-%H%M%S"), "19700102-000001")
            read.assert_called_once_with("show", "-s", "--format=%ct", "sha")


if __name__ == "__main__":
    unittest.main()
