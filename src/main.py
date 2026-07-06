from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .assets import list_backgrounds, list_fonts, list_logos, list_selected, random_background
from .config import ASSETS_DIR, BACKGROUND_DIR, CONFIG, ITEM_LABELS, ITEM_NAMES, TEMPLATES_DIR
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


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request, "all.html", _all_context(request))


@app.get("/all", response_class=HTMLResponse)
def all_params(request: Request):
    return templates.TemplateResponse(request, "all.html", _all_context(request))


@app.get("/img", response_class=HTMLResponse)
def image_page(request: Request):
    params = parse_params(request.query_params)
    data_uri = render_data_uri(params)
    if data_uri is None:
        return PlainTextResponse("没有找到背景图片，请检查 assets/background 或 bg 参数", status_code=404)
    return templates.TemplateResponse(request, "page.html", {"wallpaper": data_uri, "width": params.width, "height": params.height})


@app.get("/img/file")
def image_file(request: Request):
    params = parse_params(request.query_params)
    data = render_jpeg(params)
    if data is None:
        return PlainTextResponse("没有找到背景图片，请检查 assets/background 或 bg 参数", status_code=404)
    return Response(content=data, media_type="image/jpeg")


@app.get("/img/raw")
def raw_background():
    name = random_background()
    if not name:
        return PlainTextResponse("没有找到背景图片", status_code=404)
    return FileResponse(str(BACKGROUND_DIR / name))


def _all_context(request: Request) -> dict:
    return {
        "request": request,
        "fonts": list_fonts(),
        "logos": list_logos(),
        "bgs": list_backgrounds(),
        "lastimages": list_selected(),
        "ITEM_NAMES": ITEM_NAMES,
        "ITEM_TXT_DEFAULT": ITEM_LABELS,
        "CONFIG": CONFIG,
        "params": _param_docs(),
    }


def _param_docs() -> dict:
    docs = {
        "基础参数": {
            "bg": {"default": "随机", "range": "文件名或URL", "desc": "背景图片，来自 assets/background"},
            "bg_x": {"default": "1920", "range": "1-3840", "desc": "输出宽度"},
            "bg_y": {"default": "1080", "range": "1-2160", "desc": "输出高度"},
            "gm": {"default": "30", "range": "0-100", "desc": "背景模糊半径"},
            "cr": {"default": "60", "range": "0-200", "desc": "面板圆角"},
            "op": {"default": "40", "range": "0-100", "desc": "面板透明度"},
            "x": {"default": "125", "range": "0+", "desc": "面板 X 坐标"},
            "y": {"default": "85", "range": "0+", "desc": "面板 Y 坐标"},
            "w": {"default": "1670", "range": "1+", "desc": "面板宽度"},
            "h": {"default": "900", "range": "1+", "desc": "面板高度"},
        },
        "Logo参数": {
            "logo": {"default": "selected/LOGO.光遇.png", "range": "文件名或URL", "desc": "Logo 图片，来自 assets/logo"},
            "logo_x": {"default": "自动", "range": "数字", "desc": "Logo X 坐标"},
            "logo_y": {"default": "自动", "range": "数字", "desc": "Logo Y 坐标"},
            "logo_w": {"default": "120", "range": "1-500", "desc": "Logo 最大宽度，实际等比缩放"},
            "logo_h": {"default": "120", "range": "1-500", "desc": "Logo 最大高度，实际等比缩放"},
        },
        "文字参数": {
            "title_txt": {"default": "光崽档案", "range": "文字", "desc": "标题文字"},
            "title_size": {"default": "80", "range": "8-200", "desc": "标题字号"},
            "title_color": {"default": "(255,255,255)", "range": "RGB/HEX/颜色名", "desc": "标题颜色"},
            "user_name": {"default": "青柠", "range": "文字", "desc": "用户名"},
            "user_size": {"default": "24", "range": "8-200", "desc": "用户名字号"},
            "ts_format": {"default": "2026/07/01 00:00:00", "range": "日期格式", "desc": "时间戳格式"},
        },
        "身高参数": {},
        "Selected参数": {
            "lastimage1": {"default": "LOGO.光遇.png", "range": "文件名或URL", "desc": "selected 左图，来自 assets/logo/selected"},
            "lastimage1_x": {"default": "自动", "range": "数字", "desc": "左图 X 坐标"},
            "lastimage1_y": {"default": "自动", "range": "数字", "desc": "左图 Y 坐标"},
            "lastimage2": {"default": "SLOGEN.光是遇见，就很美好.png", "range": "文件名或URL", "desc": "selected 右图，来自 assets/logo/selected"},
            "lastimage2_x": {"default": "自动", "range": "数字", "desc": "右图 X 坐标"},
            "lastimage2_y": {"default": "自动", "range": "数字", "desc": "右图 Y 坐标"},
            "lastimage2_w": {"default": "自动", "range": "数字", "desc": "右图宽度"},
            "lastimage2_h": {"default": "自动", "range": "数字", "desc": "右图高度"},
        },
    }

    metric_defaults = [
        ("currentHeight", "current-txt", "当前身高", "7.00000"),
        ("scale", "scale-txt", "s值", "0.00000"),
        ("height", "height-txt", "当前h值", "0.00000"),
        ("minHeight", "minHeight-txt", "最低身高", "0.00000"),
        ("maxHeight", "maxHeight-txt", "最高身高", "0.00000"),
    ]
    for value_key, label_key, label, default in metric_defaults:
        docs["身高参数"][f"{value_key}_txt"] = {"default": default, "range": "数字", "desc": label}
        docs["身高参数"][f"{value_key}_dp"] = {"default": "自动", "range": "0-20", "desc": f"{label}小数位数"}
        docs["身高参数"][f"{value_key}_size"] = {"default": "自动", "range": "8-200", "desc": f"{label}字号"}
        docs["身高参数"][f"{value_key}_color"] = {"default": "白色", "range": "RGB/HEX/颜色名", "desc": f"{label}颜色"}
        docs["身高参数"][f"{label_key}_txt"] = {"default": label, "range": "文字", "desc": f"{label}标签"}

    item_docs = {}
    for item in ITEM_NAMES:
        label = ITEM_LABELS.get(item, item)
        item_docs[f"{item}_name"] = {"default": "无", "range": "ID或文字名", "desc": f"{label}图片名称"}
        item_docs[f"{item}_x"] = {"default": "自动", "range": "数字", "desc": f"{label}中心 X 坐标"}
        item_docs[f"{item}_y"] = {"default": "自动", "range": "数字", "desc": f"{label}中心 Y 坐标"}
        item_docs[f"{item}_w"] = {"default": "150", "range": "1-500", "desc": f"{label}宽度"}
        item_docs[f"{item}_h"] = {"default": "150", "range": "1-500", "desc": f"{label}高度"}
        item_docs[f"{item}_mumber"] = {"default": "自动", "range": "1+", "desc": f"{label}自动布局顺序"}
        item_docs[f"{item}_bg_op"] = {"default": "20", "range": "0-100", "desc": f"{label}背景透明度"}
        item_docs[f"{item}_bg_cr"] = {"default": "20", "range": "0-100", "desc": f"{label}背景圆角"}
        item_docs[f"{item}_bg_square"] = {"default": "false", "range": "true/false", "desc": f"{label}背景是否方形"}
        item_docs[f"{item}-txt_name"] = {"default": "false", "range": "true/false", "desc": f"是否显示{label}具体名称"}
        item_docs[f"{item}-txt_txt"] = {"default": label, "range": "文字", "desc": f"{label}标签文字"}
        item_docs[f"{item}-txt_color"] = {"default": "自动", "range": "RGB/HEX/颜色名", "desc": f"{label}标签颜色"}
    docs["装备参数"] = item_docs
    return docs
