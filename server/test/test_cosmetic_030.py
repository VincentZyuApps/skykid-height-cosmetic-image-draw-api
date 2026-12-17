"""装扮映射、同步及本批迁移回归。所有写入只发生在临时目录。"""
from __future__ import annotations

import argparse
import io
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from importlib import import_module
from pathlib import Path
from unittest.mock import patch

from cli.commands import diff, sync
from cli.utils import fnv1a_32
from cosmetic_core import __version__
from cosmetic_core.lookup import build_index
from cosmetic_core.schema import FIELDS, PENDING, SOURCES, SOURCE_TYPES, build_record, check_unique, normalize
from cosmetic_core.storage import atomic_write, digest, encode

migration = import_module("scripts.20261218.migrate_cosmetic_030")
ROOT = migration.ROOT


def outfit(item_id=1, source="追光季", body="雨伞"):
    return build_record({"id": item_id, "internal_name": "Umbrella_A"}, "season", source, body)


class RecordTests(unittest.TestCase):
    def test_reviewed_event_prefixes_keep_previous_names(self):
        data = migration.read(migration.TARGET)
        legacy = migration.read(migration.CORE / "legacy_lookup.json")
        self.assertEqual(SOURCES["sanrio_24"][:2], ["event", "三丽鸥大耳狗"])
        for slot, names in {"hair": ["发型"], "hat": ["头饰", "耳饰", "茶杯"], "neck": ["领结"],
                            "prop": ["抱枕"], "wing": ["斗篷"]}.items():
            index = build_index(data[slot], legacy[slot])
            for name in names:
                row = index["大耳狗" + name]
                self.assertIs(row, index["三丽鸥大耳狗" + name])
                self.assertEqual((row["source_type"], row["name_cn_source"]), ("event", "三丽鸥大耳狗"))
        props = build_index(data["prop"], legacy["prop"])
        for name in ("毛绒玩偶", "柔软爱心抱枕", "爱之日柔软爱心抱枕"):
            self.assertIs(props[name], props["3127747591"])
        self.assertEqual(props["3127747591"]["name_cn_source"], "爱之日")

    def test_versions_agree(self):
        project = (ROOT / "pyproject.toml").read_text("utf-8").splitlines()
        self.assertIn(f'version = "{__version__}"', project)

    def test_legacy_and_extensions(self):
        old = dict(id=1, name_cn="雨伞", internal_name="Umbrella_A", name_en="UmbrellaA",
                   season="test", icon="", mesh="", note={"key": 2})
        row = normalize(old)
        self.assertEqual(row["note"], old["note"])
        self.assertEqual(row["name_cn_self"], old["name_cn"])
        self.assertEqual(row["source_type"], "other")
        self.assertNotIn("name_en", row)
        self.assertEqual(normalize(row), row)
        self.assertIs(build_index([old])["umbrellaa"], old)
        for bad in (dict(old, name_en="custom"), dict(row, name_en=""), dict(row, name_cn="冲突"),
                    dict(row, name_en_camel="wrong"), dict(row, source_type="bad"), {"id": 1, "name_cn_self": "伞"}):
            with self.assertRaises(ValueError):
                normalize(bad)
        for body in (PENDING, "", "追光季雨伞"):
            with self.assertRaises(ValueError):
                outfit(body=body)

    def test_other_replaces_only_empty_source_types(self):
        self.assertEqual(SOURCE_TYPES, ("season", "event", "permanent", "collab", "other"))
        current = build_record({"id": 1, "season": "custom", "note": "keep"}, "other", "", "手写名")
        old = dict(current, source_type="")
        self.assertEqual(normalize(old), current)
        self.assertEqual(old["source_type"], "")
        with self.assertRaises(ValueError):
            normalize(dict(old, name_cn="不匹配"))
        with self.assertRaises(ValueError):
            build_record({"id": 2}, "other", "活动", "背饰")
        data, report = diff.compare({"neck": [old]}, [{"name": "New_Item", "type": "neck"}], {})
        self.assertEqual(report["normalized_sources"], [{"slot": "neck", "id": 1}])
        self.assertEqual(data["neck"][0], current)
        self.assertEqual(data["neck"][1]["source_type"], "other")
        self.assertEqual(diff.compare(data, [], {})[1]["summary"]["normalized_sources"], 0)

    def test_slot_scoped_aliases(self):
        a, b = outfit(), outfit(2, "音韵季")
        check_unique({"body": [a], "neck": [a]})
        with self.assertRaises(ValueError):
            check_unique({"body": [a, a]})
        self.assertIs(build_index([a])["雨伞"], a)
        index = build_index([a, b])
        self.assertNotIn("雨伞", index)
        self.assertNotIn("追光季", index)
        self.assertIs(index["追光季雨伞"], a)
        self.assertNotIn("追光季雨伞", build_index([a, outfit(3)]))
        self.assertIs(build_index([a, b], {"雨伞": 2, "1": 2})["1"], a)
        self.assertIs(build_index([a, b], {"雨伞": 2})["雨伞"], b)

    def test_client_recovery_does_not_cross_slots_or_overwrite_names(self):
        name = "CharSkyKid_Body_AP05"
        old = build_record({"id": fnv1a_32(name), "mesh": "keep"}, "", "", "原名")
        item = dict(name=name, type="body", season="season_05", mesh="new")
        data, report = diff.compare({"neck": [old]}, [item], {})
        self.assertEqual(report["summary"]["slot_conflicts"], 1)
        self.assertEqual(data, {"neck": [old]})
        data, report = diff.compare({"neck": [old], "body": [old]}, [item], {})
        self.assertEqual(report["summary"]["recoverable"], 1)
        self.assertEqual(data["neck"], [old])
        self.assertEqual(data["body"][0]["name_cn"], "原名")
        self.assertEqual(data["body"][0]["mesh"], "keep")
        self.assertEqual(data["body"][0]["name_en_camel"], "CharSkyKidBodyAP05")
        added = diff.compare({}, [item], {})[0]["body"][0]
        self.assertEqual(tuple(added), FIELDS)
        self.assertEqual(added["season"], "season_05")
        self.assertEqual(added["source_type"], "season")
        self.assertEqual(added["name_cn"], PENDING)

    def test_sync_preview_confirm_backup_and_stale_input(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            path = Path(folder) / "cosmetic_data.json"
            path.write_bytes(b'{"body":[]}\n')
            original = path.read_bytes()
            args = argparse.Namespace(game_dir=path.parent, json=path, output=None, preview_only=False, confirm=False)
            result = diff.compare({"body": []}, [{"type": "body", "name": "Test_Body"}], {})
            with patch.object(sync, "scan_changes", return_value=result):
                sync.handle_sync(args)
                self.assertEqual(list(path.parent.iterdir()), [path])
                args.output = path.with_name("preview.json")
                args.preview_only = True
                sync.handle_sync(args)
                self.assertEqual(path.read_bytes(), original)
                with self.assertRaises(FileExistsError):
                    sync.handle_sync(args)
                candidate = args.output.read_bytes()
                args.preview_only, args.output, args.confirm = False, None, True
                sync.handle_sync(args)
                self.assertEqual(path.read_bytes(), candidate)
                self.assertEqual(next(path.parent.glob("archive/*.json")).read_bytes(), original)
                with self.assertRaises(ValueError):
                    atomic_write(path, original, expected=original)
                self.assertEqual(path.read_bytes(), candidate)


class MigrationTests(unittest.TestCase):
    def test_empty_source_upgrade_preserves_manual_edits_and_rolls_back(self):
        current = migration.read(migration.TARGET)
        self.assertEqual({r["source_type"] for rows in current.values() for r in rows}, set(SOURCE_TYPES))
        old = {s: [dict(r, source_type="") if r["source_type"] == "other" else r
                   for r in rows] for s, rows in current.items()}
        self.assertTrue(migration.only_source_upgrade(old, current))
        self.assertFalse(migration.only_source_upgrade(old, dict(current, neck=[])))
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            path = Path(folder) / "map.json"
            manifest = path.parent / "check" / "manifest.json"
            path.write_bytes(encode(old))
            migration.execute("preview", path, manifest)
            report = migration.read(manifest.with_name("audit.json"))
            self.assertEqual(report["normalized_sources"], sum(
                r["source_type"] == "other" for rows in current.values() for r in rows))
            self.assertEqual(report["renamed"], 0)
            migration.execute("verify", path, manifest)
            self.assertEqual(path.read_bytes(), encode(old))
            migration.execute("apply", path, manifest, True)
            self.assertEqual(path.read_bytes(), encode(current))
            receipt = next(path.parent.glob("archive/*.manifest.json"))
            migration.execute("rollback", path, receipt, True)
            self.assertEqual(path.read_bytes(), encode(old))

    def test_frozen_batch(self):
        # 浅克隆也能运行其余测试。完整历史用于还原真实旧字节，不维护两份全库。
        result = subprocess.run(
            ["git", "show", "8e19d92bf0b93dced4ad56eceb318fd279c30e7a:assets/cosmetic/json/cosmetic_data.json"],
            cwd=ROOT, capture_output=True, check=False,
        )
        if result.returncode:
            self.skipTest("本地缺少迁移前的 Git 对象")
        original = result.stdout
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            path = Path(folder) / "cosmetic_data.json"
            path.write_bytes(original)
            manifest = path.parent / "batch" / "manifest.json"
            migration.execute("preview", path, manifest)
            migration.execute("verify", path, manifest)
            self.assertEqual(path.read_bytes(), original)
            candidate = manifest.with_name("candidate.json")
            payload = candidate.read_bytes()
            self.assertEqual(digest(payload), migration.OUTPUT_HASH)
            report = migration.read(manifest.with_name("audit.json"))
            self.assertEqual([report[k] for k in ("rows", "renamed", "pending", "missing_images", "legacy_queries")],
                             [1624, 832, 179, 134, 5588])
            candidate.write_bytes(payload + b" ")
            with self.assertRaisesRegex(ValueError, "候选文件"):
                migration.execute("apply", path, manifest, True)
            self.assertEqual(path.read_bytes(), original)
            candidate.write_bytes(payload)
            with self.assertRaisesRegex(ValueError, "confirm"):
                migration.execute("apply", path, manifest)
            migration.execute("apply", path, manifest, True)
            self.assertEqual(path.read_bytes(), payload)
            data = migration.read(path)
            self.assertEqual(encode(migration.migrate(data)), payload)
            self.assertEqual(sum(r["source_type"] == "other" for rows in data.values() for r in rows), 414)
            pins = migration.read(migration.HERE / "pinned_names.json")["entries"]
            self.assertEqual(len(pins), 34)
            for pin in pins:
                row = next(r for r in data[pin["slot"]] if r["id"] == pin["id"])
                self.assertEqual(row["name_cn"], pin["name_cn"])
            legacy = migration.read(migration.CORE / "legacy_lookup.json")
            index = build_index(data["prop"], legacy["prop"])
            self.assertEqual(index["charskykidpropap23placeablepianoupright"]["id"], 2374525542)
            self.assertEqual(index["奥利奥背包"]["id"], 2013620199)
            self.assertEqual(index["1196366474"]["name_cn"], "奥利奥背包")
            receipt = next(path.parent.glob("archive/*.manifest.json"))
            path.write_bytes(payload + b" ")
            with self.assertRaisesRegex(ValueError, "新编辑"):
                migration.execute("rollback", path, receipt, True)
            self.assertEqual(path.read_bytes(), payload + b" ")
            path.write_bytes(payload)
            migration.execute("rollback", path, receipt, True)
            self.assertEqual(path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
