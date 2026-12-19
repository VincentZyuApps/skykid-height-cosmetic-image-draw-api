# 本文件负责生成接口参数文档页面使用的字段说明。
from __future__ import annotations

from .app_config import ITEM_LABELS, ITEM_NAMES


def param_docs() -> dict[str, dict[str, dict[str, str]]]:
    """📚 生成参数文档页面使用的分组字段说明。"""
    docs: dict[str, dict[str, dict[str, str]]] = {
        "基础参数": {
            "bg": {"default": "随机", "range": "文件名或受信任的 HTTPS URL", "desc": "背景图片，来自 assets/background；远程图片默认关闭，启用后仅允许白名单 HTTPS 域名"},
            "bg_index": {"default": "未指定", "range": "正整数", "desc": "稳定背景编号（也可写 bg_id）。优先于 bg_color 和 bg，编号无效返回 422"},
            "bg_color": {"default": "未指定", "range": "中英文颜色名", "desc": "从主色包含该颜色的背景中随机抽一张，例如 蓝色 或 blue。优先于 bg，无匹配返回 422"},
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
        "Logo 参数": {
            "logo": {"default": "不显示", "range": "文件名或受信任的 HTTPS URL", "desc": "仅传入非空 logo 时绘制左上角角标。标题旁的项目徽标由 show_project_logo 单独控制。远程图片默认关闭，启用后仅允许白名单 HTTPS 域名"},
            "logo_x": {"default": "自动", "range": "数字", "desc": "Logo X 坐标"},
            "logo_y": {"default": "自动", "range": "数字", "desc": "Logo Y 坐标"},
            "logo_w": {"default": "120", "range": "1-500", "desc": "Logo 最大宽度，实际等比缩放"},
            "logo_h": {"default": "120", "range": "1-500", "desc": "Logo 最大高度，实际等比缩放"},
        },
        "标题和作者参数": {
            "show_project_logo": {"default": "true（可配置）", "range": "true / false", "desc": "在标题左侧显示透明项目徽标。省略时沿用 brand.show_project_logo，标题为空时隐藏。"},
            "title_txt": {"default": "光崽档案", "range": "文字", "desc": "标题文字，最多显示 10 个字符"},
            "title_font": {"default": "默认字体", "range": "字体文件名", "desc": "标题字体，来自 assets/font"},
            "title_size": {"default": "80", "range": "8-200", "desc": "标题字号"},
            "title_color": {"default": "(255,255,255)", "range": "RGB / HEX / 颜色名", "desc": "标题颜色"},
            "title_x": {"default": "自动", "range": "数字", "desc": "标题 X 坐标"},
            "title_y": {"default": "自动", "range": "数字", "desc": "标题 Y 坐标"},
            "author_name_1": {"default": "VincentZyu", "range": "文字", "desc": "作者 1，最多显示 20 个字符，渲染时会自动加 @ 前缀"},
            "author_name_2": {"default": "青柠", "range": "文字", "desc": "作者 2，最多显示 20 个字符，渲染时会自动加 @ 前缀"},
            "user_font": {"default": "标题字体", "range": "字体文件名", "desc": "作者 2 字体，来自 assets/font"},
            "user_size": {"default": "24", "range": "8-200", "desc": "作者署名 2 字号"},
            "user_color": {"default": "灰色", "range": "RGB / HEX / 颜色名", "desc": "作者 2 颜色"},
            "user_x": {"default": "自动", "range": "数字", "desc": "作者 2 X 坐标"},
            "user_y": {"default": "自动", "range": "数字", "desc": "作者 2 Y 坐标"},
        },
        "时间戳参数": {
            "ts_format": {"default": "2026/07/01 00:00:00", "range": "日期格式模板", "desc": "底部时间戳格式；支持 2026/2000、07、01、00:00:00 等占位写法"},
            "ts_font": {"default": "默认字体", "range": "字体文件名", "desc": "时间戳字体，来自 assets/font"},
            "ts_size": {"default": "24", "range": "8-200", "desc": "时间戳字号"},
            "ts_color": {"default": "灰色", "range": "RGB / HEX / 颜色名", "desc": "时间戳颜色"},
            "ts_x": {"default": "自动", "range": "数字", "desc": "时间戳 X 坐标"},
            "ts_y": {"default": "自动", "range": "数字", "desc": "时间戳 Y 坐标"},
        },
        "身高数值参数": {},
        "身高标签参数": {},
        "Selected 参数": {
            "lastimage1": {"default": "配置默认左图", "range": "文件名或受信任的 HTTPS URL", "desc": "selected 左图，来自服务端本地资源；远程图片默认关闭，启用后仅允许白名单 HTTPS 域名"},
            "lastimage1_x": {"default": "自动", "range": "数字", "desc": "左图 X 坐标"},
            "lastimage1_y": {"default": "自动", "range": "数字", "desc": "左图 Y 坐标"},
            "lastimage2": {"default": "配置默认右图", "range": "文件名或受信任的 HTTPS URL", "desc": "selected 右图，来自服务端本地资源；远程图片默认关闭，启用后仅允许白名单 HTTPS 域名"},
            "lastimage2_x": {"default": "自动", "range": "数字", "desc": "右图 X 坐标"},
            "lastimage2_y": {"default": "自动", "range": "数字", "desc": "右图 Y 坐标"},
            "lastimage2_w": {"default": "自动", "range": "1-2000", "desc": "右图宽度"},
            "lastimage2_h": {"default": "自动", "range": "1-2000", "desc": "右图高度"},
        },
        "分割线参数": {
            "line_min": {"default": "1", "range": "1-20", "desc": "分割线最小宽度"},
            "line_max": {"default": "3", "range": "1-20", "desc": "分割线最大宽度"},
            "line_x": {"default": "自动", "range": "数字", "desc": "分割线 X 坐标"},
            "line_y": {"default": "自动", "range": "数字", "desc": "分割线 Y 坐标"},
            "line_height": {"default": "自动", "range": "1-2000", "desc": "分割线高度"},
        },
    }

    metric_defaults = [
        ("currentHeight", "current-txt", "当前身高", "7.00000", "115", "460", "5"),
        ("scale", "scale-txt", "s值", "0.00000", "50", "150", "10"),
        ("height", "height-txt", "当前h值", "0.00000", "50", "150", "10"),
        ("minHeight", "minHeight-txt", "最低身高", "0.00000", "50", "150", "10"),
        ("maxHeight", "maxHeight-txt", "最高身高", "0.00000", "50", "150", "10"),
    ]
    for value_key, label_key, label, default, size, max_width, decimals in metric_defaults:
        docs["身高数值参数"].update({
            f"{value_key}_txt": {"default": default, "range": "数字或文字", "desc": label},
            f"{value_key}_font": {"default": "默认字体", "range": "字体文件名", "desc": f"{label}数值字体，来自 assets/font"},
            f"{value_key}_size": {"default": size, "range": "8-200", "desc": f"{label}数值字号"},
            f"{value_key}_color": {"default": "白色", "range": "RGB / HEX / 颜色名", "desc": f"{label}数值颜色"},
            f"{value_key}_x": {"default": "自动", "range": "数字", "desc": f"{label}数值 X 坐标"},
            f"{value_key}_y": {"default": "自动", "range": "数字", "desc": f"{label}数值 Y 坐标"},
            f"{value_key}_dp": {"default": decimals, "range": "0-20", "desc": f"{label}小数位数"},
            f"{value_key}_long": {"default": max_width, "range": "10-1000", "desc": f"{label}最大显示宽度，超出会自动缩小字体"},
        })
        docs["身高标签参数"].update({
            f"{label_key}_txt": {"default": label, "range": "文字", "desc": f"{label}标签文字"},
            f"{label_key}_font": {"default": "默认字体", "range": "字体文件名", "desc": f"{label}标签字体，来自 assets/font"},
            f"{label_key}_size": {"default": "30", "range": "8-200", "desc": f"{label}标签字号"},
            f"{label_key}_color": {"default": "白色", "range": "RGB / HEX / 颜色名", "desc": f"{label}标签颜色"},
            f"{label_key}_x": {"default": "自动", "range": "数字", "desc": f"{label}标签 X 坐标"},
            f"{label_key}_y": {"default": "自动", "range": "数字", "desc": f"{label}标签 Y 坐标"},
        })

    item_docs: dict[str, dict[str, str]] = {}
    for item in ITEM_NAMES:
        label = ITEM_LABELS.get(item, item)
        item_docs[f"{item}_id"] = {"default": "无", "range": "32 位整数", "desc": f"{label}完整装扮 ID，精确匹配，优先于旧版 _name"}
        item_docs[f"{item}_name"] = {"default": "无", "range": "ID 或文字名", "desc": f"{label}旧版兼容参数，建议改传完整数字 ID"}
        item_docs[f"{item}_x"] = {"default": "自动", "range": "数字", "desc": f"{label}中心 X 坐标"}
        item_docs[f"{item}_y"] = {"default": "自动", "range": "数字", "desc": f"{label}中心 Y 坐标"}
        item_docs[f"{item}_w"] = {"default": "150", "range": "1-500", "desc": f"{label}图片宽度"}
        item_docs[f"{item}_h"] = {"default": "150", "range": "1-500", "desc": f"{label}图片高度"}
        item_docs[f"{item}_mumber"] = {"default": "自动", "range": "1-99", "desc": f"{label}自动布局顺序；源码字段名为 mumber"}
        item_docs[f"{item}_bg_op"] = {"default": "20", "range": "0-100", "desc": f"{label}外框不透明度（%），内框为其两倍，上限 100%。0 只隐藏两层底色，保留文字和图标"}
        item_docs[f"{item}_bg_cr"] = {"default": "20", "range": "0-100", "desc": f"{label}背景圆角"}
        item_docs[f"{item}_bg_square"] = {"default": "false", "range": "true / false", "desc": f"{label}背景是否方形"}
        item_docs[f"{item}_bg_x"] = {"default": "自动", "range": "数字", "desc": f"{label}背景 X 坐标"}
        item_docs[f"{item}_bg_y"] = {"default": "自动", "range": "数字", "desc": f"{label}背景 Y 坐标"}
        item_docs[f"{item}_bg_w"] = {"default": "160", "range": "1-600", "desc": f"{label}背景宽度"}
        item_docs[f"{item}_bg_h"] = {"default": "160", "range": "1-600", "desc": f"{label}背景高度"}
        item_docs[f"{item}-txt_name"] = {"default": "false", "range": "true / false", "desc": f"分类【{label}】固定在图标上方。true 时强调底部装扮名，false 时使用常规字号。来源前缀按季节蓝、活动粉、常驻金、联动紫分色，其他和本体为白色。未知装扮 ID 默认显示前三位加 ...，可在配置中开启完整显示"}
        item_docs[f"{item}-txt_txt"] = {"default": label, "range": "文字", "desc": f"{label}标签文字"}
        item_docs[f"{item}-txt_color"] = {"default": "自动", "range": "RGB / HEX / 颜色名", "desc": f"{label}标签颜色"}
        item_docs[f"{item}-txt_size"] = {"default": "24", "range": "8-200", "desc": f"{label}标签字号"}
        item_docs[f"{item}-txt_font"] = {"default": "标题字体", "range": "字体文件名", "desc": f"{label}标签字体，来自 assets/font"}
    docs["装备参数"] = item_docs
    return docs
