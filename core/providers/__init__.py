"""
core/providers/__init__.py
统一工厂与提供者导出
"""
from __future__ import annotations
from pathlib import Path
from core.providers.base import BaseAssetProvider
from core.providers.steam import SteamAssetProvider
from core.providers.netease import NeteaseAssetProvider


def create_asset_provider(game_dir: str | Path) -> BaseAssetProvider:
    """根据目录特征自动识别并返回 Steam 或网易国服 AssetProvider"""
    path = Path(game_dir).resolve()
    if not path.is_dir():
        raise FileNotFoundError(f"指定的客户端目录不存在: {path}")

    # 如果包含 pak/ 目录且有 pak 文件，判定为网易国服
    if (path / "pak").is_dir() and any((path / "pak").glob("*.pak")):
        return NeteaseAssetProvider(path)

    # 否则默认按标准目录结构（Steam 国际服）
    return SteamAssetProvider(path)


__all__ = [
    "BaseAssetProvider",
    "SteamAssetProvider",
    "NeteaseAssetProvider",
    "create_asset_provider",
]
