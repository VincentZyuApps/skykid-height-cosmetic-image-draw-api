from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .assets import list_backgrounds, list_fonts, list_logos, list_selected, random_background
from .config import ASSETS_DIR, BACKGROUND_DIR, CONFIG, ITEM_LABELS, ITEM_NAMES, TEMPLATES_DIR
from .param_docs import param_docs
from .params import parse_params
from .renderer import render_data_uri, render_jpeg

app = FastAPI(title="Skykid Height Cosmetic Image Draw API")
app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


@app.middleware("http")
async def cache_font_assets(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/assets/fonts/"):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response


@app.get("/", response_class=HTMLResponse, summary="文档入口")
def index(request: Request):
    return templates.TemplateResponse(request, "index.html", {"request": request})


@app.get("/params-doc", response_class=HTMLResponse, summary="API 参数索引")
def params_doc(request: Request):
    return templates.TemplateResponse(request, "params_doc.html", _doc_context(request))


@app.get("/koishi-query-doc", response_class=HTMLResponse, summary="Koishi ExtraQueryParams 填写手册")
def koishi_query_doc(request: Request):
    return templates.TemplateResponse(request, "koishi_query_doc.html", _doc_context(request))


@app.get(
    "/preview-html",
    response_class=HTMLResponse,
    summary="HTML 出图预览页",
    description="返回带渲染图片 data URI 的 HTML 预览页，适合在浏览器中检查出图效果。",
    response_description="HTML 出图预览页",
)
def preview_html(request: Request):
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
    params = parse_params(request.query_params)
    data = render_jpeg(params)
    if data is None:
        return PlainTextResponse("没有找到背景图片，请检查 assets/background 或 bg 参数", status_code=404)
    return Response(content=data, media_type="image/jpeg")


@app.get(
    "/img/background",
    summary="随机背景原图",
    description="从 assets/background 随机返回一张背景原图，不叠加面板、文字或装扮。",
    response_description="背景图片文件",
)
def image_background():
    name = random_background()
    if not name:
        return PlainTextResponse("没有找到背景图片", status_code=404)
    return FileResponse(str(BACKGROUND_DIR / name))


def _doc_context(request: Request) -> dict:
    return {
        "request": request,
        "fonts": list_fonts(),
        "logos": list_logos(),
        "bgs": list_backgrounds(),
        "lastimages": list_selected(),
        "ITEM_NAMES": ITEM_NAMES,
        "ITEM_TXT_DEFAULT": ITEM_LABELS,
        "CONFIG": CONFIG,
        "params": param_docs(),
    }
