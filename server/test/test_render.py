# 出图复现脚本：向运行中的 FastAPI 服务请求 /img/render 并保存 JPEG。
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode, urlparse, urlunparse

ITEM_NAMES = ["body", "face", "feet", "hair", "hat", "horn", "mask", "neck", "prop", "wing"]
DEFAULT_BASE_URL = "http://127.0.0.1:60704"
OUTPUT_DIR = Path(__file__).resolve().parent / "output"
BACKGROUND_DIR = Path(__file__).resolve().parents[2] / "assets" / "background"

# 预设对应 README 的四张效果预览图，三个国服预设按真实离线二维码提取 ID。
# 每个预设都在 query 里钉死 bg，四张分属蓝绿/深蓝/暗红/暖金四种色调，保证 --test all 可复现。
PRESETS: dict[str, dict] = {
    "0": {
        "slug": "测试假数据",
        "query": {
            "bg_x": "1280",
            "bg_y": "720",
            "bg": "1b0366ef9fa3dacf2b633811a7df2f98.webp",
            "author_name_1": "",
            "author_name_2": "青柠",
            "currentHeight_txt": "1.23457",
            "scale_txt": "0.1234567890",
            "height_txt": "9.8765432100",
            "minHeight_txt": "9.9999999900",
            "maxHeight_txt": "0.1111111100",
        },
        "cosmetics": {
            "body": "3114889986",
            "hair": "2737207737",
            "mask": "2954671753",
            "wing": "803430286",
            "neck": "3800884691",
            "feet": "1532093990",
            "hat": "1536064283",
            "face": "3599986885",
            "prop": "992885953",
            "horn": "3307772112",
        },
    },
    "1": {
        "slug": "国服白鸟斗",
        "query": {
            "bg_x": "1920",
            "bg_y": "1080",
            "bg": "c8aa2a5f44024f8266e355c618dda8fc.webp",
            "author_name_1": "",
            "author_name_2": "青柠",
            "currentHeight_txt": "3.74853",
            "scale_txt": "0.0090000000",
            "height_txt": "1.2589219854",
            "minHeight_txt": "13.5253000000",
            "maxHeight_txt": "1.5253000000",
        },
        "cosmetics": {
            "body": "3114889986",
            "face": "3599986885",
            "feet": "1532093990",
            "hair": "2737207737",
            "hat": "1536064283",
            "horn": "3307772112",
            "mask": "2954671753",
            "neck": "3800884691",
            "prop": "992885953",
            "wing": "803430286",
        },
    },
    "2": {
        "slug": "国服猫猫头",
        "txt_name": False,
        "query": {
            "bg_x": "1920",
            "bg_y": "1080",
            "bg": "f5b457a78791f26f54c6881a39a3c87f.webp",
            "author_name_1": "",
            "author_name_2": "青柠",
            "currentHeight_txt": "7.68970",
            "scale_txt": "0.0000000000",
            "height_txt": "-0.0299000000",
            "minHeight_txt": "13.6000200000",
            "maxHeight_txt": "1.6000200000",
        },
        "cosmetics": {
            "body": "3359163064",
            "face": "3599986885",
            "feet": "1532093990",
            "hair": "3509269224",
            "hat": "1499641684",
            "horn": "852200715",
            "mask": "2954671753",
            "neck": "2386007621",
            "prop": "3127747591",
            "wing": "3725406473",
        },
    },
    "3": {
        "slug": "国服美西螈",
        "txt_name": False,
        "query": {
            "bg_x": "1920",
            "bg_y": "1080",
            "bg": "12c79628f509ab35af747a0e2f19f45e.webp",
            "currentHeight_txt": "12.67141",
            "scale_txt": "0.0439500000",
            "height_txt": "-1.8120600000",
            "minHeight_txt": "13.2352400000",
            "maxHeight_txt": "1.2352400000",
        },
        "cosmetics": {
            "body": "1796000040",
            "face": "3599986885",
            "feet": "1532093990",
            "hair": "667804750",
            "hat": "2656707950",
            "horn": "4281186011",
            "mask": "578857470",
            "neck": "268594609",
            "prop": "1312009238",
            "wing": "2789095970",
        },
    },
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="test_render",
        description="复现/自定义光崽档案出图，请求服务端 /img/render 并保存图片。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例:\n"
            "  uv run python server/test/test_render.py --test\n"
            "  uv run python server/test/test_render.py --test all --open\n"
            "  uv run python server/test/test_render.py --cosmetic body=9501707 --no-txt-name\n"
            "  uv run python server/test/test_render.py --all-real --show-url\n"
        ),
    )
    parser.add_argument("--test", nargs="?", const="0", metavar="PRESET", help="使用内置预设 0/1/2/3 或 all，不带数字默认为 0")
    parser.add_argument("--list-presets", action="store_true", help="列出内置预设后退出")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"服务地址，默认 {DEFAULT_BASE_URL}")
    parser.add_argument("--cosmetic", action="append", metavar="KEY=VAL", help="指定部位装扮，可重复，如 --cosmetic body=9501707")
    parser.add_argument("--param", action="append", metavar="K=V", help="原样透传任意 query 参数，可重复")
    parser.add_argument("--no-cosmetic", action="store_true", help="不传任何装扮，验证空卡片")
    parser.add_argument("--all-real", action="store_true", help="十个部位各取一个真实装扮 ID")
    parser.add_argument("--random-real", type=int, metavar="N", help="随机取 N 个真实装扮 ID 填入前 N 个部位")
    parser.add_argument("--width", type=int, help="画布宽度 bg_x")
    parser.add_argument("--height", type=int, help="画布高度 bg_y")
    parser.add_argument("--bg", help="背景图片文件名或服务端白名单内的 HTTPS URL")
    parser.add_argument("--bg-index", type=int, metavar="N", help="从本机 assets/background 排序后取第 N 张（负数从末尾数），避免随机背景")
    parser.add_argument("--gm", type=int, help="背景模糊半径")
    parser.add_argument("--panel", metavar="X,Y,W,H", help="面板位置与尺寸，如 125,85,1670,900")
    parser.add_argument("--cr", type=int, help="面板圆角")
    parser.add_argument("--op", type=int, help="面板透明度")
    parser.add_argument("--current", help="当前身高数值 currentHeight_txt")
    parser.add_argument("--scale", help="s 值 scale_txt")
    parser.add_argument("--h-value", help="当前 h 值 height_txt")
    parser.add_argument("--min-height", help="最低身高 minHeight_txt")
    parser.add_argument("--max-height", help="最高身高 maxHeight_txt")
    parser.add_argument("--title", help="标题文字 title_txt")
    parser.add_argument("--author1", help="作者 1，传空字符串则不显示")
    parser.add_argument("--author2", help="作者 2，传空字符串则不显示")
    parser.add_argument("--txt-name", dest="txt_name", action="store_true", default=None, help="为每个部位发送 {item}-txt_name=true")
    parser.add_argument("--no-txt-name", dest="txt_name", action="store_false", help="为每个部位发送 {item}-txt_name=false")
    parser.add_argument("-o", "--out", help="输出文件路径；目录会自动创建")
    parser.add_argument("--show-url", action="store_true", help="打印完整请求 URL")
    parser.add_argument("--url-only", action="store_true", help="只打印 URL，不发请求")
    parser.add_argument("--open", dest="open_after", action="store_true", help="保存后用系统默认程序打开")
    parser.add_argument("--timeout", type=float, default=15.0, help="请求超时秒数，默认 15")
    parser.add_argument("--proxy", help="代理地址，如 http://127.0.0.1:7890")
    return parser


def parse_pairs(items: list[str] | None, what: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for item in items or []:
        if "=" not in item:
            fail(f"{what} 需要写成 KEY=VALUE：{item}")
        key, value = item.split("=", 1)
        result[key.strip()] = value.strip()
    return result


def fail(message: str) -> None:
    print(f"[x] {message}", file=sys.stderr)
    raise SystemExit(1)


def resolve_presets(value: str | None) -> list[str]:
    if value is None:
        return [None]
    if value == "all":
        return list(PRESETS)
    if value not in PRESETS:
        fail(f"未知预设 {value}，可选：{', '.join(PRESETS)} 或 all")
    return [value]


def build_query(args: argparse.Namespace, preset: dict | None) -> tuple[dict[str, str], str]:
    query: dict[str, str] = dict(preset["query"]) if preset else {}
    cosmetics: dict[str, str] = dict(preset["cosmetics"]) if preset else {}

    for key, value in parse_pairs(args.cosmetic, "--cosmetic").items():
        if key not in ITEM_NAMES:
            fail(f"未知部位 {key}，可选：{', '.join(ITEM_NAMES)}")
        cosmetics[key] = value

    if args.no_cosmetic:
        cosmetics.clear()
    if args.all_real or args.random_real:
        slots = ITEM_NAMES if args.all_real else ITEM_NAMES[: args.random_real]
        cosmetics.update(real_cosmetics(args.base_url, slots, args.timeout, args.proxy))

    for key, value in parse_pairs(args.param, "--param").items():
        query[key] = value

    if args.width is not None:
        query["bg_x"] = str(args.width)
    if args.height is not None:
        query["bg_y"] = str(args.height)
    for arg_name, key in [("bg", "bg"), ("gm", "gm"), ("cr", "cr"), ("op", "op")]:
        value = getattr(args, arg_name)
        if value is not None:
            query[key] = str(value)
    if args.bg_index is not None and "bg" not in query:
        query["bg"] = pick_local_background(args.bg_index)
    if args.panel:
        parts = [part.strip() for part in args.panel.split(",")]
        if len(parts) != 4:
            fail(f"--panel 需要四个数字：{args.panel}")
        for key, value in zip(["x", "y", "w", "h"], parts):
            query[key] = value
    for arg_name, key in [
        ("current", "currentHeight_txt"),
        ("scale", "scale_txt"),
        ("h_value", "height_txt"),
        ("min_height", "minHeight_txt"),
        ("max_height", "maxHeight_txt"),
        ("title", "title_txt"),
        ("author1", "author_name_1"),
        ("author2", "author_name_2"),
    ]:
        value = getattr(args, arg_name)
        if value is not None:
            query[key] = value

    txt_name = args.txt_name if args.txt_name is not None else bool(preset and preset.get("txt_name", True))
    for item in ITEM_NAMES:
        name = cosmetics.get(item)
        if not name:
            continue
        suffix = "id" if str(name).lstrip("-").isdigit() else "name"
        query[f"{item}_{suffix}"] = name
        query[f"{item}-txt_name"] = "true" if txt_name else "false"

    slug = preset["slug"] if preset else "custom"
    return query, slug


def pick_local_background(index: int) -> str:
    """🖼️ 从本机素材目录按序号挑一张背景，只把文件名发给服务端。"""
    if not BACKGROUND_DIR.is_dir():
        fail(f"本机没有背景目录：{BACKGROUND_DIR}，请改用 --bg")
    files = sorted(
        path.name
        for path in BACKGROUND_DIR.iterdir()
        if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
    )
    if not files:
        fail(f"{BACKGROUND_DIR} 下没有可用背景")
    try:
        return files[index]
    except IndexError:
        fail(f"--bg-index {index} 超出范围，本机共 {len(files)} 张背景")


def real_cosmetics(base_url: str, slots: list[str], timeout: float, proxy: str | None) -> dict[str, str]:
    """🎲 从服务端装扮 JSON 里为每个部位挑一个真实 ID。"""
    import random

    url = base_url.rstrip("/") + "/assets/cosmetic/json/cosmetic_data.json"
    data = json.loads(fetch_text(url, timeout, proxy))
    by_type: dict[str, list[str]] = {}
    for item in ITEM_NAMES:
        entries = data.get(item) if isinstance(data, dict) else None
        ids = [str(entry["id"]) for entry in entries or [] if isinstance(entry, dict) and entry.get("id")]
        if ids:
            by_type[item] = ids

    picked: dict[str, str] = {}
    for slot in slots:
        options = by_type.get(slot)
        if not options:
            print(f"[!] 装扮数据里没有 {slot} 的记录，改用占位名称")
            picked[slot] = f"测试{slot}"
            continue
        picked[slot] = random.choice(options)
    return picked


def fetch_text(url: str, timeout: float, proxy: str | None) -> str:
    return fetch_bytes(url, timeout, proxy)[1].decode("utf-8", "replace")


def fetch_bytes(url: str, timeout: float, proxy: str | None) -> tuple[str, bytes]:
    handlers: list[urllib.request.BaseHandler] = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(url, headers={"User-Agent": "test-render/1.0"})
    try:
        with opener.open(request, timeout=timeout) as response:
            return response.headers.get("Content-Type", ""), response.read()
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace").strip()
        fail(f"HTTP {error.code} {url}\n    {detail or '(空响应体)'}")
    except urllib.error.URLError as error:
        fail(f"连不上服务 {url}\n    {error.reason}\n    确认 FastAPI 已启动，或加 --proxy http://127.0.0.1:7890")


def output_path(args: argparse.Namespace, preset_key: str | None, slug: str) -> Path:
    if preset_key:
        name = f"render.{preset_key}.{slug}.jpg"
    else:
        name = f"render.custom.{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
    if not args.out:
        return OUTPUT_DIR / name
    target = Path(args.out)
    return target / name if not target.suffix else target


def open_file(path: Path) -> None:
    import os
    import subprocess

    if sys.platform == "win32":
        os.startfile(str(path))  # type: ignore[attr-defined]
        return
    subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main() -> int:
    args = build_parser().parse_args()
    if args.list_presets:
        for key, preset in PRESETS.items():
            print(f"  {key}: {preset['slug']}  ({preset['query'].get('bg_x')}x{preset['query'].get('bg_y')})")
        return 0

    presets = resolve_presets(args.test)
    base = args.base_url.rstrip("/")
    for key in presets:
        preset = PRESETS[key] if key else None
        query, slug = build_query(args, preset)
        url = f"{base}/img/render?{urlencode(query)}"
        if args.show_url or args.url_only:
            print(url)
        if args.url_only:
            continue
        content_type, data = fetch_bytes(url, args.timeout, args.proxy)
        if "image" not in content_type:
            fail(f"响应不是图片（Content-Type={content_type or '未知'}），前 200 字节：{data[:200].decode('utf-8', 'replace')}")
        path = output_path(args, key, slug)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        print(f"[ok] {slug}: {path}  ({len(data)} bytes)")
        if args.open_after:
            open_file(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
