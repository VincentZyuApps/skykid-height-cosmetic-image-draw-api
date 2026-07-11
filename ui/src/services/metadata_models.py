# 本文件定义客户端 metadata 恢复使用的数据模型、阈值和通用关键词。
from __future__ import annotations

from dataclasses import dataclass, field


STRICT_MAX_SHAPE_ERROR = 0.03
STRICT_MIN_SHAPE_MARGIN = 0.0025
STRICT_MIN_SCORE = 300.0
STRICT_MIN_SCORE_MARGIN = 24.0
HIGH_CONFIDENCE_MAX_SHAPE_ERROR = 0.045
HIGH_CONFIDENCE_MAX_BINARY_ERROR = 0.02
HIGH_CONFIDENCE_MIN_SHAPE_MARGIN = 0.02
HIGH_CONFIDENCE_MIN_SCORE = 360.0
HIGH_CONFIDENCE_MIN_SCORE_MARGIN = 60.0
CONSENSUS_MAX_SHAPE_ERROR = 0.03
COARSE_CANDIDATE_LIMIT = 64
RECOVERY_CANDIDATE_LIMIT = 5
KEYWORD_TOKENS = {
    "背饰": ("back", "backpack", "shoulder"),
    "钢琴": ("piano",),
    "吉他": ("guitar",),
    "鼓": ("drum",),
    "笛": ("flute",),
    "乐器": ("instrument",),
    "桌": ("table",),
    "冰": ("ice", "glacier"),
    "石": ("stone",),
    "椅": ("chair",),
    "床": ("bed",),
    "帐篷": ("tent",),
    "灯": ("lamp", "lantern", "light"),
    "书": ("book",),
    "伞": ("umbrella",),
    "猫": ("cat", "kitty", "feline"),
    "兔": ("bunny", "rabbit"),
    "项链": ("necklace", "pendant", "neck"),
    "耳环": ("earring",),
    "面具": ("mask",),
    "帽": ("hat", "cap"),
    "发": ("hair",),
    "裤": ("pants", "trouser"),
    "裙": ("skirt", "dress"),
    "斗篷": ("wing", "cape", "cloak"),
    "鞋": ("shoe", "boot"),
    "姆明": ("moomin",),
    "妮妮": ("ninny", "nini", "bell"),
    "彩虹": ("rainbow", "color"),
    "花憩": ("bloom",),
    "万圣": ("mischief", "halloween"),
    "圣诞": ("feast", "winter"),
    "宴会": ("feast", "winter", "xmas"),
    "周年": ("anniversary",),
}


@dataclass
class MetadataCandidate:
    source: str
    internal_name: str
    icon: str
    mesh: str
    season: str
    error: float
    score: float
    binary_error: float = 1.0
    shape_margin: float = 0.0
    score_margin: float = 0.0
    placeable_mesh: str = ""
    placeable_name: str = ""
    carry_mesh: str = ""
    carry_mesh_references: int = 0
    placeable_mesh_references: int = 0
    outfit_shader: str = ""
    outfit_diffuse: str = ""
    outfit_normal: str = ""
    placeable_shader: str = ""
    placeable_diffuse: str = ""
    placeable_diffuse2: str = ""
    placeable_normal: str = ""
    placeable_category: str = ""
    mesh_exists: bool = False
    conflict: bool = False
    reasons: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return {
            "source": self.source,
            "internal_name": self.internal_name,
            "icon": self.icon,
            "mesh": self.mesh,
            "carry_mesh": self.carry_mesh,
            "carry_mesh_references": self.carry_mesh_references,
            "placeable_mesh_references": self.placeable_mesh_references,
            "placeable_mesh": self.placeable_mesh,
            "placeable_name": self.placeable_name,
            "outfit_shader": self.outfit_shader,
            "outfit_diffuse": self.outfit_diffuse,
            "outfit_normal": self.outfit_normal,
            "placeable_shader": self.placeable_shader,
            "placeable_diffuse": self.placeable_diffuse,
            "placeable_diffuse2": self.placeable_diffuse2,
            "placeable_normal": self.placeable_normal,
            "placeable_category": self.placeable_category,
            "season": self.season,
            "shape_error": round(self.error, 6),
            "binary_error": round(self.binary_error, 6),
            "shape_margin": round(self.shape_margin, 6),
            "score": round(self.score, 3),
            "score_margin": round(self.score_margin, 3),
            "mesh_exists": self.mesh_exists,
            "conflict": self.conflict,
            "reasons": list(self.reasons),
        }


@dataclass
class MetadataResolutionReport:
    scanned: int = 0
    resolved: int = 0
    direct_resolved: int = 0
    strict_resolved: int = 0
    high_confidence_resolved: int = 0
    consensus_resolved: int = 0
    needs_review: int = 0
    skipped_no_image: int = 0
    skipped_no_candidate: int = 0
    mesh_catalog_count: int = 0
    recovery_path: str = ""
    failed: list[str] = field(default_factory=list)
    applied: list[str] = field(default_factory=list)
    recovery_items: list[dict[str, object]] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return {
            "scanned": self.scanned,
            "resolved": self.resolved,
            "direct_resolved": self.direct_resolved,
            "strict_resolved": self.strict_resolved,
            "high_confidence_resolved": self.high_confidence_resolved,
            "consensus_resolved": self.consensus_resolved,
            "needs_review": self.needs_review,
            "skipped_no_image": self.skipped_no_image,
            "skipped_no_candidate": self.skipped_no_candidate,
            "mesh_catalog_count": self.mesh_catalog_count,
            "recovery_path": self.recovery_path,
            "failed": list(self.failed),
            "applied": list(self.applied),
        }
