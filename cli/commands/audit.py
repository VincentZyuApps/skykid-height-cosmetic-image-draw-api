"""本机只读检查。"""
import json
from pathlib import Path

from core.audit import audit
from core.client import index_outfits
from core.paths import CATALOG, COSMETIC_DIR
from core.providers import create_asset_provider


def register_subcommand(subparsers):
    parser = subparsers.add_parser("audit-outfits", help="检查部位冲突、来源、图标和客户端差量")
    parser.add_argument("-g", "--game-dir", type=Path)
    parser.add_argument("-j", "--json", type=Path, default=CATALOG)
    parser.add_argument("--images", type=Path, default=COSMETIC_DIR / "image")
    parser.add_argument("-o", "--output", type=Path, help="将完整报告保存到新文件")
    parser.set_defaults(handler=handle_audit)


def handle_audit(args):
    client = None
    if args.game_dir:
        provider = create_asset_provider(args.game_dir)
        try:
            items = provider.read_json("Data/Resources/OutfitDefs.json")
            if not isinstance(items, list):
                raise ValueError("客户端缺少 OutfitDefs.json")
            client = index_outfits(items)
        finally:
            provider.close()
    report = audit(json.loads(args.json.read_bytes()), args.images, client)
    print(f"记录 {report['records']}，独立 ID {report['unique_ids']}，新增候选 {len(report['candidates'])}")
    for name, keys in report["issues"].items():
        print(f"{name}  {len(keys)}  {', '.join(keys[:3])}")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf8") as out:
            json.dump(report, out, ensure_ascii=False, indent=2)
    return 0
