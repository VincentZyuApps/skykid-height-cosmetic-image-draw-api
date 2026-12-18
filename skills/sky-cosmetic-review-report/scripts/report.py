# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools>=4.50", "brotli", "pillow>=10.4", "jinja2>=3.1"]
# ///
"""以已提交的装扮快照生成离线 HTML 和 GitHub Release 正文。不会修改映射或发布。"""
from __future__ import annotations

import argparse
import base64
import html
import io
import json
import re
import subprocess
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import urlopen

from fontTools import subset
from fontTools.ttLib import TTFont
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from PIL import Image

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[1]
sys.path.insert(0, str(ROOT))
from core.icons import ICON_TYPES, choose_image
from core.schema import PENDING, SLOTS, check_unique

CATALOG = "assets/cosmetic/json/cosmetic.json"
IMAGES = "assets/cosmetic/image"
FONT = "assets/fonts/LXGWWenKaiMono-Regular.ttf"
SLOT_NAMES = dict(zip(SLOTS, "身体 面部 脚部 头发 帽子 角饰 面具 颈部 背饰 斗篷".split(), strict=True))
SOURCE_NAMES = dict(season="季节", event="活动", permanent="常驻", collab="联动", other="其他")
BEIJING = timezone(timedelta(hours=8))


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def revision(ref: str) -> str:
    return git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()


def github_repo(repo: str | None) -> str:
    if not repo:
        url = git("remote", "get-url", "origin").decode().strip()
        repo = re.sub(r"^(?:git@github\.com:|https://github\.com/)", "", url).removesuffix(".git")
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII):
        raise ValueError("请用 --repo OWNER/REPO 指定 GitHub 仓库")
    return repo


def catalog(sha: str) -> dict:
    data = json.loads(git("show", f"{sha}:{CATALOG}"))
    check_unique(data)
    return {f"{slot}:{r['id']}": r for slot, rows in data.items() for r in rows}


def icon_paths(sha: str) -> dict:
    paths = defaultdict(list)
    for name in git("ls-tree", "-r", "-z", "--name-only", sha, "--", IMAGES).decode().split("\0"):
        p = Path(name)
        number, sep, _ = p.name.partition("_")
        if (p.parent.parent.as_posix() == IMAGES and p.parent.name in SLOTS and sep
                and number.isascii() and number.isdecimal() and p.suffix.lower() in ICON_TYPES):
            paths[f"{p.parent.name}:{int(number)}"].append(p)
    return paths


def uri(kind: str, data: bytes) -> str:
    return "data:" + kind + ";base64," + base64.b64encode(data).decode("ascii")


def thumb(data: bytes) -> str:
    with Image.open(io.BytesIO(data)) as image:
        image = image.convert("RGBA")
        image.thumbnail((176, 176), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        image.save(out, "PNG", optimize=True)
    return uri("image/png", out.getvalue())


def embedded_font(sha: str, page: str) -> str:
    # 只选页面实际需要的字，保留版权和授权信息。所有输入字体均来自同一快照。
    visible = html.unescape(re.sub(r"<[^>]+>", "", page) + "".join(re.findall(r'placeholder="([^"]+)"', page)))
    font = TTFont(io.BytesIO(git("show", f"{sha}:{FONT}")), recalcTimestamp=False)
    opts = subset.Options()
    opts.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
    sub = subset.Subsetter(options=opts)
    sub.populate(text=visible + "".join(map(chr, range(32, 127))))
    sub.subset(font)
    for num, name in [(1, "Sky Review"), (3, "Sky Review Regular"), (4, "Sky Review Regular"),
                      (6, "SkyReview-Regular")]:
        font["name"].removeNames(nameID=num)
        font["name"].setName(name, num, 3, 1, 0x409)
    font.flavor = "woff2"
    file = io.BytesIO()
    font.save(file)
    return uri("font/woff2", file.getvalue())


def link(label: str, url: str) -> tuple[str, str]:
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.username is not None
            or any(c.isspace() or c in '<>"\\|' for c in url)):
        raise ValueError(f"请提供公开 HTTPS 证据链接，检查 {label}")
    return label, quote(url, safe=":/%#?=&-._~+")


def verify_image(pair: tuple[str, bytes]) -> None:
    url, data = pair
    for attempt in range(3):
        try:
            with urlopen(url, timeout=20) as res:
                if res.status != 200 or res.read(len(data) + 1) != data:
                    raise ValueError(f"图标与 Git 快照不一致 {url}")
            return
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def select(args, rows: dict, images: dict) -> tuple[dict, dict]:
    if args.review:
        spec = json.loads(args.review.read_text(encoding="utf-8-sig"))
        old = catalog(revision(spec["base"])) if spec.get("base") else {}
        return spec, old
    if args.since:
        old = catalog(revision(args.since))
        keys = [k for k, r in rows.items() if k not in old or r["name_cn"] != old[k]["name_cn"]]
        title, label = "光遇装扮名称变更", "新增或改名"
        summary = "按部位和完整 ID 对照当前库与基线，仅列出新增记录及中文显示名变化。"
    else:
        old = {}
        keys = [k for k, r in rows.items() if r["name_cn"] == PENDING and (not args.with_icons or images.get(k))]
        title, label = "光遇装扮待标清单", "有图待标" if args.with_icons else "待标"
        summary = "按部位与完整 ID 展示现有记录。图标可辅助识别款式，不能单独证明玩家可获取。"
    return dict(title=title, summary=summary, groups=[
        dict(name=label, note="", items=[dict(key=k) for k in keys])]), old


def prepare(spec, rows, images, old, repo, sha):
    seen, raw = set(), {}
    for group in spec["groups"]:
        group.setdefault("note", "")
        for entry in group["items"]:
            key = entry["key"]
            if key not in rows or key in seen:
                raise ValueError(f"部位和 ID 不存在或重复 {key}")
            seen.add(key)
            slot, number = key.split(":")
            row = rows[key]
            name = row["name_cn"]
            if entry.get("name", name) != name:
                raise ValueError(f"{key} 显示名与快照不一致，检查 --ref")
            before = old.get(key, {}).get("name_cn") if old else None
            image = choose_image(images.get(key, []), name)
            url = pic = ""
            if image:
                path = image.as_posix()
                url = f"https://raw.githubusercontent.com/{repo}/{sha}/{quote(path)}"
                raw[url] = git("show", f"{sha}:{path}")
                pic = thumb(raw[url])
            primary = ""
            if main := entry.get("primary"):
                owner = rows[f"{main}:{number}"]
                if main == slot or not row["internal_name"] or owner["internal_name"] != row["internal_name"]:
                    raise ValueError(f"无法核对主部位 {key}")
                primary = SLOT_NAMES[main] + " · " + owner["name_cn"]
            entry.update(name=name, slot=slot, part=SLOT_NAMES[slot], source=SOURCE_NAMES[row["source_type"]],
                         old=before if before != name else "", added=bool(old and key not in old),
                         primary=primary, reason=entry.get("reason", ""), hint=entry.get("hint", ""),
                         links=[link(*pair) for pair in entry.get("links", [])],
                         proposal=entry.get("proposal", ""), row=row, url=url, pic=pic)
    if not seen:
        raise ValueError("没有符合条件的记录，未生成空报告")
    return raw


def md(s: str) -> str:
    text = html.escape(" ".join(s.split()), quote=False)
    return re.sub(r"([\\\x60*_\[\]|~])", r"\\\1", text).replace("@", "&#64;")


def markdown(spec, repo, sha, version, stamp) -> str:
    lines = [f"## {md(spec['title'])} · {version}", "", md(spec["summary"]), "",
             f"北京时间 {stamp} · [数据快照 {sha[:8]}](https://github.com/{repo}/blob/{sha}/{CATALOG})",
             "", "下载附件中的 **HTML** 后可离线查图、筛选和展开字段。Markdown 中的图标取自上方快照。", ""]
    for group in spec["groups"]:
        lines.extend([f"### {md(group['name'])}（{len(group['items'])}）", "", md(group["note"]), "",
                      "| 图标 | 部位与 ID | 显示名 | 核对说明 |", "|:---:|---|---|---|"])
        for e in group["items"]:
            icon = f'<img src="{e["url"]}" width="56" height="56" alt="{e["key"]}">' if e["url"] else "缺图"
            name = "**" + md(e["name"]) + "**"
            if e["old"]:
                name = md(e["old"]) + " → " + name
            elif e["added"]:
                name = "新增 " + name
            for label, field in [("建议", "proposal"), ("主部位", "primary"), ("线索", "hint")]:
                if e[field]:
                    name += "<br>" + label + " · " + md(e[field])
            notes = [md(e["reason"])] if e["reason"] else []
            if e["links"]:
                notes.append(" · ".join(f"[{md(a)}]({b})" for a, b in e["links"]))
            desc = "<br>".join(notes) or md(e["row"]["internal_name"]) or "—"
            lines.append(f'| {icon} | {e["part"]} · {e["source"]}<br><code>{e["key"]}</code> | {name} | {desc} |')
        lines.append("")
    return "\n".join(lines)


def build(args):
    sha = revision(args.ref)
    repo = github_repo(args.repo)
    version = re.search(r'^version = "([\w.+-]+)"', git("show", sha + ":pyproject.toml").decode(), re.M)[1]
    now = datetime.now(BEIJING)
    tag = f"report-v{version}-{now:%Y%m%d-%H%M%S}-UTC8"
    stamp = now.strftime("%Y-%m-%d %H:%M:%S")
    rows, images = catalog(sha), icon_paths(sha)
    spec, old = select(args, rows, images)
    raw = prepare(spec, rows, images, old, repo, sha)
    if args.verify_raw:
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(verify_image, raw.items()))
    assets = SKILL / "assets"
    env = Environment(loader=FileSystemLoader(assets), autoescape=True, undefined=StrictUndefined)
    render = env.get_template("report.html").render
    context = dict(report=spec, sha=sha, version=version, stamp=stamp, repo=repo, tag=tag,
                   total=sum(len(g["items"]) for g in spec["groups"]), slots=SLOT_NAMES,
                   logo=thumb(git("show", sha + ":cli/review/logo.png")),
                   license=(assets / "LXGW-OFL.txt").read_text(encoding="utf8"))
    page = render(font=embedded_font(sha, render(font="", **context)), **context)
    notes = markdown(spec, repo, sha, version, stamp)
    folder = args.out.resolve() / tag
    folder.mkdir(parents=True, exist_ok=False)
    for ext, content in [("html", page), ("md", notes)]:
        (folder / f"{tag}.{ext}").write_text(content, encoding="utf8", newline="\n")
    print(json.dumps(dict(tag=tag, repo=repo, sha=sha, records=context["total"], icons=len(raw),
                          verified=args.verify_raw, folder=str(folder), markdown_chars=len(notes)), ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--review", type=Path, help="分组校对 JSON")
    source.add_argument("--since", help="对比基线提交，显示新增与改名")
    source.add_argument("--pending", action="store_true", help="查看待标")
    parser.add_argument("--with-icons", action="store_true", help="待标中只看有图的条目")
    parser.add_argument("--ref", default="HEAD", help="数据、版本和图标所在的 Git 提交")
    parser.add_argument("--repo", help="用于生成 raw 链接的 GitHub OWNER/REPO，默认取 origin")
    parser.add_argument("--out", type=Path, required=True, help="输出父目录")
    parser.add_argument("--verify-raw", action="store_true", help="在线逐个比对 GitHub raw 图标与 Git 字节")
    args = parser.parse_args()
    if args.with_icons and not args.pending:
        parser.error("--with-icons 仅用于 --pending")
    build(args)


if __name__ == "__main__":
    main()
