# 本文件定义渲染流程使用的数据类和参数结构。
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class Rect:
    x: int
    y: int
    width: int
    height: int
    radius: int
    opacity: int


@dataclass(slots=True)
class TextSpec:
    text: str
    font: str | None = None
    size: int = 30
    color: str | None = None
    x: int | None = None
    y: int | None = None
    max_width: int | None = None
    decimals: int | None = None


@dataclass(slots=True)
class LogoSpec:
    name: str | None
    x: int | None
    y: int | None
    width: int
    height: int


@dataclass(slots=True)
class SelectedSpec:
    image1: str | None
    image1_x: int | None
    image1_y: int | None
    image2: str | None
    image2_x: int | None
    image2_y: int | None
    image2_width: int | None
    image2_height: int | None


@dataclass(slots=True)
class LineSpec:
    min_width: int
    max_width: int
    x: int | None
    y: int | None
    height: int | None


@dataclass(slots=True)
class CosmeticSpec:
    item: str
    name: str | None = None
    x: int | None = None
    y: int | None = None
    width: int = 150
    height: int = 150
    order: int | None = None
    bg_opacity: int = 20
    bg_radius: int = 20
    bg_square: bool = False
    bg_x: int | None = None
    bg_y: int | None = None
    bg_width: int = 160
    bg_height: int = 160
    label: str | None = None
    label_color: str | None = None
    label_size: int = 19
    label_font: str | None = None
    emphasize_name: bool = False
    label_x: int | None = None
    label_y: int | None = None


@dataclass(slots=True)
class RenderParams:
    width: int
    height: int
    background: str | None
    blur_radius: int
    panel: Rect
    logo: LogoSpec
    title: TextSpec
    author: TextSpec
    user: TextSpec
    current_height: TextSpec
    current_height_label: TextSpec
    scale: TextSpec
    scale_label: TextSpec
    height_value: TextSpec
    height_label: TextSpec
    min_height: TextSpec
    min_height_label: TextSpec
    max_height: TextSpec
    max_height_label: TextSpec
    timestamp: TextSpec
    timestamp_format: str
    selected: SelectedSpec
    line: LineSpec
    cosmetics: dict[str, CosmeticSpec] = field(default_factory=dict)
    show_project_logo: bool = True
    explicit_background: bool = False
