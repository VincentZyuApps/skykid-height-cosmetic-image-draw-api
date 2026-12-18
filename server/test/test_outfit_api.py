"""本机 ASGI 契约和卡片回归。按正常启动步骤提前准备 server/config/config.yaml。"""
from __future__ import annotations

import io
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from PIL import Image

from core import __version__
from core.schema import FIELDS

ROOT = Path(__file__).resolve().parents[2]
PUBLIC_JSON = "/assets/cosmetic/json/cosmetic_data.json"


@unittest.skipUnless((ROOT / "server/config/config.yaml").is_file(), "需要本地服务端配置")
class ApiTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        from server.src.app_config import CONFIG, DEFAULT_CONFIG
        with patch("server.src.app_logging.configure_logging"):
            from server.src.main import app
        cls.app = app
        settings = patch.dict(CONFIG, DEFAULT_CONFIG, clear=True)
        settings.start()
        cls.addClassCleanup(settings.stop)

    def client(self, host="127.0.0.1", remote="127.0.0.1"):
        transport = httpx.ASGITransport(app=self.app, client=(remote, 12345))
        return httpx.AsyncClient(transport=transport, base_url=f"http://{host}")

    async def test_public_routes(self):
        async with self.client() as client:
            data = await client.get(PUBLIC_JSON)
            self.assertEqual(data.status_code, 200)
            self.assertIn("max-age=300", data.headers["cache-control"])
            self.assertEqual(tuple(data.json()["body"][0])[:10], FIELDS)
            spec = (await client.get("/openapi.json")).json()
            self.assertEqual(spec["info"]["version"], __version__)
            self.assertIn(PUBLIC_JSON, spec["paths"])
            self.assertNotIn("/img/background", spec["paths"])
            self.assertEqual((await client.get("/static/js/font-toggle.js")).status_code, 200)
            self.assertEqual((await client.get("/img/background")).status_code, 200)
            for folder in ("fonts", "background", "logo", "cosmetic/image"):
                sample = next(p for p in (ROOT / "assets" / folder).rglob("*") if p.is_file())
                self.assertEqual((await client.get("/" + sample.relative_to(ROOT).as_posix())).status_code, 404)
            for resource in ("/assets/cosmetic/json/", "/assets/cosmetic/json/archive/", "/templates/preview.html",
                             "/review-font.ttf"):
                self.assertEqual((await client.get(resource)).status_code, 404)
        for host, remote in [("example.org", "127.0.0.1"), ("localhost", "192.0.2.1")]:
            async with self.client(host, remote) as client:
                self.assertEqual((await client.get("/img/background")).status_code, 404)

    async def test_resolver_and_thumbnails(self):
        async with self.client() as client:
            items = {"body": 3114889986 - 2**32, "mask": 2954671753, "wing": None, "hat": "不存在"}
            result = await client.post("/api/v1/resolve-outfits", json={"items": items})
            expected = {"body": "音韵季紧身棉裤", "mask": "常驻矮人面具", "wing": None, "hat": None}
            self.assertEqual(result.json(), {"code": 200, "message": "ok", "data": expected})
            self.assertEqual((await client.post("/api/v1/resolve-outfits", json={})).status_code, 400)
            images = []
            for value in ("3114889986", str(3114889986 - 2**32), "3114889986", "0", "95606433"):
                response = await client.get(f"/img/cosmetic/body/{value}?size=medium")
                self.assertEqual(response.headers["content-type"], "image/png")
                image = Image.open(io.BytesIO(response.content))
                self.assertEqual((image.size, image.mode), ((48, 48), "RGBA"))
                images.append(image.tobytes())
            self.assertEqual(images[0], images[1])
            self.assertEqual(images[0], images[2])
            self.assertEqual(len(set(images)), 3)

    def test_empty_marker_is_centered_small_and_muted(self):
        from server.src.asset_store import get_cosmetic_image, load_no_image
        empty = load_no_image()
        alpha = empty.getchannel("A")
        left, top, right, bottom = alpha.getbbox()
        self.assertLessEqual(right - left, empty.width * 0.6)
        self.assertLessEqual(bottom - top, empty.height * 0.6)
        self.assertAlmostEqual(left + right, empty.width, delta=empty.width * 0.04)
        self.assertAlmostEqual(top + bottom, empty.height, delta=empty.height * 0.04)
        self.assertTrue(105 <= alpha.getextrema()[1] <= 130)
        for value in (None, "0", "-1", "未穿戴", "未佩戴"):
            self.assertIs(get_cosmetic_image("body", value), empty)
        self.assertGreater(get_cosmetic_image("body", "3114889986").getchannel("A").getextrema()[1], 200)

    async def test_exact_id_and_empty(self):
        async with self.client() as client:
            async def icon(slot, value):
                return await client.get(f"/img/cosmetic/{slot}/{value}?size=small")
            self.assertNotEqual((await icon("body", "95606433")).content, (await icon("body", "956064331")).content)
            self.assertEqual((await icon("body", "95606433")).headers["cache-control"], "no-store")
            for bad in ("4294967296", "-2147483649", "紧身棉裤", "956064331.png"):
                self.assertEqual((await icon("body", bad)).status_code, 422)
                self.assertEqual((await client.get("/img/render", params={"body_id":bad})).status_code, 422)
            for slot, number in (("feet",1532093990), ("neck",3800884691), ("face",3599986885),
                                 ("hat",1470462579), ("horn",3680499229), ("prop",2035109393)):
                self.assertEqual((await icon(slot, number)).content, (await icon(slot, 0)).content)
            for slot, number in (("hair",1740771042), ("mask",4267756678), ("wing",1324678683)):
                self.assertNotEqual((await icon(slot, number)).content, (await icon(slot, 0)).content)
            for name in ("cosmetic.json", "sources.json"):
                self.assertEqual((await client.get("/assets/cosmetic/json/" + name)).status_code, 404)

    async def test_slot_identity_and_missing_icons(self):
        from server.src.asset_store import outfit_data

        expected = {slot: next(r["name_cn"] for r in outfit_data()[slot] if r["id"] == 3855001923)
                    for slot in ("body", "feet", "hair")}
        async with self.client() as client:
            response = await client.post("/api/v1/resolve-outfits",
                                         json={"items": {s: 3855001923 for s in expected}})
            self.assertEqual(response.json()["data"], expected)
            for value, state in (("956064331", "ok"), ("95606433", "missing"), ("0", "empty")):
                icon = await client.get(f"/img/cosmetic/body/{value}?size=small")
                self.assertEqual(icon.headers["x-outfit-status"], state)
            self.assertEqual((await client.get("/img/cosmetic/body/123?size=invalid")).status_code, 422)
            self.assertEqual((await client.get("/img/cosmetic/unlisted/123")).status_code, 422)

    async def test_render_both_name_styles(self):
        async with self.client() as client:
            for enabled in ("true", "false"):
                params = {"body_name": "3114889986", "mask_name": "2954671753", "prop_name": "2227003420",
                          "prop-txt_name": enabled, "body-txt_name": enabled, "bg_x": 960, "bg_y": 540}
                response = await client.get("/img/render", params=params)
                self.assertEqual(response.headers["content-type"], "image/jpeg")
                with Image.open(io.BytesIO(response.content)) as image:
                    self.assertEqual(image.size, (960, 540))
                    image.verify()

    def test_category_is_always_above_the_icon(self):
        from PIL import ImageDraw
        from server.src.app_config import ITEM_LABELS
        from server.src.draw_utils import draw_cosmetic
        from server.src.render_schema import CosmeticSpec
        for enabled in (True, False):
            for slot, label in ITEM_LABELS.items():
                canvas = Image.new("RGBA", (208, 286))
                spec = CosmeticSpec(item=slot, name="未穿戴", emphasize_name=enabled)
                with patch.object(ImageDraw.ImageDraw, "text", autospec=True) as draw:
                    draw_cosmetic(canvas, spec, 104, 143, 90, None)
                calls = [(c.args[1][1], c.args[2]) for c in draw.call_args_list]
                self.assertEqual([value for y, value in calls if y < 44], [f"【{label}】"])
                self.assertEqual([value for y, value in calls if y >= 216], ["未穿戴"])

    def test_all_names_fit(self):
        from server.src.asset_store import outfit_data
        from server.src.name_layout import COLORS, WHITE, layout
        for scale in (1, 0.5, 2 / 3, 0.75, 1.2):
            def px(n):
                return max(1, round(n * scale))

            width, height = px(208) - px(20), px(286) - px(44) - px(172)
            for rows in outfit_data().values():
                for row in rows:
                    for emphasize in (True, False):
                        source, kind = row["name_cn_source"], row["source_type"]
                        lines = layout(emphasize, source, row["name_cn_self"], kind, None, px(23), px(15),
                                       width, height, px(4), px(2))
                        runs = [run for line in lines for run in line.runs]
                        self.assertEqual("".join(run.text for run in runs), row["name_cn"])
                        self.assertEqual("".join(run.text for run in runs if run.color != WHITE), source)
                        if source:
                            self.assertIn(COLORS[kind], {run.color for run in runs})
                        self.assertLessEqual(max(line.width for line in lines), width, row["name_cn"])
                        self.assertLessEqual(sum(line.height for line in lines) + (len(lines) - 1) * px(4),
                                             height, row["name_cn"])


if __name__ == "__main__":
    unittest.main()
