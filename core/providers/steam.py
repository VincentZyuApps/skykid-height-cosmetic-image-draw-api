"""
core/providers/steam.py
Steam 国际服文件目录资源提供者
"""
from __future__ import annotations
from pathlib import Path
from typing import List, Optional
from core.providers.base import BaseAssetProvider


class SteamAssetProvider(BaseAssetProvider):
    """
    基于 Steam 客户端安装目录的文件提供者。
    标准结构通常为:
      <sky_root>/data/assets/initial/Data/...
      <sky_root>/data/Strings/...
    """

    def __init__(self, root_dir: str | Path):
        self.root = Path(root_dir).resolve()
        if not self.root.is_dir():
            raise FileNotFoundError(f"Steam 游戏根目录不存在: {self.root}")

        # 内部常见搜索路径前缀
        self.prefixes = [
            self.root / "data" / "assets" / "initial",
            self.root / "data",
            self.root,
        ]

    def _resolve_path(self, relative_path: str) -> Optional[Path]:
        norm = relative_path.replace("\\", "/").lstrip("/")
        # 先按直接相对路径
        for p in self.prefixes:
            target = p / norm
            if target.is_file():
                return target
            # 兼容全小写
            parent = target.parent
            if parent.is_dir():
                low_name = target.name.lower()
                for child in parent.iterdir():
                    if child.name.lower() == low_name and child.is_file():
                        return child
        return None

    def file_exists(self, relative_path: str) -> bool:
        return self._resolve_path(relative_path) is not None

    def read_bytes(self, relative_path: str) -> Optional[bytes]:
        target = self._resolve_path(relative_path)
        if target and target.is_file():
            return target.read_bytes()
        return None

    def list_files(self, prefix: str = "") -> List[str]:
        res = []
        norm_prefix = prefix.replace("\\", "/").lstrip("/").lower()
        for root in self.prefixes:
            if not root.is_dir():
                continue
            for p in root.rglob("*"):
                if p.is_file():
                    rel = p.relative_to(root).as_posix()
                    if rel.lower().startswith(norm_prefix):
                        res.append(rel)
        return list(dict.fromkeys(res))
