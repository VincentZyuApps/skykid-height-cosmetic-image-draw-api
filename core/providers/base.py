"""
core/providers/base.py
客户端资源提供者抽象基类
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional
import json

from core.localization import parse_apple_strings


class BaseAssetProvider(ABC):
    """客户端资产提供者基类"""

    @abstractmethod
    def read_bytes(self, relative_path: str) -> Optional[bytes]:
        """读取指定相对路径文件的二进制内容"""
        pass

    @abstractmethod
    def file_exists(self, relative_path: str) -> bool:
        """检查相对路径文件是否存在"""
        pass

    @abstractmethod
    def list_files(self, prefix: str = "") -> List[str]:
        """列出包含指定前缀的所有相对路径"""
        pass

    def read_text(self, relative_path: str, encoding: str = "utf-8") -> Optional[str]:
        data = self.read_bytes(relative_path)
        if data is None:
            return None
        if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
            return data.decode("utf-16")
        return data.decode(encoding, errors="replace")

    def read_json(self, relative_path: str) -> Optional[Any]:
        text = self.read_text(relative_path)
        if text is None:
            return None
        return json.loads(text)

    def read_strings(self, relative_path: str) -> Dict[str, str]:
        text = self.read_text(relative_path)
        if not text:
            return {}
        return parse_apple_strings(text)

    def close(self) -> None:
        pass
