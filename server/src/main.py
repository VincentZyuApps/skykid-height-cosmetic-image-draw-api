# 本文件负责创建 FastAPI 应用、注册路由并串联参数解析和图片渲染。
from __future__ import annotations

from time import perf_counter

from core import __version__
from core.lookup import normalize_id, is_empty

from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .asset_store import (
    COSMETIC_THUMBNAIL_SIZES, image_index, list_fonts, outfit_name,
    project_logo_png, random_background, render_cosmetic_thumbnail_bytes,
)
from .app_logging import configure_logging, logger, serialize_for_log
from .app_config import (
    BACKGROUND_DIR,
    CONFIG,
    COSMETIC_DATA_FILE,
    ITEM_LABELS,
    ITEM_NAMES,
    STATIC_DIR,
    TEMPLATES_DIR,
)
from .api_docs import param_docs
from .backgrounds import select_background
from .render_params import parse_params
from .image_renderer import render_data_uri, render_jpeg

configure_logging()
app = FastAPI(title="Skykid Height Cosmetic Image Draw API", version=__version__)
app.add_middleware(
    CORSMiddleware,
    allow_origins=(CONFIG.get("cors") or {}).get("extra_origins", []),
    allow_origin_regex=r"^https://([a-z0-9-]+\.)?(github|gitee)\.io$|^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
LOCAL_CLIENT_HOSTS = {"127.0.0.1", "::1", "localhost"}
LOCAL_REQUEST_HOSTS = {"127.0.0.1", "::1", "localhost"}


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    """🪵 记录每个 HTTP 请求的耗时和状态码。"""
    started = perf_counter()
    response = await call_next(request)
    elapsed_ms = (perf_counter() - started) * 1000
    logger.info(
        "request method=%s path=%s status=%s elapsed_ms=%.2f client=%s",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
        request.client.host if request.client else "",
    )
    return response


@app.get("/", response_class=HTMLResponse, summary="文档入口")
def index(request: Request):
    """🏠 渲染首页文档入口。"""
    return templates.TemplateResponse(request, "index.html", {"request": request})


@app.get("/params-doc", response_class=HTMLResponse, summary="API 参数索引")
def params_doc(request: Request):
    """📚 渲染 API 参数索引页面。"""
    return templates.TemplateResponse(request, "params_doc.html", _doc_context(request))


@app.get("/koishi-query-doc", response_class=HTMLResponse, summary="Koishi ExtraQueryParams 填写手册")
def koishi_query_doc(request: Request):
    """🧩 渲染 Koishi 参数填写手册页面。"""
    return templates.TemplateResponse(request, "koishi_query_doc.html", _doc_context(request))


@app.get("/api/v1/resolve-background", summary="为本次出图选定一个背景编号")
def resolve_background(request: Request):
    """传 bg_index 或 bg_color，编号优先。只返回一个编号，供直连消息固定本次选图。"""
    selected = select_background(request.query_params)
    if selected is None:
        raise HTTPException(422, "请指定 bg_index 或 bg_color")
    return JSONResponse({"bg_index": selected[0]}, headers={"Cache-Control": "no-store"})


@app.get(
    "/preview-html",
    response_class=HTMLResponse,
    summary="HTML 出图预览页",
    description="返回带渲染图片 data URI 的 HTML 预览页。与 /img/render 共用参数，可用 show_project_logo=false 隐藏标题旁的项目徽标。",
    response_description="HTML 出图预览页",
)
def preview_html(request: Request):
    """👀 返回带 data URI 图片的 HTML 预览页。"""
    params = _parse_render_params(request)
    data_uri = render_data_uri(params)
    if data_uri is None:
        logger.warning("render failed route=/preview-html reason=no_background background=%s", params.background)
        return PlainTextResponse("没有找到背景图片，请检查 assets/background 或 bg 参数", status_code=404)
    return templates.TemplateResponse(request, "preview.html", {"wallpaper": data_uri, "width": params.width, "height": params.height})


@app.get(
    "/img/render",
    summary="渲染 JPEG 图片",
    description="根据 URL 参数渲染身高和装扮信息，返回 JPEG 图片。show_project_logo=false 隐藏标题旁的项目徽标。仅传入非空 logo 时绘制左上角角标。",
    response_description="JPEG 图片",
)
def image_render(request: Request):
    """🖼️ 渲染并直接返回 JPEG 图片。"""
    params = _parse_render_params(request)
    data = render_jpeg(params)
    if data is None:
        logger.warning("render failed route=/img/render reason=no_background background=%s", params.background)
        return PlainTextResponse("没有找到背景图片，请检查 assets/background 或 bg 参数", status_code=404)
    logger.debug("render success route=/img/render bytes=%s cosmetics_count=%s", len(data), len(params.cosmetics))
    return Response(content=data, media_type="image/jpeg")


def _is_local_request(request: Request) -> bool:
    """🔒 判断请求是否来自本机调试环境。"""
    client_host = request.client.host if request.client else ""
    request_host = request.url.hostname or ""
    return client_host in LOCAL_CLIENT_HOSTS and request_host in LOCAL_REQUEST_HOSTS


@app.get(
    "/img/background",
    summary="随机背景原图",
    description="从 assets/background 随机返回一张背景原图，仅允许本机调试访问。",
    response_description="背景图片文件",
    include_in_schema=False,
)
def image_background(request: Request):
    """🌄 仅本机调试时随机返回一张背景原图。"""
    if not _is_local_request(request):
        logger.warning(
            "blocked background request client=%s host=%s",
            request.client.host if request.client else "",
            request.url.hostname or "",
        )
        return PlainTextResponse("Not Found", status_code=404)
    name = random_background()
    if not name:
        return PlainTextResponse("没有找到背景图片", status_code=404)
    return FileResponse(str(BACKGROUND_DIR / name))


@app.get(
    "/assets/cosmetic/json/cosmetic_data.json",
    summary="获取装扮映射 JSON",
    description="公开返回 assets/cosmetic/json/cosmetic_data.json 装扮映射数据，供 API 调用方按需读取。",
    response_description="装扮映射 JSON 文件",
    response_class=FileResponse,
)
def cosmetic_data_json():
    """📦 公开返回装扮映射 JSON 数据文件。"""
    if not COSMETIC_DATA_FILE.exists():
        return PlainTextResponse("没有找到装扮映射文件 cosmetic.json", status_code=404)
    return FileResponse(
        str(COSMETIC_DATA_FILE),
        media_type="application/json",
        headers={"Cache-Control": "public, max-age=300"},
    )


@app.post("/api/v1/resolve-outfits", summary="批量解析装扮ID为中文名称")
async def resolve_outfits_endpoint(request: Request):
    """🏷️ 批量解析装扮 ID，返回装扮中文名称字典。"""
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"code": 400, "message": "请求体必须为合法 JSON", "data": {}}, status_code=400)

    items = body.get("items") if isinstance(body, dict) else None
    if not isinstance(items, dict):
        return JSONResponse({"code": 400, "message": "items 必须为字典对象", "data": {}}, status_code=400)

    resolved: dict[str, str | None] = {}
    for item_key, raw_val in items.items():
        if raw_val is None or str(raw_val).strip() == "":
            resolved[str(item_key)] = None
            continue
        item_id = normalize_id(raw_val)
        cn_name = outfit_name(str(item_key), item_id) if item_id and item_key in ITEM_NAMES else None
        resolved[str(item_key)] = cn_name

    return JSONResponse({"code": 200, "message": "ok", "data": resolved})


@app.get(
    "/img/logo.png",
    summary="获取项目 Logo",
    response_class=Response,
    responses={200: {"content": {"image/png": {"schema": {"type": "string", "format": "binary"}}}}},
)
def image_project_logo():
    """返回 192×192 的透明 PNG，供客户端在查询标题旁显示。"""
    try:
        data = project_logo_png()
    except OSError:
        return PlainTextResponse("项目 Logo 不可用", status_code=404, headers={"Cache-Control": "no-store"})
    return Response(data, media_type="image/png", headers={"Cache-Control": "public, max-age=300"})


@app.get(
    "/img/cosmetic/{item}/{outfit_id}",
    summary="获取装扮部件缩略图",
    description="根据装扮类型（如 body/hair/mask）和完整数字 ID获取指定尺寸的透明底 PNG 小图标。",
    response_description="透明底 PNG 小图标",
)
def image_cosmetic(item: str, outfit_id: str, size: str = "minimal"):
    """🧢 渲染并返回装扮单品缩略图。"""
    key = normalize_id(outfit_id)
    if item not in ITEM_NAMES or size not in COSMETIC_THUMBNAIL_SIZES or key is None:
        raise HTTPException(422, "请提供有效部位、完整的 32 位数字 ID 和受支持的尺寸")
    empty = is_empty(item, key)
    missing = not empty and (item, int(key)) not in image_index()
    # 未知 ID 统一复用占位图，避免冲掉有效图标的内存缓存。
    data = render_cosmetic_thumbnail_bytes(item, "?" if missing else key, size)
    return Response(
        content=data,
        media_type="image/png",
        headers={"Cache-Control": "no-store" if missing else "public, max-age=3600",
                 "X-Outfit-Status": "missing" if missing else "empty" if empty else "ok"},
    )


def _doc_context(request: Request) -> dict:
    """📦 组装模板页面需要的公共文档上下文。"""
    return {
        "request": request,
        "fonts": list_fonts(),
        "ITEM_NAMES": ITEM_NAMES,
        "ITEM_TXT_DEFAULT": ITEM_LABELS,
        "CONFIG": CONFIG,
        "params": param_docs(),
    }


def _parse_render_params(request: Request):
    logger.trace("raw query path=%s query=%s", request.url.path, dict(request.query_params.multi_items()))
    params = parse_params(request.query_params)
    if params.cosmetics:
        logger.debug("cosmetics parsed path=%s cosmetics=%s", request.url.path, serialize_for_log(params.cosmetics))
    else:
        logger.debug("cosmetics parsed path=%s cosmetics={}", request.url.path)
    logger.trace("render params path=%s params=%s", request.url.path, serialize_for_log(params))
    return params
