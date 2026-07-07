from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .assets import list_fonts, random_background
from .config import BACKGROUND_DIR, CONFIG, FONT_DIR, ITEM_LABELS, ITEM_NAMES, STATIC_DIR, TEMPLATES_DIR
from .param_docs import param_docs
from .params import parse_params
from .renderer import render_data_uri, render_jpeg

app = FastAPI(title="Skykid Height Cosmetic Image Draw API")
app.mount("/assets/fonts", StaticFiles(directory=str(FONT_DIR)), name="fonts")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
LOCAL_CLIENT_HOSTS = {"127.0.0.1", "::1", "localhost"}
LOCAL_REQUEST_HOSTS = {"127.0.0.1", "::1", "localhost"}


@app.middleware("http")
async def cache_font_assets(request: Request, call_next):
    """🔤 给公开字体资源追加长期缓存响应头。"""
    response = await call_next(request)
    if request.url.path.startswith("/assets/fonts/"):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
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


@app.get(
    "/preview-html",
    response_class=HTMLResponse,
    summary="HTML 出图预览页",
    description="返回带渲染图片 data URI 的 HTML 预览页，适合在浏览器中检查出图效果。",
    response_description="HTML 出图预览页",
)
def preview_html(request: Request):
    """👀 返回带 data URI 图片的 HTML 预览页。"""
    params = parse_params(request.query_params)
    data_uri = render_data_uri(params)
    if data_uri is None:
        return PlainTextResponse("没有找到背景图片，请检查 assets/background 或 bg 参数", status_code=404)
    return templates.TemplateResponse(request, "preview.html", {"wallpaper": data_uri, "width": params.width, "height": params.height})


@app.get(
    "/img/render",
    summary="渲染 JPEG 图片",
    description="根据 URL 参数渲染身高和装扮信息，并直接返回 JPEG 图片，推荐给机器人调用。",
    response_description="JPEG 图片",
)
def image_render(request: Request):
    """🖼️ 渲染并直接返回 JPEG 图片。"""
    params = parse_params(request.query_params)
    data = render_jpeg(params)
    if data is None:
        return PlainTextResponse("没有找到背景图片，请检查 assets/background 或 bg 参数", status_code=404)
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
        return PlainTextResponse("Not Found", status_code=404)
    name = random_background()
    if not name:
        return PlainTextResponse("没有找到背景图片", status_code=404)
    return FileResponse(str(BACKGROUND_DIR / name))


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
