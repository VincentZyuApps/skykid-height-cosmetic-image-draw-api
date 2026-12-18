"""
cli/utils.py
通用哈希算法与文本处理工具
"""
from __future__ import annotations
import re
from pathlib import Path
from typing import Dict

from cosmetic_core.client import fnv1a_32 as fnv1a_32


REPO_ROOT = Path(__file__).resolve().parents[1]


def repo_path(*parts: str) -> Path:
    """解析仓库根目录下的路径，避免默认值随当前工作目录漂移。"""
    return REPO_ROOT.joinpath(*parts)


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
