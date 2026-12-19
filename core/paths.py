"""项目资产路径。"""
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def repo_path(*parts: str) -> Path:
    """解析仓库根目录下的路径，避免默认值随当前工作目录漂移。"""
    return REPO_ROOT.joinpath(*parts)


PROJECT_LOGO = repo_path("assets", "logo", "project", "logo.png")
COSMETIC_DIR = repo_path("assets", "cosmetic")
CATALOG = COSMETIC_DIR / "json" / "cosmetic.json"
SOURCE_FILE = COSMETIC_DIR / "json" / "sources.json"
