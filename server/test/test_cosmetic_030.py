"""装扮映射、同步及本批迁移回归。所有写入只发生在临时目录。"""
from __future__ import annotations

import argparse
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from cli.commands import sync
from core import diff
from core.paths import CATALOG
from core.client import fnv1a_32
from core import __version__
from core.lookup import build_index, lookup_key
from core.schema import FIELDS, PENDING, build_record, check_unique, normalize
from core.sources import SOURCES, SOURCE_TYPES
from core.storage import atomic_write, digest, encode

ROOT = Path(__file__).resolve().parents[2]


def outfit(item_id=1, source="追光季", body="雨伞"):
    return build_record({"id": item_id, "internal_name": "Umbrella_A"}, "season", source, body)


class RecordTests(unittest.TestCase):
    def test_reviewed_names_include_provisional_labels_and_keep_slot_boundaries(self):
        data = json.loads(CATALOG.read_bytes())
        for slot, number, kind, prefix, body in [
            ("face", "1285002304", "permanent", "常驻", "霞谷毕业面具A"),
            ("face", "2664370995", "permanent", "常驻", "霞谷毕业面具B"),
            ("hair", "1794435961", "collab", "任天堂NS", "精灵发型"),
            ("hat", "2392703269", "collab", "《花》", "主题发饰"),
            ("neck", "2274659967", "event", "宴会节", "花环颈饰"),
            ("feet", "2898638012", "season", "珍珠季", "珍珠扣鞋"),
            ("wing", "560539817", "event", "周年庆", "TGC连帽斗篷"),
            ("prop", "3292575134", "other", "", "换色钢琴"),
        ]:
            with self.subTest(slot=slot, number=number):
                index = build_index(data[slot])
                row = index[number]
                self.assertIs(index[lookup_key(prefix + body)], row)
                self.assertEqual(row["name_cn"], prefix + body)
                self.assertEqual((row["source_type"], row["name_cn_source"], row["name_cn_self"]),
                                 (kind, prefix, body))
        self.assertEqual(build_index(data["neck"])["1609195382"]["name_cn"], PENDING)
        self.assertEqual(build_index(data["body"])["1609195382"]["name_cn"], "姆明季妮妮半透明红色长裙")

    def test_reviewed_names_resolve_by_slot_and_keep_ambiguous_short_names_out(self):
        data = json.loads(CATALOG.read_bytes())
        bodies = build_index(data["body"])
        self.assertNotIn("背带裤", bodies)
        self.assertIs(bodies["集结季背带裤"], bodies["4235588648"])
        self.assertIs(bodies["三丽鸥大耳狗背带裤"], bodies["4101175531"])
        for slot, number, kind, prefix, body in [
            ("hat", "968708107", "season", "珍珠季", "流辉珍珠头饰"),
            ("body", "2225980364", "event", "寻宝节", "冒险家裙装"),
            ("prop", "3467243952", "event", "周年庆", "电吉他"),
            ("mask", "330667910", "collab", "风之旅人", "超凡面具"),
            ("prop", "3467430754", "collab", "传送门", "同伴方块"),
        ]:
            with self.subTest(slot=slot, number=number):
                index = build_index(data[slot])
                row = index[number]
                self.assertIs(index[prefix + body], row)
                self.assertEqual((row["source_type"], row["name_cn_source"], row["name_cn_self"]),
                                 (kind, prefix, body))

    def test_season_prefixes_keep_handwritten_names_queryable(self):
        data = json.loads(CATALOG.read_bytes())
        for slot, number, prefix, name in [
            ("wing", "803430286", "音韵季", "白鸟羽翼斗篷"),
            ("hair", "667804750", "表演季", "帝企鹅发型-白枭"),
            ("hair", "3509269224", "表演季", "猫耳头套-猫猫头"),
            ("body", "1609195382", "姆明季", "妮妮半透明红色长裙"),
            ("prop", "772545524", "拾光季", "毕业礼相机"),
        ]:
            index = build_index(data[slot])
            row = index[number]
            self.assertEqual((row["name_cn_source"], row["name_cn_self"]), (prefix, name))
            self.assertIs(index[name], row)
            self.assertIs(index[prefix + name], row)

    def test_reviewed_event_prefixes_keep_previous_names(self):
        data = json.loads(CATALOG.read_bytes())
        self.assertEqual(SOURCES["sanrio_24"][:2], ["event", "三丽鸥大耳狗"])
        for slot, names in {"hair": ["发型"], "hat": ["头饰", "耳饰", "茶杯"], "neck": ["领结"],
                            "prop": ["抱枕"], "wing": ["斗篷"]}.items():
            index = build_index(data[slot])
            for name in names:
                row = index["大耳狗" + name]
                self.assertIs(row, index["三丽鸥大耳狗" + name])
                self.assertEqual((row["source_type"], row["name_cn_source"]), ("event", "三丽鸥大耳狗"))
        props = build_index(data["prop"])
        for name in ("柔软爱心抱枕", "爱之日柔软爱心抱枕"):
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
    def test_beta9_catalog(self):
        from core.sources import GROUPS, index_sources
        from core.audit import audit
        data = json.loads(CATALOG.read_bytes())
        check_unique(data)
        self.assertEqual(len(SOURCES), 114)
        self.assertEqual(SOURCES["color_26"], SOURCES["rainbow_23"])
        self.assertEqual(SOURCES["sanrio_24"], SOURCES["ivory_26"])
        self.assertEqual(SOURCES["season_32"][1], "珍珠季")
        with self.assertRaises(ValueError):
            index_sources({**GROUPS, "copy": GROUPS["season_32"]})
        report = audit(data, CATALOG.parents[1] / "image")
        self.assertEqual(report["records"], 1674)
        self.assertEqual(report["records"] - report["unique_ids"], 20)
        self.assertFalse(report["issues"].get("identical"))

    def test_backup_roundtrip(self):
        from core.storage import backup
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cosmetic.json"
            original = CATALOG.read_bytes()
            path.write_bytes(original)
            saved = backup(path, original)
            atomic_write(path, b"{}", expected=original)
            atomic_write(path, saved.read_bytes(), expected=b"{}")
            self.assertEqual(digest(path.read_bytes()), digest(original))


if __name__ == "__main__":
    unittest.main()
