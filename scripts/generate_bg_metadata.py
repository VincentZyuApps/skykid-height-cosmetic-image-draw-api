"""
提取背景图片主题色，生成 background.json

用法:
  cd skykid-height-cosmetic-image-draw-api
  python scripts/generate_bg_metadata.py              # 增量更新 + 自动备份
  python scripts/generate_bg_metadata.py --skip-bak   # 增量更新，跳过备份
  python scripts/generate_bg_metadata.py --force       # 全量重建 + 自动备份
  python scripts/generate_bg_metadata.py --force --skip-bak  # 全量重建，跳过备份

输出: assets/background/json/background.json
备份: assets/background/json/background.bak.YYYYMMDD-HHmmss.json
"""

from PIL import Image
import json
import os
import sys
import shutil
from datetime import datetime

BG_DIR = os.path.join(os.path.dirname(__file__), '..', 'assets', 'background')
OUT_DIR = os.path.join(os.path.dirname(__file__), '..', 'assets', 'background', 'json')
OUT_FILE = os.path.join(OUT_DIR, 'background.json')

# 颜色名称 → RGB 调色板 (固定 23 个单词)
COLOR_PALETTE = [
    # 黑灰白
    ("black",    (15,  15,  15)),
    ("gray",     (128, 128, 128)),
    ("silver",   (192, 192, 192)),
    ("white",    (245, 245, 245)),
    ("cream",    (240, 230, 190)),
    # 蓝系
    ("navy",     (30,  50,  110)),
    ("indigo",   (70,  50,  140)),
    ("blue",     (60,  110, 200)),
    ("cyan",     (80,  200, 210)),
    # 红/粉
    ("red",      (200, 30,  30)),
    ("pink",     (230, 150, 170)),
    ("coral",    (230, 130, 100)),
    # 橙/黄
    ("orange",   (230, 150, 50)),
    ("gold",     (210, 180, 60)),
    ("yellow",   (230, 210, 80)),
    # 大地
    ("brown",    (130, 85,  45)),
    ("beige",    (210, 195, 160)),
    # 绿
    ("green",    (60,  150, 70)),
    ("teal",     (50,  150, 130)),
    ("olive",    (110, 120, 50)),
    ("lime",     (130, 200, 60)),
    # 紫
    ("purple",   (130, 60,  180)),
    ("lavender", (180, 155, 210)),
]


def color_distance(c1, c2):
    """加权欧氏距离，近似人眼感知"""
    r1, g1, b1 = c1
    r2, g2, b2 = c2
    rmean = (r1 + r2) / 2
    return (
        (2 + rmean / 256) * (r1 - r2) ** 2 +
        4 * (g1 - g2) ** 2 +
        (2 + (255 - rmean) / 256) * (b1 - b2) ** 2
    ) ** 0.5


def rgb_to_name(rgb):
    """将 RGB 映射到最近的单词颜色名"""
    return min(COLOR_PALETTE, key=lambda p: color_distance(rgb, p[1]))[0]


def rgb_to_hex(rgb):
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def extract_colors(image_path, n=3):
    """从图片中提取 n 个主色调，返回 [(r,g,b), ...]"""
    img = Image.open(image_path).convert('RGB')
    img_small = img.resize((60, 60), Image.LANCZOS)
    quantized = img_small.quantize(colors=24, method=Image.Quantize.MEDIANCUT)
    palette = quantized.getpalette()
    counts = quantized.getcolors()

    color_counts = []
    for count, idx in counts:
        r, g, b = palette[idx * 3], palette[idx * 3 + 1], palette[idx * 3 + 2]
        color_counts.append((count, (r, g, b)))
    color_counts.sort(key=lambda x: -x[0])

    result = []
    used_names = set()
    for _, rgb in color_counts:
        name = rgb_to_name(rgb)
        if name in used_names:
            for _, rgb2 in color_counts:
                name2 = rgb_to_name(rgb2)
                if name2 not in used_names:
                    result.append(rgb2)
                    used_names.add(name2)
                    break
            continue
        result.append(rgb)
        used_names.add(name)
        if len(result) >= n:
            break

    if len(result) < n:
        for _, rgb in color_counts:
            if rgb not in result:
                result.append(rgb)
            if len(result) >= n:
                break

    return result[:n]


def backup_json():
    """备份现有 JSON，格式: background.bak.YYYYMMDD-HHmmss.json"""
    if not os.path.isfile(OUT_FILE):
        return None
    ts = datetime.now().strftime('%Y%m%d-%H%M%S')
    basename = os.path.splitext(os.path.basename(OUT_FILE))[0]
    bak_name = f"{basename}.bak.{ts}.json"
    bak_path = os.path.join(OUT_DIR, bak_name)
    shutil.copy2(OUT_FILE, bak_path)
    return bak_path


def load_existing():
    """加载已有 JSON 数据"""
    if os.path.isfile(OUT_FILE):
        with open(OUT_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def _compact_short_arrays(text):
    """将 JSON 中的短字符串数组压缩为单行。
    例如:
        "color": [
          "red",
          "blue"
        ]
    变成:
        "color": ["red", "blue"]
    """
    import re
    # 匹配多行的短字符串数组（元素全是字符串，总字符数 < 200）
    pattern = re.compile(
        r'(\[)(?:\s*\n\s*)("[^"]*"(?:\s*,\s*\n\s*"[^"]*")*)\s*\n\s*(\])'
    )

    def replacer(m):
        inner = m.group(2)
        # 清理换行和多余空格，保留逗号后的单空格
        items = re.findall(r'"[^"]*"', inner)
        compact = ', '.join(items)
        return f'[{compact}]'

    return pattern.sub(replacer, text)


def main():
    args = sys.argv[1:]
    skip_bak = '--skip-bak' in args
    force = '--force' in args

    os.makedirs(OUT_DIR, exist_ok=True)

    # 扫描图片
    files = sorted(f for f in os.listdir(BG_DIR)
                   if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"))
                   and os.path.isfile(os.path.join(BG_DIR, f)))
    file_set = set(files)
    total = len(files)

    # 加载旧数据
    old_data = load_existing()
    old_keys = {name for name, row in old_data.items() if not row.get("retired")}

    # 分类：新图 / 已有图 / 已删除图
    new_files = [f for f in files if f not in old_keys]
    kept_files = [f for f in files if f in old_keys]
    removed_files = old_keys - file_set

    if not force and not new_files and not removed_files:
        print(f"✅ 没有新增/删除图片，无需更新。（共 {total} 张）")
        return

    # 备份
    if not skip_bak and old_data:
        bak_path = backup_json()
        if bak_path:
            print(f"📦 备份: {os.path.basename(bak_path)}")

    # 构建数据
    data = {}
    process_count = 0

    if force:
        # 全量重建
        to_process = files
        mode = "全量重建"
    else:
        # 增量：保留旧数据，只处理新图
        # 先复制旧数据中仍然存在的图片
        for f in kept_files:
            data[f] = old_data[f]
        to_process = new_files
        mode = "增量更新"

    print(f"\n📂 共 {total} 张图 | 新增: {len(new_files)} | 删除: {len(removed_files)} | 模式: {mode}")
    if force:
        print(f"⚠️  --force 全量重建，所有图片重新提取颜色（但保留已有的 tag）")

    if to_process:
        print(f"\n开始提取 {len(to_process)} 张图片颜色...\n")

    for i, filename in enumerate(to_process, 1):
        filepath = os.path.join(BG_DIR, filename)
        colors = extract_colors(filepath, n=3)
        names = [rgb_to_name(c) for c in colors]
        hexes = [rgb_to_hex(c) for c in colors]

        # 保留旧 tag（如果存在）
        old_tags = old_data.get(filename, {}).get('tag', [])

        data[filename] = {
            "color": names,
            "tag": old_tags
        }

        process_count += 1
        color_info = ', '.join(f"{n}({h})" for n, h in zip(names, hexes))
        tag_note = f" (保留 {len(old_tags)} 个 tag)" if old_tags else ""
        print(f"  [{i:3d}/{len(to_process)}] {filename[:16]}.. → {color_info}{tag_note}")

    assign_indexes(data, old_data)

    # 写入（压缩短数组到单行）
    raw = json.dumps(data, ensure_ascii=False, indent=2)
    compressed = _compact_short_arrays(raw)
    with open(OUT_FILE, 'w', encoding='utf-8') as f:
        f.write(compressed)
        f.write('\n')

    # 汇总
    print(f"\n✅ 完成！输出: {OUT_FILE}")
    print(f"   总计: {total} 张 | 处理: {process_count} | 删除: {len(removed_files)}")
    if removed_files:
        print(f"   已移除的图片: {', '.join(sorted(removed_files)[:5])}{'...' if len(removed_files) > 5 else ''}")


def assign_indexes(data, old_data):
    """重提颜色也保留原编号。已删图片保留编号，恢复同名文件时可以继续使用。"""
    next_index = max((row["index"] for row in old_data.values()), default=0) + 1
    for filename in sorted(data):
        if filename in old_data:
            data[filename]["index"] = old_data[filename]["index"]
        else:
            data[filename]["index"] = next_index
            next_index += 1
    for filename, row in old_data.items():
        if filename not in data:
            data[filename] = {**row, "retired": True}


if __name__ == '__main__':
    main()
