# 本文件负责建立 Steam Sky 客户端 mesh、OutfitDefs、PlaceableDefs 和 Icon 的轻量内存索引。
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Iterable

from assets.client_icon import parse_regions
from core.client import index_outfits
from core.providers import create_asset_provider
from models.cosmetic_model import OUTFIT_TYPES
from services.asset_signatures import (
    MASK_SIZE,
    SIGNATURE_CACHE_VERSION,
    IconSignature,
    binary_mask_error,
    decode_bc4_crop,
    grayscale_mask_error,
    load_signature_cache,
    read_ktx1_bc4_payload,
    save_signature_cache,
    signature_from_alpha,
)


MESH_VARIANT_RE = re.compile(
    r"_(?:StripAnim|CompOcc|ZipPos|ZipUvs|StripNorm|StripUv13|NoOcc|NoCollision)(?:_|$).*$",
    re.IGNORECASE,
)
RELATED_OUTFIT_TYPES: dict[str, tuple[str, ...]] = {
    "body": ("body",),
    "face": ("face", "mask"),
    "feet": ("feet",),
    "hair": ("hair", "hat", "horn"),
    "hat": ("hat", "hair", "horn"),
    "horn": ("horn", "hat", "hair"),
    "mask": ("mask", "face"),
    "neck": ("neck",),
    "prop": ("prop",),
    "wing": ("wing",),
}


ProgressCallback = Callable[[str, int, int], None]


@dataclass(frozen=True)
class MeshCatalogEntry:
    name: str
    base_name: str
    path: Path
    relative_path: str
    category: str


@dataclass(frozen=True)
class OutfitAssetCandidate:
    outfit_type: str
    internal_name: str
    icon: str
    carry_mesh: str
    placeable_mesh: str
    placeable_name: str
    season: str
    signature: IconSignature | None
    carry_mesh_exists: bool
    placeable_mesh_exists: bool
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

    @property
    def representative_mesh(self) -> str:
        if not self.carry_mesh:
            return self.placeable_mesh
        if not self.placeable_mesh:
            return self.carry_mesh
        if self.placeable_mesh_exists and not self.carry_mesh_exists:
            return self.placeable_mesh
        if self.carry_mesh_exists and not self.placeable_mesh_exists:
            return self.carry_mesh
        if self.placeable_mesh_references < self.carry_mesh_references:
            return self.placeable_mesh
        return self.carry_mesh

    @property
    def primary_mesh(self) -> str:
        return self.representative_mesh

    @property
    def primary_mesh_exists(self) -> bool:
        if self.representative_mesh == self.placeable_mesh:
            return self.placeable_mesh_exists
        return self.carry_mesh_exists


class ClientAssetIndex:
    def __init__(self, sky_dir: Path) -> None:
        self.sky_dir = sky_dir.expanduser().resolve()
        self.assets_root = self.sky_dir / "data" / "assets"
        self.resources_dir = self.assets_root / "initial" / "Data" / "Resources"
        self.image_bc_dir = self.assets_root / "initial" / "Data" / "Images" / "Bin" / "BC"

        provider = create_asset_provider(sky_dir)
        try:
            self.outfits = provider.read_json("Data/Resources/OutfitDefs.json") or []
            self.placeables = provider.read_json("Data/Resources/PlaceableDefs.json") or []
            self.npcs = provider.read_json("Data/Resources/NpcDefs.json") or []
        finally:
            provider.close()
        self.outfits_by_id = index_outfits(self.outfits)

        # 网易客户端的定义存放于 pak，Steam 专属的松散图集与模型可能不存在。
        atlas = self.resources_dir / "UIPackedAtlas.lua"
        self.regions = parse_regions(atlas) if atlas.is_file() else {}

        self.outfit_by_name: dict[str, dict[str, Any]] = {}
        self.outfits_by_icon: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.outfits_by_mesh: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.outfit_names_by_mesh: dict[str, set[str]] = defaultdict(set)
        self.placeables_by_outfit: dict[str, list[tuple[int, dict[str, Any]]]] = defaultdict(list)
        self.outfit_names_by_id: dict[tuple[str, str], set[str]] = defaultdict(set)
        self.outfit_mesh_reference_counts: Counter[str] = Counter()
        self.placeable_mesh_reference_counts: Counter[str] = Counter()
        self._build_definition_indexes()

        self._mesh_entries: list[MeshCatalogEntry] | None = None
        self._meshes_by_exact: dict[str, list[MeshCatalogEntry]] = defaultdict(list)
        self._meshes_by_base: dict[str, list[MeshCatalogEntry]] = defaultdict(list)
        self._icon_signatures: dict[str, IconSignature] | None = None
        self._candidate_cache: dict[str, OutfitAssetCandidate] = {}
        self._candidates_by_type: dict[str, list[OutfitAssetCandidate]] | None = None

    @property
    def mesh_count(self) -> int:
        return len(self._mesh_entries or [])

    def ensure_mesh_catalog(self, progress: ProgressCallback | None = None) -> None:
        if self._mesh_entries is not None:
            return
        if not self.assets_root.exists():
            raise FileNotFoundError(f"找不到客户端 assets 目录：{self.assets_root}")

        paths = sorted(self.assets_root.rglob("*.mesh"), key=mesh_path_sort_key)
        entries: list[MeshCatalogEntry] = []
        exact: dict[str, list[MeshCatalogEntry]] = defaultdict(list)
        base: dict[str, list[MeshCatalogEntry]] = defaultdict(list)
        total = len(paths)
        for index, path in enumerate(paths, 1):
            if progress is not None and (index == 1 or index % 500 == 0 or index == total):
                progress("索引客户端 mesh", index, total)
            name = path.stem
            entry = MeshCatalogEntry(
                name=name,
                base_name=strip_mesh_variant_suffix(name),
                path=path,
                relative_path=path.relative_to(self.assets_root).as_posix(),
                category=infer_mesh_category(path, name),
            )
            entries.append(entry)
            exact[name.casefold()].append(entry)
            base[entry.base_name.casefold()].append(entry)

        self._mesh_entries = entries
        self._meshes_by_exact = exact
        self._meshes_by_base = base
        self._candidate_cache.clear()
        self._candidates_by_type = None

    def mesh_entries(self, mesh_name: str) -> list[MeshCatalogEntry]:
        if not mesh_name:
            return []
        self.ensure_mesh_catalog()
        key = Path(mesh_name).stem.casefold()
        matches = self._meshes_by_exact.get(key)
        if matches:
            return list(matches)
        base_key = strip_mesh_variant_suffix(Path(mesh_name).stem).casefold()
        return list(self._meshes_by_base.get(base_key, []))

    def mesh_exists(self, mesh_name: str) -> bool:
        return bool(self.mesh_entries(mesh_name))

    def preferred_mesh_path(self, mesh_name: str) -> Path | None:
        matches = self.mesh_entries(mesh_name)
        return min(matches, key=lambda item: mesh_path_sort_key(item.path)).path if matches else None

    def ensure_icon_signatures(self, progress: ProgressCallback | None = None) -> None:
        if self._icon_signatures is not None:
            return
        if not self.regions:
            self._icon_signatures = {}
            return
        icons_by_atlas: dict[str, list[str]] = defaultdict(list)
        for icon in sorted(
            {
                str(outfit.get("icon") or "")
                for outfit in self.outfits
                if str(outfit.get("icon") or "") in self.regions
            },
            key=str.casefold,
        ):
            icons_by_atlas[str(self.regions[icon]["atlas"])].append(icon)
        cache_metadata = self.signature_cache_metadata(icons_by_atlas)
        cached = load_signature_cache(cache_metadata)
        if cached is not None:
            self._icon_signatures = cached
            return
        signatures: dict[str, IconSignature] = {}
        total = sum(len(icons) for icons in icons_by_atlas.values())
        current = 0
        for atlas_name, icons in sorted(icons_by_atlas.items(), key=lambda item: item[0].casefold()):
            try:
                width, height, payload = read_ktx1_bc4_payload(self.image_bc_dir / f"{atlas_name}.ktx")
            except Exception:
                current += len(icons)
                continue
            for icon in icons:
                current += 1
                if progress is not None and (current == 1 or current % 100 == 0 or current == total):
                    progress("建立客户端 Icon 索引", current, total)
                try:
                    crop_w, crop_h, alpha = decode_bc4_crop(payload, width, height, self.regions[icon]["uv"])
                    signatures[icon] = signature_from_alpha(alpha, crop_w, crop_h)
                except Exception:
                    continue
        self._icon_signatures = signatures
        save_signature_cache(cache_metadata, signatures)
        self._candidate_cache.clear()
        self._candidates_by_type = None

    def signature_cache_metadata(self, icons_by_atlas: dict[str, list[str]]) -> dict[str, object]:
        files = [
            self.resources_dir / "OutfitDefs.json",
            self.resources_dir / "PlaceableDefs.json",
            self.resources_dir / "NpcDefs.json",
            self.resources_dir / "UIPackedAtlas.lua",
        ]
        files.extend(self.image_bc_dir / f"{atlas}.ktx" for atlas in sorted(icons_by_atlas, key=str.casefold))
        fingerprints: dict[str, list[int]] = {}
        for path in files:
            try:
                stat = path.stat()
            except OSError:
                continue
            fingerprints[path.relative_to(self.sky_dir).as_posix()] = [stat.st_size, stat.st_mtime_ns]
        return {
            "version": SIGNATURE_CACHE_VERSION,
            "sky_dir": str(self.sky_dir),
            "mask_size": MASK_SIZE,
            "icons": sum(len(icons) for icons in icons_by_atlas.values()),
            "files": fingerprints,
        }

    def icon_signature(self, icon: str) -> IconSignature | None:
        self.ensure_icon_signatures()
        return (self._icon_signatures or {}).get(icon)

    def candidate_by_name(self, internal_name: str, include_signature: bool = False) -> OutfitAssetCandidate | None:
        outfit = self.outfit_by_name.get(internal_name)
        return self.candidate_from_outfit(outfit, include_signature) if outfit is not None else None

    def candidates_for_icon(self, icon: str, include_signature: bool = False) -> list[OutfitAssetCandidate]:
        return self._candidates_from_outfits(self.outfits_by_icon.get(icon, []), include_signature)

    def candidates_for_mesh(self, mesh: str, include_signature: bool = False) -> list[OutfitAssetCandidate]:
        key = strip_mesh_variant_suffix(Path(mesh).stem).casefold()
        names = self.outfit_names_by_mesh.get(key, set())
        if names:
            return [
                candidate
                for name in sorted(names, key=str.casefold)
                if (candidate := self.candidate_by_name(name, include_signature)) is not None
            ]
        return self._candidates_from_outfits(self.outfits_by_mesh.get(key, []), include_signature)

    def candidates_for_id(self, item_type: str, item_id: str, include_signature: bool = False) -> list[OutfitAssetCandidate]:
        names = self.outfit_names_by_id.get((item_type, str(item_id)), set())
        return [
            candidate
            for name in sorted(names, key=str.casefold)
            if (candidate := self.candidate_by_name(name, include_signature)) is not None
        ]

    def candidates_for_types(
        self,
        item_types: Iterable[str],
        progress: ProgressCallback | None = None,
    ) -> list[OutfitAssetCandidate]:
        self.ensure_mesh_catalog(progress)
        self.ensure_icon_signatures(progress)
        if self._candidates_by_type is None:
            grouped: dict[str, list[OutfitAssetCandidate]] = defaultdict(list)
            for outfit in self.outfits:
                candidate = self.candidate_from_outfit(outfit, include_signature=True)
                if candidate is not None and candidate.signature is not None:
                    grouped[candidate.outfit_type].append(candidate)
            for candidates in grouped.values():
                candidates.sort(key=lambda item: item.internal_name.casefold())
            self._candidates_by_type = grouped
        result: list[OutfitAssetCandidate] = []
        for item_type in item_types:
            result.extend(self._candidates_by_type.get(item_type, []))
        return result

    def candidate_from_outfit(
        self,
        outfit: dict[str, Any] | None,
        include_signature: bool = False,
    ) -> OutfitAssetCandidate | None:
        if not outfit:
            return None
        internal_name = str(outfit.get("name") or "")
        if not internal_name:
            return None
        cache_key = f"{internal_name}|{int(include_signature)}|{int(self._mesh_entries is not None)}"
        cached = self._candidate_cache.get(cache_key)
        if cached is not None:
            return cached

        icon = str(outfit.get("icon") or "")
        carry_mesh = str(outfit.get("mesh") or "")
        placeable = self.best_placeable_for_outfit(internal_name)
        placeable_mesh = str(placeable.get("mesh") or "") if placeable is not None else ""
        signature = self.icon_signature(icon) if include_signature and icon else None
        candidate = OutfitAssetCandidate(
            outfit_type=str(outfit.get("type") or ""),
            internal_name=internal_name,
            icon=icon,
            carry_mesh=carry_mesh,
            placeable_mesh=placeable_mesh,
            placeable_name=str(placeable.get("name") or "") if placeable is not None else "",
            season=str(outfit.get("season") or ""),
            signature=signature,
            carry_mesh_exists=self.mesh_exists(carry_mesh) if self._mesh_entries is not None and carry_mesh else False,
            placeable_mesh_exists=self.mesh_exists(placeable_mesh) if self._mesh_entries is not None and placeable_mesh else False,
            carry_mesh_references=self.mesh_reference_count(self.outfit_mesh_reference_counts, carry_mesh),
            placeable_mesh_references=self.mesh_reference_count(self.placeable_mesh_reference_counts, placeable_mesh),
            outfit_shader=str(outfit.get("shader") or ""),
            outfit_diffuse=str(outfit.get("diffuseTex") or ""),
            outfit_normal=str(outfit.get("normTex") or ""),
            placeable_shader=str(placeable.get("shader") or "") if placeable is not None else "",
            placeable_diffuse=str(placeable.get("diffuse1Tex") or "") if placeable is not None else "",
            placeable_diffuse2=str(placeable.get("diffuse2Tex") or "") if placeable is not None else "",
            placeable_normal=str(placeable.get("normTex") or "") if placeable is not None else "",
            placeable_category=str(placeable.get("category") or "") if placeable is not None else "",
        )
        self._candidate_cache[cache_key] = candidate
        return candidate

    def best_placeable_for_outfit(self, internal_name: str) -> dict[str, Any] | None:
        linked = self.placeables_by_outfit.get(internal_name, [])
        if not linked:
            return None
        return min(
            linked,
            key=lambda item: (
                0 if self._mesh_entries is not None and self.mesh_exists(str(item[1].get("mesh") or "")) else 1,
                item[0],
                str(item[1].get("name") or "").casefold(),
            ),
        )[1]

    def _candidates_from_outfits(
        self,
        outfits: Iterable[dict[str, Any]],
        include_signature: bool,
    ) -> list[OutfitAssetCandidate]:
        result: list[OutfitAssetCandidate] = []
        seen: set[str] = set()
        for outfit in outfits:
            candidate = self.candidate_from_outfit(outfit, include_signature)
            if candidate is None or candidate.internal_name in seen:
                continue
            seen.add(candidate.internal_name)
            result.append(candidate)
        return result

    def _build_definition_indexes(self) -> None:
        for outfit in self.outfits:
            name = str(outfit.get("name") or "")
            if not name:
                continue
            self.outfit_by_name[name] = outfit
            icon = str(outfit.get("icon") or "")
            if icon:
                self.outfits_by_icon[icon].append(outfit)
            mesh = str(outfit.get("mesh") or "")
            if mesh:
                mesh_key = strip_mesh_variant_suffix(mesh).casefold()
                self.outfits_by_mesh[mesh_key].append(outfit)
                self.outfit_names_by_mesh[mesh_key].add(name)
                self.outfit_mesh_reference_counts[mesh_key] += 1

        for placeable in self.placeables:
            mesh = str(placeable.get("mesh") or "")
            mesh_key = strip_mesh_variant_suffix(mesh).casefold() if mesh else ""
            if mesh_key:
                self.placeable_mesh_reference_counts[mesh_key] += 1
            outfit_name = str(placeable.get("outfit_name") or "")
            if outfit_name:
                self.placeables_by_outfit[outfit_name].append((0, placeable))
                if mesh_key:
                    self.outfit_names_by_mesh[mesh_key].add(outfit_name)
            related_props = placeable.get("related_props")
            if isinstance(related_props, list):
                for item in related_props:
                    if not isinstance(item, dict):
                        continue
                    related_name = str(item.get("outfit") or "")
                    if related_name:
                        self.placeables_by_outfit[related_name].append((1, placeable))
                        if mesh_key:
                            self.outfit_names_by_mesh[mesh_key].add(related_name)

        for npc in self.npcs:
            outfit = npc.get("outfit")
            outfit_list = npc.get("outfitList")
            if not isinstance(outfit, dict) or not isinstance(outfit_list, dict):
                continue
            for item_type in OUTFIT_TYPES:
                value = outfit.get(item_type)
                if not isinstance(value, dict) or value.get("id") is None:
                    continue
                key = (item_type, str(value.get("id")))
                for name in outfit_list.get(item_type, []):
                    if name:
                        self.outfit_names_by_id[key].add(str(name))

    @staticmethod
    def mesh_reference_count(counts: Counter[str], mesh: str) -> int:
        if not mesh:
            return 0
        return int(counts.get(strip_mesh_variant_suffix(mesh).casefold(), 0))


def get_client_asset_index(sky_dir: Path) -> ClientAssetIndex:
    return _cached_client_asset_index(str(sky_dir.expanduser().resolve()))


def clear_client_asset_index_memory() -> None:
    _cached_client_asset_index.cache_clear()


@lru_cache(maxsize=4)
def _cached_client_asset_index(sky_dir: str) -> ClientAssetIndex:
    return ClientAssetIndex(Path(sky_dir))


def read_json_list(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise TypeError(f"Expected JSON array in {path}, got {type(data).__name__}")
    return [item for item in data if isinstance(item, dict)]


def strip_mesh_variant_suffix(mesh_name: str) -> str:
    return MESH_VARIANT_RE.sub("", Path(mesh_name).stem)


def mesh_path_sort_key(path: Path) -> tuple[int, int, str]:
    normalized = path.as_posix().casefold()
    return (
        0 if "/initial/" in normalized else 1,
        0 if "/data/meshes/bin/" in normalized else 1,
        normalized,
    )


def infer_mesh_category(path: Path, mesh_name: str) -> str:
    lower_path = path.as_posix().casefold()
    lower_name = mesh_name.casefold()
    if lower_name.startswith(("body_", "hair_", "cape_", "char")) or "/data/meshes/bin/" in lower_path:
        return "Character"
    if "/levels/" in lower_path:
        return "Level"
    if lower_name.startswith(("prop_", "furn_", "bonfire")):
        return "Prop"
    return "Other"
