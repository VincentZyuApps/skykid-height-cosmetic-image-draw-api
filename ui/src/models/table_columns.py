# 本文件负责 GUI 表格列名、列标签和只读列定义。

from cosmetic_core.schema import FIELDS

COLUMNS = ["type", *FIELDS]
READONLY_COLUMNS = set(COLUMNS) - {"name_cn_source", "name_cn_self", "source_type"}
COLUMN_LABELS = {
    "type": "🏷️ type",
    "id": "🆔 id",
    "name_cn": "🇨🇳 name_cn",
    "name_cn_source": "🏷️ name_cn_source",
    "name_cn_self": "✍️ name_cn_self",
    "source_type": "📌 source_type",
    "name_en_camel": "🔤 name_en_camel",
    "internal_name": "🔧 internal_name",
    "icon": "🖼️ icon",
    "mesh": "🧊 mesh",
    "season": "🍂 season",
}

