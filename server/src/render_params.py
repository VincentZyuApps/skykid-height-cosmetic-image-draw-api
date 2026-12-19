# 本文件负责把 URL 查询参数解析成渲染所需的数据结构。
from __future__ import annotations

from starlette.datastructures import QueryParams
from fastapi import HTTPException

from core.lookup import normalize_id

from .app_config import ITEM_LABELS, ITEM_NAMES, cfg
from .backgrounds import select_background
from .render_schema import CosmeticSpec, LineSpec, LogoSpec, Rect, RenderParams, SelectedSpec, TextSpec


def _raw(query: QueryParams, key: str, default=None):
    """🧾 从 query 中读取原始字符串参数。"""
    return query.get(key, default)


def _int(query: QueryParams, key: str, default: int | None, min_value: int | None = None, max_value: int | None = None) -> int | None:
    """🔢 从 query 中读取整数参数，并按范围裁剪。"""
    value = query.get(key)
    if value is None or value == "":
        result = default
    else:
        try:
            result = int(value)
        except ValueError:
            result = default
    if result is None:
        return None
    if min_value is not None:
        result = max(min_value, result)
    if max_value is not None:
        result = min(max_value, result)
    return result


def _bool(query: QueryParams, key: str, default: bool = False) -> bool:
    """✅ 从 query 中读取布尔参数。"""
    value = query.get(key)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def _scaled(value: int, ratio: float, minimum: int = 8) -> int:
    """📏 把配置里的像素默认值按画布比例缩放。"""
    return max(minimum, round(value * ratio))


def _metric(
    query: QueryParams,
    prefix: str,
    default_text: str,
    label_key: str,
    default_label: str,
    size: int,
    label_size: int,
    color: str = "(255,255,255)",
    long_default: int = 150,
    ratio: float = 1.0,
) -> tuple[TextSpec, TextSpec]:
    """📊 解析一组身高数值和对应标签文本参数。"""
    value_size = _scaled(size, ratio)
    label_px = _scaled(label_size, ratio)
    value = TextSpec(
        text=_raw(query, f"{prefix}_txt", default_text),
        font=_raw(query, f"{prefix}_font", None),
        size=_int(query, f"{prefix}_size", value_size, 8, 200) or value_size,
        color=_raw(query, f"{prefix}_color", color),
        x=_int(query, f"{prefix}_x", None),
        y=_int(query, f"{prefix}_y", None),
        decimals=_int(query, f"{prefix}_dp", None, 0, 20),
        max_width=_int(query, f"{prefix}_long", _scaled(long_default, ratio, 10), 10, 1000),
    )
    label = TextSpec(
        text=_raw(query, f"{label_key}_txt", default_label),
        font=_raw(query, f"{label_key}_font", None),
        size=_int(query, f"{label_key}_size", label_px, 8, 200) or label_px,
        color=_raw(query, f"{label_key}_color", "(255,255,255)"),
        x=_int(query, f"{label_key}_x", None),
        y=_int(query, f"{label_key}_y", None),
    )
    return value, label


def _cosmetics(query: QueryParams, ratio: float = 1.0) -> dict[str, CosmeticSpec]:
    """🧢 解析所有装扮图片和装扮文字参数。"""
    result: dict[str, CosmeticSpec] = {}
    for item in ITEM_NAMES:
        # 旧客户端仍可传 *_name，新客户端只传完整 ID，二者同时出现时 ID 优先。
        if f"{item}_id" in query:
            name = normalize_id(query[f"{item}_id"])
            if name is None:
                raise HTTPException(422, f"{item}_id 必须为完整的 32 位数字 ID")
        else:
            name = _raw(query, f"{item}_name", None)
        has_any = name is not None or any(key.startswith(f"{item}_") or key.startswith(f"{item}-txt_") for key in query.keys())
        if not has_any:
            continue
        size = _scaled(cfg("style", "item_size", 150), ratio, 1)
        label_size = _scaled(cfg("style", "item_label_size", 19), ratio)
        result[item] = CosmeticSpec(
            item=item,
            name=name,
            x=_int(query, f"{item}_x", None),
            y=_int(query, f"{item}_y", None),
            width=_int(query, f"{item}_w", size, 1, 500) or size,
            height=_int(query, f"{item}_h", size, 1, 500) or size,
            order=_int(query, f"{item}_mumber", None, 1, 99),
            bg_opacity=_int(query, f"{item}_bg_op", 20, 0, 100) or 0,
            bg_radius=_int(query, f"{item}_bg_cr", 20, 0, 100) or 20,
            bg_square=_bool(query, f"{item}_bg_square", False),
            bg_x=_int(query, f"{item}_bg_x", None),
            bg_y=_int(query, f"{item}_bg_y", None),
            bg_width=_int(query, f"{item}_bg_w", _scaled(160, ratio, 1), 1, 600) or 160,
            bg_height=_int(query, f"{item}_bg_h", _scaled(160, ratio, 1), 1, 600) or 160,
            label=_raw(query, f"{item}-txt_txt", ITEM_LABELS.get(item, item)),
            label_color=_raw(query, f"{item}-txt_color", None),
            label_size=_int(query, f"{item}-txt_size", label_size, 8, 200) or label_size,
            label_font=_raw(query, f"{item}-txt_font", None),
            emphasize_name=_bool(query, f"{item}-txt_name", False),
        )
    return result


def parse_params(query: QueryParams) -> RenderParams:
    """🧭 把 URL query 统一解析成渲染参数对象。"""
    width = _int(query, "bg_x", cfg("render", "width", 1920), 1, 3840) or 1920
    height = _int(query, "bg_y", cfg("render", "height", 1080), 1, 2160) or 1080
    # 📐 面板、字号和卡片尺寸默认按画布比例缩放，显式传参时仍按像素处理。
    ratio = max(0.5, min(1.2, min(width / 1920, height / 1080)))
    panel_x = _int(query, "x", round(cfg("render", "panel_x", 110) * ratio), 0, width - 1) or 0
    panel_y = _int(query, "y", round(cfg("render", "panel_y", 60) * ratio), 0, height - 1) or 0
    panel_width = _int(query, "w", round(cfg("render", "panel_width", 1740) * ratio), 1, width) or 1
    panel_height = _int(query, "h", round(cfg("render", "panel_height", 940) * ratio), 1, height) or 1
    panel_width = min(panel_width, width - panel_x)
    panel_height = min(panel_height, height - panel_y)

    label_size = cfg("style", "label_size", 30)
    metric_size = cfg("style", "metric_value_size", 50)
    current_size = cfg("style", "current_height_size", 120)

    current_height, current_label = _metric(
        query, "currentHeight", "7.00000", "current-txt", "当前身高", current_size, label_size, "(254,216,76)", 460, ratio
    )
    if current_height.decimals is None:
        current_height.decimals = 5
    scale, scale_label = _metric(query, "scale", "0.00000", "scale-txt", "s值", metric_size, label_size, ratio=ratio)
    height_value, height_label = _metric(query, "height", "0.00000", "height-txt", "当前h值", metric_size, label_size, ratio=ratio)
    min_height, min_height_label = _metric(query, "minHeight", "0.00000", "minHeight-txt", "最低身高", metric_size, label_size, ratio=ratio)
    max_height, max_height_label = _metric(query, "maxHeight", "0.00000", "maxHeight-txt", "最高身高", metric_size, label_size, ratio=ratio)
    for metric in (scale, height_value, min_height, max_height):
        if metric.decimals is None:
            metric.decimals = 10

    selected_background = select_background(query)
    return RenderParams(
        width=width,
        height=height,
        background=selected_background[1] if selected_background else _raw(query, "bg"),
        explicit_background=selected_background is not None,
        blur_radius=_int(query, "gm", cfg("render", "blur_radius", 30), 0, 100) or 0,
        panel=Rect(
            x=panel_x,
            y=panel_y,
            width=panel_width,
            height=panel_height,
            radius=_int(query, "cr", _scaled(cfg("render", "panel_radius", 60), ratio, 0), 0, 200) or 0,
            opacity=_int(query, "op", cfg("render", "panel_opacity", 40), 0, 100) or 0,
        ),
        logo=LogoSpec(
            name=_raw(query, "logo"),
            x=_int(query, "logo_x", None),
            y=_int(query, "logo_y", None),
            width=_int(query, "logo_w", _scaled(cfg("brand", "logo_width", 120), ratio, 1), 1, 500) or 120,
            height=_int(query, "logo_h", _scaled(cfg("brand", "logo_height", 120), ratio, 1), 1, 500) or 120,
        ),
        show_project_logo=_bool(query, "show_project_logo", cfg("brand", "show_project_logo", True)),
        title=TextSpec(
            text=_raw(query, "title_txt", cfg("brand", "title", "光崽档案")),
            font=_raw(query, "title_font", None),
            size=_int(query, "title_size", _scaled(cfg("style", "title_size", 80), ratio), 8, 200) or 80,
            color=_raw(query, "title_color", "(255,255,255)"),
            x=_int(query, "title_x", None),
            y=_int(query, "title_y", None),
        ),
        author=TextSpec(
            text=_raw(query, "author_name_1", _raw(query, "author_name", cfg("brand", "author_name_1", "VincentZyu"))),
            font=_raw(query, "author_font", None),
            size=_int(query, "author_size", _scaled(cfg("style", "user_size", 24), ratio), 8, 200) or 24,
            color=_raw(query, "author_color", None),
            x=_int(query, "author_x", None),
            y=_int(query, "author_y", None),
        ),
        user=TextSpec(
            text=_raw(query, "author_name_2", _raw(query, "user_name", cfg("brand", "author_name_2", "青柠"))),
            font=_raw(query, "user_font", None),
            size=_int(query, "user_size", _scaled(cfg("style", "user_size", 24), ratio), 8, 200) or 24,
            color=_raw(query, "user_color", None),
            x=_int(query, "user_x", None),
            y=_int(query, "user_y", None),
        ),
        current_height=current_height,
        current_height_label=current_label,
        scale=scale,
        scale_label=scale_label,
        height_value=height_value,
        height_label=height_label,
        min_height=min_height,
        min_height_label=min_height_label,
        max_height=max_height,
        max_height_label=max_height_label,
        timestamp=TextSpec(
            text="",
            font=_raw(query, "ts_font", None),
            size=_int(query, "ts_size", _scaled(24, ratio), 8, 200) or 24,
            color=_raw(query, "ts_color", None),
            x=_int(query, "ts_x", None),
            y=_int(query, "ts_y", None),
        ),
        timestamp_format=_raw(query, "ts_format", "2026/07/01 00:00:00"),
        selected=SelectedSpec(
            image1=_raw(query, "lastimage1", cfg("selected", "image1", "LOGO.光遇.png")),
            image1_x=_int(query, "lastimage1_x", None),
            image1_y=_int(query, "lastimage1_y", None),
            image2=_raw(query, "lastimage2", cfg("selected", "image2", "SLOGEN.光是遇见，就很美好.png")),
            image2_x=_int(query, "lastimage2_x", None),
            image2_y=_int(query, "lastimage2_y", None),
            image2_width=_int(query, "lastimage2_w", None, 1, 2000),
            image2_height=_int(query, "lastimage2_h", None, 1, 2000),
        ),
        line=LineSpec(
            min_width=_int(query, "line_min", 1, 1, 20) or 1,
            max_width=_int(query, "line_max", 3, 1, 20) or 3,
            x=_int(query, "line_x", None),
            y=_int(query, "line_y", None),
            height=_int(query, "line_height", None, 1, 2000),
        ),
        cosmetics=_cosmetics(query, ratio),
    )
