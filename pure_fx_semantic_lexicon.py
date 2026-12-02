#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pure-FX 語意詞庫 (Semantic Lexicon)
=====================================
將曲目標題解析為結構化視覺意圖 (title → structured intent)：

    "The Shadow of Saturn"
      → 母體候選排名 : PLANETARY_BODY(70) > COSMIC_NEBULA(20) > CRYOGENIC_GLACIER_CAVE(10)
      → 變體         : rings
      → 尺度 / 材質   : planetary / ice
      → 密度 / 靜止度 : medium / 0.8
      → 敘事弧 / 主題 : Stillness / cosmic_solitude

設計原則
- 英文以「單字邊界」比對（不再以子字串比對：'tree' 不會命中 'street'、'ice' 不會命中 'office'）
- 片語（event horizon、blue hour、space station…）優先於單字
- 每個詞條給出「多個加權母體候選」，供防撞閘門在主選被占用時改用語意上次佳的母體
- 支援專輯資料夾內的 album_manifest.json 逐曲手動覆寫
- 完全決定性：相同標題 + 相同 manifest → 相同意圖
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

# ──────────────────────────────────────────────────────────────────────────────
# 1. 軸值域
# ──────────────────────────────────────────────────────────────────────────────
DENSITY_REGIMES = ('void', 'sparse', 'medium', 'dense')
DENSITY_FRACTION = {'void': 0.035, 'sparse': 0.16, 'medium': 0.50, 'dense': 1.0}
SCALE_REGIMES = ('intimate', 'architectural', 'landscape', 'planetary', 'cosmic')
MATERIALS = ('light', 'crystal', 'ice', 'water', 'organic', 'dust', 'metal', 'glyph', 'stone', 'concrete')
COMPOSITIONS = ('immersive', 'hero_center', 'horizon_line', 'symmetric_corridor', 'overhead')
NARRATIVE_ARCS = ('Stillness', 'Emergence', 'Dissolution', 'Descent', 'Reveal', 'Breathing', 'Approach')

# 色系：(色相中心°, 色相跨度°, 彩度倍率, 亮度偏移)；'free' 表示不限制
PALETTE_FAMILIES: Dict[str, Tuple[float, float, float, float]] = {
    'free': (0.0, 360.0, 1.0, 0.0),
    'blue_hour': (228.0, 36.0, 0.95, -0.03),
    'glacial': (195.0, 40.0, 0.72, 0.04),
    'stone_mono': (38.0, 50.0, 0.28, 0.0),
    'concrete_mono': (215.0, 70.0, 0.14, 0.0),
    'ember': (18.0, 30.0, 1.10, -0.02),
    'void_black': (250.0, 140.0, 0.55, -0.08),
    'verdant': (128.0, 50.0, 0.90, 0.0),
    'dawn_gold': (52.0, 40.0, 0.95, 0.03),
    'abyssal': (205.0, 34.0, 0.95, -0.05),
    'violet_cosmic': (282.0, 50.0, 0.95, -0.02),
    'aurora_teal': (165.0, 45.0, 1.0, 0.0),
    'extinct': (0.0, 360.0, 1.25, 0.02),  # 罕見色相：在解碼時刻意避開常見的青 / 藍 / 洋紅
    'sand_ochre': (40.0, 28.0, 0.70, 0.04),
}

# L1 作者世界觀（Collection 新增 5 套）
AUTEUR_THEMES: Dict[str, Dict[str, Any]] = {
    'liminality': {
        'id': 'liminality_absence',
        'title': '閾限與缺席 (Liminality & Absence)',
        'motif': '空無一人的建築',
        'motifs': ['空無一人的建築', '回聲', '人造光的殘留'],
        'manifesto': '空間在人離開之後才開始說話。',
        'color_arc': '冷白日光燈 → 褪色 → 殘餘的一道光',
        'genre_cluster': '閾限建築 (Liminal Architecture)',
    },
    'dormancy': {
        'id': 'deep_time_dormancy',
        'title': '深時間與休眠 (Deep Time & Dormancy)',
        'motif': '沉睡的地質',
        'motifs': ['沉睡的地質', '石化', '極慢的呼吸'],
        'manifesto': '以萬年為單位的呼吸，人眼只看得見其中一次吐息。',
        'color_arc': '石灰 → 微溫的餘燼 → 石灰',
        'genre_cluster': '地質時間 (Geological Time)',
    },
    'cosmic_solitude': {
        'id': 'cosmic_solitude',
        'title': '宇宙孤寂 (Cosmic Solitude)',
        'motif': '無人觀看的天體',
        'motifs': ['無人觀看的天體', '距離', '寂靜的軌道'],
        'manifesto': '距離本身就是一種聲音。',
        'color_arc': '深空黑 → 單一恆星的邊緣光 → 深空黑',
        'genre_cluster': '宇宙孤寂 (Cosmic Solitude)',
    },
    'archive': {
        'id': 'memory_archive',
        'title': '記憶與檔案 (Memory & Archive)',
        'motif': '無人閱讀的記錄',
        'motifs': ['無人閱讀的記錄', '褪色的字形', '收藏'],
        'manifesto': '被保存的一切，終將比保存它的人更長久。',
        'color_arc': '紙色暖光 → 字形發光 → 字形消散',
        'genre_cluster': '檔案與記憶 (Archive & Memory)',
    },
    'genesis': {
        'id': 'genesis_dissolution',
        'title': '起源與消散 (Genesis & Dissolution)',
        'motif': '第一道光與最後一口氣',
        'motifs': ['第一道光', '凝聚', '最後一口氣'],
        'manifesto': '開始與結束是同一個動作的兩個方向。',
        'color_arc': '純黑 → 單點白光 → 全光譜 → 餘暉',
        'genre_cluster': '起源與消散 (Genesis & Dissolution)',
    },
}

ARC_PROGRESSIONS: Dict[str, List[str]] = {
    'Stillness': ['靜觀 I (Stillness)', '靜觀 II (Dwelling)', '靜觀 III (Attention)', '靜觀 IV (Afterimage)'],
    'Emergence': ['虛空 (Void)', '初光 (First Light)', '凝聚 (Condensation)', '成形 (Formation)'],
    'Dissolution': ['完整 (Wholeness)', '鬆動 (Loosening)', '崩解 (Dissolution)', '餘暉 (Afterglow)'],
    'Descent': ['表層 (Surface)', '下沉 (Sinking)', '深處 (Depth)', '底部 (Floor)'],
    'Reveal': ['遮蔽 (Veiled)', '透光 (Glimpse)', '顯露 (Unveiling)', '全景 (Revealed)'],
    'Breathing': ['吸 (Inhale)', '停 (Hold)', '呼 (Exhale)', '眠 (Rest)'],
    'Approach': ['遠方 (Far)', '接近 (Nearing)', '臨界 (Threshold)', '越界 (Crossing)'],
}

# ──────────────────────────────────────────────────────────────────────────────
# 2. 母體預設側寫（標題未指定某軸時，由主母體提供預設值）
#    (scale, material, density, composition, palette_family, arc)
# ──────────────────────────────────────────────────────────────────────────────
MATRIX_PROFILES: Dict[str, Tuple[str, str, str, str, str, str]] = {
    'ANCIENT_FOREST_CANOPY': ('landscape', 'organic', 'dense', 'immersive', 'verdant', 'Reveal'),
    'BIOLUMINESCENT_FUNGAL_GROVE': ('intimate', 'organic', 'dense', 'immersive', 'aurora_teal', 'Breathing'),
    'SPORE_DANDELION_DRIFT': ('intimate', 'organic', 'medium', 'immersive', 'dawn_gold', 'Breathing'),
    'ORGANIC_BIOMIMETIC': ('intimate', 'organic', 'dense', 'immersive', 'verdant', 'Breathing'),
    'SAVANNA_FIREFLY_SWARM': ('landscape', 'light', 'medium', 'horizon_line', 'dawn_gold', 'Breathing'),
    'ATMOSPHERIC_CLIMATE': ('landscape', 'light', 'dense', 'horizon_line', 'aurora_teal', 'Breathing'),
    'BAMBOO_RAIN_RIPPLES': ('landscape', 'water', 'medium', 'immersive', 'verdant', 'Stillness'),
    'STRATOSPHERIC_CLOUD_DAWN': ('landscape', 'dust', 'medium', 'horizon_line', 'dawn_gold', 'Reveal'),
    'SUPERCELL_VORTEX_EYE': ('landscape', 'dust', 'dense', 'immersive', 'free', 'Approach'),
    'CRYOGENIC_GLACIER_CAVE': ('architectural', 'ice', 'medium', 'immersive', 'glacial', 'Descent'),
    'ALPINE_TOPOGRAPHY': ('landscape', 'stone', 'sparse', 'horizon_line', 'free', 'Stillness'),
    'AEOLIAN_DESERT_DUNES': ('landscape', 'dust', 'medium', 'horizon_line', 'sand_ochre', 'Dissolution'),
    'TECTONIC_MAGMA_VENT': ('landscape', 'stone', 'medium', 'immersive', 'ember', 'Breathing'),
    'SUBTERRANEAN_GEODE': ('architectural', 'crystal', 'medium', 'immersive', 'free', 'Reveal'),
    'ABYSSAL_DEEP_SEA': ('architectural', 'water', 'medium', 'immersive', 'abyssal', 'Descent'),
    'PELAGIC_OCEAN_SWELL': ('landscape', 'water', 'medium', 'horizon_line', 'free', 'Stillness'),
    'COSMIC_NEBULA': ('cosmic', 'light', 'dense', 'immersive', 'violet_cosmic', 'Approach'),
    'DEEP_SPACE_STARGATE': ('cosmic', 'light', 'dense', 'symmetric_corridor', 'free', 'Approach'),
    'PLASMA_MAGNETOSPHERE': ('planetary', 'light', 'medium', 'hero_center', 'free', 'Breathing'),
    'SOLAR_CORONA_PROMINENCE': ('planetary', 'light', 'dense', 'hero_center', 'ember', 'Breathing'),
    'MICROSCOPIC_QUANTUM': ('intimate', 'light', 'dense', 'immersive', 'free', 'Emergence'),
    'GENOMIC_DOUBLE_HELIX': ('intimate', 'light', 'medium', 'hero_center', 'free', 'Emergence'),
    'CYMATIC_CHLADNI_MANDALA': ('intimate', 'crystal', 'medium', 'overhead', 'free', 'Breathing'),
    'QUANTUM_FOAM_SINGULARITY': ('cosmic', 'light', 'medium', 'hero_center', 'violet_cosmic', 'Emergence'),
    'SACRED_CATHEDRAL_NAVE': ('architectural', 'stone', 'sparse', 'symmetric_corridor', 'stone_mono', 'Stillness'),
    'SACRED_MANDALA_CATHEDRAL': ('architectural', 'light', 'medium', 'symmetric_corridor', 'dawn_gold', 'Reveal'),
    'ZEN_INK_KARE_SANSUI': ('landscape', 'dust', 'sparse', 'overhead', 'stone_mono', 'Stillness'),
    'MINIMALIST_LIGHT_CORRIDOR': ('architectural', 'light', 'sparse', 'symmetric_corridor', 'free', 'Approach'),
    'CYBER_SKYLINE_GRID': ('landscape', 'concrete', 'medium', 'symmetric_corridor', 'free', 'Stillness'),
    'CHRONOS_CLOCKWORK_ASTROLABE': ('intimate', 'metal', 'medium', 'hero_center', 'dawn_gold', 'Breathing'),
    # ── Collection 01/02 新增 13 座 ──
    'PLANETARY_BODY': ('planetary', 'stone', 'medium', 'hero_center', 'free', 'Stillness'),
    'BRUTALIST_LABYRINTH': ('architectural', 'concrete', 'medium', 'symmetric_corridor', 'concrete_mono', 'Descent'),
    'PRIMORDIAL_VOID': ('cosmic', 'light', 'void', 'hero_center', 'void_black', 'Emergence'),
    'VOLUMETRIC_DUST_BEAM': ('architectural', 'dust', 'sparse', 'immersive', 'dawn_gold', 'Reveal'),
    'INFINITE_ARCHIVE': ('architectural', 'glyph', 'dense', 'symmetric_corridor', 'dawn_gold', 'Reveal'),
    'MIRROR_LAKE_HORIZON': ('landscape', 'water', 'medium', 'horizon_line', 'free', 'Stillness'),
    'BLACK_HOLE_ACCRETION': ('cosmic', 'light', 'dense', 'hero_center', 'ember', 'Approach'),
    'STELLAR_REMNANT': ('cosmic', 'light', 'dense', 'hero_center', 'free', 'Dissolution'),
    'PETRIFIED_SEA': ('landscape', 'stone', 'medium', 'horizon_line', 'stone_mono', 'Stillness'),
    'LIMINAL_POOL_ROOM': ('architectural', 'water', 'sparse', 'symmetric_corridor', 'aurora_teal', 'Stillness'),
    'ORBITAL_STATION': ('architectural', 'metal', 'sparse', 'symmetric_corridor', 'concrete_mono', 'Stillness'),
    'SOLITARY_HERO': ('landscape', 'organic', 'sparse', 'hero_center', 'free', 'Stillness'),
    'GALLERY_PLINTHS': ('architectural', 'light', 'medium', 'symmetric_corridor', 'extinct', 'Reveal'),
}

NEW_WORLD_MATRICES = (
    'PLANETARY_BODY', 'BRUTALIST_LABYRINTH', 'PRIMORDIAL_VOID', 'VOLUMETRIC_DUST_BEAM',
    'INFINITE_ARCHIVE', 'MIRROR_LAKE_HORIZON', 'BLACK_HOLE_ACCRETION', 'STELLAR_REMNANT',
    'PETRIFIED_SEA', 'LIMINAL_POOL_ROOM', 'ORBITAL_STATION', 'SOLITARY_HERO', 'GALLERY_PLINTHS',
)

MATRIX_VARIANTS: Dict[str, Tuple[str, ...]] = {
    'PLANETARY_BODY': ('sunless', 'rings', 'hollow'),
    'BRUTALIST_LABYRINTH': ('maze', 'chamber', 'sand'),
    'PRIMORDIAL_VOID': ('genesis', 'tesseract', 'deep_field'),
    'VOLUMETRIC_DUST_BEAM': ('beam', 'fog_grid'),
    'INFINITE_ARCHIVE': ('archive', 'lost'),
    'MIRROR_LAKE_HORIZON': ('lake', 'whiteout', 'blue_hour'),
    'PETRIFIED_SEA': ('ocean', 'fossil_forest', 'giant'),
    'LIMINAL_POOL_ROOM': ('pool', 'weightless'),
    'SOLITARY_HERO': ('tree', 'crystal'),
}

# ──────────────────────────────────────────────────────────────────────────────
# 3. 詞條
#    m      : {母體: 權重}，可多個候選
#    v      : 變體 (dict 母體→變體)
#    其餘   : scale / material / density / stillness / composition / palette / arc / theme / chimera
#    w      : 該詞條對「非母體軸」的優先權（同一軸多詞條衝突時取高者）
# ──────────────────────────────────────────────────────────────────────────────
E = Dict[str, Any]
PHRASES: Dict[str, E] = {
    'event horizon': {'m': {'BLACK_HOLE_ACCRETION': 90, 'DEEP_SPACE_STARGATE': 30, 'QUANTUM_FOAM_SINGULARITY': 20},
                      'scale': 'cosmic', 'material': 'light', 'arc': 'Approach', 'theme': 'cosmic_solitude', 'w': 9},
    'space station': {'m': {'ORBITAL_STATION': 90, 'MINIMALIST_LIGHT_CORRIDOR': 25, 'PLANETARY_BODY': 15},
                      'scale': 'architectural', 'material': 'metal', 'theme': 'cosmic_solitude', 'w': 9},
    'blue hour': {'m': {'MIRROR_LAKE_HORIZON': 70, 'PELAGIC_OCEAN_SWELL': 35, 'STRATOSPHERIC_CLOUD_DAWN': 25},
                  'v': {'MIRROR_LAKE_HORIZON': 'blue_hour'}, 'palette': 'blue_hour', 'arc': 'Dissolution', 'w': 9},
    'swimming pool': {'m': {'LIMINAL_POOL_ROOM': 90, 'BRUTALIST_LABYRINTH': 20}, 'v': {'LIMINAL_POOL_ROOM': 'pool'},
                      'material': 'water', 'theme': 'liminality', 'w': 9},
    'magnetic field': {'m': {'PLASMA_MAGNETOSPHERE': 90, 'ATMOSPHERIC_CLIMATE': 25}, 'scale': 'planetary', 'w': 8},
    'last tree': {'m': {'SOLITARY_HERO': 90, 'ANCIENT_FOREST_CANOPY': 20}, 'v': {'SOLITARY_HERO': 'tree'},
                  'composition': 'hero_center', 'density': 'sparse', 'arc': 'Stillness', 'theme': 'genesis', 'w': 9},
    'giant crystal': {'m': {'SUBTERRANEAN_GEODE': 70, 'SOLITARY_HERO': 45, 'CRYOGENIC_GLACIER_CAVE': 20},
                      'v': {'SOLITARY_HERO': 'crystal'}, 'material': 'crystal', 'arc': 'Reveal', 'w': 8},
    'fossil forest': {'m': {'PETRIFIED_SEA': 80, 'ANCIENT_FOREST_CANOPY': 30}, 'v': {'PETRIFIED_SEA': 'fossil_forest'},
                      'material': 'stone', 'theme': 'dormancy', 'w': 9},
    'sleeping giant': {'m': {'PETRIFIED_SEA': 70, 'ALPINE_TOPOGRAPHY': 35}, 'v': {'PETRIFIED_SEA': 'giant'},
                       'arc': 'Breathing', 'theme': 'dormancy', 'w': 9},
    'sleeping volcano': {'m': {'TECTONIC_MAGMA_VENT': 90, 'ALPINE_TOPOGRAPHY': 20}, 'arc': 'Breathing',
                         'density': 'sparse', 'theme': 'dormancy', 'w': 9},
    'mechanical garden': {'m': {'CHRONOS_CLOCKWORK_ASTROLABE': 80, 'ORGANIC_BIOMIMETIC': 60},
                          'chimera': ('CHRONOS_CLOCKWORK_ASTROLABE', 'ORGANIC_BIOMIMETIC', 0.42), 'w': 9},
    'infinite mirrors': {'m': {'MINIMALIST_LIGHT_CORRIDOR': 85, 'LIMINAL_POOL_ROOM': 20, 'SUBTERRANEAN_GEODE': 15},
                         'material': 'crystal', 'arc': 'Approach', 'w': 9},
    'extinct colors': {'m': {'GALLERY_PLINTHS': 90, 'SUBTERRANEAN_GEODE': 20}, 'palette': 'extinct',
                       'theme': 'archive', 'w': 9},
    'lost languages': {'m': {'INFINITE_ARCHIVE': 85, 'ZEN_INK_KARE_SANSUI': 30}, 'v': {'INFINITE_ARCHIVE': 'lost'},
                       'arc': 'Dissolution', 'theme': 'archive', 'w': 9},
    'before everything began': {'m': {'PRIMORDIAL_VOID': 95, 'QUANTUM_FOAM_SINGULARITY': 35, 'COSMIC_NEBULA': 20},
                                'v': {'PRIMORDIAL_VOID': 'genesis'}, 'density': 'void', 'arc': 'Emergence',
                                'theme': 'genesis', 'w': 10},
    'last breath': {'arc': 'Dissolution', 'theme': 'genesis', 'w': 8},
    'unwritten dimension': {'m': {'PRIMORDIAL_VOID': 80, 'QUANTUM_FOAM_SINGULARITY': 45, 'INFINITE_ARCHIVE': 20},
                            'v': {'PRIMORDIAL_VOID': 'tesseract'}, 'arc': 'Emergence', 'theme': 'genesis', 'w': 9},
    'horizon disappears': {'m': {'MIRROR_LAKE_HORIZON': 80, 'PELAGIC_OCEAN_SWELL': 35, 'AEOLIAN_DESERT_DUNES': 15},
                           'v': {'MIRROR_LAKE_HORIZON': 'whiteout'}, 'arc': 'Dissolution', 'density': 'sparse', 'w': 9},
    'hollow moon': {'m': {'PLANETARY_BODY': 85, 'SUBTERRANEAN_GEODE': 25}, 'v': {'PLANETARY_BODY': 'hollow'},
                    'arc': 'Reveal', 'theme': 'cosmic_solitude', 'w': 9},
    'weight of water': {'m': {'ABYSSAL_DEEP_SEA': 85, 'PELAGIC_OCEAN_SWELL': 30}, 'arc': 'Descent', 'w': 9},
    'emerging minerals': {'m': {'SUBTERRANEAN_GEODE': 85, 'CRYOGENIC_GLACIER_CAVE': 20}, 'arc': 'Emergence',
                          'density': 'sparse', 'w': 9},
    'underground chamber': {'m': {'BRUTALIST_LABYRINTH': 80, 'SUBTERRANEAN_GEODE': 35},
                            'v': {'BRUTALIST_LABYRINTH': 'chamber'}, 'arc': 'Descent', 'density': 'sparse',
                            'theme': 'liminality', 'w': 9},
    'concrete labyrinth': {'m': {'BRUTALIST_LABYRINTH': 95, 'CYBER_SKYLINE_GRID': 20},
                           'v': {'BRUTALIST_LABYRINTH': 'maze'}, 'material': 'concrete', 'theme': 'liminality', 'w': 9},
    'weightless room': {'m': {'LIMINAL_POOL_ROOM': 80, 'MINIMALIST_LIGHT_CORRIDOR': 30},
                        'v': {'LIMINAL_POOL_ROOM': 'weightless'}, 'arc': 'Breathing', 'theme': 'liminality', 'w': 9},
    'architecture of sand': {'m': {'AEOLIAN_DESERT_DUNES': 70, 'BRUTALIST_LABYRINTH': 55},
                             'v': {'BRUTALIST_LABYRINTH': 'sand'},
                             'chimera': ('AEOLIAN_DESERT_DUNES', 'BRUTALIST_LABYRINTH', 0.38),
                             'material': 'stone', 'palette': 'sand_ochre', 'arc': 'Dissolution', 'w': 9},
    'petrified ocean': {'m': {'PETRIFIED_SEA': 95, 'PELAGIC_OCEAN_SWELL': 20}, 'v': {'PETRIFIED_SEA': 'ocean'},
                        'material': 'stone', 'stillness': 0.95, 'theme': 'dormancy', 'w': 10},
    'silent megacity': {'m': {'CYBER_SKYLINE_GRID': 85, 'BRUTALIST_LABYRINTH': 30}, 'material': 'concrete',
                        'density': 'sparse', 'theme': 'liminality', 'w': 9},
    'interstellar distance': {'m': {'COSMIC_NEBULA': 70, 'PRIMORDIAL_VOID': 45, 'DEEP_SPACE_STARGATE': 20},
                              'v': {'PRIMORDIAL_VOID': 'deep_field'}, 'density': 'void', 'arc': 'Approach',
                              'theme': 'cosmic_solitude', 'w': 9},
    'light within dust': {'m': {'VOLUMETRIC_DUST_BEAM': 90, 'SACRED_CATHEDRAL_NAVE': 25},
                          'v': {'VOLUMETRIC_DUST_BEAM': 'beam'}, 'material': 'dust', 'arc': 'Reveal', 'w': 9},
    'geometry of fog': {'m': {'VOLUMETRIC_DUST_BEAM': 75, 'MINIMALIST_LIGHT_CORRIDOR': 45},
                        'v': {'VOLUMETRIC_DUST_BEAM': 'fog_grid'},
                        'chimera': ('VOLUMETRIC_DUST_BEAM', 'MINIMALIST_LIGHT_CORRIDOR', 0.36),
                        'material': 'dust', 'arc': 'Reveal', 'w': 9},
    'empty cathedral': {'m': {'SACRED_CATHEDRAL_NAVE': 90, 'VOLUMETRIC_DUST_BEAM': 40},
                        'chimera': ('SACRED_CATHEDRAL_NAVE', 'VOLUMETRIC_DUST_BEAM', 0.34),
                        'density': 'sparse', 'stillness': 0.9, 'theme': 'liminality', 'w': 10},
    'sleeping valley': {'m': {'ALPINE_TOPOGRAPHY': 80, 'STRATOSPHERIC_CLOUD_DAWN': 30, 'MIRROR_LAKE_HORIZON': 15},
                        'material': 'dust', 'arc': 'Breathing', 'theme': 'dormancy', 'w': 9},
    'alpine lake': {'m': {'MIRROR_LAKE_HORIZON': 90, 'ALPINE_TOPOGRAPHY': 30}, 'v': {'MIRROR_LAKE_HORIZON': 'lake'},
                    'material': 'water', 'w': 9},
    'giant redwood': {'m': {'ANCIENT_FOREST_CANOPY': 95, 'SOLITARY_HERO': 15}, 'density': 'dense', 'w': 9},
    'shadow of saturn': {'m': {'PLANETARY_BODY': 90, 'COSMIC_NEBULA': 25, 'CRYOGENIC_GLACIER_CAVE': 10},
                         'v': {'PLANETARY_BODY': 'rings'}, 'material': 'ice', 'palette': 'glacial', 'w': 9},
    'sunless planet': {'m': {'PLANETARY_BODY': 90, 'PRIMORDIAL_VOID': 25, 'ALPINE_TOPOGRAPHY': 10},
                       'v': {'PLANETARY_BODY': 'sunless'}, 'palette': 'void_black', 'density': 'sparse', 'w': 9},
    'akashic archive': {'m': {'INFINITE_ARCHIVE': 95, 'SACRED_MANDALA_CATHEDRAL': 30},
                        'v': {'INFINITE_ARCHIVE': 'archive'}, 'theme': 'archive', 'w': 9},
    'beneath the ice': {'m': {'CRYOGENIC_GLACIER_CAVE': 90, 'ABYSSAL_DEEP_SEA': 30, 'MIRROR_LAKE_HORIZON': 10},
                        'arc': 'Descent', 'material': 'ice', 'w': 9},
    'silent geometry': {'m': {'MINIMALIST_LIGHT_CORRIDOR': 60, 'CYMATIC_CHLADNI_MANDALA': 55, 'GALLERY_PLINTHS': 15},
                        'density': 'sparse', 'stillness': 0.9, 'w': 9},
    # ─── Boreal Horizon 專輯專屬多詞片語語意庫 ───
    'atlantic skyline': {'m': {'PELAGIC_OCEAN_SWELL': 85, 'STRATOSPHERIC_CLOUD_DAWN': 65, 'CYBER_SKYLINE_GRID': 30},
                         'scale': 'landscape', 'composition': 'horizon_line', 'palette': 'blue_hour', 'w': 10},
    'infinite skyline': {'m': {'STRATOSPHERIC_CLOUD_DAWN': 85, 'INFINITE_ARCHIVE': 55, 'CYBER_SKYLINE_GRID': 25},
                         'scale': 'cosmic', 'composition': 'symmetric_corridor', 'arc': 'Approach', 'w': 10},
    'astral causeway': {'m': {'DEEP_SPACE_STARGATE': 85, 'COSMIC_NEBULA': 65, 'MINIMALIST_LIGHT_CORRIDOR': 40},
                        'scale': 'cosmic', 'composition': 'symmetric_corridor', 'arc': 'Approach', 'w': 10},
    'polar overpass': {'m': {'CRYOGENIC_GLACIER_CAVE': 85, 'ATMOSPHERIC_CLIMATE': 60, 'BRUTALIST_LABYRINTH': 40},
                       'material': 'ice', 'palette': 'glacial', 'scale': 'architectural', 'w': 10},
    'silent causeway': {'m': {'MINIMALIST_LIGHT_CORRIDOR': 85, 'BRUTALIST_LABYRINTH': 50, 'SUBTERRANEAN_GEODE': 25},
                        'density': 'sparse', 'stillness': 0.9, 'arc': 'Stillness', 'w': 10},
    'silent meridian': {'m': {'CHRONOS_CLOCKWORK_ASTROLABE': 85, 'SACRED_MANDALA_CATHEDRAL': 50, 'INFINITE_ARCHIVE': 35},
                        'density': 'sparse', 'stillness': 0.9, 'arc': 'Stillness', 'w': 10},
    'soft collapse': {'m': {'PETRIFIED_SEA': 85, 'CHRONOS_CLOCKWORK_ASTROLABE': 50, 'TECTONIC_MAGMA_VENT': 35},
                      'material': 'stone', 'arc': 'Dissolution', 'stillness': 0.85, 'w': 10},
    'twilight timberland': {'m': {'ANCIENT_FOREST_CANOPY': 85, 'STRATOSPHERIC_CLOUD_DAWN': 45, 'BIOLUMINESCENT_FUNGAL_GROVE': 30},
                            'palette': 'twilight', 'scale': 'landscape', 'arc': 'Reveal', 'w': 10},
    'boreal horizon': {'m': {'MIRROR_LAKE_HORIZON': 85, 'ATMOSPHERIC_CLIMATE': 60, 'STRATOSPHERIC_CLOUD_DAWN': 35},
                       'palette': 'aurora_borealis', 'scale': 'landscape', 'composition': 'horizon_line', 'w': 10},
    'infinite overlook': {'m': {'ALPINE_TOPOGRAPHY': 85, 'STRATOSPHERIC_CLOUD_DAWN': 50, 'INFINITE_ARCHIVE': 30},
                          'scale': 'landscape', 'composition': 'horizon_line', 'arc': 'Approach', 'w': 10},
}

WORDS: Dict[str, E] = {
    # 自然地景
    'ridge': {'m': {'ALPINE_TOPOGRAPHY': 60, 'MIRROR_LAKE_HORIZON': 15}, 'scale': 'landscape', 'w': 4},
    'mountain': {'m': {'ALPINE_TOPOGRAPHY': 60}, 'w': 4},
    'valley': {'m': {'ALPINE_TOPOGRAPHY': 50, 'STRATOSPHERIC_CLOUD_DAWN': 15}, 'w': 4},
    'redwood': {'m': {'ANCIENT_FOREST_CANOPY': 70}, 'w': 4},
    'forest': {'m': {'ANCIENT_FOREST_CANOPY': 55, 'BIOLUMINESCENT_FUNGAL_GROVE': 15}, 'w': 3},
    'tree': {'m': {'SOLITARY_HERO': 35, 'ANCIENT_FOREST_CANOPY': 30}, 'w': 3},
    'lake': {'m': {'MIRROR_LAKE_HORIZON': 65, 'PELAGIC_OCEAN_SWELL': 15}, 'material': 'water', 'w': 4},
    'ice': {'m': {'CRYOGENIC_GLACIER_CAVE': 60, 'MIRROR_LAKE_HORIZON': 10}, 'material': 'ice', 'palette': 'glacial', 'w': 5},
    'glacier': {'m': {'CRYOGENIC_GLACIER_CAVE': 60}, 'material': 'ice', 'w': 5},
    'ocean': {'m': {'PELAGIC_OCEAN_SWELL': 55, 'ABYSSAL_DEEP_SEA': 20}, 'material': 'water', 'w': 3},
    'water': {'m': {'ABYSSAL_DEEP_SEA': 35, 'PELAGIC_OCEAN_SWELL': 30, 'MIRROR_LAKE_HORIZON': 15}, 'material': 'water', 'w': 4},
    'sand': {'m': {'AEOLIAN_DESERT_DUNES': 60}, 'material': 'dust', 'palette': 'sand_ochre', 'w': 4},
    'volcano': {'m': {'TECTONIC_MAGMA_VENT': 70}, 'palette': 'ember', 'w': 4},
    'horizon': {'m': {'MIRROR_LAKE_HORIZON': 45, 'PELAGIC_OCEAN_SWELL': 30}, 'composition': 'horizon_line', 'w': 3},
    'fog': {'m': {'VOLUMETRIC_DUST_BEAM': 45, 'STRATOSPHERIC_CLOUD_DAWN': 25}, 'material': 'dust', 'w': 4},
    'mist': {'m': {'VOLUMETRIC_DUST_BEAM': 35, 'STRATOSPHERIC_CLOUD_DAWN': 30}, 'material': 'dust', 'w': 3},
    'dust': {'m': {'VOLUMETRIC_DUST_BEAM': 55}, 'material': 'dust', 'w': 4},
    'crystal': {'m': {'SUBTERRANEAN_GEODE': 55, 'SOLITARY_HERO': 20}, 'material': 'crystal', 'w': 4},
    'minerals': {'m': {'SUBTERRANEAN_GEODE': 60}, 'material': 'crystal', 'w': 4},
    'mineral': {'m': {'SUBTERRANEAN_GEODE': 60}, 'material': 'crystal', 'w': 4},
    'fossil': {'m': {'PETRIFIED_SEA': 60}, 'material': 'stone', 'theme': 'dormancy', 'w': 5},
    'petrified': {'m': {'PETRIFIED_SEA': 70}, 'material': 'stone', 'theme': 'dormancy', 'w': 6},
    'stone': {'m': {'PETRIFIED_SEA': 35, 'BRUTALIST_LABYRINTH': 20}, 'material': 'stone', 'w': 5},
    'atlantic': {'m': {'PELAGIC_OCEAN_SWELL': 70, 'ABYSSAL_DEEP_SEA': 35, 'STRATOSPHERIC_CLOUD_DAWN': 20}, 'material': 'water', 'palette': 'blue_hour', 'w': 5},
    'boreal': {'m': {'ATMOSPHERIC_CLIMATE': 70, 'CRYOGENIC_GLACIER_CAVE': 40, 'MIRROR_LAKE_HORIZON': 25}, 'palette': 'aurora_borealis', 'w': 5},
    'polar': {'m': {'CRYOGENIC_GLACIER_CAVE': 70, 'ATMOSPHERIC_CLIMATE': 40}, 'material': 'ice', 'palette': 'glacial', 'w': 5},
    'timberland': {'m': {'ANCIENT_FOREST_CANOPY': 75, 'BIOLUMINESCENT_FUNGAL_GROVE': 30}, 'scale': 'landscape', 'w': 5},
    'overpass': {'m': {'BRUTALIST_LABYRINTH': 60, 'MINIMALIST_LIGHT_CORRIDOR': 35, 'STRATOSPHERIC_CLOUD_DAWN': 25}, 'scale': 'architectural', 'w': 5},
    'overlook': {'m': {'ALPINE_TOPOGRAPHY': 70, 'STRATOSPHERIC_CLOUD_DAWN': 40}, 'scale': 'landscape', 'composition': 'horizon_line', 'w': 5},
    'meridian': {'m': {'CHRONOS_CLOCKWORK_ASTROLABE': 70, 'SACRED_MANDALA_CATHEDRAL': 35, 'CYMATIC_CHLADNI_MANDALA': 25}, 'scale': 'cosmic', 'w': 5},
    'causeway': {'m': {'MINIMALIST_LIGHT_CORRIDOR': 65, 'DEEP_SPACE_STARGATE': 35, 'BRUTALIST_LABYRINTH': 25}, 'scale': 'architectural', 'w': 5},
    'astral': {'m': {'COSMIC_NEBULA': 70, 'DEEP_SPACE_STARGATE': 45}, 'scale': 'cosmic', 'material': 'light', 'w': 5},
    'skyline': {'m': {'STRATOSPHERIC_CLOUD_DAWN': 60, 'CYBER_SKYLINE_GRID': 55, 'BRUTALIST_LABYRINTH': 30}, 'scale': 'architectural', 'w': 5},
    'collapse': {'m': {'PETRIFIED_SEA': 65, 'TECTONIC_MAGMA_VENT': 40, 'CHRONOS_CLOCKWORK_ASTROLABE': 30}, 'material': 'stone', 'arc': 'Dissolution', 'w': 5},
    'twilight': {'m': {'MIRROR_LAKE_HORIZON': 60, 'STRATOSPHERIC_CLOUD_DAWN': 40}, 'palette': 'twilight', 'w': 4},
    'soft': {'stillness': 0.85, 'density': 'sparse', 'arc': 'Breathing', 'w': 4},
    # 建築
    'cathedral': {'m': {'SACRED_CATHEDRAL_NAVE': 65, 'SACRED_MANDALA_CATHEDRAL': 20}, 'scale': 'architectural', 'w': 4},
    'concrete': {'m': {'BRUTALIST_LABYRINTH': 60}, 'material': 'concrete', 'palette': 'concrete_mono', 'w': 6},
    'labyrinth': {'m': {'BRUTALIST_LABYRINTH': 60, 'MINIMALIST_LIGHT_CORRIDOR': 15}, 'w': 4},
    'maze': {'m': {'BRUTALIST_LABYRINTH': 60}, 'w': 4},
    'pool': {'m': {'LIMINAL_POOL_ROOM': 65}, 'w': 4},
    'chamber': {'m': {'BRUTALIST_LABYRINTH': 45, 'SUBTERRANEAN_GEODE': 20}, 'scale': 'architectural', 'w': 4},
    'room': {'m': {'LIMINAL_POOL_ROOM': 40, 'MINIMALIST_LIGHT_CORRIDOR': 20}, 'scale': 'intimate', 'w': 3},
    'architecture': {'m': {'BRUTALIST_LABYRINTH': 35}, 'w': 2},
    'library': {'m': {'INFINITE_ARCHIVE': 70}, 'material': 'glyph', 'theme': 'archive', 'w': 5},
    'archive': {'m': {'INFINITE_ARCHIVE': 70}, 'material': 'glyph', 'theme': 'archive', 'w': 5},
    'museum': {'m': {'GALLERY_PLINTHS': 70}, 'theme': 'archive', 'w': 5},
    'mirror': {'m': {'MINIMALIST_LIGHT_CORRIDOR': 55, 'MIRROR_LAKE_HORIZON': 25}, 'w': 4},
    'mirrors': {'m': {'MINIMALIST_LIGHT_CORRIDOR': 55, 'MIRROR_LAKE_HORIZON': 25}, 'w': 4},
    'megacity': {'m': {'CYBER_SKYLINE_GRID': 65}, 'w': 4},
    'city': {'m': {'CYBER_SKYLINE_GRID': 50}, 'w': 3},
    'station': {'m': {'ORBITAL_STATION': 55}, 'w': 4},
    'garden': {'m': {'ORGANIC_BIOMIMETIC': 40}, 'w': 2},
    'geometry': {'m': {'MINIMALIST_LIGHT_CORRIDOR': 35, 'CYMATIC_CHLADNI_MANDALA': 30}, 'w': 3},
    'mechanical': {'m': {'CHRONOS_CLOCKWORK_ASTROLABE': 55}, 'material': 'metal', 'w': 4},
    # 宇宙
    'saturn': {'m': {'PLANETARY_BODY': 70, 'COSMIC_NEBULA': 15}, 'scale': 'planetary', 'w': 5},
    'planet': {'m': {'PLANETARY_BODY': 70}, 'scale': 'planetary', 'w': 5},
    'moon': {'m': {'PLANETARY_BODY': 65}, 'scale': 'planetary', 'w': 5},
    'sunless': {'palette': 'void_black', 'density': 'sparse', 'w': 5},
    'interstellar': {'m': {'COSMIC_NEBULA': 50, 'PRIMORDIAL_VOID': 30}, 'scale': 'cosmic', 'w': 5},
    'star': {'m': {'STELLAR_REMNANT': 50, 'COSMIC_NEBULA': 30, 'SOLAR_CORONA_PROMINENCE': 15}, 'scale': 'cosmic', 'w': 4},
    'akashic': {'m': {'INFINITE_ARCHIVE': 80}, 'w': 5},
    'magnetic': {'m': {'PLASMA_MAGNETOSPHERE': 70}, 'w': 4},
    'dimension': {'m': {'PRIMORDIAL_VOID': 45, 'QUANTUM_FOAM_SINGULARITY': 35}, 'w': 4},
    'nebula': {'m': {'COSMIC_NEBULA': 60}, 'w': 4},
    'galaxy': {'m': {'COSMIC_NEBULA': 60}, 'w': 4},
    # 情緒 / 狀態修飾（不指定母體）
    'silence': {'density': 'sparse', 'stillness': 0.9, 'arc': 'Stillness', 'w': 5},
    'silent': {'density': 'sparse', 'stillness': 0.85, 'arc': 'Stillness', 'w': 5},
    'empty': {'density': 'sparse', 'stillness': 0.85, 'theme': 'liminality', 'w': 5},
    'abandoned': {'density': 'sparse', 'stillness': 0.8, 'theme': 'liminality', 'material': 'concrete', 'w': 4},
    'sleeping': {'arc': 'Breathing', 'stillness': 0.75, 'theme': 'dormancy', 'w': 5},
    'beneath': {'arc': 'Descent', 'w': 4},
    'underground': {'arc': 'Descent', 'scale': 'architectural', 'w': 4},
    'inside': {'arc': 'Reveal', 'scale': 'architectural', 'w': 3},
    'hollow': {'arc': 'Reveal', 'w': 3},
    'lost': {'arc': 'Dissolution', 'w': 3},
    'last': {'arc': 'Dissolution', 'density': 'sparse', 'w': 3},
    'breath': {'arc': 'Dissolution', 'w': 3},
    'emerging': {'arc': 'Emergence', 'w': 4},
    'began': {'arc': 'Emergence', 'density': 'void', 'w': 5},
    'distance': {'arc': 'Approach', 'w': 3},
    'infinite': {'arc': 'Approach', 'w': 2},
    'weightless': {'stillness': 0.6, 'arc': 'Breathing', 'w': 4},
    'giant': {'scale': 'landscape', 'w': 2},
    'unwritten': {'arc': 'Emergence', 'w': 4},
    'extinct': {'palette': 'extinct', 'w': 5},
    'shadow': {'w': 1},
    'light': {'m': {'VOLUMETRIC_DUST_BEAM': 20}, 'w': 1},
}

_STOP = {'the', 'of', 'a', 'an', 'and', 'in', 'on', 'at', 'to', 'above', 'within', 'where', 'before', 'everything'}

# ──────────────────────────────────────────────────────────────────────────────
# 4. 解析
# ──────────────────────────────────────────────────────────────────────────────
def title_from_song_key(song_key: str) -> str:
    """'03 - The Alpine Lake.wav::12345' → 'The Alpine Lake'"""
    s = str(song_key or '')
    s = re.sub(r'::\d+$', '', s)
    s = os.path.basename(s)
    s = re.sub(r'\.(wav|mp3|flac|aiff?|m4a|ogg)$', '', s, flags=re.I)
    s = re.sub(r'^\s*\d{1,3}\s*[-_.)\]]*\s*', '', s)
    s = s.replace('_', ' ')
    return s.strip()


def tokenize(title: str) -> List[str]:
    return re.findall(r"[a-z]+", title.lower())


def _normalize_key(s: str) -> str:
    return ' '.join(tokenize(s))


_MANIFEST_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}


def load_album_manifest(source_path: Optional[str]) -> Dict[str, Dict[str, Any]]:
    """讀取 <專輯資料夾>/album_manifest.json：{"tracks": {"The Alpine Lake": {"world_matrix": ..., ...}}}"""
    if not source_path:
        return {}
    folder = source_path if os.path.isdir(source_path) else os.path.dirname(str(source_path))
    path = os.path.join(folder, 'album_manifest.json')
    if not os.path.exists(path):
        return {}
    try:
        mt = os.path.getmtime(path)
        hit = _MANIFEST_CACHE.get(path)
        if hit and hit[0] == mt:
            return hit[1]
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        tracks = data.get('tracks', {}) if isinstance(data, dict) else {}
        norm = {_normalize_key(k): v for k, v in tracks.items() if isinstance(v, dict)}
        _MANIFEST_CACHE[path] = (mt, norm)
        return norm
    except Exception:
        return {}


def _legacy_keyword_scores(title_lower: str, tokens: List[str]) -> Dict[str, float]:
    """沿用原 30 座母體的關鍵字表作為低權重後備（英文單字邊界 / 中文子字串）"""
    scores: Dict[str, float] = {}
    try:
        from pure_fx_genome import WORLD_MOTHER_MATRICES
    except Exception:
        return scores
    tok_set = set(tokens)
    for m_id, _title, keywords in WORLD_MOTHER_MATRICES:
        s = 0.0
        for kw in keywords:
            if re.search(r'[\u4e00-\u9fff]', kw):
                if kw in title_lower:
                    s += 12.0
            elif '_' not in kw and kw in tok_set:
                s += 8.0 + len(kw)
        if s > 0:
            scores[m_id] = s
    return scores


def resolve_title_intent(song_key: str, source_path: Optional[str] = None) -> Dict[str, Any]:
    """標題 → 結構化視覺意圖（完全決定性）"""
    title = title_from_song_key(song_key)
    tokens = tokenize(title)
    joined = ' '.join(tokens)
    scores: Dict[str, float] = {}
    variants: Dict[str, str] = {}
    axes: Dict[str, Tuple[float, Any]] = {}
    chimera = None
    matched: List[str] = []

    def apply(entry: E, label: str, boost: float):
        nonlocal chimera
        matched.append(label)
        for m_id, wv in entry.get('m', {}).items():
            scores[m_id] = scores.get(m_id, 0.0) + float(wv) * boost
        for m_id, var in entry.get('v', {}).items():
            variants.setdefault(m_id, var)
        prio = float(entry.get('w', 1)) * boost
        for ax in ('scale', 'material', 'density', 'stillness', 'composition', 'palette', 'arc', 'theme'):
            if ax in entry and (ax not in axes or prio > axes[ax][0]):
                axes[ax] = (prio, entry[ax])
        if 'chimera' in entry and chimera is None:
            chimera = entry['chimera']

    # 片語：由長到短，並以字邊界比對
    for phrase in sorted(PHRASES.keys(), key=lambda p: -len(p)):
        if re.search(r'(?:^| )' + re.escape(phrase) + r'(?: |$)', joined):
            apply(PHRASES[phrase], phrase, 1.5)
    for tok in tokens:
        if tok in WORDS and tok not in _STOP:
            apply(WORDS[tok], tok, 1.0)

    # 原關鍵字表低權重後備（僅在新詞庫沒有任何母體分數時才參與）
    if not scores:
        for m_id, s in _legacy_keyword_scores(str(song_key).lower(), tokens).items():
            scores[m_id] = s * 0.6

    ranked = [m for m, _ in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))]
    intent: Dict[str, Any] = {
        'title': title,
        'tokens': tokens,
        'matched': matched,
        'candidates': ranked,
        'candidate_scores': {m: round(scores[m], 2) for m in ranked},
        'variants': variants,
        'chimera': list(chimera) if chimera else None,
    }
    for ax, (_p, val) in axes.items():
        intent[ax] = val

    # 手動覆寫
    man = load_album_manifest(source_path).get(_normalize_key(title))
    if man:
        intent['manifest'] = True
        if man.get('world_matrix'):
            wm = str(man['world_matrix'])
            intent['candidates'] = [wm] + [c for c in intent['candidates'] if c != wm]
            intent['manifest_world_matrix'] = wm
        for k_src, k_dst in (('secondary_world_matrix', 'manifest_secondary'), ('variant', 'manifest_variant'),
                             ('scale', 'scale'), ('material', 'material'), ('density', 'density'),
                             ('stillness', 'stillness'), ('composition', 'composition'),
                             ('palette_family', 'palette'), ('palette', 'palette'),
                             ('arc', 'arc'), ('narrative_arc', 'arc'), ('theme', 'theme')):
            if k_src in man:
                intent[k_dst] = man[k_src]
    return intent


def finalize_axes(intent: Dict[str, Any], world_matrix: str, u_a: float = 0.5, u_b: float = 0.5) -> Dict[str, Any]:
    """以主母體側寫補齊意圖未指定的軸，回傳完整軸設定"""
    prof = MATRIX_PROFILES.get(world_matrix, ('landscape', 'light', 'medium', 'immersive', 'free', 'Stillness'))
    scale = intent.get('scale') or prof[0]
    material = intent.get('material') or prof[1]
    density = intent.get('density') or prof[2]
    composition = intent.get('composition') or prof[3]
    palette = intent.get('palette') or prof[4]
    arc = intent.get('arc') or prof[5]
    if 'stillness' in intent:
        stillness = float(intent['stillness'])
    else:
        base = {'Stillness': 0.78, 'Breathing': 0.62, 'Reveal': 0.5, 'Descent': 0.45,
                'Dissolution': 0.4, 'Emergence': 0.4, 'Approach': 0.35}.get(arc, 0.45)
        stillness = base + (u_a - 0.5) * 0.16
    variants = MATRIX_VARIANTS.get(world_matrix, ())
    variant = intent.get('manifest_variant') or intent.get('variants', {}).get(world_matrix)
    if not variant and variants:
        variant = variants[int(u_b * len(variants)) % len(variants)]
    return {
        'scale_regime': scale if scale in SCALE_REGIMES else 'landscape',
        'material': material if material in MATERIALS else 'light',
        'density_regime': density if density in DENSITY_REGIMES else 'medium',
        'composition': composition if composition in COMPOSITIONS else 'immersive',
        'palette_family': palette if palette in PALETTE_FAMILIES else 'free',
        'narrative_arc': arc if arc in NARRATIVE_ARCS else 'Stillness',
        'stillness': round(float(max(0.0, min(0.98, stillness))), 3),
        'matrix_variant': variant or '',
        'auteur_theme_key': intent.get('theme') if intent.get('theme') in AUTEUR_THEMES else None,
    }


def arc_envelope(arc: str, p: float, t: float = 0.0) -> Dict[str, float]:
    """敘事弧時間包絡：p ∈ [0,1] 為全曲進度"""
    p = max(0.0, min(1.0, float(p)))

    def smooth(a: float, b: float, x: float) -> float:
        if b <= a:
            return 1.0 if x >= b else 0.0
        y = max(0.0, min(1.0, (x - a) / (b - a)))
        return y * y * (3.0 - 2.0 * y)

    env = {'density': 1.0, 'brightness': 1.0, 'fog': 1.0, 'dolly_z': 0.0, 'dolly_y': 0.0}
    if arc == 'Emergence':
        k = smooth(0.0, 0.72, p)
        env['density'] = 0.05 + 0.95 * k
        env['brightness'] = 0.30 + 0.70 * k
    elif arc == 'Dissolution':
        k = smooth(0.30, 1.0, p)
        env['density'] = 1.0 - 0.86 * k
        env['brightness'] = 1.0 - 0.60 * k
        env['fog'] = 1.0 + 0.4 * k
    elif arc == 'Descent':
        env['brightness'] = 1.0 - 0.42 * smooth(0.0, 1.0, p)
        env['dolly_y'] = -1.1 * smooth(0.0, 1.0, p)
    elif arc == 'Reveal':
        k = smooth(0.0, 0.55, p)
        env['brightness'] = 0.35 + 0.65 * k
        env['fog'] = 1.6 - 0.9 * k
    elif arc == 'Breathing':
        import math
        b = 0.5 + 0.5 * math.sin(2.0 * math.pi * t / 14.0)
        env['brightness'] = 0.74 + 0.26 * b
        env['density'] = 0.88 + 0.12 * b
    elif arc == 'Approach':
        env['dolly_z'] = 1.7 * smooth(0.0, 1.0, p)
    return env


# ──────────────────────────────────────────────────────────────────────────────
# 6. 世界模型 2D 概念生圖結構化 Prompt 引擎 (World Model Prompt Generator)
# ──────────────────────────────────────────────────────────────────────────────

def generate_world_model_prompt(
    track_title: str,
    album_manifest: Optional[Dict[str, Any]] = None,
    occupied_matrices: Optional[set] = None,
    source_path: Optional[str] = None,
    target_matrix: Optional[str] = None,
) -> Dict[str, Any]:
    """
    為指定曲目生成專屬的世界模型 2D 概念生圖結構化提示詞 (ChatGPT / Nano Banana / Imagen 3)。
    嚴格遵循議會規範：
    [Auteur Theme] + [World Matrix] + [Depth Stratification] + [Atmospheric Physics]
    保持中心虛空、負空間與 1:1 刀鋒銳利大景深。
    """
    intent = resolve_title_intent(track_title, source_path=source_path)
    if target_matrix:
        world_matrix = target_matrix
    else:
        candidates = intent.get('candidates', ['SACRED_CATHEDRAL_NAVE'])
        world_matrix = candidates[0] if candidates else 'SACRED_CATHEDRAL_NAVE'
        if occupied_matrices and world_matrix in occupied_matrices:
            # 改用第二順位候選母體
            for cand in candidates:
                if cand not in occupied_matrices:
                    world_matrix = cand
                    break

    staging = finalize_axes(intent, world_matrix)
    theme_key = staging.get('auteur_theme_key') or 'liminality'
    theme_info = AUTEUR_THEMES.get(theme_key, AUTEUR_THEMES['liminality'])
    palette_key = staging.get('palette_family', 'free')

    # 色彩語意修飾詞
    palette_desc_map = {
        'blue_hour': "deep indigo and sapphire blue hour twilight, cold atmospheric haze",
        'glacial': "sub-zero glacial cyan, frosted obsidian, pale ice crystalline glow",
        'stone_mono': "monochromatic limestone ochre, brutalist concrete texture, desaturated dust",
        'ember': "smoldering deep volcanic ember, muted bronze edge glow, charcoal shadows",
        'void_black': "absolute cosmic obsidian black, ultra-deep negative space, razor-sharp edge rim",
        'verdant': "ancient petrified moss emerald, subtle bioluminescent fungal spores",
        'dawn_gold': "ethereal dawn amber, low-angle horizontal crepuscular sunbeam",
        'abyssal': "midnight abyss navy, hydrodynamic caustic ceiling, deep sea pressure mist",
        'violet_cosmic': "deep ultraviolet nebula dust, interstellar accretion ring, faint starlight",
    }
    palette_desc = palette_desc_map.get(palette_key, "monochromatic cinematic tones, meditative subdued chroma")

    # 母體具象視覺錨點
    matrix_motif_map = {
        "SACRED_CATHEDRAL_NAVE": "monumental gothic pointed rib vaulting, soaring bundle columns, ethereal rose window tracery",
        "CHRONOS_CLOCKWORK_ASTROLABE": "ancient armillary astrolabe rings, brass equatorial gears, central celestial sun sphere",
        "MINIMALIST_LIGHT_CORRIDOR": "brutalist Tadao Ando light corridor, massive fair-faced concrete walls, single vertical slit of divine sunbeam",
        "CYBER_SKYLINE_GRID": "megastructure brutalist skyscraper towers, high-altitude skybridges, delicate communication spires",
        "SOLITARY_HERO": "ancient weathering obelisk monolith, solitary basalt plinth, sharp pyramidion capstone",
        "UNIVERSAL_SACRED_MONOLITH": "stellated sacred octahedron core, floating wireframe icosahedron cage, divine proportion",
        "ALPINE_TOPOGRAPHY": "infinite stratified topographic mountain ridges, receding glacial mist valleys, majestic horizon",
        "ABYSSAL_DEEP_SEA": "underwater hydrothermal vents, ethereal floating bioluminescent organisms, caustic ceiling light",
        "COSMIC_NEBULA": "vast inclined galactic accretion disk, relativistic polar jet beams, pinpoint starry expanse",
        "ATMOSPHERIC_CLIMATE": "curtain-like vertical geomagnetic aurora drapery, high-altitude stratospheric cloud sea",
        "PLANETARY_BODY": "monolithic planetary sphere horizon, ancient ice rings cast in soft shadow, cosmic solitude",
        "BRUTALIST_LABYRINTH": "monolithic concrete labyrinth blocks, heavy cast shadows, contemplative silence",
    }
    matrix_motif = matrix_motif_map.get(world_matrix, f"monumental architectural {world_matrix.lower()} structure")

    # 正向提示詞構建
    prompt = (
        f"Masterpiece cinematic still, {matrix_motif}, {theme_info['manifesto']} "
        f"Scale: {staging['scale_regime']}, Composition: {staging['composition']} with divine golden ratio negative space. "
        f"Depth stratification: microscopic crystal dust in extreme foreground, razor-sharp architectural silhouette in midground focal plane, "
        f"infinite atmospheric horizon in background. "
        f"Lighting: Double Henyey-Greenstein volumetric fog, sharp Tyndall godrays piercing heavy haze, aerial Rayleigh perspective. "
        f"Palette: {palette_desc}. "
        f"Slow cinema aesthetic, Denis Villeneuve and Andrei Tarkovsky cinematography, shot on 65mm IMAX, Hasselblad 80mm f/8, ultra-sharp acutance, photorealistic, 8k"
    )

    # 負向提示詞
    negative_prompt = (
        "cluttered, bright oversaturated colors, neon chaos, cheap 3D video game look, plastic textures, "
        "distorted faces, text, watermark, signature, blurry foreground, motion blur, bad geometry, low resolution"
    )

    return {
        "track_title": track_title,
        "world_matrix": world_matrix,
        "auteur_theme": theme_info['title'],
        "scale_regime": staging['scale_regime'],
        "palette_family": palette_key,
        "narrative_arc": staging['narrative_arc'],
        "prompt": prompt,
        "negative_prompt": negative_prompt,
        "aspect_ratio": "16:9",
        "suggested_models": ["ChatGPT DALL-E 3", "Google Nano Banana / Imagen 3", "Midjourney v6"],
        "depth_stratification": {
            "foreground": "micro-crevices, suspended dust and filaments",
            "midground": f"monumental {world_matrix} core in razor-sharp focus",
            "background": "infinite atmospheric horizon, volumetric Tyndall rays, Rayleigh aerial perspective"
        }
    }


def generate_album_world_prompts(
    track_titles: List[str],
    album_manifest: Optional[Dict[str, Any]] = None
) -> List[Dict[str, Any]]:
    """為整張專輯所有曲目生成零撞臉、多樣性保障的世界模型 2D 概念生圖提示詞清單"""
    prompts = []
    occupied: set = set()
    for title in track_titles:
        p = generate_world_model_prompt(title, album_manifest=album_manifest, occupied_matrices=occupied)
        prompts.append(p)
        occupied.add(p['world_matrix'])
    return prompts

