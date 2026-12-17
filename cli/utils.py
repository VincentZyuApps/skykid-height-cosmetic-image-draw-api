"""
cli/utils.py
通用哈希算法与文本处理工具
"""
from __future__ import annotations
import re
from pathlib import Path
from typing import Dict


REPO_ROOT = Path(__file__).resolve().parents[1]


def repo_path(*parts: str) -> Path:
    """解析仓库根目录下的路径，避免默认值随当前工作目录漂移。"""
    return REPO_ROOT.joinpath(*parts)


def fnv1a_32(text: str) -> int:
    """计算字符串的标准 32 位 FNV-1a 哈希值（与光遇客户端装扮 ID 算法一致）"""
    h = 2166136261
    for b in text.encode("utf-8"):
        h ^= b
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def parse_apple_strings(content: str) -> Dict[str, str]:
    """解析 Apple Localizable.strings 格式文本"""
    pattern = re.compile(r'^\s*"((?:\\.|[^"\\])*)"\s*=\s*"((?:\\.|[^"\\])*)"\s*;', re.MULTILINE)
    res = {}
    for k, v in pattern.findall(content):
        res[k] = v
    return res


def clean_rich_text(text: str) -> str:
    """清理光遇本地化文本中的富文本标记（如 <2>、</2>、<hinticon/> 等）"""
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", "", text)
    return text.strip()
