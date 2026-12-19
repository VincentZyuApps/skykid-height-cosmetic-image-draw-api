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
            for folder in ("font", "background", "logo", "cosmetic/image"):
                sample = next(p for p in (ROOT / "assets" / folder).rglob("*") if p.is_file())
                self.assertEqual((await client.get("/" + sample.relative_to(ROOT).as_posix())).status_code, 404)
            for resource in ("/assets/cosmetic/json/", "/assets/cosmetic/json/archive/", "/templates/preview.html",
                             "/review-font.ttf"):
                self.assertEqual((await client.get(resource)).status_code, 404)
        for host, remote in [("example.org", "127.0.0.1"), ("localhost", "192.0.2.1")]:
            async with self.client(host, remote) as client:
                self.assertEqual((await client.get("/img/background")).status_code, 404)

    def test_brand_settings_use_numbered_author_names(self):
        from starlette.datastructures import QueryParams
        from server.src.app_config import CONFIG
        from server.src.render_params import parse_params

        with patch.dict(CONFIG, {"brand": {"author_name": "old", "user_name": "old"}}):
            params = parse_params(QueryParams())
            self.assertEqual((params.author.text, params.user.text), ("VincentZyu", "青柠"))
        with patch.dict(CONFIG, {"brand": {"author_name_1": "甲", "author_name_2": "乙"}}):
            params = parse_params(QueryParams())
            self.assertEqual((params.author.text, params.user.text), ("甲", "乙"))
            override = parse_params(QueryParams({"author_name": "A", "user_name": "B"}))
            self.assertEqual((override.author.text, override.user.text), ("A", "B"))

    async def test_background_selection(self):
        from server.src.backgrounds import catalog
        from server.src.render_params import parse_params
        from starlette.datastructures import QueryParams

        names, colors = catalog()
        self.assertIn(37, colors["blue"])
        self.assertNotIn(37, colors["pink"])
        for key in ("bg_index", "bg_id"):
            selected = parse_params(QueryParams({key: "37", "bg_color": "pink", "bg": "other.webp"}))
            self.assertEqual(selected.background, names[37])
        async with self.client() as client:
            route = "/api/v1/resolve-background"
            for color in ("蓝色", "蓝", "BLUE"):
                result = await client.get(route, params={"bg_color": color})
                self.assertIn(result.json()["bg_index"], colors["blue"])
                self.assertEqual(result.headers["cache-control"], "no-store")
            result = await client.get(route, params={"bg_index": 37, "bg_color": "bad"})
            self.assertEqual(result.json(), {"bg_index": 37})
            self.assertEqual((await client.get(route)).status_code, 422)
            for path in ("/img/render", "/preview-html", route):
                for query in ("bg_index=0&bg_color=blue", "bg_index=999999", "bg_index=-1", "bg_color=unknown"):
                    self.assertEqual((await client.get(f"{path}?{query}")).status_code, 422)
            with patch("server.src.asset_store.random_background", side_effect=AssertionError):
                for path in ("/img/render?bg_index=37&bg_color=pink", "/preview-html?bg_color=蓝色"):
                    self.assertEqual((await client.get(path + "&bg_x=960&bg_y=540")).status_code, 200)
            for path in ("/assets/font/font.json", "/assets/fonts/LXGWWenKaiMono-Regular.ttf",
                         "/assets/font/LXGWWenKaiMono-Regular.ttf", "/assets/background/json/background.json",
                         "/assets/logo/json/logo.json"):
                self.assertEqual((await client.get(path)).status_code, 404)

    def test_background_index_survives_rescan(self):
        from scripts.generate_bg_metadata import assign_indexes
        old = {"b": {"index": 1}, "c": {"index": 2}}
        rows = {"a": {}, "b": {}}
        assign_indexes(rows, old)
        self.assertEqual([rows[x]["index"] for x in "abc"], [3, 1, 2])
        self.assertTrue(rows["c"]["retired"])
        restored = {"c": {}, "d": {}}
        assign_indexes(restored, rows)
        self.assertEqual(restored["c"], {"index": 2})
        self.assertEqual(restored["d"]["index"], 4)

    async def test_project_logo_only_exposes_a_fixed_thumbnail(self):
        from core.paths import PROJECT_LOGO
        from server.src.asset_store import project_logo_png

        project_logo_png.cache_clear()
        self.addCleanup(project_logo_png.cache_clear)
        async with self.client("api.example.org", "192.0.2.1") as client:
            spec = (await client.get("/openapi.json")).json()
            endpoint = spec["paths"]["/img/logo.png"]["get"]
            self.assertIn("image/png", endpoint["responses"]["200"]["content"])
            response = await client.get("/img/logo.png")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["cache-control"], "public, max-age=300")
            self.assertEqual(response.headers["content-type"], "image/png")
            with Image.open(io.BytesIO(response.content)) as png, Image.open(PROJECT_LOGO) as source:
                self.assertEqual((png.size, png.mode), ((192, 192), "RGBA"))
                self.assertEqual(png.getchannel("A").getextrema(), (0, 255))
                self.assertEqual(png.tobytes(), source.convert("RGBA").resize(png.size, Image.Resampling.LANCZOS).tobytes())
            self.assertEqual((await client.get("/img/logo.png?file=other.png")).content, response.content)
            self.assertEqual(project_logo_png.cache_info().hits, 1)
            for path in ("/assets/logo/project/logo.png", "/img/logo/other.png", "/logo.png"):
                self.assertEqual((await client.get(path)).status_code, 404)
            with patch("server.src.main.project_logo_png", side_effect=FileNotFoundError):
                missing = await client.get("/img/logo.png")
                self.assertEqual(missing.status_code, 404)
                self.assertEqual(missing.headers["cache-control"], "no-store")

    async def test_render_project_logo_switches(self):
        from server.src.app_config import CONFIG
        from server.src.asset_store import project_logo_image

        async with self.client() as client:
            for path in ("/params-doc", "/koishi-query-doc"):
                self.assertIn("show_project_logo", (await client.get(path)).text)
            with patch("server.src.image_renderer.project_logo_image", wraps=project_logo_image) as logo:
                async def check(expected, **params):
                    logo.reset_mock()
                    response = await client.get("/img/render", params={"bg_x": 960, "bg_y": 540, **params})
                    self.assertEqual(response.headers["content-type"], "image/jpeg")
                    self.assertEqual(logo.call_count, int(expected))

                await check(True, logo="")
                await check(False, show_project_logo="false")
                await check(False, title_txt="")
                with patch.dict(CONFIG["brand"], show_project_logo=False):
                    await check(False)
                    await check(True, show_project_logo="true")

    async def test_corner_logo_requires_an_explicit_request(self):
        from server.src.app_config import CONFIG
        from server.src.asset_store import load_logo

        asset = "selected/LOGO.光遇.png"
        async with self.client() as client:
            with patch.dict(CONFIG["brand"], logo=asset), patch("server.src.image_renderer.load_logo", wraps=load_logo) as corner:
                for query in ({}, {"logo": ""}, {"logo": asset}):
                    corner.reset_mock()
                    response = await client.get("/img/render", params={"bg_x": 960, "bg_y": 540, **query})
                    self.assertEqual(response.headers["content-type"], "image/jpeg")
                    if query.get("logo"):
                        corner.assert_called_once_with(asset)
                    else:
                        corner.assert_not_called()

    def test_header_logo_transparency_and_fallback(self):
        from PIL import ImageDraw
        from starlette.datastructures import QueryParams
        from server.src.image_renderer import _draw_header
        from server.src.render_params import parse_params

        def header(**query):
            params = parse_params(QueryParams({"author_name_1": "", "author_name_2": "", **query}))
            canvas = Image.new("RGBA", (params.width, params.height))
            _draw_header(canvas, ImageDraw.Draw(canvas), params)
            return canvas

        # 手动指定文字位置时，开关只改变文字左侧的像素。
        x = 270
        shown = header(title_x=x)
        hidden = header(title_x=x, show_project_logo="false")
        self.assertIsNone(hidden.crop((0, 0, x, 300)).getbbox())
        self.assertEqual(shown.crop((x, 0, 900, 300)), hidden.crop((x, 0, 900, 300)))
        alpha = shown.crop((0, 0, x, 300)).getchannel("A")
        self.assertIsNotNone(alpha.getbbox())
        self.assertEqual(alpha.crop(alpha.getbbox()).getextrema(), (0, 255))
        self.assertIsNone(header(title_txt="").getbbox())
        original = header(show_project_logo="false")
        with patch("server.src.image_renderer.project_logo_image", side_effect=FileNotFoundError):
            self.assertEqual(header(), original)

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
                spec = CosmeticSpec(item=slot, name="未穿戴", emphasize_name=enabled, bg_opacity=0)
                with patch.object(ImageDraw.ImageDraw, "text", autospec=True,
                                  side_effect=ImageDraw.ImageDraw.text) as draw:
                    draw_cosmetic(canvas, spec, 104, 143, 90, None)
                self.assertEqual([c.args[2] for c in draw.call_args_list], [f"【{label}】", "未穿戴"])
                self.assertIsNotNone(canvas.crop((0, 0, 208, 44)).getbbox())
                self.assertIsNotNone(canvas.crop((0, 216, 208, 286)).getbbox())

    def test_only_empty_outfit_names_are_small_and_translucent(self):
        from PIL import ImageDraw
        from server.src.draw_utils import draw_cosmetic
        from server.src.render_schema import CosmeticSpec

        def name_style(slot, value, emphasize=True):
            canvas = Image.new("RGBA", (208, 286))
            spec = CosmeticSpec(item=slot, name=value, emphasize_name=emphasize)
            with patch.object(ImageDraw.ImageDraw, "text", autospec=True,
                              side_effect=ImageDraw.ImageDraw.text) as draw:
                draw_cosmetic(canvas, spec, 104, 143, 90, None)
            style = draw.call_args.kwargs
            return style["font"].size, style["fill"]

        size, color = name_style("face", "3599986885")
        self.assertEqual((size, color), name_style("neck", "3800884691", False))
        self.assertEqual((size, color), name_style("feet", "0"))
        self.assertEqual((size, color), name_style("body", "未穿戴"))
        self.assertTrue(0 < color[3] < 255)
        self.assertLess(max(color[:3]) - min(color[:3]), 12)
        for slot, value in (("mask", "4267756678"), ("hair", "1740771042"), ("body", "3599986885")):
            normal_size, normal_color = name_style(slot, value)
            self.assertLess(size, normal_size)
            self.assertEqual(normal_color, "#FFFFFF")

    def test_card_backgrounds_blend_and_allow_zero_opacity(self):
        from starlette.datastructures import QueryParams
        from server.src.draw_utils import draw_cosmetic
        from server.src.render_params import parse_params

        for opacity in (0, 20, 100):
            spec = parse_params(QueryParams(f"wing_id=803430286&wing_bg_op={opacity}")).cosmetics["wing"]
            self.assertEqual(spec.bg_opacity, opacity)
            for value in (20, 220):
                canvas = Image.new("RGBA", (208, 286), (value, value, value, 255))
                draw_cosmetic(canvas, spec, 104, 143, 90, None)
                for point, fill, amount in [((7, 130), 218, opacity), ((20, 130), 12, min(100, 2 * opacity))]:
                    red, _, _, alpha = canvas.getpixel(point)
                    self.assertAlmostEqual(red, value + (fill - value) * amount / 100, delta=1)
                    self.assertEqual(alpha, 255)

    def test_source_legend_shares_palette_and_stays_above_timestamp(self):
        from starlette.datastructures import QueryParams
        from server.src.image_renderer import _draw_source_legend, _source_legend
        from server.src.name_layout import COLORS, SOURCE_LABELS
        from server.src.render_params import parse_params
        from server.src.text_utils import parse_color
        from core.sources import SOURCE_TYPES

        self.assertEqual(tuple(SOURCE_LABELS), SOURCE_TYPES)
        self.assertEqual(COLORS["season"], "#A9D7FF")
        self.assertEqual(COLORS["event"], "#FFABCA")
        legend = _source_legend()
        colors = {color for _, color in legend.getcolors(maxcolors=legend.width * legend.height)}
        for color in COLORS.values():
            self.assertIn((*parse_color(color), 255), colors)
        for size in (1920, 1280, 960):
            height = size * 9 // 16
            canvas = Image.new("RGBA", (size, height))
            query = f"bg_x={size}&bg_y={height}"
            _draw_source_legend(canvas, parse_params(QueryParams(query)))
            self.assertIsNone(canvas.getbbox())
            params = parse_params(QueryParams(query + "&body_id=3114889986"))
            _draw_source_legend(canvas, params)
            left, top, right, bottom = canvas.getbbox()
            self.assertGreater(left, size * 0.6)
            self.assertGreater(top, height * 0.75)
            self.assertLess(bottom, height * 0.86)
            self.assertLess(right, size)

    def test_name_emphasis_uses_subpixel_strokes(self):
        from server.src.name_layout import SAMPLE, layout
        for enabled, weight in [(False, 0.25), (True, 0.5)]:
            lines = layout(enabled, "音韵季", "白鸟羽翼斗篷", "season", None, 23, 15, 188, 70, 4, 2)
            self.assertEqual({run.stroke / SAMPLE for line in lines for run in line.runs}, {weight})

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
