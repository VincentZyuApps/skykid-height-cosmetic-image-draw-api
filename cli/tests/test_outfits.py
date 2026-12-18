"""CLI 入口、旧库恢复与确认前的校验。"""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from cli.__main__ import main
from cli.commands.diff import compare
from cosmetic_core.client import fnv1a_32, index_outfits
from cosmetic_core.lookup import build_index
from cosmetic_core.schema import build_record, source_rule
from cosmetic_core.storage import encode


class OutfitTests(unittest.TestCase):
    def test_commands_and_aliases(self):
        for names in (("start-webui", "webui"), ("scan-assets", "scan"), ("diff-outfits", "diff"),
                      ("sync-outfits", "sync"), ("clean-icons",)):
            for name in names:
                with self.subTest(name=name), patch.object(sys, "argv", ["cli", name, "--help"]):
                    with redirect_stdout(io.StringIO()) as log, self.assertRaises(SystemExit) as exit_info:
                        main()
                    self.assertEqual(exit_info.exception.code, 0)
                    self.assertIn(names[0], log.getvalue())

    def test_exact_sources_preserve_names_and_skip_new_rows(self):
        items = [
            {"type": "hair", "name": "CharSkyKid_Hair_ElderNight", "icon": "night", "mesh": "veil"},
            {"type": "hair", "name": "CharSkyKid_Hair_AP15Manta_01", "season": "season_15"},
            {"type": "hair", "name": "CharSkyKid_Hair_AP16ClassicAurora", "season": "season_16"},
            {"type": "prop", "name": "New"},
        ]
        rows = [build_record({"id": item_id}, "other", "", name) for item_id, name in
                [(3721236258, "指甲盖发型"), (752338700, "遥鲲发型"), (947901990, "留辫蘑菇头")]]
        current = {"hair": rows}
        raw = encode(current)
        kept, report = compare(current, items, {}, existing_only=True)
        self.assertEqual(kept["hair"][0]["name_cn"], "指甲盖发型")
        self.assertEqual(kept["hair"][0]["source_type"], "permanent")
        self.assertEqual(report["summary"]["source_suggestions"], 3)
        updated, report = compare(current, items, {}, existing_only=True, apply_sources=True)
        self.assertEqual(encode(current), raw)
        self.assertEqual(report["summary"]["excluded_new"], 1)
        self.assertEqual(list(updated), ["hair"])
        self.assertEqual([r["name_cn"] for r in updated["hair"]],
                         ["常驻指甲盖发型", "破晓季遥鲲发型", "欧若拉季留辫蘑菇头"])
        self.assertEqual(updated["hair"][0]["season"], "")
        self.assertEqual(updated["hair"][0]["mesh"], "veil")
        self.assertEqual(compare(updated, items, {}, existing_only=True, apply_sources=True)[0], updated)
        self.assertIsNone(source_rule("", "CharSkyKid_Hair_ElderManta"))
        self.assertIsNone(source_rule("", "CharSkyKid_Prop_Test"))
        with self.assertRaises(ValueError):
            index_outfits([items[0], dict(items[0], mesh="different")])

    def test_cross_slot_needs_matching_owner_and_preserves_alias(self):
        item = dict(name="CharSkyKid_Body_Witch", type="body", season="mischief_21")
        raw = dict(id=fnv1a_32(item["name"]), internal_name=item["name"], season=item["season"])
        owner = build_record(raw, "event", "万圣节", "女巫长裙")
        repeat = build_record(raw, "other", "", "巫师衣服")
        unrelated = build_record(dict(raw, internal_name="Unrelated"), "other", "", "手写名")
        cat = {"body": [owner], "hair": [repeat], "face": [unrelated]}
        out, _ = compare(cat, [item], {}, apply_sources=True)
        self.assertEqual(out["hair"][0], dict(repeat, source_type="event"))
        self.assertEqual(out["face"][0], unrelated)
        self.assertEqual(out["body"][0]["name_cn"], "万圣节恶作剧日女巫长裙")
        index = build_index(out["body"])
        for name in ("女巫长裙", "万圣节女巫长裙", "恶作剧日女巫长裙"):
            self.assertIs(index[name], out["body"][0])

    def test_recovered_event_key_does_not_trigger_later_rename(self):
        row = build_record({"id": 3217045629}, "event", "万圣节", "枫叶发饰")
        item = dict(name="CharSkyKid_Hat_MischiefLeaf", type="hat", season="mischief_25")
        data, _ = compare({"hat": [row]}, [item], {}, apply_sources=True)
        self.assertEqual(data["hat"][0]["season"], "mischief_25")
        self.assertEqual(data["hat"][0]["name_cn"], row["name_cn"])
        self.assertEqual(compare(data, [item], {}, apply_sources=True)[0], data)
        self.assertEqual(build_index(data["hat"])["恶作剧日枫叶发饰"]["id"], row["id"])

    def test_preview_must_match_before_backup(self):
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
            root = Path(directory)
            resource = root / "Data/Resources/OutfitDefs.json"
            resource.parent.mkdir(parents=True)
            resource.write_text('[{"name":"Test","type":"body"}]', encoding="utf-8")
            path, candidate = root / "data.json", root / "approved.json"
            path.write_bytes(b'{"body":[]}\n')
            candidate.write_bytes(b'{}')
            args = ["cli", "sync-outfits", "-g", str(root), "-j", str(path),
                    "--expect-preview", str(candidate), "--confirm"]
            with patch.object(sys, "argv", args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main()
            self.assertEqual(json.loads(path.read_bytes()), {"body": []})
            self.assertFalse((root / "archive").exists())
            with patch.object(sys, "argv", ["cli", "sync-outfits", "-g", str(root), "-j", str(path),
                                            "-o", str(root / "checked.json")]):
                self.assertEqual(main(), 0)
            args[-2] = str(root / "checked.json")
            with patch.object(sys, "argv", args):
                self.assertEqual(main(), 0)
            self.assertEqual(path.read_bytes(), (root / "checked.json").read_bytes())
            self.assertEqual(next((root / "archive").glob("*.json")).read_bytes(), b'{"body":[]}\n')
