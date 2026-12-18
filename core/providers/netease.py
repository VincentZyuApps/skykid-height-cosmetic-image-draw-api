"""
core/providers/netease.py
网易国服 Pak 资源提供者
"""
from __future__ import annotations
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from core.providers.base import BaseAssetProvider


class NeteaseAssetProvider(BaseAssetProvider):
    """
    网易国服客户端资源提供者。
    支持自动索引 <game_root>/pak/*.pak 内部资源（标准 zip 格式），
    同时透明支持外部 <game_root>/data/Strings 等非 pak 资源。
    """

    def __init__(self, root_dir: str | Path):
        self.root = Path(root_dir).resolve()
        if not self.root.is_dir():
            raise FileNotFoundError(f"网易国服游戏根目录不存在: {self.root}")

        self.pak_dir = self.root / "pak"
        self._archives: Dict[str, zipfile.ZipFile] = {}
        # file_map: 小写规范化路径 -> (zip_obj, 原始zip内路径)
        self._file_map: Dict[str, Tuple[zipfile.ZipFile, str]] = {}
        self._init_paks()

    def _init_paks(self) -> None:
        if not self.pak_dir.is_dir():
            return

        pak_files = list(self.pak_dir.glob("*.pak"))
        # 让 initial.pak 排在最前（元数据主要存放在此）
        pak_files.sort(key=lambda p: (0 if p.stem.lower() == "initial" else 1, p.name))

        for pak in pak_files:
            try:
                zf = zipfile.ZipFile(pak, "r")
                self._archives[pak.name] = zf
                for name in zf.namelist():
                    norm_key = name.replace("\\", "/").lstrip("/").lower()
                    if norm_key not in self._file_map:
                        self._file_map[norm_key] = (zf, name)
            except Exception:
                pass

    def file_exists(self, relative_path: str) -> bool:
        norm_key = relative_path.replace("\\", "/").lstrip("/").lower()
        if norm_key in self._file_map:
            return True
        # 降级检查外部常规路径
        external_paths = [
            self.root / relative_path,
            self.root / "data" / relative_path,
        ]
        return any(p.is_file() for p in external_paths)

    def read_bytes(self, relative_path: str) -> Optional[bytes]:
        norm_key = relative_path.replace("\\", "/").lstrip("/").lower()
        # 1. 优先从 pak 读取
        entry = self._file_map.get(norm_key)
        if entry:
            zf, orig_name = entry
            try:
                return zf.read(orig_name)
            except Exception:
                pass

        # 2. 从外部散装文件读取（例如 data/Strings/zh-Hans.lproj/Localizable.strings）
        for candidate in [self.root / relative_path, self.root / "data" / relative_path]:
            if candidate.is_file():
                return candidate.read_bytes()
        return None

    def list_files(self, prefix: str = "") -> List[str]:
        norm_prefix = prefix.replace("\\", "/").lstrip("/").lower()
        return [orig for k, (zf, orig) in self._file_map.items() if k.startswith(norm_prefix)]

    def close(self) -> None:
        for zf in self._archives.values():
            try:
                zf.close()
            except Exception:
                pass
        self._archives.clear()
        self._file_map.clear()
