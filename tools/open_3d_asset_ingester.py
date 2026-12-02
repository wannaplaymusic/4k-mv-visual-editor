#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
4K MV Visual Integration Editor - Open 3D Asset Ingester & Catalog
=============================================================================
職責：
1. 連結免費/開源 CC0 3D 模型庫（Poly Haven 公開 API 520+ 款真實 3D 幾何網格 + 程序化神聖幾何）。
2. 建立「三分天下：母體空間親和度分級 (Tier-A 建築器物 / Tier-B 自然有機地景 / Tier-C 純能量場)」：
   - Tier-A (建築、遺跡與神聖器物): 具象人文厚度，啟用半透明光雕 Surfel 與體積微粒。
   - Tier-B (自然有機生態與地景露頭): 森林巨木、蒲公英、深海礁群，啟用多實例聚落與半透明點雲。
   - Tier-C (純連續能量場與宏觀天體): 嚴格禁用寫實小石塊 (moon_rock)，維持純粹連續流體場。
3. 自動透過 trimesh 執行「曲率重要性加權泊松取樣 (Curvature-Weighted Importance Sampling)」
   65,536 點雲，並預算 `geodesic_u` (歸一化高度場) 與 `ao` (環境遮蔽) 烘焙至 `.npz`。
4. 支援零阻塞非同步預取 (`prewarm_album_assets_async`) 與正規化去重快取檔名。
=============================================================================
"""

import os
import sys
import json
import time
import math
import shutil
import threading
import urllib.request
import urllib.error
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

import numpy as np

try:
    import trimesh
except ImportError:
    trimesh = None

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
RAW_MODELS_DIR = WORKSPACE_ROOT / "assets_cache" / "3d_raw_models"
BAKED_NPZ_DIR = WORKSPACE_ROOT / "assets_cache" / "3d_baked_npz"
CATALOG_PATH = RAW_MODELS_DIR / "asset_catalog_manifest.json"

RAW_MODELS_DIR.mkdir(parents=True, exist_ok=True)
BAKED_NPZ_DIR.mkdir(parents=True, exist_ok=True)

# ──────────────────────────────────────────────────────────────────────────────
# 1. 母體空間親和度三級分類法 (Spatial Affinity Taxonomy: Tier-A / Tier-B / Tier-C)
# ──────────────────────────────────────────────────────────────────────────────
WORLD_MATRIX_AFFINITY_TIERS: Dict[str, str] = {
    # 🏛️ Tier-A：建築、遺跡與神聖器物 (Monumental & Artifact - 100% 具象半透明光雕)
    "SACRED_CATHEDRAL_NAVE": "Tier-A",
    "SACRED_MANDALA_CATHEDRAL": "Tier-A",
    "MINIMALIST_LIGHT_CORRIDOR": "Tier-A",
    "CYBER_SKYLINE_GRID": "Tier-A",
    "GLITCH_METROPOLIS": "Tier-A",
    "CHRONOS_CLOCKWORK_ASTROLABE": "Tier-A",
    "DEEP_SPACE_STARGATE": "Tier-A",
    "BRUTALIST_LABYRINTH": "Tier-A",
    "SOLITARY_HERO": "Tier-A",
    "GALLERY_PLINTHS": "Tier-A",
    "INFINITE_ARCHIVE": "Tier-A",
    "ORBITAL_STATION": "Tier-A",
    "LIMINAL_POOL": "Tier-A",
    "LIMINAL_POOL_ROOM": "Tier-A",
    "CYMATIC_CHLADNI_MANDALA": "Tier-A",

    # 🌲 Tier-B：自然有機生態與地景露頭 (Organic & Topographic - 多實例三景聚落 + 半透明點雲)
    "ANCIENT_FOREST_CANOPY": "Tier-B",
    "BIOLUMINESCENT_FUNGAL_GROVE": "Tier-B",
    "SPORE_DANDELION_DRIFT": "Tier-B",
    "ORGANIC_BIOMIMETIC": "Tier-B",
    "SAVANNA_FIREFLY_SWARM": "Tier-B",
    "BAMBOO_RAIN_RIPPLES": "Tier-B",
    "CRYOGENIC_GLACIER_CAVE": "Tier-B",
    "ALPINE_TOPOGRAPHY": "Tier-B",
    "AEOLIAN_DESERT_DUNES": "Tier-B",
    "TECTONIC_MAGMA_VENT": "Tier-B",
    "SUBTERRANEAN_GEODE": "Tier-B",
    "ABYSSAL_DEEP_SEA": "Tier-B",
    "PELAGIC_OCEAN_SWELL": "Tier-B",
    "ZEN_INK_KARE_SANSUI": "Tier-B",
    "MIRROR_LAKE": "Tier-B",
    "MIRROR_LAKE_HORIZON": "Tier-B",
    "PETRIFIED_SEA": "Tier-B",
    "STRATOSPHERIC_CLOUD_DAWN": "Tier-B",

    # 🌌 Tier-C：純連續能量場與宏觀天體 (Pure Field & Cosmic Void - 嚴禁寫實小石頭，維持純流體或神聖解析流形)
    "COSMIC_NEBULA": "Tier-C",
    "BLACK_HOLE_ACCRETION": "Tier-C",
    "EVENT_HORIZON_DISK": "Tier-C",
    "PRIMORDIAL_VOID": "Tier-C",
    "ATMOSPHERIC_CLIMATE": "Tier-C",
    "AURORA_BOREALIS_CURTAIN": "Tier-C",
    "SUPERCELL_VORTEX_EYE": "Tier-C",
    "PLASMA_MAGNETOSPHERE": "Tier-C",
    "SOLAR_CORONA_PROMINENCE": "Tier-C",
    "MICROSCOPIC_QUANTUM": "Tier-C",
    "GENOMIC_DOUBLE_HELIX": "Tier-C",
    "QUANTUM_FOAM_SINGULARITY": "Tier-C",
    "QUANTUM_FOAM_MATRIX": "Tier-C",
    "PLANETARY_BODY": "Tier-C",
    "STELLAR_REMNANT": "Tier-C",
    "VOLUMETRIC_DUST_BEAM": "Tier-C",

    # ✨ 2026 議會新增六大旗艦世界母體 (P0 Expansion)
    "GYROID_BIOMORPHIC_LATTICE": "Tier-A",       # TPMS 數學螺旋極小曲面晶格
    "ELIASSON_MONOFREQUENCY_HAZE": "Tier-C",     # 埃利亞松單色頻譜霧室 (純能量光場)
    "SMITHSONIAN_RELIC_SANCTUARY": "Tier-A",     # 史密森尼遠古文物聖殿 (Smithsonian CC0)
    "VOYAGER_DEEP_SPACE_PROBE": "Tier-A",        # 深空探測器孤獨航跡 (NASA 3D CC0)
    "CONNECTOME_SYNAPTIC_FOREST": "Tier-B",      # 大腦神經連接組突觸林 (NIH 3D / 神經拓撲)
    "ANADOL_LATENT_DATA_MONOLITH": "Tier-A",     # 神經潛空間液態記憶碑 (數據流體雕塑)
}


def get_matrix_affinity_tier(world_matrix: str) -> str:
    """取得指定世界母體的 3D 資產空間親和度等級 (Tier-A / Tier-B / Tier-C)"""
    return WORLD_MATRIX_AFFINITY_TIERS.get(world_matrix, "Tier-B")


# ──────────────────────────────────────────────────────────────────────────────
# 2. 43 座世界母體與結構化 3D 資產配置目錄 (Structured Multi-Model Asset Profiles)
# ──────────────────────────────────────────────────────────────────────────────
WORLD_MATRIX_TO_3D_ASSET_MAP: Dict[str, List[Dict[str, Any]]] = {
    # 🌲 Tier-B：森林、菌菇、孢子與生態系 (支援多實例聚落與流體樹冠繞流)
    "ANCIENT_FOREST_CANOPY": [
        {
            "id": "dead_tree_trunk", "source": "polyhaven", "title": "遠古神木枯幹巨幹", "category": "nature",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.25, "curvature_boost": 1.8,
            "instance_cluster": {"count": 5, "layout": "golden_spiral_depth"},
        },
        {
            "id": "fir_tree_01", "source": "polyhaven", "title": "高山冷杉參天古樹", "category": "nature",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.40, "curvature_boost": 2.2,
            "instance_cluster": {"count": 5, "layout": "golden_spiral_depth"},
        },
        {
            "id": "dead_quiver_trunk", "source": "polyhaven", "title": "分形古木分支主幹", "category": "nature",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.25, "curvature_boost": 1.8,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "dead_tree_trunk_02", "source": "polyhaven", "title": "原始森林蒼勁伏木", "category": "nature",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.20, "curvature_boost": 1.7,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "BIOLUMINESCENT_FUNGAL_GROVE": [
        {
            "id": "cheiridopsis_succulent", "source": "polyhaven", "title": "深林發光肉質蕈傘", "category": "plants",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.15, "curvature_boost": 2.0,
            "instance_cluster": {"count": 5, "layout": "golden_spiral_depth"},
        },
        {
            "id": "crystalline_iceplant", "source": "polyhaven", "title": "結晶狀生物螢光藻體", "category": "plants",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.15, "curvature_boost": 2.1,
            "instance_cluster": {"count": 5, "layout": "golden_spiral_depth"},
        },
        {
            "id": "calathea_orbifolia_01", "source": "polyhaven", "title": "闊葉熱帶發光菌叢", "category": "plants",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.20, "curvature_boost": 1.9,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "SPORE_DANDELION_DRIFT": [
        {
            "id": "dandelion_01", "source": "polyhaven", "title": "微觀蒲公英放射冠毛", "category": "flowers",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.10, "curvature_boost": 2.4,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "cheiridopsis_succulent", "source": "polyhaven", "title": "孢子囊放射絨球", "category": "plants",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.05, "curvature_boost": 2.0,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "celandine_01", "source": "polyhaven", "title": "花序分枝浮游孢子", "category": "flowers",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.10, "curvature_boost": 2.2,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "ORGANIC_BIOMIMETIC": [
        {
            "id": "crystalline_iceplant", "source": "polyhaven", "title": "黃金螺旋肉質花冠", "category": "plants",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.15, "curvature_boost": 2.1,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "cheiridopsis_succulent", "source": "polyhaven", "title": "仿生有機微觀拓撲", "category": "plants",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.15, "curvature_boost": 2.0,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "SAVANNA_FIREFLY_SWARM": [
        {
            "id": "boulder_01", "source": "polyhaven", "title": "稀樹草原風化露頭石", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.10, "curvature_boost": 1.6,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "sand_rocks_small_01", "source": "polyhaven", "title": "熱帶草原碎石堆", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.15, "curvature_boost": 1.7,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "BAMBOO_RAIN_RIPPLES": [
        {
            "id": "stone_01", "source": "polyhaven", "title": "煙雨庭園水面汀石", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.05, "curvature_boost": 1.5,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "boulder_01", "source": "polyhaven", "title": "竹林伴生青苔臥石", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.10, "curvature_boost": 1.6,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "STRATOSPHERIC_CLOUD_DAWN": [
        {
            "id": "mountainside", "source": "polyhaven", "title": "穿雲浮空天柱峰", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.45, "curvature_boost": 1.9,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "coastal_cliff_04", "source": "polyhaven", "title": "破曉晨曦倒懸浮石", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.35, "curvature_boost": 1.8,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "CRYOGENIC_GLACIER_CAVE": [
        {
            "id": "rock_09", "source": "polyhaven", "title": "萬年冰封漂礫巨石", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.25, "curvature_boost": 1.8,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "round_cliff_rocks", "source": "polyhaven", "title": "極地冰洞溶蝕穹頂石", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.30, "curvature_boost": 1.9,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "rock_07", "source": "polyhaven", "title": "冰川尖稜冰蝕角岩", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.20, "curvature_boost": 2.0,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],

    # 🏔️ Tier-B：大地、山巒、荒漠與地質系
    "ALPINE_TOPOGRAPHY": [
        {
            "id": "mountainside", "source": "polyhaven", "title": "阿爾卑斯刀鋒斷崖", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.45, "curvature_boost": 1.9,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "coastal_cliff_04", "source": "polyhaven", "title": "冰磧石灰岩巨峰", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.40, "curvature_boost": 1.8,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "rock_07", "source": "polyhaven", "title": "角峰尖峭角岩", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.35, "curvature_boost": 2.0,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "namaqualand_boulder_01", "source": "polyhaven", "title": "山脊裸露花崗岩峰", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.35, "curvature_boost": 1.8,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "AEOLIAN_DESERT_DUNES": [
        {
            "id": "sand_rocks_small_01", "source": "polyhaven", "title": "風蝕鳴沙風棱石", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.20, "curvature_boost": 1.7,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "coast_land_rocks_02", "source": "polyhaven", "title": "乾枯古河道礫石", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.25, "curvature_boost": 1.7,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "TECTONIC_MAGMA_VENT": [
        {
            "id": "rock_09", "source": "polyhaven", "title": "地心熔岩玄武岩塊", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.25, "curvature_boost": 1.9,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "rock_07", "source": "polyhaven", "title": "熱液噴口結晶錐岩", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.25, "curvature_boost": 2.1,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "SUBTERRANEAN_GEODE": [
        {
            "id": "rock_07", "source": "polyhaven", "title": "天然多稜紫晶簇石", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.25, "curvature_boost": 2.2,
            "instance_cluster": {"count": 5, "layout": "golden_spiral_depth"},
        },
        {
            "id": "moon_rock_06", "source": "polyhaven", "title": "地下晶洞空腔礦岩", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.20, "curvature_boost": 2.0,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "crystalline_iceplant", "source": "polyhaven", "title": "分形石筍結晶簇", "category": "plants",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.20, "curvature_boost": 2.3,
            "instance_cluster": {"count": 5, "layout": "golden_spiral_depth"},
        },
    ],

    # 🌊 Tier-B：深海幽淵與無垠大洋系
    "ABYSSAL_DEEP_SEA": [
        {
            "id": "coast_rocks_02", "source": "polyhaven", "title": "深海熱泉古珊瑚礁石", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.25, "curvature_boost": 1.9,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "coast_land_rocks_03", "source": "polyhaven", "title": "洋底海溝玄武岩礁", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.30, "curvature_boost": 1.8,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "PELAGIC_OCEAN_SWELL": [
        {
            "id": "coast_land_rocks_02", "source": "polyhaven", "title": "大洋湧浪衝擊礁石", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.30, "curvature_boost": 1.8,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "coast_rocks_05", "source": "polyhaven", "title": "遠洋巨浪暗礁海蝕柱", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.35, "curvature_boost": 1.9,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "dutch_ship_large_01", "source": "polyhaven", "title": "深海沈船沉積殘骸", "category": "ships",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.40, "curvature_boost": 2.3,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],

    # 🏛️ Tier-A：神聖建築、東方枯山水、星門遺跡與未來文明系
    "DEEP_SPACE_STARGATE": [
        {
            "id": "large_iron_gate", "source": "polyhaven", "title": "遠古星門合金巨拱", "category": "structures",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": False,
            "base_scale_mult": 1.35, "curvature_boost": 2.2,
            "instance_cluster": {"count": 3, "layout": "axial_colonnade"},
        },
        {
            "id": "CHRONOS_CLOCKWORK_ASTROLABE", "source": "procedural", "title": "星門渾天折躍三環", "category": "procedural",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": False,
            "base_scale_mult": 1.30, "curvature_boost": 2.0,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
        {
            "id": "vintage_spacecraft_instrument", "source": "polyhaven", "title": "超空間導航星規核", "category": "instrument",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": False,
            "base_scale_mult": 1.20, "curvature_boost": 2.1,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],
    "CYMATIC_CHLADNI_MANDALA": [
        {
            "id": "brass_pan_01", "source": "polyhaven", "title": "聲學共振金屬音缽", "category": "dishes",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.15, "curvature_boost": 2.0,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
        {
            "id": "stone_01", "source": "polyhaven", "title": "克拉尼圖案基底石台", "category": "rocks",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.15, "curvature_boost": 1.7,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "SACRED_CATHEDRAL_NAVE": [
        {
            "id": "large_castle_door", "source": "polyhaven", "title": "哥德聖殿厚重門柱", "category": "structures",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.35, "curvature_boost": 2.1,
            "instance_cluster": {"count": 3, "layout": "axial_colonnade"},
        },
        {
            "id": "SACRED_CATHEDRAL_NAVE", "source": "procedural", "title": "哥德八束柱與尖肋拱頂中殿", "category": "procedural",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.40, "curvature_boost": 2.0,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
        {
            "id": "Chandelier_01", "source": "polyhaven", "title": "聖殿懸浮青銅吊燈", "category": "lighting",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": False,
            "base_scale_mult": 1.25, "curvature_boost": 2.4,
            "instance_cluster": {"count": 3, "layout": "axial_colonnade"},
        },
    ],
    "SACRED_MANDALA_CATHEDRAL": [
        {
            "id": "brass_vase_01", "source": "polyhaven", "title": "神聖幾何儀式祭器", "category": "vases",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.20, "curvature_boost": 2.2,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
        {
            "id": "SACRED_CATHEDRAL_NAVE", "source": "procedural", "title": "黃金分割曼陀羅拱頂聖殿", "category": "procedural",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.35, "curvature_boost": 2.0,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],
    "ZEN_INK_KARE_SANSUI": [
        {
            "id": "boulder_01", "source": "polyhaven", "title": "枯山水定風立石", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.15, "curvature_boost": 1.7,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "namaqualand_boulder_02", "source": "polyhaven", "title": "禪意三尊石主石", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.20, "curvature_boost": 1.8,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "MINIMALIST_LIGHT_CORRIDOR": [
        {
            "id": "concrete_road_barrier", "source": "polyhaven", "title": "安藤忠雄極簡清水模柱", "category": "structures",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.30, "curvature_boost": 1.9,
            "instance_cluster": {"count": 3, "layout": "axial_colonnade"},
        },
        {
            "id": "concrete_road_barrier_02", "source": "polyhaven", "title": "粗獷主義幾何光廊護欄", "category": "structures",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.30, "curvature_boost": 1.9,
            "instance_cluster": {"count": 3, "layout": "axial_colonnade"},
        },
        {
            "id": "MINIMALIST_LIGHT_CORRIDOR", "source": "procedural", "title": "光之門扉巨石雙柱長廊", "category": "procedural",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.35, "curvature_boost": 1.8,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],
    "CYBER_SKYLINE_GRID": [
        {
            "id": "CYBER_SKYLINE_GRID", "source": "procedural", "title": "賽博天際線大廈群 A (階梯尖塔)", "category": "procedural",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.45, "curvature_boost": 2.0,
            "instance_cluster": {"count": 3, "layout": "axial_colonnade"},
        },
        {
            "id": "modular_factory_facade", "source": "polyhaven", "title": "巨構工業建築立面", "category": "structures",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.40, "curvature_boost": 2.2,
            "instance_cluster": {"count": 3, "layout": "axial_colonnade"},
        },
        {
            "id": "coastal_cliff_02", "source": "polyhaven", "title": "粗獷巨柱大廈岩層", "category": "rocks",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.35, "curvature_boost": 1.9,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "CHRONOS_CLOCKWORK_ASTROLABE": [
        {
            "id": "CHRONOS_CLOCKWORK_ASTROLABE", "source": "procedural", "title": "渾天三環星盤與棘輪核心", "category": "procedural",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.30, "curvature_boost": 2.2,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
        {
            "id": "alarm_clock_01", "source": "polyhaven", "title": "精密機械鐘錶齒輪鐘體", "category": "props",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.25, "curvature_boost": 2.3,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
        {
            "id": "vintage_spacecraft_instrument", "source": "polyhaven", "title": "天體航行多盤星規儀", "category": "instrument",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.25, "curvature_boost": 2.3,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],
    "BRUTALIST_LABYRINTH": [
        {
            "id": "concrete_road_barrier_02", "source": "polyhaven", "title": "粗獷主義掩體混凝土塊", "category": "structures",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.35, "curvature_boost": 1.9,
            "instance_cluster": {"count": 3, "layout": "axial_colonnade"},
        },
        {
            "id": "large_castle_door", "source": "polyhaven", "title": "幾何迷宮巨大岩石閘門", "category": "structures",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.35, "curvature_boost": 2.1,
            "instance_cluster": {"count": 3, "layout": "axial_colonnade"},
        },
    ],
    "MIRROR_LAKE_HORIZON": [
        {
            "id": "boulder_01", "source": "polyhaven", "title": "鏡面湖心沉睡巨石", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.15, "curvature_boost": 1.7,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
        {
            "id": "sand_rocks_small_01", "source": "polyhaven", "title": "湖畔倒影平緩石灘", "category": "rocks",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.20, "curvature_boost": 1.7,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "SOLITARY_HERO": [
        {
            "id": "SOLITARY_HERO", "source": "procedural", "title": "孤寂英雄守望四棱方尖碑", "category": "procedural",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.30, "curvature_boost": 2.0,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
        {
            "id": "boulder_01", "source": "polyhaven", "title": "孤寂英雄守望方尖岩", "category": "rocks",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.20, "curvature_boost": 1.8,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
        {
            "id": "cannon_01", "source": "polyhaven", "title": "遠古要塞殘存青銅砲體", "category": "props",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.15, "curvature_boost": 2.2,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],
    "GALLERY_PLINTHS": [
        {
            "id": "brass_vase_01", "source": "polyhaven", "title": "滅絕色彩展台古典銅瓶", "category": "vases",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.20, "curvature_boost": 2.2,
            "instance_cluster": {"count": 3, "layout": "axial_colonnade"},
        },
        {
            "id": "UNIVERSAL_SACRED_MONOLITH", "source": "procedural", "title": "神聖星狀八面體核心展品", "category": "procedural",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.25, "curvature_boost": 2.0,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],
    "INFINITE_ARCHIVE": [
        {
            "id": "SACRED_CATHEDRAL_NAVE", "source": "procedural", "title": "阿卡西記錄無限拱廊柱列", "category": "procedural",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.40, "curvature_boost": 2.0,
            "instance_cluster": {"count": 3, "layout": "axial_colonnade"},
        },
        {
            "id": "vintage_spacecraft_instrument", "source": "polyhaven", "title": "阿卡西星圖全息觀測儀", "category": "instrument",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": False,
            "base_scale_mult": 1.25, "curvature_boost": 2.2,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],
    "ORBITAL_STATION": [
        {
            "id": "CHRONOS_CLOCKWORK_ASTROLABE", "source": "procedural", "title": "深空離心重力環形太空站", "category": "procedural",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": False,
            "base_scale_mult": 1.40, "curvature_boost": 2.2,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
        {
            "id": "vintage_spacecraft_instrument", "source": "polyhaven", "title": "軌道艙精密導航陀螺儀", "category": "instrument",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": False,
            "base_scale_mult": 1.25, "curvature_boost": 2.3,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],
    "LIMINAL_POOL": [
        {
            "id": "MINIMALIST_LIGHT_CORRIDOR", "source": "procedural", "title": "閾限池室純白瓷磚拱廊", "category": "procedural",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.35, "curvature_boost": 1.8,
            "instance_cluster": {"count": 3, "layout": "axial_colonnade"},
        },
        {
            "id": "concrete_road_barrier", "source": "polyhaven", "title": "池室靜水隔斷柱列", "category": "structures",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.25, "curvature_boost": 1.8,
            "instance_cluster": {"count": 3, "layout": "axial_colonnade"},
        },
    ],

    # 🌌 Tier-C：宇宙星系、高能天體與微觀量子系
    # (預設在 Ambient 純流體場中不載入寫實小石塊；若強制載入或測試時，提供神聖幾何與高維晶格候選)
    "COSMIC_NEBULA": [
        {
            "id": "UNIVERSAL_SACRED_MONOLITH", "source": "procedural", "title": "星雲引力拉格朗日神聖八面體", "category": "procedural",
            "affinity_tier": "Tier-C", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.20, "curvature_boost": 2.0,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
        {
            "id": "CHRONOS_CLOCKWORK_ASTROLABE", "source": "procedural", "title": "星系軌道共振天球環", "category": "procedural",
            "affinity_tier": "Tier-C", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.30, "curvature_boost": 2.1,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],
    "BLACK_HOLE_ACCRETION": [
        {
            "id": "CHRONOS_CLOCKWORK_ASTROLABE", "source": "procedural", "title": "史瓦西視界光子球赤道環", "category": "procedural",
            "affinity_tier": "Tier-C", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.35, "curvature_boost": 2.2,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
        {
            "id": "UNIVERSAL_SACRED_MONOLITH", "source": "procedural", "title": "引力透鏡奇點高維多面體", "category": "procedural",
            "affinity_tier": "Tier-C", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.20, "curvature_boost": 2.0,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],
    "PRIMORDIAL_VOID": [
        {
            "id": "UNIVERSAL_SACRED_MONOLITH", "source": "procedural", "title": "原初虛空星狀八面體核心", "category": "procedural",
            "affinity_tier": "Tier-C", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.15, "curvature_boost": 2.0,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],
    "QUANTUM_FOAM_SINGULARITY": [
        {
            "id": "UNIVERSAL_SACRED_MONOLITH", "source": "procedural", "title": "卡拉比-丘量子晶格奇點", "category": "procedural",
            "affinity_tier": "Tier-C", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.20, "curvature_boost": 2.2,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],

    # ✨ 2026 議會新增六大旗艦世界母體 (P0 Expansion：TPMS 極小曲面 / Smithsonian / NASA 3D / Connectome)
    "GYROID_BIOMORPHIC_LATTICE": [
        {
            "id": "tpms_gyroid_lattice", "source": "procedural_tpms", "title": "Alan Schoen 螺旋極小曲面晶格", "category": "math_art",
            "affinity_tier": "Tier-A", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.30, "curvature_boost": 2.4,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
        {
            "id": "tpms_schwarz_p", "source": "procedural_tpms", "title": "Schwarz-P 連續多孔光海綿", "category": "math_art",
            "affinity_tier": "Tier-A", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.30, "curvature_boost": 2.3,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],
    "ELIASSON_MONOFREQUENCY_HAZE": [
        {
            "id": "UNIVERSAL_SACRED_MONOLITH", "source": "procedural", "title": "單色頻譜光學霧室核心", "category": "light_art",
            "affinity_tier": "Tier-C", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.15, "curvature_boost": 1.8,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],
    "SMITHSONIAN_RELIC_SANCTUARY": [
        {
            "id": "smithsonian_triceratops_skull", "source": "smithsonian", "title": "史密森尼 CC0 遠古三角龍頭骨化石", "category": "museum",
            "glb_url": "https://3d-api.si.edu/content/document/3d_package:d8c626d4-4ebc-11ea-b77f-2e728ce88125/resources/triceratops-horridus-100k.glb",
            "fallback_polyhaven_id": "brass_vase_01",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.25, "curvature_boost": 2.3,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
        {
            "id": "brass_vase_01", "source": "polyhaven", "title": "遠古儀式青銅雙耳聖器", "category": "museum",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": True,
            "base_scale_mult": 1.25, "curvature_boost": 2.2,
            "instance_cluster": {"count": 3, "layout": "axial_colonnade"},
        },
    ],
    "VOYAGER_DEEP_SPACE_PROBE": [
        {
            "id": "nasa_voyager_probe", "source": "nasa_3d", "title": "NASA 航海家一號深空探測器", "category": "aerospace",
            "glb_url": "https://raw.githubusercontent.com/nasa/NASA-3D-Resources/master/3D%20Models/Voyager%20(1)/Voyager.glb",
            "fallback_polyhaven_id": "vintage_spacecraft_instrument",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": False,
            "base_scale_mult": 1.30, "curvature_boost": 2.4,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
        {
            "id": "vintage_spacecraft_instrument", "source": "polyhaven", "title": "深空慣性導航黃金星規儀", "category": "aerospace",
            "affinity_tier": "Tier-A", "render_mode": "surfel_hybrid", "ground_snap": False,
            "base_scale_mult": 1.25, "curvature_boost": 2.3,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],
    "CONNECTOME_SYNAPTIC_FOREST": [
        {
            "id": "connectome_synapse_tree", "source": "procedural_tpms", "title": "神經連接組三維突觸樹突林", "category": "biology",
            "affinity_tier": "Tier-B", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.35, "curvature_boost": 2.4,
            "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
        },
    ],
    "ANADOL_LATENT_DATA_MONOLITH": [
        {
            "id": "modular_factory_facade", "source": "polyhaven", "title": "Refik Anadol 液態記憶建築巨碑", "category": "data_art",
            "affinity_tier": "Tier-A", "render_mode": "translucent_cloud", "ground_snap": True,
            "base_scale_mult": 1.40, "curvature_boost": 2.2,
            "instance_cluster": {"count": 3, "layout": "axial_colonnade"},
        },
        {
            "id": "tpms_gyroid_lattice", "source": "procedural_tpms", "title": "潛空間高維流動數據拓撲", "category": "data_art",
            "affinity_tier": "Tier-A", "render_mode": "translucent_cloud", "ground_snap": False,
            "base_scale_mult": 1.30, "curvature_boost": 2.2,
            "instance_cluster": {"count": 1, "layout": "hero_single"},
        },
    ],
}


class Open3DAssetIngester:
    """
    開源 3D 模型檢索、下載、多變種管理、曲率重要性加權取樣與表面點雲烘焙管線
    """

    POLYHAVEN_API_BASE = "https://api.polyhaven.com"
    _BG_DOWNLOAD_LOCKS: Dict[str, threading.Lock] = {}

    def __init__(self, raw_dir: Path = RAW_MODELS_DIR, baked_dir: Path = BAKED_NPZ_DIR):
        self.raw_dir = raw_dir
        self.baked_dir = baked_dir
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.baked_dir.mkdir(parents=True, exist_ok=True)
        self.catalog = self._load_catalog()

    def _load_catalog(self) -> Dict[str, Any]:
        if CATALOG_PATH.exists():
            try:
                with open(CATALOG_PATH, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def _save_catalog(self):
        try:
            with open(CATALOG_PATH, "w", encoding="utf-8") as f:
                json.dump(self.catalog, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[INGESTER WARNING] 保存資產目錄清單失敗: {e}")

    @staticmethod
    def get_candidate_profile(world_matrix: str, occurrence_index: int = 0) -> Dict[str, Any]:
        """取得指定世界母體在第 occurrence_index 次出現時的結構化 3D 資產配置 Profile"""
        candidates = WORLD_MATRIX_TO_3D_ASSET_MAP.get(world_matrix, [])
        if not candidates:
            tier = get_matrix_affinity_tier(world_matrix)
            if tier == "Tier-C":
                candidates = [
                    {
                        "id": "UNIVERSAL_SACRED_MONOLITH", "source": "procedural",
                        "title": "高維神聖幾何流形", "affinity_tier": "Tier-C",
                        "render_mode": "translucent_cloud", "ground_snap": False,
                        "base_scale_mult": 1.2, "curvature_boost": 2.0,
                        "instance_cluster": {"count": 1, "layout": "hero_single"},
                    }
                ]
            else:
                candidates = [
                    {
                        "id": "mountainside", "source": "polyhaven", "title": "遠古山脈露頭",
                        "affinity_tier": tier, "render_mode": "translucent_cloud",
                        "ground_snap": True, "base_scale_mult": 1.3, "curvature_boost": 1.8,
                        "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
                    },
                    {
                        "id": "rock_07", "source": "polyhaven", "title": "多稜角結晶岩",
                        "affinity_tier": tier, "render_mode": "translucent_cloud",
                        "ground_snap": True, "base_scale_mult": 1.25, "curvature_boost": 2.0,
                        "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
                    },
                    {
                        "id": "coastal_cliff_04", "source": "polyhaven", "title": "海岸峭壁巨岩",
                        "affinity_tier": tier, "render_mode": "translucent_cloud",
                        "ground_snap": True, "base_scale_mult": 1.35, "curvature_boost": 1.8,
                        "instance_cluster": {"count": 3, "layout": "golden_spiral_depth"},
                    },
                ]
        chosen = dict(candidates[occurrence_index % len(candidates)])
        chosen["variant_slot"] = occurrence_index % len(candidates)
        chosen.setdefault("affinity_tier", get_matrix_affinity_tier(world_matrix))
        chosen.setdefault("render_mode", "surfel_hybrid" if chosen["affinity_tier"] == "Tier-A" else "translucent_cloud")
        chosen.setdefault("ground_snap", chosen["affinity_tier"] != "Tier-C")
        chosen.setdefault("base_scale_mult", 1.25)
        chosen.setdefault("curvature_boost", 1.8)
        chosen.setdefault("instance_cluster", {"count": 1, "layout": "hero_single"})
        return chosen

    def _is_polyhaven_model(self, asset_id: str) -> bool:
        try:
            req = urllib.request.Request(
                f"{self.POLYHAVEN_API_BASE}/info/{asset_id}",
                headers={"User-Agent": "4K-MV-Visual-Editor/2.0"}
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return int(data.get("type", -1)) == 2
        except Exception:
            return False

    def fetch_polyhaven_model(self, asset_id: str, resolution: str = "1k") -> Optional[Path]:
        """從 Poly Haven 下載指定 3D 模型 (glTF 格式)，若本地已快取則 0 毫秒直接回傳"""
        dest_folder = self.raw_dir / asset_id
        gltf_file = dest_folder / f"{asset_id}_{resolution}.gltf"
        if gltf_file.exists():
            return gltf_file
        # 檢查是否有其他解析度已存在本地
        existing_gltfs = list(dest_folder.glob("*.gltf")) if dest_folder.exists() else []
        if existing_gltfs:
            return existing_gltfs[0]

        if not self._is_polyhaven_model(asset_id):
            print(f"[INGESTER ERROR] {asset_id} 不是 Poly Haven 的 3D 模型 (type != 2) 或網路離線，跳過。")
            return None

        dest_folder.mkdir(parents=True, exist_ok=True)
        api_url = f"{self.POLYHAVEN_API_BASE}/files/{asset_id}"
        req = urllib.request.Request(api_url, headers={"User-Agent": "4K-MV-Visual-Editor/2.0"})

        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            print(f"[INGESTER WARNING] 無法查詢 Poly Haven 資產 {asset_id}: {e}")
            return None

        gltf_info = data.get("gltf", {}).get(resolution, {})
        gltf_data = gltf_info.get("gltf", {})
        gltf_url = gltf_data.get("url")

        if not gltf_url:
            for res_cand in ["2k", "1k", "raw"]:
                gltf_info = data.get("gltf", {}).get(res_cand, {})
                gltf_data = gltf_info.get("gltf", {})
                gltf_url = gltf_data.get("url")
                if gltf_url:
                    break

        if not gltf_url:
            print(f"[INGESTER WARNING] 資產 {asset_id} 未找到合適的 glTF 下載鏈接")
            return None

        try:
            print(f"[INGESTER] ⬇️ 聯網下載開源 3D 模型: {asset_id} -> {gltf_file.name}")
            urllib.request.urlretrieve(gltf_url, str(gltf_file))
        except Exception as e:
            print(f"[INGESTER ERROR] 下載 .gltf 失敗: {e}")
            return None

        includes = gltf_data.get("include", {})
        for inc_name, inc_meta in includes.items():
            if inc_name.endswith(".bin"):
                bin_target = dest_folder / inc_name
                bin_url = inc_meta.get("url")
                if bin_url and not bin_target.exists():
                    try:
                        print(f"[INGESTER] ⬇️ 下載 3D 幾何頂點數據: {inc_name}")
                        urllib.request.urlretrieve(bin_url, str(bin_target))
                    except Exception as e:
                        print(f"[INGESTER WARNING] 下載 .bin 失敗: {e}")

        self.catalog[asset_id] = {
            "source": "polyhaven",
            "local_path": str(gltf_file),
            "downloaded_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "resolution": resolution,
        }
        self._save_catalog()
        return gltf_file

    def resolve_and_fetch_world_matrix_asset(
        self,
        world_matrix: str,
        index: int = 0
    ) -> Optional[Path]:
        """
        供 `blender_geometric_alchemist.py` 調用的標準介面：
        解析該世界母體對應之開源 3D 模型並回傳本地 `.gltf` 原始網格路徑。
        """
        profile = self.get_candidate_profile(world_matrix, occurrence_index=index)
        if profile.get("source") == "procedural":
            return None
        asset_id = profile["id"]
        return self.fetch_polyhaven_model(asset_id)

    def fetch_glb_from_url(self, asset_id: str, url: str, source_name: str = "open_cc0") -> Optional[Path]:
        """從 Smithsonian Open Access 3D / NASA 3D Resources / 任意 CC0 URL 下載 .glb 並快取至 raw_dir"""
        dest_folder = self.raw_dir / asset_id
        glb_file = dest_folder / f"{asset_id}.glb"
        if glb_file.exists() and glb_file.stat().st_size > 1024:
            return glb_file
        if not url:
            return None
        dest_folder.mkdir(parents=True, exist_ok=True)
        try:
            print(f"[INGESTER] ⬇️ 聯網下載 {source_name} CC0 3D 模型: {asset_id} -> {glb_file.name}")
            req = urllib.request.Request(url, headers={"User-Agent": "4K-MV-Visual-Editor/2.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = resp.read()
            if len(data) < 128:
                return None
            glb_file.write_bytes(data)
            self.catalog[asset_id] = {
                "source": source_name,
                "local_path": str(glb_file),
                "downloaded_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "url": url,
            }
            self._save_catalog()
            return glb_file
        except Exception as e:
            print(f"[INGESTER WARNING] 下載 {source_name} 模型 {asset_id} 失敗 ({e})，將平滑降級。")
            return None

    def _bake_procedural_tpms_to_npz(
        self,
        asset_id: str,
        out_path: Path,
        n_points: int = 65536
    ) -> Optional[Path]:
        """
        純 NumPy 數學極小曲面與神經突觸流形點雲生成器：
        - `tpms_gyroid_lattice`: Alan Schoen Gyroid 螺旋極小曲面
        - `tpms_schwarz_p`: Schwarz-P 連續多孔光海綿
        - `connectome_synapse_tree`: 神經連接組樹突分形網路
        """
        try:
            rng = np.random.RandomState(42)
            if asset_id in ("tpms_gyroid_lattice", "tpms_schwarz_p"):
                # 透過高解析度網格篩選零等值面附近的體素並投影至梯度法線，構建極致精確的 TPMS 極小曲面
                res = 72
                lin = np.linspace(-math.pi * 1.45, math.pi * 1.45, res, dtype=np.float32)
                xx, yy, zz = np.meshgrid(lin, lin, lin, indexing="ij")
                if asset_id == "tpms_gyroid_lattice":
                    field = np.sin(xx) * np.cos(yy) + np.sin(yy) * np.cos(zz) + np.sin(zz) * np.cos(xx)
                    gx = np.cos(xx) * np.cos(yy) - np.sin(zz) * np.sin(xx)
                    gy = -np.sin(xx) * np.sin(yy) + np.cos(yy) * np.cos(zz)
                    gz = -np.sin(yy) * np.sin(zz) + np.cos(zz) * np.cos(xx)
                else:
                    field = np.cos(xx) + np.cos(yy) + np.cos(zz)
                    gx = -np.sin(xx)
                    gy = -np.sin(yy)
                    gz = -np.sin(zz)

                mask = np.abs(field) < 0.22
                px, py, pz = xx[mask], yy[mask], zz[mask]
                nx, ny, nz = gx[mask], gy[mask], gz[mask]
                f_val = field[mask]
                g_norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-5
                # Newton-Raphson 一步投影精準收斂至等值面 f(x,y,z) = 0
                px = px - f_val * nx / (g_norm * g_norm)
                py = py - f_val * ny / (g_norm * g_norm)
                pz = pz - f_val * nz / (g_norm * g_norm)

                pts_all = np.column_stack([px, py, pz]).astype(np.float32) / (math.pi * 3.0)
                norms_all = np.column_stack([nx / g_norm, ny / g_norm, nz / g_norm]).astype(np.float32)
                idx = rng.choice(len(pts_all), size=n_points, replace=(len(pts_all) < n_points))
                pts = pts_all[idx] + rng.normal(0.0, 0.002, (n_points, 3)).astype(np.float32)
                normals = norms_all[idx]
                curv = np.clip(np.abs(np.sin(pts[:, 0] * 12.0) * np.cos(pts[:, 1] * 12.0)) * 0.85, 0.1, 1.0).astype(np.float32)
            else:
                # connectome_synapse_tree：32 條輻射樹突主幹 + 突觸末梢簇
                n_branches = 48
                pts_b = []
                norms_b = []
                pts_per_b = max(256, (n_points + n_branches - 1) // n_branches)
                for b_i in range(n_branches):
                    theta = rng.uniform(0, 2.0 * math.pi)
                    phi = math.acos(rng.uniform(-0.85, 0.85))
                    dir_v = np.array([math.sin(phi) * math.cos(theta), math.cos(phi), math.sin(phi) * math.sin(theta)], dtype=np.float32)
                    t_s = np.linspace(0.02, 0.46, pts_per_b, dtype=np.float32)
                    wobble = np.column_stack([
                        np.sin(t_s * 16.0 + b_i) * 0.045,
                        np.cos(t_s * 14.0 - b_i * 0.7) * 0.045,
                        np.sin(t_s * 18.0 + b_i * 1.3) * 0.045,
                    ]).astype(np.float32)
                    rad_t = (0.028 * (1.0 - t_s * 1.6) + 0.004)[:, None]
                    ang_t = rng.uniform(0, 2.0 * math.pi, pts_per_b)
                    perp = np.column_stack([np.cos(ang_t), np.sin(ang_t), np.sin(ang_t + 1.0)]).astype(np.float32)
                    perp /= np.maximum(1e-5, np.linalg.norm(perp, axis=1, keepdims=True))
                    b_pts = t_s[:, None] * dir_v[None, :] + wobble + perp * rad_t
                    pts_b.append(b_pts)
                    norms_b.append(perp)
                pts = np.vstack(pts_b)[:n_points].astype(np.float32)
                normals = np.vstack(norms_b)[:n_points].astype(np.float32)
                curv = np.clip(np.linalg.norm(pts, axis=1) * 1.8, 0.1, 1.0).astype(np.float32)

            y_min, y_max = float(np.min(pts[:, 1])), float(np.max(pts[:, 1]))
            geodesic_u = np.clip((pts[:, 1] - y_min) / max(1e-5, y_max - y_min), 0.0, 1.0).astype(np.float32)
            azimuth = np.arctan2(pts[:, 2], pts[:, 0]) / (2.0 * math.pi) + 0.5
            sort_idx = np.argsort(np.floor(geodesic_u * 32.0) + azimuth * 0.95)
            pts = pts[sort_idx]
            normals = normals[sort_idx]
            curv = curv[sort_idx]
            geodesic_u = geodesic_u[sort_idx]
            ao = np.clip(1.0 - curv * 0.45, 0.35, 1.0).astype(np.float32)

            out_path.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(
                out_path,
                points=pts,
                normals=normals,
                curvature=curv,
                geodesic_u=geodesic_u,
                ao=ao,
                bounds=np.array([np.min(pts, axis=0), np.max(pts, axis=0)], dtype=np.float32),
                engine_type="Pure_NumPy_TPMS_Manifold",
                point_count=len(pts),
                asset_id=asset_id,
            )
            print(f"[BAKE SUCCESS] ✨ 程序化數學流形 {asset_id} -> {out_path.name} ({len(pts)} 點)")
            return out_path
        except Exception as e:
            print(f"[INGESTER WARNING] 程序化流形烘焙異常 {asset_id}: {e}")
            return None

    @staticmethod
    def _parse_gltf_pure_numpy(gltf_path: Path) -> Optional[Tuple[np.ndarray, np.ndarray, np.ndarray]]:
        """
        零外部依賴純 NumPy glTF 2.0 + .bin / .glb 幾何解析器：
        即使系統未安裝 trimesh，也能 100% 直接從 Poly Haven / NASA / Smithsonian 的 .gltf/.glb 檔案萃取
        頂點座標 (V, 3)、三角面索引 (F, 3) 與頂點法線 (V, 3)！
        """
        try:
            if gltf_path.suffix.lower() == ".glb":
                import struct
                glb_bytes = gltf_path.read_bytes()
                if len(glb_bytes) < 20 or glb_bytes[:4] != b"glTF":
                    return None
                offset = 12
                gltf = None
                raw_bytes = b""
                while offset + 8 <= len(glb_bytes):
                    chunk_len, chunk_type = struct.unpack_from("<II", glb_bytes, offset)
                    offset += 8
                    chunk_data = glb_bytes[offset:offset + chunk_len]
                    offset += chunk_len
                    if chunk_type == 0x4E4F534A:  # JSON
                        gltf = json.loads(chunk_data.decode("utf-8"))
                    elif chunk_type == 0x004E4942:  # BIN
                        raw_bytes = chunk_data
                if gltf is None or not raw_bytes:
                    return None
            else:
                with open(gltf_path, "r", encoding="utf-8") as f:
                    gltf = json.load(f)

                buffers = gltf.get("buffers", [])
                if not buffers:
                    return None
                bin_uri = buffers[0].get("uri", "")
                bin_path = gltf_path.parent / bin_uri
                if not bin_path.exists():
                    cand_bins = list(gltf_path.parent.glob("*.bin"))
                    if not cand_bins:
                        return None
                    bin_path = cand_bins[0]
                raw_bytes = bin_path.read_bytes()
            accessors = gltf.get("accessors", [])
            buffer_views = gltf.get("bufferViews", [])

            comp_dtype_map = {
                5120: np.int8,
                5121: np.uint8,
                5122: np.int16,
                5123: np.uint16,
                5125: np.uint32,
                5126: np.float32,
            }
            type_cnt_map = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

            def _read_accessor(acc_idx: int) -> np.ndarray:
                acc = accessors[acc_idx]
                bv = buffer_views[acc["bufferView"]]
                dt = np.dtype(comp_dtype_map[acc["componentType"]])
                cnt = int(acc["count"])
                num_comp = type_cnt_map[acc["type"]]
                byte_offset = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
                byte_stride = int(bv.get("byteStride", 0))
                item_bytes = dt.itemsize * num_comp
                if byte_stride and byte_stride != item_bytes:
                    arr = np.ndarray(
                        shape=(cnt, num_comp),
                        dtype=dt,
                        buffer=raw_bytes,
                        offset=byte_offset,
                        strides=(byte_stride, dt.itemsize),
                    ).copy()
                else:
                    arr = np.frombuffer(
                        raw_bytes, dtype=dt, count=cnt * num_comp, offset=byte_offset
                    ).copy()
                    if num_comp > 1:
                        arr = arr.reshape(cnt, num_comp)
                return arr

            all_verts = []
            all_norms = []
            all_faces = []
            v_offset = 0

            for mesh_def in gltf.get("meshes", []):
                for prim in mesh_def.get("primitives", []):
                    attrs = prim.get("attributes", {})
                    if "POSITION" not in attrs:
                        continue
                    v_pos = _read_accessor(attrs["POSITION"]).astype(np.float32)
                    if "NORMAL" in attrs:
                        v_nrm = _read_accessor(attrs["NORMAL"]).astype(np.float32)
                    else:
                        v_nrm = np.zeros_like(v_pos)
                        v_nrm[:, 1] = 1.0

                    if "indices" in prim:
                        idx_arr = _read_accessor(prim["indices"]).astype(np.int64).ravel()
                        f_arr = idx_arr.reshape(-1, 3) + v_offset
                    else:
                        f_arr = np.arange(len(v_pos), dtype=np.int64).reshape(-1, 3) + v_offset

                    all_verts.append(v_pos)
                    all_norms.append(v_nrm)
                    all_faces.append(f_arr)
                    v_offset += len(v_pos)

            if not all_verts or not all_faces:
                return None

            return np.vstack(all_verts), np.vstack(all_faces), np.vstack(all_norms)
        except Exception as e:
            print(f"[INGESTER WARNING] 純 NumPy glTF 解析異常 ({gltf_path.name}): {e}")
            return None

    def bake_gltf_to_npz(
        self,
        gltf_path: Path,
        out_path: Path,
        n_points: int = 65536,
        curvature_boost: float = 1.8
    ) -> Optional[Path]:
        """
        將 glTF 3D 幾何表面執行「曲率重要性加權取樣 (Curvature-Weighted Importance Sampling)」
        為 65,536 Surfel 點雲（支援 trimesh 或零依賴純 NumPy glTF 解析器雙引擎），並預算：
        - `normals`: 單位表面法向量 (N, 3)
        - `curvature`: 局部表面曲率 κ ∈ [0, 1] (N,)
        - `geodesic_u`: 自底部根基 (0.0) 至頂部尖峰 (1.0) 的歸一化高度場，供四幕辯證局部風化與生長使用 (N,)
        - `ao`: 基於法向朝向與內凹曲率合成的微結構環境光遮蔽 (N,)
        """
        try:
            if trimesh is not None:
                mesh = trimesh.load(str(gltf_path), force="mesh")
                if isinstance(mesh, trimesh.Scene):
                    mesh = mesh.dump(concatenate=True)
                vertices = np.asarray(mesh.vertices, dtype=np.float32)
                faces = np.asarray(mesh.faces, dtype=np.int64)
                v_norms = np.asarray(mesh.vertex_normals, dtype=np.float32)
            else:
                parsed = self._parse_gltf_pure_numpy(gltf_path)
                if parsed is None:
                    print(f"[INGESTER ERROR] 無法解析 {gltf_path.name}。")
                    return None
                vertices, faces, v_norms = parsed

            # 中心歸零並縮放至 [-0.48, 0.48] 規範立方體內
            centroid = (np.min(vertices, axis=0) + np.max(vertices, axis=0)) * 0.5
            vertices = vertices - centroid[None, :]
            max_extent = float(np.max(np.abs(vertices)))
            if max_extent > 0:
                vertices = (vertices / max_extent) * 0.48

            # 計算三角面法線與面積
            v0 = vertices[faces[:, 0]]
            v1 = vertices[faces[:, 1]]
            v2 = vertices[faces[:, 2]]
            cross_vec = np.cross(v1 - v0, v2 - v0)
            cross_len = np.linalg.norm(cross_vec, axis=1, keepdims=True)
            face_areas = np.maximum(1e-8, (cross_len[:, 0] * 0.5).astype(np.float64))
            fn = (cross_vec / np.maximum(1e-6, cross_len)).astype(np.float32)

            # 計算各三角面面積與頂點法線夾角曲率，實施曲率重要性加權抽樣
            try:
                v0_n = v_norms[faces[:, 0]]
                v1_n = v_norms[faces[:, 1]]
                v2_n = v_norms[faces[:, 2]]
                avg_vn = (v0_n + v1_n + v2_n) / 3.0
                avg_vn /= np.maximum(1e-6, np.linalg.norm(avg_vn, axis=1, keepdims=True))
                face_curv_est = np.clip(1.0 - np.abs(np.sum(fn * avg_vn, axis=1)), 0.0, 1.0)
                face_weights = face_areas * (1.0 + float(curvature_boost) * (face_curv_est * 3.5))
            except Exception:
                face_curv_est = np.zeros(len(face_areas), dtype=np.float32)
                face_weights = face_areas

            face_probs = face_weights / np.sum(face_weights)
            rng = np.random.RandomState(42)
            chosen_faces = rng.choice(len(face_areas), size=n_points, p=face_probs)

            # 重心座標均勻抽樣
            f_v = faces[chosen_faces]
            p0 = vertices[f_v[:, 0]]
            p1 = vertices[f_v[:, 1]]
            p2 = vertices[f_v[:, 2]]
            r1 = np.sqrt(rng.uniform(0.0, 1.0, size=(n_points, 1)).astype(np.float32))
            r2 = rng.uniform(0.0, 1.0, size=(n_points, 1)).astype(np.float32)
            pts = ((1.0 - r1) * p0 + r1 * (1.0 - r2) * p1 + r1 * r2 * p2).astype(np.float32)

            normals = fn[chosen_faces].astype(np.float32)
            norms_len = np.linalg.norm(normals, axis=1, keepdims=True)
            normals /= np.maximum(1e-6, norms_len)

            # 依表面法向方差或頂點法線發散度計算局部曲率 (Local Surface Curvature)
            try:
                from scipy.spatial import cKDTree
                k_nn = min(12, len(pts))
                if k_nn >= 3:
                    _, nn_idx = cKDTree(pts).query(pts, k=k_nn)
                    normal_diff = normals[:, None, :] - normals[nn_idx]
                    curv = np.clip(np.linalg.norm(normal_diff, axis=-1).mean(axis=1) * 2.5, 0.0, 1.0).astype(np.float32)
                else:
                    curv = np.clip(face_curv_est[chosen_faces] * 2.2, 0.0, 1.0).astype(np.float32)
            except Exception:
                curv = np.clip(face_curv_est[chosen_faces] * 2.2, 0.0, 1.0).astype(np.float32)

            # 計算歸一化測地線高度場 geodesic_u ∈ [0, 1] (沿主軸自底向上排序，並確保點雲按高度平滑排列以支援跨模型同胚插值)
            y_min, y_max = float(np.min(pts[:, 1])), float(np.max(pts[:, 1]))
            geodesic_u = np.clip((pts[:, 1] - y_min) / max(1e-5, y_max - y_min), 0.0, 1.0).astype(np.float32)

            # 按 geodesic_u + 方位角排序點雲，使不同 3D 模型在執行點對點同胚流形變形 (Morphing) 時具有空間拓撲一致性
            azimuth = np.arctan2(pts[:, 2], pts[:, 0]) / (2.0 * math.pi) + 0.5
            topo_sort_key = np.floor(geodesic_u * 32.0) + azimuth * 0.95
            sort_idx = np.argsort(topo_sort_key)
            pts = pts[sort_idx]
            normals = normals[sort_idx]
            curv = curv[sort_idx]
            geodesic_u = geodesic_u[sort_idx]

            # 計算微結構環境遮蔽 AO ∈ [0.25, 1.0]
            hemi_sky = np.clip(normals[:, 1] * 0.5 + 0.5, 0.15, 1.0)
            ao = np.clip((1.0 - curv * 0.55) * (0.55 + 0.45 * hemi_sky), 0.25, 1.0).astype(np.float32)

            out_path.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(
                out_path,
                points=pts,
                normals=normals,
                curvature=curv,
                geodesic_u=geodesic_u,
                ao=ao,
                bounds=np.array([np.min(pts, axis=0), np.max(pts, axis=0)], dtype=np.float32),
                engine_type="Trimesh_PolyHaven_CC0_CurvatureWeighted",
                point_count=n_points,
                asset_id=gltf_path.parent.name
            )
            print(f"[BAKE SUCCESS] ✨ {gltf_path.name} -> {out_path.name} ({n_points} 點, 曲率加權+高度場+AO)")
            return out_path
        except Exception as e:
            print(f"[INGESTER ERROR] 烘焙 {gltf_path} 失敗: {e}")
            return None

    def get_unique_baked_asset_for_matrix(
        self,
        world_matrix: str,
        occurrence_index: int = 0,
        force_redownload: bool = False,
        allow_network: bool = True
    ) -> Optional[Path]:
        """
        核心介面：每當同一世界母體再次出現時，必定調度不同的 3D 模型並返回對應烘焙 .npz
        - occurrence_index: 該母體在當前專輯/會話中的出現序號 (0, 1, 2, 3...)
        - allow_network: 若為 False (例如在 30FPS 實時渲染迴圈中)，僅查找本地已烘焙快取，若無則排入背景執行緒預取並立即回傳本地可用替代品，確保 0ms 阻塞。
        """
        profile = self.get_candidate_profile(world_matrix, occurrence_index=occurrence_index)
        asset_id = profile["id"]
        source = profile.get("source", "polyhaven")
        slot = profile.get("variant_slot", 0)
        curv_boost = float(profile.get("curvature_boost", 1.8))

        # 1. 正規化去重檔名 + 向後兼容舊版檔名查找
        canonical_npz = self.baked_dir / f"{world_matrix}_var{slot}_{asset_id}_mesh.npz"
        exact_occ_npz = self.baked_dir / f"{world_matrix}_var{occurrence_index}_{asset_id}_mesh.npz"
        generic_asset_npz = self.baked_dir / f"{asset_id}_mesh.npz"

        if not force_redownload:
            for cand_p in (exact_occ_npz, canonical_npz, generic_asset_npz):
                if cand_p.exists():
                    return cand_p
            # 查找任何已烘焙的同 asset_id 檔案
            existing_same_asset = list(self.baked_dir.glob(f"*_{asset_id}_mesh.npz"))
            if existing_same_asset:
                return existing_same_asset[0]

        # 2. 若是程序化數學極小曲面或神經流形，直接 0 外部依賴烘焙
        if source == "procedural_tpms":
            baked = self._bake_procedural_tpms_to_npz(asset_id, canonical_npz)
            if baked and baked.exists():
                return baked

        # 2B. 若是程序化幾何，檢查是否有程序化烘焙檔案
        if source == "procedural" or asset_id == world_matrix:
            for proc_p in (self.baked_dir / f"{asset_id}_mesh.npz", self.baked_dir / f"{world_matrix}_mesh.npz"):
                if proc_p.exists():
                    return proc_p

        # 3. 檢查本地 raw_dir 是否已經下載過該 glTF/GLB (無需聯網即可快速烘焙)
        local_raw_meshes = (
            list((self.raw_dir / asset_id).glob("*.glb")) + list((self.raw_dir / asset_id).glob("*.gltf"))
            if (self.raw_dir / asset_id).exists() else []
        )
        if local_raw_meshes:
            baked = self.bake_gltf_to_npz(local_raw_meshes[0], canonical_npz, curvature_boost=curv_boost)
            if baked and baked.exists():
                return baked

        # 4. 若不允許在當前執行緒阻塞聯網，啟動背景預取並先回傳本地同母體可用變種
        if not allow_network:
            self.trigger_background_prefetch(world_matrix, occurrence_index)
            return self._find_best_local_fallback(world_matrix, occurrence_index)

        # 5. 聯網從多源免費 CC0 庫下載 (Smithsonian / NASA 3D / Poly Haven)
        print(f"\n[INGESTER] 🌐 世界母體 [{world_matrix}] 第 {occurrence_index + 1} 次出現 (Slot {slot}, 來源={source}) -> 檢索 3D 模型: {profile.get('title')} ({asset_id})")
        mesh_path: Optional[Path] = None
        if source in ("smithsonian", "nasa_3d") and profile.get("glb_url"):
            mesh_path = self.fetch_glb_from_url(asset_id, profile["glb_url"], source_name=source)
            if mesh_path is None and profile.get("fallback_polyhaven_id"):
                mesh_path = self.fetch_polyhaven_model(profile["fallback_polyhaven_id"])
        else:
            mesh_path = self.fetch_polyhaven_model(asset_id)

        if mesh_path and mesh_path.exists():
            baked = self.bake_gltf_to_npz(mesh_path, canonical_npz, curvature_boost=curv_boost)
            if baked and baked.exists():
                return baked

        return self._find_best_local_fallback(world_matrix, occurrence_index)

    def _find_best_local_fallback(self, world_matrix: str, occurrence_index: int = 0) -> Optional[Path]:
        """當網路離線或背景預取尚未完成時，從本地已烘焙快取中挑選最契合的不重複模型"""
        candidates = WORLD_MATRIX_TO_3D_ASSET_MAP.get(world_matrix, [])
        for fallback_idx in range(len(candidates)):
            alt_cand = candidates[(occurrence_index + fallback_idx) % len(candidates)]
            alt_id = alt_cand["id"]
            matches = list(self.baked_dir.glob(f"*_{alt_id}_mesh.npz"))
            if matches:
                return matches[0]
            direct_p = self.baked_dir / f"{alt_id}_mesh.npz"
            if direct_p.exists():
                return direct_p

        matrix_matches = sorted(list(self.baked_dir.glob(f"{world_matrix}*_mesh.npz")))
        if matrix_matches:
            return matrix_matches[occurrence_index % len(matrix_matches)]

        base_p = self.baked_dir / f"{world_matrix}_mesh.npz"
        if base_p.exists():
            return base_p
        return None

    def trigger_background_prefetch(self, world_matrix: str, occurrence_index: int = 0):
        """在背景獨立執行緒中非同步下載並烘焙 3D 資產，絕不卡頓主渲染與 UI 預覽"""
        lock_key = f"{world_matrix}_{occurrence_index}"
        if lock_key not in self._BG_DOWNLOAD_LOCKS:
            self._BG_DOWNLOAD_LOCKS[lock_key] = threading.Lock()

        lock = self._BG_DOWNLOAD_LOCKS[lock_key]
        if not lock.acquire(blocking=False):
            return

        def _worker():
            try:
                self.get_unique_baked_asset_for_matrix(
                    world_matrix, occurrence_index=occurrence_index, allow_network=True
                )
            except Exception as e:
                print(f"[INGESTER BG WARNING] 背景預取 {lock_key} 異常: {e}")
            finally:
                lock.release()

        t = threading.Thread(target=_worker, daemon=True, name=f"3DPrefetch_{lock_key}")
        t.start()

    def prewarm_album_assets(self, allocations: List[Dict[str, Any]], async_mode: bool = False):
        """
        為整張專輯的排他分發結果預先熱身下載與烘焙所有 3D 資產
        """
        def _run_batch():
            for item in allocations:
                wm = item.get("world_matrix", "")
                occ = int(item.get("occurrence_index", 0))
                if wm and get_matrix_affinity_tier(wm) != "Tier-C":
                    self.get_unique_baked_asset_for_matrix(wm, occurrence_index=occ, allow_network=True)

        if async_mode:
            t = threading.Thread(target=_run_batch, daemon=True, name="Album3DPrewarm")
            t.start()
        else:
            _run_batch()


def main():
    print("==================================================================")
    print("🚀 4K MV Open 3D Asset Ingester: 空間親和度分級與動態多模型輪替測試")
    print("==================================================================")
    ingester = Open3DAssetIngester()

    for matrix in ("ALPINE_TOPOGRAPHY", "SACRED_CATHEDRAL_NAVE", "COSMIC_NEBULA"):
        tier = get_matrix_affinity_tier(matrix)
        print(f"\n🌌 母體 [{matrix}] 空間親和度等級: {tier}")
        for occ in range(3):
            prof = ingester.get_candidate_profile(matrix, occurrence_index=occ)
            p = ingester.get_unique_baked_asset_for_matrix(matrix, occurrence_index=occ)
            print(f"   👉 第 {occ+1} 次出現: {prof['title']} ({prof['id']}) | 模式={prof['render_mode']} | 檔案={p.name if p else None}")


if __name__ == "__main__":
    main()
