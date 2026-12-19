"""校对台独立运行，不读取出图服务配置，不写正式库。"""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

import httpx
from PIL import Image

from cli.review.app import create_app
from core.client import fnv1a_32
from core.paths import PROJECT_LOGO
from core.schema import build_record
from core.storage import encode


class ReviewTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        assets = root / "cosmetic"
        self.fonts = root / "fonts"
        self.catalog = assets / "json" / "cosmetic.json"
        self.catalog.parent.mkdir(parents=True)
        self.draft = root / "tmp" / "suggestions.json"
        self.rows = {"body": [build_record({"id": 1}, "season", "音韵季", "棉裤")],
                     "neck": [dict(build_record({"id": 1}, "other", "", "项链"), source_type="")]}
        self.original = encode(self.rows)
        self.catalog.write_bytes(self.original)
        icon_dir = assets / "image" / "body"
        icon_dir.mkdir(parents=True)
        Image.new("RGBA", (400, 200), "orange").save(icon_dir / "1_棉裤.png")
        self.stop = Mock()
        self.app = create_app(assets, self.draft, self.stop)
        self.origin = "http://127.0.0.1:60705"
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url=self.origin)
        self.addAsyncCleanup(self.client.aclose)
        self.headers = {"Origin": self.origin, "X-Cosmetic-Review": "1"}
        snapshot = (await self.client.get("/api/catalog")).json()
        self.edit = {"action": "save", "slot": "body", "id": 1, "new_name_cn": "音韵季紧身棉裤",
                     "note": "核对来源", "revision": snapshot["revision"]}

    async def post(self, **fields):
        return await self.client.post("/api/suggestions", headers=self.headers, json={**self.edit, **fields})

    async def test_catalog_and_thumbnails_are_read_only(self):
        snapshot = (await self.client.get("/api/catalog")).json()
        self.assertEqual(snapshot["icons"], ["body:1"])
        self.assertEqual(snapshot["rows"]["neck:1"]["name_cn"], "项链")
        self.assertEqual(snapshot["rows"]["neck:1"]["source_type"], "other")
        self.assertEqual(self.catalog.read_bytes(), self.original)
        icon = await self.client.get("/api/icon/body/1")
        self.assertEqual(Image.open(io.BytesIO(icon.content)).size, (192, 96))
        for path in ("/", "/review.js", "/review.css"):
            self.assertEqual((await self.client.get(path)).status_code, 200)
        for path in ("/api/icon/neck/1", "/openapi.json", "/docs", "/assets/cosmetic/json/cosmetic.json"):
            self.assertEqual((await self.client.get(path)).status_code, 404)
        self.assertFalse(self.draft.exists())

    async def test_brand_images_and_client_comparison(self):
        self.assertIn('/favicon.png?v=13', (await self.client.get("/")).text)
        self.assertEqual((await self.client.get("/logo.png")).content, PROJECT_LOGO.read_bytes())
        self.assertEqual((await self.client.get("/favicon.ico")).content, (await self.client.get("/favicon.png")).content)
        for path, size in (("/favicon.ico", 128), ("/favicon.png", 128), ("/logo.png", 512)):
            result = await self.client.get(path)
            self.assertEqual(result.headers["content-type"], "image/png")
            self.assertEqual(Image.open(io.BytesIO(result.content)).size, (size, size))
        self.assertIsNone((await self.client.get("/api/catalog")).json()["client_count"])
        name = "CharSkyKid_Hair_ElderNight"
        item_id = fnv1a_32(name)
        row = build_record({"id": item_id}, "other", "", "指甲盖发型")
        self.catalog.write_bytes(encode({"hair": [row]}))
        items = [dict(type="hair", name=name, mesh="Hair_ElderNight", private="ignored"),
                 dict(type="body", name="NotInCatalog")]
        app = create_app(self.catalog.parents[1], self.draft, self.stop, outfits=items)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=self.origin) as client:
            snapshot = (await client.get("/api/catalog")).json()
            key = f"hair:{item_id}"
            self.assertEqual(snapshot["client_count"], 2)
            self.assertEqual(list(snapshot["comparisons"]), [key])
            self.assertEqual(snapshot["comparisons"][key]["rule"], ["permanent", "常驻"])
            fields = snapshot["comparisons"][key]["fields"]
            self.assertNotIn("private", fields)
            self.assertEqual(fields["internal_name"], name)
            self.assertEqual(snapshot["rows"][key], row)
            self.assertEqual(self.catalog.read_bytes(), encode({"hair": [row]}))

    async def test_review_font_is_one_local_file(self):
        url = "/review-font.ttf"
        self.assertIn(url, (await self.client.get("/review.css")).text)
        self.assertEqual((await self.client.get(url)).status_code, 404)
        self.fonts.mkdir()
        font = self.fonts / "LXGWWenKaiMono-Regular.ttf"
        font.write_bytes(b"local test font")
        response = await self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, font.read_bytes())
        self.assertEqual(response.headers["content-type"], "font/ttf")
        self.assertIn("private", response.headers["cache-control"])
        self.assertEqual(response.headers["cross-origin-resource-policy"], "same-origin")
        for path in ("/assets/fonts/", "/assets/fonts/" + font.name, "/review-font.ttf/other.ttf"):
            self.assertEqual((await self.client.get(path)).status_code, 404)
        remote = httpx.ASGITransport(app=self.app, client=("192.0.2.1", 12345))
        async with httpx.AsyncClient(transport=remote, base_url=self.origin) as client:
            self.assertEqual((await client.get(url)).status_code, 404)

    async def test_save_update_reload_and_remove(self):
        first = await self.post()
        self.assertEqual(first.status_code, 200)
        entry = json.loads(self.draft.read_bytes())["suggestions"][0]
        self.assertEqual(entry["old_name_cn"], "音韵季棉裤")
        self.assertEqual(entry["new_name_cn"], self.edit["new_name_cn"])
        self.assertEqual(entry["note"], self.edit["note"])
        self.assertEqual((await self.post()).status_code, 409)
        second = await self.post(revision=first.json()["revision"], note="核对过了")
        self.assertEqual(second.status_code, 200)
        snapshot = (await self.client.get("/api/catalog")).json()
        self.assertEqual(list(snapshot["suggestions"]), ["body:1"])
        self.assertEqual(snapshot["suggestions"]["body:1"]["note"], "核对过了")
        removed = await self.post(revision=snapshot["revision"], action="remove")
        self.assertEqual(removed.json()["suggestions"], {})
        self.assertEqual(self.catalog.read_bytes(), self.original)

    async def test_conflicts_and_invalid_input_do_not_overwrite(self):
        for name in ("", "音韵季棉裤", "第一行\n第二行", "字" * 121):
            self.assertEqual((await self.post(new_name_cn=name)).status_code, 422)
        self.assertEqual((await self.post(id=404)).status_code, 404)
        self.catalog.write_bytes(self.original + b" ")
        self.assertEqual((await self.post()).status_code, 409)
        self.assertFalse(self.draft.exists())
        self.draft.parent.mkdir()
        self.draft.write_bytes(b"invalid")
        self.assertEqual((await self.post()).status_code, 409)
        self.assertEqual(self.draft.read_bytes(), b"invalid")

    async def test_origin_and_host_checks(self):
        bad = {**self.headers, "Origin": "https://example.org"}
        self.assertEqual((await self.client.get("/", headers={"Host": "example.org"})).status_code, 400)
        for headers in ({}, bad, {"Origin": self.origin}):
            result = await self.client.post("/api/suggestions", headers=headers, json=self.edit)
            self.assertEqual(result.status_code, 403)
            self.assertEqual((await self.client.post("/api/stop", headers=headers)).status_code, 403)
        self.stop.assert_not_called()
        self.assertFalse(self.draft.exists())
        self.assertEqual((await self.client.post("/api/stop", headers=self.headers)).status_code, 200)
        self.stop.assert_called_once()
