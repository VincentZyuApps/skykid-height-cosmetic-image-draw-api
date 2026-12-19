"""Offline regression checks. Run with unittest discovery in this directory."""
import json
import unittest
from unittest.mock import Mock, patch

import lookup


class LookupTests(unittest.TestCase):
    def test_event_and_comment(self):
        data = lookup.extract("""
==活动==
|详细公告=冬季活动
<!-- |物品=旧款
|UI-斗篷-旧款-无框;;代币;30 -->
|UI-颈饰-花环颈饰-无框;;雪花代币;12|任务
{{展示图|物品|花环颈饰|颈饰}}
向<span>冬日邮差</span>兑换。
""", ["冬日邮差", "旧款"])
        self.assertEqual(data["fields"][0]["value"], "冬季活动")
        self.assertEqual(data["exchanges"], [
            dict(kind="颈饰", label="花环颈饰", currency="雪花代币", price=12)
        ])
        self.assertEqual(data["displays"], [dict(kind="颈饰", label="花环颈饰")])
        self.assertEqual([r["section"] for r in data["excerpts"]], ["活动"])

    def test_gallery_region_and_hidden_line(self):
        data = lookup.gallery("""
<div class="box-icon3 INT">[[文件:UI-发型-林克发型.png|center|link=]]</div>
<div class="box-icon3">[[文件:UI-面具-文雀装扮.png|link=文雀装扮礼包]]</div>
<!-- <div class="box-icon3">[[文件:UI-发型-大耳狗兜帽.png|link=]]</div> -->
""", ["发型", "文雀"])
        self.assertEqual([e["label"] for e in data["entries"]], ["林克发型", "文雀装扮"])
        self.assertEqual(data["entries"][0]["region"], "INT")
        self.assertEqual(data["entries"][1]["target"], "文雀装扮礼包")
        self.assertIn("大耳狗兜帽", data["hidden_notes_only"][0])

    def test_missing_page_is_different_from_failed_query(self):
        session = Mock()
        response = session.get.return_value
        response.status_code = 200
        response.json.return_value = {"query": {"pages": [{"title": "缺页", "missing": True}]}}
        self.assertEqual(lookup.pages(session, ["缺页"], [])["pages"][0]["status"], "missing")
        response.json.return_value = {"error": {"code": "badvalue"}}
        with self.assertRaises(ValueError):
            lookup.pages(session, ["缺页"], [])
        response.status_code = 567
        with self.assertRaises(ValueError):
            lookup.search(session, "斗篷", 5)

    def test_exact_slot_and_id(self):
        catalog = {s: [dict(id=3751864662, name_cn=n, internal_name="Test")]
                   for s, n in [("body", "长衫"), ("feet", "【待标】")]}
        keys = ["body:3751864662", "feet:3751864662"]
        with patch("core.paths.CATALOG") as file:
            file.read_bytes.return_value = json.dumps(catalog).encode()
            result = lookup.inspect_items(keys, None)["items"]
            self.assertEqual([r["key"] for r in result], keys)
            self.assertEqual(result[1]["other_slots"]["body"], "长衫")
            with self.assertRaises(ValueError):
                lookup.inspect_items(["body:37518646"], None)
