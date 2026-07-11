# 本文件提供表格筛选、排序和行标识使用的纯函数与尺寸常量。
from __future__ import annotations

from models.table_columns import COLUMNS
from models.cosmetic_model import DEFAULT_CN_NAME, OutfitRow


ACTION_COLUMN_INDEX = len(COLUMNS)
ACTION_COLUMN_WIDTH = 356
ACTION_WIDGET_WIDTH = ACTION_COLUMN_WIDTH - 10


def split_detail_values(value: str) -> list[str]:
    return [item.strip() for item in value.split("|") if item.strip()]


def row_key(row: OutfitRow) -> str:
    return f"{row.type}:{row.id}"


def id_sort_key(row: OutfitRow) -> tuple[int, int | str]:
    return (0, int(row.id)) if row.id.isdigit() else (1, row.id.lower())


def text_sort_key(row: OutfitRow, field: str) -> tuple[str, tuple[int, int | str]]:
    return (str(getattr(row, field, "")).casefold(), id_sort_key(row))


def filtered_rows_snapshot(
    rows: list[OutfitRow],
    filter_spec: tuple[str, str, bool, bool],
    existing_keys: set[str],
    icon_available_keys: set[str],
) -> list[OutfitRow]:
    item_type, keyword, pending, icon_only = filter_spec
    result = []
    for row in rows:
        if item_type != "全部" and row.type != item_type:
            continue
        if pending and row.name_cn != DEFAULT_CN_NAME:
            continue
        if icon_only and row_key(row) not in existing_keys and row_key(row) not in icon_available_keys:
            continue
        haystack = " ".join(
            [row.type, row.id, row.name_cn, row.name_en, row.internal_name, row.icon, row.mesh, row.season]
        ).casefold()
        if keyword and keyword not in haystack:
            continue
        result.append(row)
    return result


def sort_rows_ascending_snapshot(rows: list[OutfitRow], field: str) -> list[OutfitRow]:
    if field == "id":
        return sorted(rows, key=id_sort_key)
    return sorted(rows, key=lambda row: text_sort_key(row, field))
