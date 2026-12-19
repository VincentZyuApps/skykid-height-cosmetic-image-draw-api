"""从实际文件读取 Logo 和字体信息。使用 --check 只验证清单。"""
import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageFont

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def logos(root: Path) -> dict:
    rows = {}
    originals = {}
    for path in sorted(root.rglob("*"), key=lambda p: p.as_posix()):
        if path.suffix.lower() not in {".png", ".webp", ".jpg", ".jpeg"} or not path.is_file():
            continue
        name = path.relative_to(root).as_posix()
        kind = "project" if name.startswith("project/") else "slogan" if path.stem.startswith("SLOGEN") else "wordmark"
        with Image.open(path) as image:
            rows[name] = dict(
                kind=kind, format=image.format, width=image.width, height=image.height,
                transparent=image.convert("RGBA").getchannel("A").getextrema()[0] < 255,
                bytes=path.stat().st_size,
            )
        digest = hashlib.sha256(path.read_bytes()).digest()
        first = originals.setdefault(digest, name)
        if first != name:
            rows[name]["duplicate_of"] = first
    return rows


def fonts(root: Path) -> dict:
    rows = {}
    for path in sorted(root.iterdir()):
        if path.suffix.lower() not in {".ttf", ".otf", ".ttc"} or not path.is_file():
            continue
        family, style = ImageFont.truetype(str(path), 16).getname()
        rows[path.name] = dict(family=family, style=style, format=path.suffix[1:].upper(), bytes=path.stat().st_size)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    catalogs = {
        ASSETS / "logo/json/logo.json": logos(ASSETS / "logo"),
        ASSETS / "font/font.json": fonts(ASSETS / "font"),
    }
    for path, rows in catalogs.items():
        if args.check:
            if not path.is_file() or json.loads(path.read_text(encoding="utf-8")) != rows:
                raise SystemExit(f"清单需要更新 {path}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(path.relative_to(ASSETS), len(rows))


if __name__ == "__main__":
    main()
