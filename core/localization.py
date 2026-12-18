"""客户端文本解析和装扮名称候选。"""
import re
from typing import Dict


def parse_apple_strings(content: str) -> Dict[str, str]:
    """解析 Apple Localizable.strings 格式文本"""
    pattern = re.compile(r'^\s*"((?:\\.|[^"\\])*)"\s*=\s*"((?:\\.|[^"\\])*)"\s*;', re.MULTILINE)
    res = {}
    for k, v in pattern.findall(content):
        res[unescape_string(k)] = clean_rich_text(unescape_string(v))
    return res


def clean_rich_text(text: str) -> str:
    """清理光遇本地化文本中的富文本标记（如 <2>、</2>、<hinticon/> 等）"""
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\{\{\d+\}\}", "", text)
    return " ".join(text.split())


def unescape_string(value: str) -> str:
    return value.replace(r"\\", "\\").replace(r"\"", '"').replace(r"\n", "\n").replace(r"\t", "\t")


def match_chinese_name(internal_name: str, strings_map: Dict[str, str]) -> str:
    """基于内部名称和本地化字典推测中文名，严格优先匹配 name/title 键，避开 description 描述"""
    if not internal_name:
        return ""
    clean = internal_name.replace("CharSkyKid_", "").replace("NPC_", "")
    clean_lower = clean.lower()

    # 1. 第一优先级：包含 clean_lower 且包含 _name_ 的键（例如 consumable_name_... / commerce_item_name_...）
    for k, v in strings_map.items():
        k_lower = k.lower()
        if clean_lower in k_lower and "_name" in k_lower:
            cleaned_val = clean_rich_text(v)
            if cleaned_val and len(cleaned_val) < 25:
                return cleaned_val

    # 2. 第二优先级：包含 clean_lower 且以 name 开头或包含 title 的键
    for k, v in strings_map.items():
        k_lower = k.lower()
        if clean_lower in k_lower and ("name" in k_lower or "title" in k_lower) and "desc" not in k_lower:
            cleaned_val = clean_rich_text(v)
            if cleaned_val and len(cleaned_val) < 25:
                return cleaned_val

    # 3. 第三优先级：退化匹配任意非 desc 包含项
    for k, v in strings_map.items():
        k_lower = k.lower()
        if clean_lower in k_lower and "desc" not in k_lower:
            cleaned_val = clean_rich_text(v)
            if cleaned_val and len(cleaned_val) < 25:
                return cleaned_val

    return ""
