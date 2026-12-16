from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
FONT_PATH = ROOT / "assets" / "fonts" / "LXGWWenKaiMono-Regular.ttf"
OUTPUT_PATH = Path(__file__).resolve().with_name("id_icon_mapping.png")

W, H = 1200, 1420

BG = "#F5F7FB"
CARD = "#FFFFFF"
INK = "#172033"
MUTED = "#5C667A"
LINE = "#DCE2EE"
BLUE = "#3157D5"
BLUE_BG = "#EEF3FF"
GREEN = "#187A5B"
GREEN_BG = "#ECF8F2"
AMBER = "#9A5B13"
AMBER_BG = "#FFF6E7"
CODE_BG = "#F2F4F8"


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_PATH), size)


def text(draw: ImageDraw.ImageDraw, xy: tuple[int, int], value: str, size: int, fill: str = INK, anchor: str = "la") -> None:
    draw.text(xy, value, font=font(size), fill=fill, anchor=anchor)


def rounded(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], radius: int = 22, fill: str = CARD, outline: str | None = LINE, width: int = 2) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def pill(draw: ImageDraw.ImageDraw, xy: tuple[int, int], value: str, size: int, fg: str, bg: str, pad_x: int = 16, pad_y: int = 8) -> int:
    f = font(size)
    bbox = draw.textbbox((0, 0), value, font=f)
    w = bbox[2] - bbox[0] + pad_x * 2
    h = bbox[3] - bbox[1] + pad_y * 2
    x, y = xy
    rounded(draw, (x, y, x + w, y + h), radius=h // 2, fill=bg, outline=None, width=0)
    draw.text((x + pad_x, y + h // 2), value, font=f, fill=fg, anchor="lm")
    return w


def arrow_down(draw: ImageDraw.ImageDraw, cx: int, y1: int, y2: int, color: str = BLUE) -> None:
    draw.line((cx, y1, cx, y2 - 10), fill=color, width=5)
    draw.polygon([(cx - 11, y2 - 14), (cx + 11, y2 - 14), (cx, y2)], fill=color)


def arrow_right(draw: ImageDraw.ImageDraw, x1: int, x2: int, cy: int, color: str = BLUE) -> None:
    draw.line((x1, cy, x2 - 10, cy), fill=color, width=4)
    draw.polygon([(x2 - 14, cy - 9), (x2 - 14, cy + 9), (x2, cy)], fill=color)


def stage_title(draw: ImageDraw.ImageDraw, x: int, y: int, number: str, title: str, note: str) -> None:
    draw.ellipse((x, y, x + 42, y + 42), fill=BLUE)
    draw.text((x + 21, y + 21), number, font=font(22), fill="#FFFFFF", anchor="mm")
    text(draw, (x + 58, y + 3), title, 30, INK)
    text(draw, (x + 58, y + 44), note, 19, MUTED)


def main() -> None:
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    # Header
    draw.rectangle((70, 54, 82, 154), fill=BLUE)
    text(draw, (102, 48), "ID 与 icon 对应原理", 56, INK)
    text(draw, (104, 126), "离线导出时绑定，运行时按文件名前缀取图", 24, MUTED)

    # Key takeaway
    rounded(draw, (70, 182, 1130, 300), radius=22, fill=BLUE_BG, outline="#CBD8FF", width=2)
    pill(draw, (94, 196), "核心结论", 18, BLUE, "#DCE6FF")
    text(draw, (98, 232), "服务端不是从 ID 反算 icon，而是查找文件名以“ID_”开头的 PNG。", 27, INK)
    text(draw, (98, 268), "映射关系在导出客户端图标时，就已经写进了图片文件名。", 20, MUTED)

    # Stage 1
    rounded(draw, (70, 310, 1130, 586))
    stage_title(draw, 98, 334, "1", "读取客户端装扮定义", "同一个装扮条目同时包含内部名与 icon key")

    rounded(draw, (100, 420, 628, 560), radius=16, fill=CODE_BG, outline="#E3E8F1")
    text(draw, (122, 436), "OutfitDefs.json（示意）", 18, MUTED)
    text(draw, (122, 468), "name : CharSkyKidExampleHair", 21, INK)
    text(draw, (122, 498), "type : hair", 21, INK)
    text(draw, (122, 528), "icon : UiOutfitExampleHair", 21, INK)

    arrow_right(draw, 648, 706, 490)
    rounded(draw, (724, 420, 1100, 560), radius=16, fill=GREEN_BG, outline="#BFE6D5")
    text(draw, (746, 436), "ID = FNV-1a-32(name)", 21, GREEN)
    text(draw, (746, 472), "1155897192", 32, INK)
    text(draw, (746, 526), "NpcDefs 也提供同一数字 ID / 部位", 17, MUTED)

    arrow_down(draw, 600, 586, 636)

    # Stage 2
    rounded(draw, (70, 636, 1130, 958))
    stage_title(draw, 98, 658, "2", "导出图标，并写入文件名", "拿到 icon 对应的图集区域后裁成透明 PNG")

    boxes = [
        ("icon key", "UiOutfitExampleHair", "OutfitDefs.icon 字段"),
        ("atlas 区域", "UIPackedAtlas.lua", "记录 image + uv"),
        ("裁剪 PNG", "KTX / BC4", "按 uv 裁出图标"),
    ]
    bx = 100
    for idx, (label, value, sub) in enumerate(boxes):
        rounded(draw, (bx, 780, bx + 286, 866), radius=16, fill=CODE_BG, outline="#E3E8F1")
        text(draw, (bx + 18, 794), label, 17, MUTED)
        text(draw, (bx + 18, 818), value, 20, INK)
        text(draw, (bx + 18, 844), sub, 15, MUTED)
        if idx < 2:
            arrow_right(draw, bx + 294, bx + 356, 823)
        bx += 356

    rounded(draw, (100, 884, 1100, 928), radius=12, fill=GREEN_BG, outline=None, width=0)
    text(draw, (120, 906), "文件名规则：  {id}_{中文名}_{英文名}.png", 21, GREEN, anchor="lm")

    arrow_down(draw, 600, 958, 1008)

    # Stage 3
    rounded(draw, (70, 1008, 1130, 1262))
    stage_title(draw, 98, 1032, "3", "运行时按 ID 找图片", "请求进来后，只需要部位和 ID 前缀")

    pill(draw, (100, 1130), "GET /img/cosmetic/hair/1155897192", 21, "#FFFFFF", BLUE, pad_x=20, pad_y=12)
    arrow_right(draw, 586, 650, 1158)
    rounded(draw, (666, 1120, 1100, 1198), radius=14, fill=CODE_BG, outline="#E3E8F1")
    text(draw, (686, 1134), "查找 hair / 1155897192_*.png", 21, INK)
    text(draw, (686, 1166), "命中后缩放，返回 PNG", 18, MUTED)

    text(draw, (100, 1218), "cosmetic_data.json 负责名称与元数据：id / name_cn / internal_name / icon / mesh", 18, MUTED)

    # Note
    rounded(draw, (70, 1292, 1130, 1386), radius=20, fill=AMBER_BG, outline="#F3D7AA", width=2)
    pill(draw, (94, 1312), "注意", 18, AMBER, "#FFE6BD")
    text(draw, (172, 1316), "FNV-1a 是单向哈希：只有 ID 不能反推出内部名或 icon key。", 22, INK)
    text(draw, (172, 1350), "若本地没有图片，只能重新扫描客户端装扮定义来重建映射。", 18, MUTED)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUTPUT_PATH, quality=95)
    print(OUTPUT_PATH)


if __name__ == "__main__":
    main()
