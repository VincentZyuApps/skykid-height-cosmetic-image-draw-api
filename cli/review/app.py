"""本机校对 API。正式文件只读，建议独立保存，禁止目录挂载。"""
from __future__ import annotations

import io
import json
import threading
from collections import defaultdict
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Callable, Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from cosmetic_core import __version__, lookup
from cosmetic_core.client import cross_slot_matches, index_outfits
from cosmetic_core.lookup import choose_image
from cosmetic_core.schema import SLOTS, SOURCES, check_unique, normalize, source_rule
from cosmetic_core.storage import atomic_write, digest, encode

HERE = Path(__file__).parent
ICON_TYPES = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}


class Change(BaseModel):
    action: Literal["save", "remove"]
    slot: str
    id: int
    revision: str
    new_name_cn: str = Field(default="", max_length=120)
    note: str = Field(default="", max_length=1000)


def icon_index(folder: Path, rows: dict) -> dict[str, Path]:
    prefs = json.loads(Path(lookup.__file__).with_name("icon_preferences.json").read_bytes())
    paths = {}
    for slot in SLOTS:
        directory = folder / slot
        if not directory.is_dir():
            continue
        grouped = defaultdict(list)
        for file in directory.iterdir():
            prefix, sep, _ = file.name.partition("_")
            if sep and file.suffix.lower() in ICON_TYPES and file.is_file():
                grouped[f"{slot}:{prefix}"].append(file)
        for key, files in grouped.items():
            if key in rows:
                paths[key] = choose_image(files, prefs.get(key, rows[key]["name_cn"]))
    return paths


@lru_cache(maxsize=512)
def thumbnail(path: Path, mtime: int) -> bytes:
    with Image.open(path) as original:
        original.thumbnail((192, 192), Image.Resampling.LANCZOS)
        image = original.convert("RGBA")
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def read_draft(path: Path) -> tuple[bytes | None, dict]:
    if not path.exists():
        return None, {}
    raw = path.read_bytes()
    try:
        data = json.loads(raw)
        if data["format"] != 1 or not isinstance(data["suggestions"], list):
            raise ValueError
        entries = {}
        for item in data["suggestions"]:
            key = f"{item['slot']}:{item['id']}"
            if key in entries or not all(isinstance(item[k], str) for k in (
                "old_name_cn", "new_name_cn", "internal_name", "note", "updated_at"
            )):
                raise ValueError
            entries[key] = item
        return raw, entries
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(409, "建议文件无法识别，已停止写入。请检查原文件。") from exc


def compare_catalog(data: dict, client: dict) -> dict:
    """客户端只提供核对依据。仅返回正式库已有记录对应的字段。"""
    result = {}
    duplicates = cross_slot_matches(client, data)
    for slot, rows in data.items():
        for row in rows:
            key = slot, int(row["id"])
            match = client.get(key) or duplicates.get(key)
            if not match:
                continue
            fields = {k: match.get(k) or "" for k in ("type", "icon", "mesh", "season")}
            fields["internal_name"] = match["name"]
            rule = source_rule(fields["season"], fields["internal_name"])
            result[f"{slot}:{key[1]}"] = {"fields": fields, "rule": rule}
    return result


def create_app(assets: Path, draft: Path, stop: Callable[[], None], *, outfits: list | None = None) -> FastAPI:
    catalog = assets / "json" / "cosmetic_data.json"
    if draft.resolve().is_relative_to(assets.resolve()):
        raise ValueError("建议文件不能写入正式资源目录")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    lock = threading.Lock()
    catalog_hash = ""
    rows = {}
    icons = {}
    client = index_outfits(outfits) if outfits is not None else None
    comparisons = {}

    def refresh():
        nonlocal catalog_hash, rows, icons, comparisons
        raw = catalog.read_bytes()
        current = digest(raw)
        if current != catalog_hash:
            data = json.loads(raw)
            check_unique(data)
            records = {f"{slot}:{row['id']}": normalize(row) for slot, items in data.items() for row in items}
            paths = icon_index(assets / "image", records)
            comparisons = compare_catalog(data, client) if client is not None else {}
            catalog_hash, rows, icons = current, records, paths

    refresh()

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        if request.method not in ("GET", "HEAD"):
            origin = request.headers.get("origin")
            if (origin != "http://" + request.headers.get("host", "") or
                    request.headers.get("x-cosmetic-review") != "1"):
                return Response("仅允许从本机校对页写入", status_code=403)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'"
        )
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["X-Content-Type-Options"] = "nosniff"
        if "cache-control" not in response.headers:
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def index():
        return FileResponse(HERE / "index.html", media_type="text/html")

    @app.get("/favicon.ico")
    @app.get("/favicon.png")
    def favicon():
        return FileResponse(HERE / "favicon.png", media_type="image/png")

    @app.get("/logo.png")
    def logo():
        return FileResponse(HERE / "logo.png", media_type="image/png")

    @app.get("/review.css")
    def stylesheet():
        return FileResponse(HERE / "review.css", media_type="text/css")

    @app.get("/review-font.ttf")
    def review_font(request: Request):
        # 只给回环校对台读取这一份字体，不挂载素材目录。
        font = assets.parent / "fonts" / "LXGWWenKaiMono-Regular.ttf"
        if not request.client or request.client.host not in ("127.0.0.1", "::1") or not font.is_file():
            raise HTTPException(404, "字体不可用")
        return FileResponse(font, media_type="font/ttf", headers={"Cache-Control": "private, max-age=86400"})

    @app.get("/review.js")
    def javascript():
        return FileResponse(HERE / "review.js", media_type="text/javascript")

    @app.get("/api/catalog")
    def list_rows():
        with lock:
            refresh()
            raw, entries = read_draft(draft)
            return {"version": __version__, "revision": catalog_hash + ":" + digest(raw or b""),
                    "rows": rows, "icons": list(icons), "sources": SOURCES, "suggestions": entries,
                    "client_count": len(client) if client is not None else None, "comparisons": comparisons,
                    "draft_path": str(draft)}

    @app.get("/api/icon/{slot}/{item_id}")
    def icon(slot: str, item_id: int):
        path = icons.get(f"{slot}:{item_id}")
        if path is None:
            raise HTTPException(404, "没有图标")
        try:
            content = thumbnail(path, path.stat().st_mtime_ns)
        except OSError as exc:
            raise HTTPException(404, "图标不可用") from exc
        return Response(content, media_type="image/png", headers={"Cache-Control": "private, max-age=60"})

    @app.post("/api/suggestions")
    def update(change: Change):
        with lock:
            refresh()
            raw, entries = read_draft(draft)
            if change.revision != catalog_hash + ":" + digest(raw or b""):
                raise HTTPException(409, "正式库或建议已更新。请先复制当前输入，刷新页面后核对。")
            key = f"{change.slot}:{change.id}"
            row = rows.get(key)
            if change.action == "remove":
                if key not in entries:
                    raise HTTPException(404, "未找到这条建议")
                del entries[key]
            else:
                if not row:
                    raise HTTPException(404, "正式库中没有该记录")
                name, note = change.new_name_cn.strip(), change.note.strip()
                if not name or name == row["name_cn"] or not name.isprintable():
                    raise HTTPException(422, "请填写与当前名称不同的单行中文名")
                entries[key] = {
                    "slot": change.slot, "id": row["id"], "old_name_cn": row["name_cn"],
                    "new_name_cn": name, "internal_name": row["internal_name"], "note": note,
                    "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                }
            payload = encode({"format": 1, "suggestions": list(entries.values())})
            try:
                atomic_write(draft, payload, expected=raw)
            except (ValueError, OSError) as exc:
                raise HTTPException(409, "写入失败，检查文件权限及其他编辑后再试。") from exc
            return {"revision": catalog_hash + ":" + digest(payload), "suggestions": entries}

    @app.post("/api/stop")
    def stop_server():
        stop()
        return {"ok": True}

    return app
