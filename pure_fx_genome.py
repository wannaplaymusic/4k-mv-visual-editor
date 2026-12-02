# -*- coding: utf-8 -*-
"""
♾️ Pure-FX Infinite Song-Genome Engine (5,000+ 曲目零撞臉自激生成架構)
=====================================================================

問題：初版 `AutonomousPureFXEngine` 僅有 6 組寫死的母題（6 種激勵公式 × 6 組固定 4-FX 堆疊 ×
6 組 RGB 調色盤），且算子呼叫級 DNA 只從 4~5 組靜態 ACES 調色盤抽樣。渲染 5,000+ 首曲目時
必然大規模撞臉。

本模組以「連續參數基因組 + 低差異序列 + 持久化帳本 + 雙層新穎性閘門」取代離散預設：

1. 32 維 R_d (廣義黃金比例 Kronecker) 低差異序列
   u_n = frac(0.5 + n · α)，α_i = φ_d^-(i+1)，φ_d 為 x^(d+1) = x + 1 的正根 (Martin Roberts, 2018)。
   相較亂數抽樣（生日悖論於 √N 首即開始碰撞），R_d 序列在 32 維超立方體內均勻鋪滿，
   第 n 首與前 n-1 首之間保持最大化的最小距離。
2. 基因解碼 (u → Genome)：
   - OKLCH 連續程序化調色盤 (8 種和聲結構 × 連續色相/明度/彩度 × 時間色相漂移)
   - 16 種空間基底場 × 16 種次基底 × 連續空間頻率 / k∈[1..12] 對稱折疊 / 域扭曲 / 各向異性
   - 4 層功能分層 (形態生成 / 流體渦旋 / 光學干涉 / 質感幾何) 有序算子圖 (Ambient 37 款, Kinetic 49 款)
   - 鎖定每曲 DNA 覆寫 (幾何模式 / 尺度 / 對稱軸 / 色彩極性 / 扭曲指數 / 專屬調色盤)
   - 無理數比例 (√質數) 多相潮汐 LFO，單曲內永不循環
   - 6 種曲式段落演化方案 (Intro/Verse/Chorus/Bridge/Outro 算子拓撲相變)
3. 持久化帳本 `assets_cache/pure_fx_genome_ledger.json` (每首僅存 ~0.5KB：序號 + u 向量)：
   - 同一首歌重渲染 → 100% 決定性重現
   - 全域閘門：離散簽名 (算子序列 + 基底對 + 和聲) 在全帳本中絕對唯一
   - 區域閘門：與最近 48 首感知距離 ≥ 門檻、與上一首色相差 ≥ 25°、主基底不同、算子重疊 ≤ 1

本模組僅依賴 numpy (cv2 為可選加速)，不 import post_processor，避免循環依賴。
"""

from __future__ import annotations

import os
import json
import math
import hashlib
import itertools
import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

from pure_fx_semantic_lexicon import (
    resolve_title_intent,
    finalize_axes,
    arc_envelope,
    AUTEUR_THEMES,
    NARRATIVE_ARCS,
    PALETTE_FAMILIES,
    SCALE_REGIMES,
    MATERIALS,
    DENSITY_REGIMES,
    COMPOSITIONS,
)

import numpy as np

try:
    import cv2  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None

logger = logging.getLogger("VisualStudio.PureFXGenome")

GENOME_DIM = 32
DEFAULT_LEDGER_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "assets_cache", "pure_fx_genome_ledger.json"
)

# ──────────────────────────────────────────────────────────────────────────────
# 1. 算子分層圖譜 (Operator Strata)
#    kinetic_only=True 的算子在 Ambient 模式下禁用 (高頻故障 / 硬邊 / 光敏風險)
#    strobe_chroma_invert 完全排除 (ITU-R BT.1702 光敏安全)
# ──────────────────────────────────────────────────────────────────────────────
OPERATOR_STRATA: Dict[str, List[Tuple[str, bool]]] = {
    'A_morphogenesis': [
        ('particle_lenia_life', False), ('physarum_slime_network', False),
        ('reaction_diffusion_growth', False), ('cyclic_cellular_automata', False),
        ('turing_pattern', False), ('chladni_sand_aggregation', False),
        ('boids_flocking_murmuration', False), ('aizawa_attractor_stream', False),
        ('hyper_dimensional_fold', True), ('quantum_tunneling', True),
    ],
    'B_fluid_vortex': [
        ('kelvin_helmholtz_billows', False), ('rayleigh_taylor_plumes', False),
        ('karman_vortex_street', False), ('leapfrog_vortex_rings', False),
        ('marangoni_tears_flow', False), ('acoustic_cavitation_bubbles', False),
        ('gravitational_lensing', False), ('slit_scan_time_warp', False),
        ('clifford_torus', False), ('sedimentation', False),
        ('acid_curl_fluid', True), ('optical_flow_codec_mosh', True),
    ],
    'C_optical': [
        ('thin_film_iridescence', False), ('birefringence_stress_glass', False),
        ('schlieren_thermal_refraction', False), ('prismatic_refraction_prism', False),
        ('anamorphic_streak_flare', False), ('volumetric_caustics', False),
        ('holographic_moire', False), ('lens_defocus', False), ('glow_illumination', False),
        ('ntsc_yiq_chroma_crawl', True), ('hologram_glitch', True),
    ],
    'D_texture_geometry': [
        ('anisotropic_kuwahara_flow', False), ('photochemical_halation_weave', False),
        ('kuwahara_paint', False), ('jfa_geodesic_contour', False),
        ('magnetic_field_lines', False), ('sine_terrain_displacement', False),
        ('delaunay_voronoi_mesh', False), ('latent_hallucination', False),
        ('temporal_feedback', False), ('kaleidoscope', False),
        ('ballistic_laser_shrapnel', True), ('quadtree_adaptive_subdivision', True),
        ('bayer_brutalist_dither', True), ('cyber_wireframe_lidar', True),
        ('voronoi_shatter', True), ('tape_head_drag', True),
    ],
}
STRATA_ORDER = ('A_morphogenesis', 'B_fluid_vortex', 'C_optical', 'D_texture_geometry')
STRATA_PERMUTATIONS = list(itertools.permutations(range(4)))  # 24 種分層順序


def operator_pool(mode: str) -> Dict[str, List[str]]:
    amb = (mode == 'ambient')
    return {
        s: [name for name, kin_only in OPERATOR_STRATA[s] if not (amb and kin_only)]
        for s in STRATA_ORDER
    }


def all_operators(mode: str) -> List[str]:
    pool = operator_pool(mode)
    return [op for s in STRATA_ORDER for op in pool[s]]


# ──────────────────────────────────────────────────────────────────────────────
# 2. 空間基底場 & 和聲結構
# ──────────────────────────────────────────────────────────────────────────────
BASIS_FIELDS = (
    'ganzfeld_dome', 'sugimoto_horizon', 'gaussian_blooms', 'caustic_net',
    'chladni_nodal', 'spiral_arms', 'lissajous_weave', 'voronoi_cells',
    'turing_stripes', 'superformula_blob', 'curl_fbm', 'tyndall_rays',
    'interference_rings', 'moire_lines', 'aurora_curtains', 'nebula_fbm',
)
BASIS_TITLES = (
    '完全光場穹頂', '杉本海平線', '冰川高斯花園', '深海焦散網',
    '克拉尼節線', '星雲旋臂', '李薩如織紋', '沃羅諾伊晶胞',
    '圖靈條紋', '超級公式有機體', '旋度碎形流', '丁達爾光柱',
    '雙源干涉環', '莫爾疊紋', '極光帷幕', '星雲碎形霧',
)

# 每組為 4 色 (deep, mid, glow, accent) 的色相偏移 (度) —— 徹底封殺單色冥想 (Monochrome)，全色譜釋放雙色極與三色寶石和聲
HARMONIES: Tuple[Tuple[str, str, Tuple[float, float, float, float]], ...] = (
    ('bioluminescent_contrast', '螢光撞色', (0.0, 38.0, 175.0, 218.0)),
    ('analogous', '類比漸層', (-25.0, 15.0, 42.0, 180.0)),
    ('complementary', '互補張力', (0.0, 28.0, 180.0, 208.0)),
    ('split_complementary', '分裂互補', (0.0, 42.0, 150.0, 210.0)),
    ('triadic', '三角和聲', (0.0, 120.0, 240.0, 48.0)),
    ('tetradic', '四方和聲', (0.0, 90.0, 180.0, 270.0)),
    ('golden_angle', '黃金角螺旋', (0.0, 137.508, 275.016, 52.524)),
    ('warm_cool_dyad', '冷暖雙極', (0.0, 18.0, 168.0, 45.0)),
)

SECTION_SCHEMES = ('steady', 'rotate', 'swap_reserve', 'breathing', 'mirror', 'migration')
SECTION_INDEX = {
    'intro': 0, 'verse': 1, 'build-up': 2, 'buildup': 2, 'build': 2, 'pre-chorus': 2,
    'chorus': 3, 'drop': 4, 'bridge': 5, 'breakdown': 5, 'outro': 6,
}
LFO_PRIMES = (2.0, 3.0, 5.0, 7.0, 11.0, 13.0, 17.0, 19.0)

# 八大宇宙星系 · 28 座三維世界母體萬神殿 (28 Macro World Mother Matrices Pantheon)
WORLD_MOTHER_MATRICES: Tuple[Tuple[str, str, Tuple[str, ...]], ...] = (
    # 🌲 星系 I：森林、菌菇、孢子與生態系 (Forest, Fungi, Spores & Biosphere)
    ('ANCIENT_FOREST_CANOPY', '🌲 遠古巨木森林與穿林丁達爾母體', (
        'forest', 'woods', 'canopy', 'tree', 'timber', 'redwood', 'pine', 'cedar', 'sylvan',
        'grove', 'wildwood', 'bough', '森林', '巨木', '樹冠', '林間', '松', '杉',
    )),
    ('BIOLUMINESCENT_FUNGAL_GROVE', '🍄 幽光菌菇森林與放射菌褶母體', (
        'mushroom', 'fungal', 'fungi', 'mycelium', 'toadstool', 'cap', 'gill', 'agaric',
        'cordyceps', 'lichen', '菌菇', '蘑菇', '蕈', '菌絲', '靈芝', '螢光菇',
    )),
    ('SPORE_DANDELION_DRIFT', '🫧 微觀蒲公英絨球與懸浮孢子雲母體', (
        'spore', 'dandelion', 'pollen', 'plume', 'pappus', 'seed', 'drifting', 'float',
        'aerosol', 'fluff', '孢子', '蒲公英', '花粉', '絨球', '漂浮', '微塵',
    )),
    ('ORGANIC_BIOMIMETIC', '🌿 黃金葉序花冠與分形藤蔓母體', (
        'organic', 'bio', 'bloom', 'flora', 'fauna', 'moss', 'fern', 'garden', 'root',
        'vine', 'leaf', 'lotus', 'petal', 'botanical', '有機', '花', '藤', '葉', '蓮',
    )),
    ('SAVANNA_FIREFLY_SWARM', '🌾 流螢搖曳草原與椋鳥群飛母體', (
        'firefly', 'swarm', 'murmuration', 'meadow', 'savanna', 'prairie', 'reed', 'grass',
        'flock', 'glowworm', 'field', '流螢', '螢火蟲', '草原', '蘆葦', '麥浪', '群飛',
    )),

    # 🌩️ 星系 II：多元大氣、極光、煙雨、雲海與氣候系 (Atmosphere, Monsoon, Clouds & Climate)
    ('ATMOSPHERIC_CLIMATE', '🌌 極地北極光簾幕與地磁天穹母體', (
        'boreal', 'aurora', 'horizon', 'polar', 'geomagnetic', 'ionosphere', 'northern',
        '極光', '北極光', '磁層',
    )),
    ('BAMBOO_RAIN_RIPPLES', '🎋 煙雨竹林與水面同心漣漪母體', (
        'bamboo', 'rain', 'ripple', 'monsoon', 'drizzle', 'shower', 'puddle', 'pond',
        'raindrop', 'misty', '竹', '竹林', '雨', '漣漪', '煙雨', '聽雨', '甘霖',
    )),
    ('STRATOSPHERIC_CLOUD_DAWN', '☁️ 雲海破曉霞光與平流層積雲母體', (
        'cloud', 'dawn', 'dusk', 'twilight', 'stratus', 'cumulus', 'cirrus', 'sky',
        'daybreak', 'sunset', 'sunrise', 'afterglow', '雲海', '破曉', '霞', '晨曦', '暮光', '雲',
    )),
    ('SUPERCELL_VORTEX_EYE', '🌪️ 超級氣旋風眼與平流層閃電母體', (
        'storm', 'tempest', 'cyclone', 'typhoon', 'hurricane', 'vortex', 'thunder',
        'lightning', 'gale', 'tornado', 'climate', 'wind', '氣旋', '風暴', '雷', '閃電', '颱風', '風眼',
    )),
    ('CRYOGENIC_GLACIER_CAVE', '❄️ 極地霧凇冰洞與六角霜花結晶母體', (
        'glacier', 'ice', 'frost', 'snow', 'winter', 'arctic', 'cryo', 'icicle', 'rime',
        'blizzard', 'frozen', 'tundra', '冰洞', '冰川', '雪', '霜', '霧凇', '極地', '寒冬',
    )),

    # 🏔️ 星系 III：大地、山巒、荒漠與地質系 (Terra, Alpine, Desert & Geology)
    ('ALPINE_TOPOGRAPHY', '🏔️ 山巒等高線與冰川峽谷母體', (
        'overlook', 'mountain', 'ridge', 'peak', 'valley', 'canyon', 'alpine', 'cliff',
        'summit', 'highland', 'sierra', 'fjord', 'plateau', 'crest', '山', '嶺', '谷', '巔', '峽谷',
    )),
    ('AEOLIAN_DESERT_DUNES', '🏜️ 流沙荒漠與風蝕鳴沙母體', (
        'desert', 'dune', 'sand', 'oasis', 'mirage', 'sahara', 'arid', 'caravan', 'nomad',
        'sirocco', '荒漠', '沙漠', '沙丘', '流沙', '鳴沙', '海市蜃樓',
    )),
    ('TECTONIC_MAGMA_VENT', '🌋 地心熔岩裂谷與玄武岩柱母體', (
        'magma', 'lava', 'volcano', 'tectonic', 'obsidian', 'basalt', 'ember', 'ash',
        'caldera', 'geothermal', 'forge', '熔岩', '火山', '岩漿', '地熱', '餘燼', '黑曜石',
    )),
    ('SUBTERRANEAN_GEODE', '💎 地下紫水晶洞與螢石礦脈母體', (
        'geode', 'amethyst', 'quartz', 'gem', 'mineral', 'cavern', 'cave', 'stalactite',
        'fluorite', 'jade', 'emerald', '水晶', '晶洞', '礦脈', '寶石', '鐘乳石', '翡翠',
    )),

    # 🌊 星系 IV：深海幽淵与無垠大洋系 (Abyssal & Pelagic Ocean)
    ('ABYSSAL_DEEP_SEA', '🌊 深海熱泉與生物螢光水母母體', (
        'abyss', 'deep', 'trench', 'submerged', 'medusa', 'jellyfish', 'benthic',
        'hydrothermal', 'coral', 'reef', 'dive', '深海', '海淵', '水母', '珊瑚',
    )),
    ('PELAGIC_OCEAN_SWELL', '🌅 無垠鏡面海平線與潮汐浪湧母體', (
        'ocean', 'sea', 'tide', 'wave', 'swell', 'pelagic', 'coast', 'shore', 'surf',
        'lagoon', 'marine', 'water', 'aqua', 'current', '海平線', '汪洋', '潮汐', '波浪', '海', '洋',
    )),

    # 🌌 星系 V：宇宙星系、星門遺跡與高能天體系 (Cosmos, Stargate & Astrophysics)
    ('COSMIC_NEBULA', '🌌 宇宙星系吸積盤與深空星野母體', (
        'cosmic', 'cosmos', 'star', 'nebula', 'galaxy', 'orbit', 'lunar', 'eclipse',
        'astral', 'void', 'celestial', 'supernova', 'pulsar', 'space', 'universe', '宇宙', '星雲', '銀河',
    )),
    ('DEEP_SPACE_STARGATE', '🛸 深空星門遺跡與超空間折躍母體', (
        'stargate', 'portal', 'wormhole', 'warp', 'hyperdrive', 'relic', 'monolith',
        'gateway', 'ringworld', 'singularity', '星門', '蟲洞', '遺跡', '傳送門', '折躍',
    )),
    ('PLASMA_MAGNETOSPHERE', '🧲 電磁托卡馬克與磁偶極力線母體', (
        'plasma', 'magnetic', 'dipole', 'tokamak', 'flux', 'dynamo', 'ion', 'field',
        'solenoid', 'electromagnetic', '電漿', '磁場', '磁力線', '電磁',
    )),
    ('SOLAR_CORONA_PROMINENCE', '☀️ 恆星日冕磁環與太陽風暴母體', (
        'solar', 'sun', 'corona', 'flare', 'prominence', 'helios', 'stellar', 'radiance',
        'solstice', '日冕', '太陽', '恆星', '日珥', '烈日',
    )),

    # 🔬 星系 VI：微觀量子、基因雙螺旋與聲學物理系 (Microscopic, Genomic & Cymatics)
    ('MICROSCOPIC_QUANTUM', '🔬 微觀量子晶格與神經突觸母體', (
        'quantum', 'micro', 'crystal', 'lattice', 'cell', 'neural', 'synapse', 'molecular',
        'atom', 'photon', 'fractal', 'prism', 'ether', 'matrix', 'node', '微觀', '量子', '晶格', '神經',
    )),
    ('GENOMIC_DOUBLE_HELIX', '🧬 雙螺旋基因鏈與蛋白質摺疊母體', (
        'helix', 'dna', 'rna', 'genome', 'genetic', 'ribosome', 'protein', 'chromosome',
        'codon', 'evolution', '雙螺旋', '基因', '生命密碼',
    )),
    ('CYMATIC_CHLADNI_MANDALA', '🔔 聲學克拉尼駐波與神聖曼陀羅母體', (
        'chladni', 'cymatic', 'mandala', 'resonance', 'harmonic', 'standing', 'vibration',
        'frequency', 'acoustic', 'bell', 'singing', '克拉尼', '駐波', '曼陀羅', '共振', '頌缽',
    )),
    ('QUANTUM_FOAM_SINGULARITY', '⚛️ 普朗克量子泡沫與高維卡拉比-丘流形母體', (
        'planck', 'foam', 'calabi', 'yau', 'string_theory', 'subatomic', 'quark', 'boson',
        'entangle', 'superposition', '量子泡沫', '高維', '流形', '奇點', '糾纏',
    )),

    # 🏛️ 星系 VII：神聖建築、東方枯山水與極簡光廊系 (Sacred, Zen & Minimalist)
    ('SACRED_CATHEDRAL_NAVE', '🏛️ 神聖幾何聖殿與哥德穹頂母體', (
        'cathedral', 'sanctuary', 'temple', 'sacred', 'arch', 'vault', 'cloister',
        'pantheon', 'shrine', 'altar', 'monument', '聖殿', '教堂', '神殿', '穹頂', '迴廊',
    )),
    ('SACRED_MANDALA_CATHEDRAL', '☸️ 神聖曼陀羅蓮花穹頂與黃金幾何聖殿母體', (
        'lotus_dome', 'golden_ratio', 'rose_window', 'sri_yantra', 'flower_of_life',
        '生命之花', '蓮花穹頂', '神聖幾何', '玫瑰窗',
    )),
    ('ZEN_INK_KARE_SANSUI', '⛩️ 東方枯山水與浮空飛白水墨母體', (
        'zen', 'ink', 'calligraphy', 'scroll', 'haiku', 'oriental', 'kyoto', 'garden',
        'meditation', 'taichi', 'tao', '枯山水', '水墨', '書法', '禪', '飛白', '東方',
    )),
    ('MINIMALIST_LIGHT_CORRIDOR', '🚪 極簡幾何光廊與無限鏡廳母體', (
        'corridor', 'minimal', 'turrell', 'ganzfeld', 'infinity', 'hall', 'frame',
        'passage', 'threshold', 'liminal', 'prism', '光廊', '極簡', '鏡廳', '無限', '光門',
    )),

    # 🕰️ 星系 VIII：未來文明、賽博天際與時空星盤系 (Futuristic, Cyber & Horology)
    ('CYBER_SKYLINE_GRID', '🌆 賽博高塔天際線與光纖數據流母體', (
        'skyline', 'cyber', 'metropolis', 'city', 'neon', 'grid', 'tower', 'data',
        'digital', 'network', 'citadel', 'future', '天際線', '賽博', '星城', '高塔', '數據',
    )),
    ('CHRONOS_CLOCKWORK_ASTROLABE', '🕰️ 鐘錶齒輪迷宮與天體渾天星盤母體', (
        'clock', 'clockwork', 'astrolabe', 'orrery', 'chronos', 'pendulum', 'gear',
        'hourglass', 'time', 'epoch', 'celestial_sphere', '星盤', '渾天儀', '鐘錶', '齒輪', '時空', '時間',
    )),

    # 🪐 星系 IX：Collection 01/02 —— 行星本體、閾限建築、深時間與起源終結 (13 座)
    ('PLANETARY_BODY', '🪐 無人行星本體與晝夜交界線母體', (
        'planet', 'saturn', 'moon', 'jupiter', 'neptune', 'terminator', '行星', '土星', '月球', '衛星',
    )),
    ('BRUTALIST_LABYRINTH', '🧱 粗獷混凝土迷宮與地下密室母體', (
        'concrete', 'labyrinth', 'maze', 'brutalist', 'bunker', 'chamber', '混凝土', '迷宮', '密室', '地下',
    )),
    ('PRIMORDIAL_VOID', '⚫ 太初虛空與第一道光母體', (
        'genesis', 'primordial', 'origin', 'nothingness', 'dimension', '太初', '虛空', '起源', '維度',
    )),
    ('VOLUMETRIC_DUST_BEAM', '🔦 懸浮塵埃與方向性體積光束母體', (
        'dust', 'beam', 'fog', 'haze', 'shaft', '塵埃', '光束', '霧', '光柱',
    )),
    ('INFINITE_ARCHIVE', '📚 無限檔案館與漂浮字形母體', (
        'archive', 'library', 'akashic', 'manuscript', 'language', '檔案', '圖書館', '阿卡西', '文字',
    )),
    ('MIRROR_LAKE_HORIZON', '🏞️ 鏡面湖泊與消失的地平線母體', (
        'lake', 'mirror_lake', 'reflection', 'horizon_line', '湖', '倒影', '地平線',
    )),
    ('BLACK_HOLE_ACCRETION', '🕳️ 黑洞事件視界與光子環母體', (
        'blackhole', 'black_hole', 'event_horizon', 'accretion', 'photon_ring', '黑洞', '事件視界', '吸積盤',
    )),
    ('STELLAR_REMNANT', '💫 恆星殘骸與行星狀星雲殼層母體', (
        'remnant', 'white_dwarf', 'planetary_nebula', 'dying_star', '恆星殘骸', '白矮星', '星殼',
    )),
    ('PETRIFIED_SEA', '🪨 石化之海與化石森林母體', (
        'petrified', 'fossil', 'stone_sea', 'fossilized', '石化', '化石', '石海',
    )),
    ('LIMINAL_POOL_ROOM', '🏊 廢棄泳池與無重力房間母體', (
        'pool', 'swimming', 'weightless', 'liminal_room', 'backrooms', '泳池', '無重力', '房間',
    )),
    ('ORBITAL_STATION', '🛰️ 寂靜太空站環形艙母體', (
        'station', 'orbital', 'spacecraft', 'module', '太空站', '軌道站', '艙',
    )),
    ('SOLITARY_HERO', '🌳 荒原孤樹與單一巨物母體', (
        'solitary', 'lone', 'last_tree', 'monolith_hero', '孤樹', '最後一棵', '孤獨',
    )),
    ('GALLERY_PLINTHS', '🖼️ 滅絕色彩博物館展台母體', (
        'museum', 'gallery', 'exhibit', 'plinth', 'extinct', '博物館', '美術館', '展台', '滅絕',
    )),
)

PARTICLE_MORPHOLOGIES: Tuple[Tuple[str, str], ...] = (
    ('starburst_pinpoints', '針尖十字衍射星芒與軌道光絲'),
    ('calligraphic_silk_ribbons', '長曝光絲綢書法流線光脈'),
    ('geodesic_constellation_net', '三維拓撲星群抗鋸齒連線網'),
    ('topographic_contour_ridges', '三維山脈等高線結晶光脊'),
    ('bioluminescent_ring_spores', '生物螢光雙環孢子與柔光觸鬚'),
    ('fungal_gill_canopy_spores', '發光菌褶放射傘脈與懸浮冠毛孢子'),
    ('bamboo_rain_ripple_rings', '煙雨細絲與水面同心擴散漣漪環'),
    ('stargate_astrolabe_arcs', '星門同心刻紋環與渾天儀軌道弧線'),
)

OPTICAL_HALO_SIGNATURES: Tuple[Tuple[str, str], ...] = (
    ('anamorphic_streak', '變形寬銀幕橫向藍金拉絲光斑'),
    ('prismatic_dispersion', '稜鏡色散彩虹光譜折射光暈'),
    ('crepuscular_tyndall', '破曉聖殿穿雲丁達爾體積光束'),
    ('warm_film_halation', '膠片紅外線暖琥珀邊緣柔光'),
    ('bioluminescent_emerald_mist', '森林菌菇幽綠生物螢光漫射霧暈'),
    ('iridescent_ice_birefringence', '極地冰晶雙折射虹彩干涉光暈'),
)


def resolve_song_world_matrix(
    song_key: str,
    index: int = 0,
    u_val: float = 0.5,
    u_sec: float = 0.3,
    recent_matrices: Optional[List[str]] = None,
    source_path: Optional[str] = None
) -> Tuple[str, str, str, str, float]:
    """
    根據歌名語意分析器 (pure_fx_semantic_lexicon) 或 64-bit 決定性基因雜湊指派
    「43 座主世界母體 × 43 座次世界母體嵌合體 (Chimera Hybridization)」，
    提供 43 × 43 = 1,849 種宏觀三維世界結構組合！
    嚴格強制連續曲目若候選母體碰撞時順延至次候選，徹底根除同專輯撞臉現象。
    回傳：(primary_id, primary_title, secondary_id, secondary_title, chimera_blend)
    """
    n_mat = len(WORLD_MOTHER_MATRICES)
    intent = resolve_title_intent(song_key, source_path=source_path)
    candidates = list(intent.get('candidates', []))

    primary_id = None
    if intent.get('manifest_world_matrix'):
        primary_id = str(intent['manifest_world_matrix'])
    elif candidates:
        # 若有近期母體歷史，過濾掉已使用母體以防止連續碰撞 (Rule #1)
        if recent_matrices:
            uncollided = [c for c in candidates if c not in recent_matrices]
            cand_pool = uncollided if uncollided else [m[0] for m in WORLD_MOTHER_MATRICES if m[0] not in recent_matrices]
        else:
            cand_pool = candidates
        
        # 決定性選取候選母體：u_val 與 index
        primary_id = cand_pool[int(u_val * len(cand_pool)) % len(cand_pool)]
    else:
        h_int = int(hashlib.md5(f"{song_key}::{index}".encode('utf-8')).hexdigest()[:8], 16)
        avail = [m[0] for m in WORLD_MOTHER_MATRICES if not recent_matrices or m[0] not in recent_matrices]
        pool = avail if avail else [m[0] for m in WORLD_MOTHER_MATRICES]
        primary_idx = (h_int + index * 11 + int(u_val * 997)) % len(pool)
        primary_id = pool[primary_idx]

    p_title = next((t for m, t, _ in WORLD_MOTHER_MATRICES if m == primary_id), primary_id)

    # 決定次母體 (Secondary Sub-Matrix) 與嵌合混血權重 chimera_blend
    if intent.get('manifest_secondary'):
        s_id = str(intent['manifest_secondary'])
    elif intent.get('chimera'):
        c_pair = intent['chimera']
        s_id = c_pair[1] if c_pair[0] == primary_id else c_pair[0]
    elif len(candidates) >= 2 and candidates[1] != primary_id:
        s_id = candidates[1]
    else:
        h_int = int(hashlib.md5(f"{song_key}::{index}".encode('utf-8')).hexdigest()[:8], 16)
        sec_offset = 1 + ((h_int // 13 + index * 7 + int(u_sec * 991)) % (n_mat - 1))
        p_idx = next((i for i, (m, _, _) in enumerate(WORLD_MOTHER_MATRICES) if m == primary_id), 0)
        s_id = WORLD_MOTHER_MATRICES[(p_idx + sec_offset) % n_mat][0]

    s_title = next((t for m, t, _ in WORLD_MOTHER_MATRICES if m == s_id), s_id)
    chimera_blend = round(0.24 + 0.16 * float(u_sec), 3) if ((int(u_val * 997) + index) % 20 >= 7) else round(0.14 * float(u_sec), 3)
    return primary_id, p_title, s_id, s_title, chimera_blend


def section_to_index(section_name: Optional[str]) -> int:
    key = str(section_name or 'verse').strip().lower()
    if key in SECTION_INDEX:
        return SECTION_INDEX[key]
    for k, v in SECTION_INDEX.items():
        if k in key:
            return v
    return int(hashlib.md5(key.encode('utf-8')).hexdigest()[:4], 16) % 7


# ──────────────────────────────────────────────────────────────────────────────
# 3. 色彩科學：OKLCH → sRGB
# ──────────────────────────────────────────────────────────────────────────────
def oklch_to_srgb255(L: float, C: float, h_deg: float) -> Tuple[int, int, int]:
    h = math.radians(h_deg % 360.0)
    a = C * math.cos(h)
    b = C * math.sin(h)
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    rgb_lin = (
        4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
    )
    out = []
    for c in rgb_lin:
        c = min(1.0, max(0.0, c))
        c = 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055
        out.append(int(round(min(1.0, max(0.0, c)) * 255.0)))
    return out[0], out[1], out[2]


# ──────────────────────────────────────────────────────────────────────────────
# 4. R_d 廣義黃金比例低差異序列
# ──────────────────────────────────────────────────────────────────────────────
def _rd_alpha(dim: int) -> np.ndarray:
    phi = 2.0
    for _ in range(64):
        phi = (1.0 + phi) ** (1.0 / (dim + 1.0))
    return np.array([(1.0 / phi) ** (i + 1) % 1.0 for i in range(dim)], dtype=np.float64)


_RD_ALPHA = _rd_alpha(GENOME_DIM)


def rd_point(n: int, dim: int = GENOME_DIM) -> np.ndarray:
    """第 n 個 R_d 低差異點 (n ≥ 1)，以 Python int 乘法避免大 n 浮點誤差累積"""
    alpha = _RD_ALPHA[:dim]
    return np.mod(0.5 + float(n) * alpha, 1.0)


def _frac(x: float) -> float:
    return x - math.floor(x)


# ──────────────────────────────────────────────────────────────────────────────
# 5. 歌曲基因組
# ──────────────────────────────────────────────────────────────────────────────
class PureFXSongGenome:
    """單曲完整視覺基因組（完全由 u 向量 + mode + audio_fp 決定性解碼）"""

    def __init__(self, song_key: str, index: int, mode: str, u: Sequence[float],
                 audio_fp: Optional[Dict[str, Any]] = None,
                 recent_matrices: Optional[List[str]] = None):
        self.song_key = str(song_key)
        self.index = int(index)
        self.mode = 'kinetic' if mode == 'kinetic' else 'ambient'
        self.u = [round(float(x), 9) for x in u]
        self.audio_fp = dict(audio_fp) if isinstance(audio_fp, dict) else {}
        self._decode(recent_matrices=recent_matrices)

    # ---------- 解碼 ----------
    def _decode(self, recent_matrices: Optional[List[str]] = None):
        u = self.u
        amb = self.mode == 'ambient'
        fp = self.audio_fp

        # (a) OKLCH 調色盤（全面解放 360° 寶石色度飽和度與色相跨度，杜絕跨曲目偏灰或撞色）
        self.base_hue = (u[0] * 360.0 + self.index * 137.507764) % 360.0
        h_idx = int((u[1] * len(HARMONIES) + self.index) % len(HARMONIES))
        self.harmony, self.harmony_title, offsets = HARMONIES[h_idx]
        self.lightness_key = (0.18 + 0.22 * u[2]) if amb else (0.14 + 0.24 * u[2])
        chroma = (0.155 + 0.090 * u[3]) if amb else (0.165 + 0.095 * u[3])
        energy = float(fp.get('energy', 0.5))
        self.chroma = float(chroma * (0.94 + 0.16 * min(1.0, max(0.0, energy))))
        self.hue_drift_deg_per_min = (u[4] - 0.5) * 2.0 * (12.0 if amb else 30.0)
        self.hue_offsets = offsets

        # (b) 激勵基底場
        self.basis_primary = int(u[5] * 16) % 16
        b2 = int(u[6] * 16) % 16
        if b2 == self.basis_primary:
            b2 = (self.basis_primary + 1 + int(u[6] * 97) % 15) % 16
        self.basis_secondary = b2
        self.basis_mix = 0.2 + 0.6 * u[7]
        self.spatial_freq = (0.5 + 2.5 * u[8]) if amb else (0.6 + 3.6 * u[8])
        self.symmetry_k = 1 + int(u[9] * 12) % 12
        self.warp_amp = u[10] * (0.9 if amb else 1.4)
        self.rotation_deg = u[11] * 360.0
        self.anisotropy = (u[12] - 0.5) * 1.2

        # (c) 分層有序算子圖
        pool = operator_pool(self.mode)
        flat = [op for s in STRATA_ORDER for op in pool[s]]
        stack_size = (3 + int(u[13] * 3) % 3) if amb else (4 + int(u[13] * 3) % 3)
        perm = STRATA_PERMUTATIONS[int(u[14] * 24) % 24]
        self.strata_order = [STRATA_ORDER[p] for p in perm]
        stack: List[str] = []
        for i in range(stack_size):
            lst = pool[STRATA_ORDER[perm[i % 4]]]
            j = int(u[15 + i] * len(lst)) % len(lst)
            tries = 0
            while lst[j] in stack and tries < len(lst):
                j = (j + 1) % len(lst)
                tries += 1
            if lst[j] in stack:
                rem = [op for op in flat if op not in stack]
                stack.append(rem[int(u[15 + i] * len(rem)) % len(rem)])
            else:
                stack.append(lst[j])
        self.fx_stack = stack
        rem = [op for op in flat if op not in stack]
        r1 = rem[int(u[21] * len(rem)) % len(rem)]
        rem2 = [op for op in rem if op != r1]
        r2 = rem2[int(u[22] * len(rem2)) % len(rem2)]
        self.fx_reserve = [r1, r2]

        # (d) 每曲鎖定 DNA 覆寫
        self.geometry_mode = int(u[23] * 5) % 5
        self.dna_scale = (0.5 + 2.0 * u[24]) if amb else (0.35 + 3.0 * u[24])
        self.warp_exponent = 0.5 + 2.0 * u[25]
        pol_pool = (0, 3, 4) if amb else (0, 1, 2, 3, 4)
        self.color_polarity = pol_pool[int(u[26] * len(pol_pool)) % len(pol_pool)]
        self.symmetry_axes_idx = int(_frac(u[9] * 5.0) * 6) % 6

        # (e) 時間 / 反饋 / 鏡頭
        bpm = float(fp.get('bpm', 0.0) or 0.0)
        tempo_scale = min(1.4, max(0.7, bpm / 90.0)) if bpm > 0 else 1.0
        self.time_dilation = ((0.03 + 0.10 * u[27]) if amb else (0.45 + 0.80 * u[27])) * tempo_scale
        self.feedback_persistence = (0.50 + 0.35 * u[28]) if amb else (0.35 + 0.40 * u[28])
        self.zoom_rate = (0.0010 + 0.0035 * u[29]) if amb else (0.004 + 0.012 * u[29])
        self.rot_sign = 1.0 if _frac(u[29] * 7.0) > 0.5 else -1.0
        self.rot_amp = (0.04 + 0.10 * _frac(u[29] * 13.0)) if amb else (0.2 + 0.5 * _frac(u[29] * 13.0))

        # (f) 無理數 LFO
        start = int(u[30] * 8) % 8
        primes = [LFO_PRIMES[(start + i * 3) % 8] for i in range(4)]
        base_w = (0.08 + 0.10 * _frac(u[30] * 13.0)) if amb else (0.5 + 1.0 * _frac(u[30] * 13.0))
        self.lfo_freqs = [base_w * math.sqrt(p) / math.sqrt(primes[0]) for p in primes]
        self.lfo_phases = [_frac(u[30] * (17.0 + i * 11.0)) * 2.0 * math.pi for i in range(4)]
        self.lfo_primes = primes

        # (g) 曲式演化 / 粒子 / 28 座三維世界母體 × 雙重嵌合體 / 8 款粒子圖元 / 6 款光學光暈簽名
        self.section_scheme = SECTION_SCHEMES[int(u[31] * 6) % 6]
        self.particle_density = (0.78 + 0.22 * _frac(u[31] * 7.0)) if amb else (0.82 + 0.18 * _frac(u[31] * 7.0))
        (
            self.world_matrix,
            self.world_matrix_title,
            self.secondary_world_matrix,
            self.secondary_world_matrix_title,
            self.chimera_blend,
        ) = resolve_song_world_matrix(
            self.song_key, self.index, u[5], u[6], recent_matrices=recent_matrices,
            source_path=self.audio_fp.get('source_path') or self.audio_fp.get('audio_path')
        )
        # 依 43 座世界母體預設最佳粒子圖元與光暈，同時支援基因多樣化變異
        matrix_default_morph = {
            'ANCIENT_FOREST_CANOPY': 5,        # fungal_gill_canopy_spores
            'BIOLUMINESCENT_FUNGAL_GROVE': 5,  # fungal_gill_canopy_spores
            'SPORE_DANDELION_DRIFT': 5,        # fungal_gill_canopy_spores
            'ORGANIC_BIOMIMETIC': 1,           # calligraphic_silk_ribbons
            'SAVANNA_FIREFLY_SWARM': 4,        # bioluminescent_ring_spores
            'ATMOSPHERIC_CLIMATE': 1,          # calligraphic_silk_ribbons
            'BAMBOO_RAIN_RIPPLES': 6,          # bamboo_rain_ripple_rings
            'STRATOSPHERIC_CLOUD_DAWN': 1,     # calligraphic_silk_ribbons
            'SUPERCELL_VORTEX_EYE': 2,         # geodesic_constellation_net
            'CRYOGENIC_GLACIER_CAVE': 2,       # geodesic_constellation_net
            'ALPINE_TOPOGRAPHY': 3,            # topographic_contour_ridges
            'AEOLIAN_DESERT_DUNES': 3,         # topographic_contour_ridges
            'TECTONIC_MAGMA_VENT': 3,          # topographic_contour_ridges
            'SUBTERRANEAN_GEODE': 2,           # geodesic_constellation_net
            'ABYSSAL_DEEP_SEA': 4,             # bioluminescent_ring_spores
            'PELAGIC_OCEAN_SWELL': 6,          # bamboo_rain_ripple_rings
            'COSMIC_NEBULA': 0,                # starburst_pinpoints
            'DEEP_SPACE_STARGATE': 7,          # stargate_astrolabe_arcs
            'PLASMA_MAGNETOSPHERE': 7,         # stargate_astrolabe_arcs
            'SOLAR_CORONA_PROMINENCE': 0,      # starburst_pinpoints
            'MICROSCOPIC_QUANTUM': 2,          # geodesic_constellation_net
            'GENOMIC_DOUBLE_HELIX': 2,         # geodesic_constellation_net
            'CYMATIC_CHLADNI_MANDALA': 7,      # stargate_astrolabe_arcs
            'SACRED_CATHEDRAL_NAVE': 2,        # geodesic_constellation_net
            'ZEN_INK_KARE_SANSUI': 1,          # calligraphic_silk_ribbons
            'MINIMALIST_LIGHT_CORRIDOR': 2,    # geodesic_constellation_net
            'CYBER_SKYLINE_GRID': 2,           # geodesic_constellation_net
            'CHRONOS_CLOCKWORK_ASTROLABE': 7,  # stargate_astrolabe_arcs
            'QUANTUM_FOAM_SINGULARITY': 2,     # geodesic_constellation_net
            'SACRED_MANDALA_CATHEDRAL': 7,     # stargate_astrolabe_arcs
            'PLANETARY_BODY': 0,               # starburst_pinpoints
            'BRUTALIST_LABYRINTH': 3,          # topographic_contour_ridges
            'PRIMORDIAL_VOID': 0,              # starburst_pinpoints
            'VOLUMETRIC_DUST_BEAM': 5,         # fungal_gill_canopy_spores
            'INFINITE_ARCHIVE': 2,             # geodesic_constellation_net
            'MIRROR_LAKE': 6,                  # bamboo_rain_ripple_rings
            'BLACK_HOLE_ACCRETION': 7,         # stargate_astrolabe_arcs
            'STELLAR_REMNANT': 0,              # starburst_pinpoints
            'PETRIFIED_SEA': 3,                # topographic_contour_ridges
            'LIMINAL_POOL': 6,                 # bamboo_rain_ripple_rings
            'ORBITAL_STATION': 7,              # stargate_astrolabe_arcs
            'SOLITARY_HERO': 1,                # calligraphic_silk_ribbons
            'GALLERY_PLINTHS': 2,              # geodesic_constellation_net
        }.get(self.world_matrix, int(u[23] * len(PARTICLE_MORPHOLOGIES)) % len(PARTICLE_MORPHOLOGIES))
        self.particle_morphology, self.particle_morphology_title = PARTICLE_MORPHOLOGIES[matrix_default_morph]

        matrix_default_halo = {
            'ANCIENT_FOREST_CANOPY': 2,        # crepuscular_tyndall
            'BIOLUMINESCENT_FUNGAL_GROVE': 4,  # bioluminescent_emerald_mist
            'SPORE_DANDELION_DRIFT': 4,        # bioluminescent_emerald_mist
            'ORGANIC_BIOMIMETIC': 3,           # warm_film_halation
            'SAVANNA_FIREFLY_SWARM': 3,        # warm_film_halation
            'ATMOSPHERIC_CLIMATE': 1,          # prismatic_dispersion
            'BAMBOO_RAIN_RIPPLES': 4,          # bioluminescent_emerald_mist
            'STRATOSPHERIC_CLOUD_DAWN': 3,     # warm_film_halation
            'SUPERCELL_VORTEX_EYE': 0,         # anamorphic_streak
            'CRYOGENIC_GLACIER_CAVE': 5,       # iridescent_ice_birefringence
            'ALPINE_TOPOGRAPHY': 2,            # crepuscular_tyndall
            'AEOLIAN_DESERT_DUNES': 3,         # warm_film_halation
            'TECTONIC_MAGMA_VENT': 3,          # warm_film_halation
            'SUBTERRANEAN_GEODE': 5,           # iridescent_ice_birefringence
            'ABYSSAL_DEEP_SEA': 2,             # crepuscular_tyndall
            'PELAGIC_OCEAN_SWELL': 0,          # anamorphic_streak
            'COSMIC_NEBULA': 0,                # anamorphic_streak
            'DEEP_SPACE_STARGATE': 0,          # anamorphic_streak
            'PLASMA_MAGNETOSPHERE': 1,         # prismatic_dispersion
            'SOLAR_CORONA_PROMINENCE': 3,      # warm_film_halation
            'MICROSCOPIC_QUANTUM': 1,          # prismatic_dispersion
            'GENOMIC_DOUBLE_HELIX': 1,         # prismatic_dispersion
            'CYMATIC_CHLADNI_MANDALA': 5,      # iridescent_ice_birefringence
            'SACRED_CATHEDRAL_NAVE': 2,        # crepuscular_tyndall
            'ZEN_INK_KARE_SANSUI': 3,          # warm_film_halation
            'MINIMALIST_LIGHT_CORRIDOR': 2,    # crepuscular_tyndall
            'CYBER_SKYLINE_GRID': 0,           # anamorphic_streak
            'CHRONOS_CLOCKWORK_ASTROLABE': 0,  # anamorphic_streak
            'QUANTUM_FOAM_SINGULARITY': 1,     # prismatic_dispersion
            'SACRED_MANDALA_CATHEDRAL': 2,     # crepuscular_tyndall
            'PLANETARY_BODY': 0,               # anamorphic_streak
            'BRUTALIST_LABYRINTH': 2,          # crepuscular_tyndall
            'PRIMORDIAL_VOID': 0,              # anamorphic_streak
            'VOLUMETRIC_DUST_BEAM': 2,         # crepuscular_tyndall
            'INFINITE_ARCHIVE': 3,             # warm_film_halation
            'MIRROR_LAKE': 1,                  # prismatic_dispersion
            'BLACK_HOLE_ACCRETION': 0,         # anamorphic_streak
            'STELLAR_REMNANT': 1,              # prismatic_dispersion
            'PETRIFIED_SEA': 5,                # iridescent_ice_birefringence
            'LIMINAL_POOL': 4,                 # bioluminescent_emerald_mist
            'ORBITAL_STATION': 0,              # anamorphic_streak
            'SOLITARY_HERO': 2,                # crepuscular_tyndall
            'GALLERY_PLINTHS': 3,              # warm_film_halation
        }.get(self.world_matrix, int(u[26] * len(OPTICAL_HALO_SIGNATURES)) % len(OPTICAL_HALO_SIGNATURES))
        self.optical_halo, self.optical_halo_title = OPTICAL_HALO_SIGNATURES[matrix_default_halo]

        # 解碼 6 大全新美學基因維度 (空間尺度 / 材質光學 / 粒子密度 / 幾何構圖 / 色彩族系 / 敘事弧)
        intent = resolve_title_intent(self.song_key)
        axes = finalize_axes(intent, self.world_matrix, u_a=u[24], u_b=u[25])
        self.scale_regime = axes['scale_regime']
        self.material = axes['material']
        self.density_regime = axes['density_regime']
        self.composition = axes['composition']
        self.palette_family = axes['palette_family']
        self.narrative_arc = axes['narrative_arc']
        self.stillness = axes['stillness']
        self.matrix_variant = axes['matrix_variant']
        self.auteur_theme_key = axes.get('auteur_theme_key')

        # (h) 身分與簽名
        self.signature = f"{'|'.join(self.fx_stack)}#{self.basis_primary}-{self.basis_secondary}#{self.harmony}#{self.world_matrix}x{self.secondary_world_matrix}"
        raw = f"{self.song_key}|{self.index}|{self.mode}".encode('utf-8')
        self.genome_id = "PFX-" + hashlib.sha256(raw).hexdigest()[:12].upper()
        self.basis_title = f"{BASIS_TITLES[self.basis_primary]} × {BASIS_TITLES[self.basis_secondary]}"
        chimera_tag = f" ⊕ {self.secondary_world_matrix_title}" if self.chimera_blend >= 0.20 else ""
        self.title = f"{self.world_matrix_title}{chimera_tag} · {self.basis_title} · {self.harmony_title}"

    # ---------- 色彩 ----------
    def palette_oklch(self, t: float = 0.0) -> List[Tuple[float, float, float]]:
        drift = self.hue_drift_deg_per_min * (t / 60.0)
        L0, C = self.lightness_key, self.chroma
        fam = getattr(self, 'palette_family', 'free')
        base_h = self.base_hue
        offsets = list(self.hue_offsets)
        if fam == 'blue_hour':
            base_h = 230.0 + (self.base_hue % 20.0) - 10.0
            offsets = [0.0, 15.0, 30.0, 195.0]
            C = min(0.12, C)
        elif fam in ('stone_mono', 'concrete_mono'):
            C = max(0.12, C * 0.45)
            offsets = [0.0, 32.0, 180.0, 215.0]
        elif fam == 'glacial':
            base_h = 205.0 + (self.base_hue % 20.0) - 10.0
            offsets = [0.0, 12.0, -18.0, 180.0]
            C = min(0.14, C * 0.7)
        elif fam == 'ember':
            base_h = 28.0 + (self.base_hue % 20.0) - 10.0
            offsets = [0.0, 15.0, 35.0, -15.0]
        elif fam == 'void_black':
            L0 = max(0.04, L0 * 0.45)
            C = min(0.05, C * 0.3)
            offsets = [0.0, 10.0, 20.0, 180.0]
        elif fam == 'extinct':
            base_h = 45.0 + (self.base_hue % 30.0)
            C = min(0.08, C * 0.4)
            offsets = [0.0, 25.0, -25.0, 180.0]
        elif fam == 'mineral':
            C = max(0.15, min(0.24, C * 1.2))

        Ls = (max(0.08, L0 * 0.55), min(0.72, L0 + 0.26), min(0.88, L0 + 0.52), min(0.85, L0 + 0.46))
        Cs = (C * 0.65, C * 1.15, C * 1.32, C * 1.42)
        cap = 0.245 if self.mode == 'ambient' else 0.275
        return [
            (min(0.94, Ls[i]), min(cap, Cs[i]), (base_h + offsets[i] + drift) % 360.0)
            for i in range(4)
        ]

    def palette_rgb(self, t: float = 0.0) -> np.ndarray:
        return np.array([oklch_to_srgb255(*c) for c in self.palette_oklch(t)], dtype=np.float32)

    # ---------- 段落演化 ----------
    def stack_for_section(self, section_name: Optional[str]) -> List[str]:
        s = section_to_index(section_name)
        stack = list(self.fx_stack)
        n = len(stack)
        scheme = self.section_scheme
        if scheme == 'rotate':
            k = s % n
            stack = stack[k:] + stack[:k]
        elif scheme == 'swap_reserve':
            if s % 2 == 1:
                stack[s % n] = self.fx_reserve[(s // 2) % 2]
        elif scheme == 'breathing':
            if s in (0, 5, 6):
                stack = stack[:max(2, n - 1)]
            elif s in (3, 4):
                stack = stack + [self.fx_reserve[0]]
        elif scheme == 'mirror':
            if s % 2 == 0:
                stack = stack[::-1]
        elif scheme == 'migration':
            stack[s % n] = self.fx_reserve[(s // 2) % 2]
            k = s % n
            stack = stack[k:] + stack[:k]
        return stack

    # ---------- 潮汐權重 ----------
    def tidal_weights(self, t: float, n_ops: int, feats: Dict[str, Any], depth: float = 0.8,
                      is_beat: bool = False, beat_energy: float = 0.4) -> List[float]:
        keys = ('sub_bass', 'harmonic', 'ethereal', 'centroid')
        out = []
        for i in range(n_ops):
            w_i = self.lfo_freqs[i % 4] * (1.0 + 0.137 * (i // 4))
            ph = self.lfo_phases[i % 4] + 0.9 * (i // 4)
            feat = float(feats.get(keys[i % 4], 0.5))
            lfo = math.sin(t * w_i + ph)
            if self.mode == 'ambient':
                w = (0.52 + 0.43 * lfo) * (0.7 + 0.3 * feat) * depth
                out.append(float(min(1.15, max(0.18, w))))
            else:
                boost = 0.35 * beat_energy if is_beat else 0.0
                w = (0.6 + 0.25 * lfo + 0.3 * feat + boost) * depth
                out.append(float(min(1.35, max(0.20, w))))
        return out

    # ---------- 算子 DNA 覆寫 ----------
    def dna_overrides(self, op_idx: int, section_name: Optional[str], t: float = 0.0) -> Dict[str, Any]:
        s = section_to_index(section_name)
        evolve = 0 if self.section_scheme == 'steady' else s
        sym_choices = (1, 2, 3, 4, 6, 8)
        pal = self.palette_rgb(t)
        shift = op_idx % 4
        pal = np.roll(pal, -shift, axis=0) if shift else pal
        pol_pool = (0, 3, 4) if self.mode == 'ambient' else (0, 1, 2, 3, 4)
        pol = pol_pool[(pol_pool.index(self.color_polarity) + op_idx) % len(pol_pool)]
        return {
            'geometry_mode': (self.geometry_mode + op_idx + evolve) % 5,
            'scale_factor': float(self.dna_scale * (0.8 + 0.4 * _frac(op_idx * 0.6180339887))),
            'rotation_angle': float((self.rotation_deg + op_idx * 137.508 + t * 2.0 * self.rot_sign) % 360.0),
            'symmetry_axes': sym_choices[(self.symmetry_axes_idx + op_idx) % 6],
            'color_polarity': pol,
            'warp_exponent': float(self.warp_exponent),
            'chroma_shift': float(0.01 + 0.03 * self.u[3]) if self.mode == 'ambient' else float(0.04 + 0.12 * self.u[3]),
            'palette': pal,
            'seed': int(hashlib.md5(f"{self.genome_id}:{op_idx}:{s}".encode()).hexdigest()[:7], 16),
        }

    def variant_index(self, op_idx: int, section_name: Optional[str]) -> int:
        evolve = 0 if self.section_scheme == 'steady' else section_to_index(section_name)
        return (self.geometry_mode + op_idx * 2 + evolve) % 5

    # ---------- 感知向量 / 序列化 ----------
    def perceptual_vector(self) -> np.ndarray:
        h = math.radians(self.base_hue)
        u = self.u
        return np.array([
            0.5 + 0.5 * math.cos(h), 0.5 + 0.5 * math.sin(h), u[2], u[3], u[8], u[10],
            (self.symmetry_k - 1) / 11.0, u[27],
        ], dtype=np.float64)

    def to_dict(self) -> Dict[str, Any]:
        return {
            'genome_id': self.genome_id, 'song_key': self.song_key, 'index': self.index,
            'mode': self.mode, 'title': self.title, 'u': [round(x, 7) for x in self.u],
            'audio_fp': self.audio_fp, 'signature': self.signature,
            'world_matrix': self.world_matrix, 'world_matrix_title': self.world_matrix_title,
            'secondary_world_matrix': self.secondary_world_matrix,
            'secondary_world_matrix_title': self.secondary_world_matrix_title,
            'chimera_blend': self.chimera_blend,
            'particle_morphology': self.particle_morphology,
            'optical_halo': self.optical_halo,
            'scale_regime': getattr(self, 'scale_regime', 'landscape'),
            'material': getattr(self, 'material', 'light'),
            'density_regime': getattr(self, 'density_regime', 'medium'),
            'composition': getattr(self, 'composition', 'immersive'),
            'palette_family': getattr(self, 'palette_family', 'free'),
            'narrative_arc': getattr(self, 'narrative_arc', 'Stillness'),
            'stillness': getattr(self, 'stillness', 0.5),
            'matrix_variant': getattr(self, 'matrix_variant', ''),
            'auteur_theme_key': getattr(self, 'auteur_theme_key', None),
            'fx_stack': list(self.fx_stack), 'fx_reserve': list(self.fx_reserve),
            'basis': [BASIS_FIELDS[self.basis_primary], BASIS_FIELDS[self.basis_secondary]],
            'harmony': self.harmony, 'palette_oklch': [list(map(lambda v: round(v, 4), c)) for c in self.palette_oklch()],
            'palette_rgb': self.palette_rgb().astype(int).tolist(),
            'symmetry_k': self.symmetry_k, 'section_scheme': self.section_scheme,
            'time_dilation': round(self.time_dilation, 4),
            'lfo_primes': self.lfo_primes,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> 'PureFXSongGenome':
        return cls(d['song_key'], d['index'], d.get('mode', 'ambient'), d['u'], d.get('audio_fp'))

    def summary_text(self) -> str:
        scale = getattr(self, 'scale_regime', 'landscape')
        mat = getattr(self, 'material', 'light')
        dens = getattr(self, 'density_regime', 'medium')
        comp = getattr(self, 'composition', 'immersive')
        pal = getattr(self, 'palette_family', 'free')
        arc = getattr(self, 'narrative_arc', 'Stillness')
        return (f"🧬 {self.genome_id} #{self.index:05d} · {self.title}\n"
                f"世界母體: {self.world_matrix_title} ⊕ {self.secondary_world_matrix_title} ({self.chimera_blend:.2f}) · "
                f"粒子圖元: {self.particle_morphology_title} · 光暈: {self.optical_halo_title}\n"
                f"維度: {scale} · 材質: {mat} · 密度: {dens} · 構圖: {comp} · 色系: {pal} · 敘事弧: {arc}\n"
                f"算子鏈 [{self.section_scheme}]: {' → '.join(self.fx_stack)}  (+後備 {', '.join(self.fx_reserve)})\n"
                f"基底 {BASIS_FIELDS[self.basis_primary]}⊕{BASIS_FIELDS[self.basis_secondary]} · k={self.symmetry_k} · "
                f"H={self.base_hue:.1f}° C={self.chroma:.3f} · κ={self.time_dilation:.3f} · LFO √{'/√'.join(str(int(p)) for p in self.lfo_primes)}")


# ──────────────────────────────────────────────────────────────────────────────
# 6. 持久化帳本
# ──────────────────────────────────────────────────────────────────────────────
class PureFXGenomeLedger:
    RECENT_WINDOW = 48

    def __init__(self, path: Optional[str] = DEFAULT_LEDGER_PATH, persist: bool = True):
        self.path = path
        self.persist = bool(persist and path)
        self.entries: List[Dict[str, Any]] = []
        self._by_key: Dict[str, Dict[str, Any]] = {}
        self._signatures: set = set()
        self._recent: List[Tuple[np.ndarray, Dict[str, Any]]] = []
        self.max_index = 0
        if self.persist:
            self._load()

    @staticmethod
    def _k(song_key: str, mode: str) -> str:
        return f"{mode}::{song_key}"

    def _load(self):
        try:
            if self.path and os.path.exists(self.path):
                with open(self.path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                for e in data.get('entries', []) if isinstance(data, dict) else []:
                    self._index_entry(e)
        except Exception as e:
            logger.warning(f"Genome ledger load failed, starting fresh: {e}")

    def _index_entry(self, e: Dict[str, Any], genome: Optional[PureFXSongGenome] = None):
        full_k = self._k(e['k'], e['m'])
        if full_k in self._by_key:
            self.entries = [x for x in self.entries if self._k(x['k'], x['m']) != full_k]
        self.entries.append(e)
        self._by_key[full_k] = e
        self._signatures.add(e['s'])
        self.max_index = max(self.max_index, int(e['n']))
        if genome is None:
            try:
                genome = PureFXSongGenome(e['k'], e['n'], e['m'], e['u'], e.get('a'))
            except Exception:
                return
        self._recent.append((genome.perceptual_vector(), {
            'hue': genome.base_hue,
            'basis': genome.basis_primary,
            'stack': set(genome.fx_stack),
            'mode': genome.mode,
            'world_matrix': genome.world_matrix,
            'secondary_world_matrix': genome.secondary_world_matrix,
            'optical_halo': getattr(genome, 'optical_halo', 'anamorphic_streak'),
            'composition': getattr(genome, 'composition', 'immersive'),
            'palette_family': getattr(genome, 'palette_family', 'free'),
            'scale_regime': getattr(genome, 'scale_regime', 'landscape'),
        }))
        if len(self._recent) > self.RECENT_WINDOW:
            self._recent.pop(0)

    def __len__(self) -> int:
        return len(self.entries)

    def lookup(self, song_key: str, mode: str) -> Optional[Dict[str, Any]]:
        return self._by_key.get(self._k(song_key, mode))

    def has_signature(self, sig: str) -> bool:
        return sig in self._signatures

    def recent(self, mode: str) -> List[Tuple[np.ndarray, Dict[str, Any]]]:
        return [r for r in self._recent if r[1]['mode'] == mode]

    def register(self, genome: PureFXSongGenome, save: bool = True):
        e = {'k': genome.song_key, 'n': genome.index, 'm': genome.mode,
             'u': [round(x, 9) for x in genome.u], 's': genome.signature, 'id': genome.genome_id}
        if genome.audio_fp:
            e['a'] = genome.audio_fp
        self._index_entry(e, genome)
        if save:
            self.save()

    def save(self):
        if not self.persist:
            return
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump({'version': 1, 'dim': GENOME_DIM, 'entries': self.entries}, f,
                          ensure_ascii=False, separators=(',', ':'))
            os.replace(tmp, self.path)
        except Exception as e:
            logger.warning(f"Genome ledger save failed: {e}")


# ──────────────────────────────────────────────────────────────────────────────
# 7. 基因組合成器 (含雙層新穎性閘門)
# ──────────────────────────────────────────────────────────────────────────────
class PureFXGenomeComposer:
    MIN_RECENT_DISTANCE = 0.10      # 與最近 48 首的最小正規化感知距離
    MIN_HUE_DELTA_PREV = 48.0       # 與上一首主色相差 (度)
    MAX_STACK_OVERLAP_PREV = 1      # 與上一首共享算子上限
    MAX_ATTEMPTS = 512

    def __init__(self, ledger: Optional[PureFXGenomeLedger] = None):
        self.ledger = ledger
        self.last_attempts = 0

    @staticmethod
    def canonical_song_key(audio_path: str) -> str:
        """以檔名 + 檔案大小形成穩定曲目鍵 (搬移資料夾不影響重現)"""
        base = os.path.basename(str(audio_path))
        try:
            size = os.path.getsize(audio_path)
        except Exception:
            size = 0
        return f"{base}::{size}"

    @staticmethod
    def _hue_delta(a: float, b: float) -> float:
        d = abs(a - b) % 360.0
        return min(d, 360.0 - d)

    def _passes_gate(self, g: PureFXSongGenome) -> Tuple[bool, float]:
        if self.ledger is None:
            return True, 1.0
        if self.ledger.has_signature(g.signature):
            return False, 0.0
        recent = self.ledger.recent(g.mode)
        if not recent:
            return True, 1.0
        pv = g.perceptual_vector()
        mat = np.stack([r[0] for r in recent])
        dmin = float(np.min(np.linalg.norm(mat - pv[None, :], axis=1)) / math.sqrt(len(pv)))
        prev = recent[-1][1]
        # 嚴格強制最近 12 首歌的主世界母體絕不重複、最近 6 首歌的次世界母體不重複，且與最近 4 首歌維持顯著色相跨度
        recent_wms = {r[1].get('world_matrix') for r in recent[-12:] if r[1].get('world_matrix')}
        recent_sec_wms = {r[1].get('secondary_world_matrix') for r in recent[-6:] if r[1].get('secondary_world_matrix')}
        recent_halos = [r[1].get('optical_halo') for r in recent[-3:] if r[1].get('optical_halo')]
        recent_comps = [r[1].get('composition') for r in recent[-3:] if r[1].get('composition')]
        hue_far_enough = all(self._hue_delta(g.base_hue, r[1].get('hue', 0.0)) >= 32.0 for r in recent[-4:])
        
        # 嚴格防撞矩陣：連續曲目絕不可使用相同光學光暈、幾何構圖或相同色系家族
        ok_halo = not recent_halos or g.optical_halo != recent_halos[-1]
        ok_comp = not recent_comps or g.composition != recent_comps[-1]
        ok_pal = (not prev.get('palette_family') or g.palette_family == 'free'
                  or prev.get('palette_family') == 'free' or g.palette_family != prev.get('palette_family'))

        ok = (
            dmin >= self.MIN_RECENT_DISTANCE
            and self._hue_delta(g.base_hue, prev['hue']) >= self.MIN_HUE_DELTA_PREV
            and hue_far_enough
            and g.basis_primary != prev['basis']
            and len(set(g.fx_stack) & prev['stack']) <= self.MAX_STACK_OVERLAP_PREV
            and g.world_matrix not in recent_wms
            and g.world_matrix != prev.get('secondary_world_matrix')
            and g.secondary_world_matrix not in recent_sec_wms
            and ok_halo
            and ok_comp
            and ok_pal
        )
        return ok, dmin

    def compose(self, song_key: str, mode: str = 'ambient',
                audio_fp: Optional[Dict[str, Any]] = None, save: bool = True) -> PureFXSongGenome:
        mode = 'kinetic' if mode == 'kinetic' else 'ambient'
        song_key = str(song_key)

        # 無帳本：以 SHA-256 決定序列位置 (仍為決定性，但不保證全域去重)
        if self.ledger is None:
            n = int(hashlib.sha256(f"{mode}|{song_key}".encode('utf-8')).hexdigest()[:8], 16) + 1
            self.last_attempts = 1
            return PureFXSongGenome(song_key, n, mode, rd_point(n), audio_fp)

        # 重渲染：若帳本中已有該曲目且符合 30 母體簽名格式與無碰撞規範，則 100% 決定性重現；否則自動升級去重
        hit = self.ledger.lookup(song_key, mode)
        if hit is not None and str(hit.get('s', '')).count('#') >= 3:
            self.last_attempts = 0
            merged_fp = dict(hit.get('a') or {})
            if isinstance(audio_fp, dict):
                merged_fp.update(audio_fp)
            return PureFXSongGenome(hit['k'], hit['n'], hit['m'], hit['u'], merged_fp)

        n = self.ledger.max_index + 1
        best: Optional[Tuple[float, PureFXSongGenome]] = None
        recent_entries = self.ledger.recent(mode)
        recent_wms = [r[1].get('world_matrix') for r in recent_entries[-12:] if r[1].get('world_matrix')]
        for attempt in range(self.MAX_ATTEMPTS):
            g = PureFXSongGenome(song_key, n + attempt, mode, rd_point(n + attempt), audio_fp, recent_matrices=recent_wms)
            ok, dmin = self._passes_gate(g)
            if ok:
                self.last_attempts = attempt + 1
                self.ledger.register(g, save=save)
                return g
            if not self.ledger.has_signature(g.signature) and (best is None or dmin > best[0]):
                best = (dmin, g)
        # 極端情況：取最遠且簽名唯一者
        self.last_attempts = self.MAX_ATTEMPTS
        g = best[1] if best else PureFXSongGenome(song_key, n + self.MAX_ATTEMPTS, mode,
                                                  rd_point(n + self.MAX_ATTEMPTS), audio_fp, recent_matrices=recent_wms)
        self.ledger.register(g, save=save)
        return g


def estimate_combinatorial_space(mode: str = 'ambient') -> Dict[str, float]:
    """離散組合空間估算 (不含連續參數；連續參數使實際空間為不可數)"""
    pool = operator_pool(mode)
    sizes = (3, 4, 5) if mode == 'ambient' else (4, 5, 6)
    stacks = 0
    for perm in STRATA_PERMUTATIONS:
        for k in sizes:
            prod = 1
            used: Dict[int, int] = {}
            for i in range(k):
                s = perm[i % 4]
                avail = len(pool[STRATA_ORDER[s]]) - used.get(s, 0)
                prod *= max(1, avail)
                used[s] = used.get(s, 0) + 1
            stacks += prod
    basis_pairs = 16 * 15
    discrete = stacks * basis_pairs * len(HARMONIES) * len(SECTION_SCHEMES) * 12 * 5
    return {
        'operators': float(len(all_operators(mode))),
        'ordered_stacks': float(stacks),
        'discrete_worlds': float(discrete),
    }


# ──────────────────────────────────────────────────────────────────────────────
# 8. 參數化超流形激勵合成器 (取代 6 種寫死激勵公式)
# ──────────────────────────────────────────────────────────────────────────────
class GenomeExcitationSynthesizer:
    def __init__(self, genome: PureFXSongGenome):
        self.genome = genome
        self._grid = None
        rng = np.random.RandomState(int(genome.genome_id[4:12], 16) % (2 ** 31 - 1))
        self._vor_pts = rng.uniform(-0.9, 0.9, (7, 2)).astype(np.float32)
        self._vor_w = rng.uniform(0.05, 0.22, (7, 2)).astype(np.float32)
        self._sf = rng.uniform(0.0, 1.0, 4)

    def _get_grid(self, dw: int, dh: int):
        if self._grid is None or self._grid[0] != (dw, dh):
            ys, xs = np.mgrid[0:dh, 0:dw].astype(np.float32)
            aspect = dw / float(dh)
            xn = ((xs / float(dw)) * 2.0 - 1.0) * aspect
            yn = (ys / float(dh)) * 2.0 - 1.0
            self._grid = ((dw, dh), xn, yn)
        return self._grid[1], self._grid[2]

    def _basis(self, idx: int, x, y, r, a, t: float, f: float, feats: Dict[str, float]):
        sb = feats.get('sub_bass', 0.5)
        hm = feats.get('harmonic', 0.5)
        et = feats.get('ethereal', 0.6)
        if idx == 0:    # ganzfeld_dome
            return np.exp(-(r * r) / (1.2 + 0.4 * sb)) * 0.7 + 0.3 * (0.5 + 0.5 * np.sin(y * f * 0.8 - t * 0.4))
        if idx == 1:    # sugimoto_horizon
            hz = 1.0 / (1.0 + np.exp(-(y - 0.12 * math.sin(t * 0.2)) * f * 3.0))
            return hz * 0.75 + 0.25 * (0.5 + 0.5 * np.sin(y * f * 14.0 + t * 0.15))
        if idx == 2:    # gaussian_blooms
            acc = np.zeros_like(x)
            for k, (wx, wy) in enumerate(((0.31, 0.23), (0.27 * 1.414, 0.19), (0.17, 0.29 * 1.732))):
                cx = 0.6 * math.cos(t * wx + k * 2.1)
                cy = 0.45 * math.sin(t * wy + k * 1.3)
                acc += np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (0.35 + 0.15 * et))
            return np.clip(acc * 0.6, 0.0, 1.0)
        if idx == 3:    # caustic_net
            v = 0.5 + 0.5 * np.sin(x * f * 3.0 + np.sin(y * f * 2.0 + t * 0.6)) * np.cos(y * f * 2.6 - np.cos(x * f * 1.7 - t * 0.45))
            return v * v
        if idx == 4:    # chladni_nodal
            n_c, m_c = 1.0 + f * 1.3, 2.0 + f * 1.9
            v = np.cos(n_c * math.pi * x * 0.5) * np.cos(m_c * math.pi * y * 0.5) - np.cos(m_c * math.pi * x * 0.5) * np.cos(n_c * math.pi * y * 0.5)
            return 1.0 - np.clip(np.abs(v) * (1.6 + hm), 0.0, 1.0)
        if idx == 5:    # spiral_arms
            arms = 2.0 + float(int(self._sf[0] * 4))
            return 0.5 + 0.5 * np.sin(a * arms + r * f * 3.0 - t * 0.5)
        if idx == 6:    # lissajous_weave
            return 0.5 + 0.5 * np.sin(x * f * 3.0 + t * 0.3) * np.sin(y * f * 2.0 * 1.41421356 - t * 0.21)
        if idx == 7:    # voronoi_cells
            pts = self._vor_pts + 0.25 * np.sin(t * self._vor_w + np.arange(7)[:, None])
            d = np.stack([(x - px) ** 2 + (y - py) ** 2 for px, py in pts])
            d.sort(axis=0)
            edge = np.sqrt(d[1]) - np.sqrt(d[0])
            return np.clip(1.0 - edge * (2.5 + f), 0.0, 1.0)
        if idx == 8:    # turing_stripes
            return 0.5 + 0.5 * np.tanh(3.0 * np.sin(x * f * 4.0 + 0.8 * np.sin(y * f * 3.0 + t * 0.2)) * np.cos(y * f * 4.0 - 0.6 * np.cos(x * f * 2.0 - t * 0.17)))
        if idx == 9:    # superformula_blob
            m = 3.0 + float(int(self._sf[1] * 7))
            n1 = 0.4 + 1.6 * self._sf[2]
            rs = (np.abs(np.cos(m * a / 4.0)) ** 1.7 + np.abs(np.sin(m * a / 4.0)) ** 1.7 + 1e-4) ** (-1.0 / n1)
            rs = rs / (np.max(rs) + 1e-4) * (0.65 + 0.15 * math.sin(t * 0.3) + 0.1 * sb)
            return np.clip(1.0 - (r - rs) * 3.0, 0.0, 1.0) * np.exp(-r * 0.5)
        if idx == 10:   # curl_fbm
            v = np.zeros_like(x)
            amp = 0.5
            for o in range(3):
                s = f * (2.0 ** o)
                v += amp * np.sin(x * s + np.sin(y * s * 1.3 + t * (0.3 + 0.1 * o)) * 1.5)
                amp *= 0.5
            return np.clip(0.5 + 0.6 * v, 0.0, 1.0)
        if idx == 11:   # tyndall_rays
            ang = np.arctan2(x, y + 1.8)
            rays = 0.5 + 0.5 * np.cos(ang * f * 8.0 + math.sin(t * 0.3) * 1.5)
            return np.clip(rays * (1.0 - (y + 1.0) / 2.4), 0.0, 1.0)
        if idx == 12:   # interference_rings
            d1 = np.sqrt((x - 0.5) ** 2 + y ** 2)
            d2 = np.sqrt((x + 0.5) ** 2 + y ** 2)
            return 0.5 + 0.5 * np.cos((d1 - d2) * f * 6.0 - t * 0.5) * np.cos((d1 + d2) * f * 2.0 + t * 0.2)
        if idx == 13:   # moire_lines
            th = self._sf[3] * math.pi * 0.25 + 0.05
            return 0.5 + 0.5 * np.sin(x * f * 9.0 + t * 0.1) * np.sin((x * math.cos(th) + y * math.sin(th)) * f * 9.3)
        if idx == 14:   # aurora_curtains
            yc = 0.3 * np.sin(x * f * 1.5 + t * 0.3) + 0.2 * np.sin(x * f * 3.1 - t * 0.2) - 0.2
            return np.exp(-((y - yc) ** 2) * 6.0) * (0.6 + 0.4 * np.sin(x * f * 12.0 + t * 0.8))
        # 15 nebula_fbm
        v = np.sin(x * f * 1.3 + t * 0.2) * np.cos(y * f * 1.1 - t * 0.15) + 0.5 * np.sin((x + y) * f * 2.7 + t * 0.33)
        return np.clip((0.5 + 0.35 * v) * (0.4 + 0.6 * np.exp(-r * r * 0.6)), 0.0, 1.0)

    def generate(self, w: int, h: int, t: float, audio_feats: Optional[Dict[str, Any]] = None,
                 excitation_gain: float = 0.75) -> np.ndarray:
        g = self.genome
        feats = {k: float(v) for k, v in (audio_feats or {}).items() if isinstance(v, (int, float))}
        dw = max(160, min(480, w // 4))
        dh = max(90, min(270, h // 4))
        x0, y0 = self._get_grid(dw, dh)

        # 旋轉 + 各向異性 + 域扭曲 + k 重對稱折疊
        th = math.radians(g.rotation_deg + t * 1.5 * g.rot_sign)
        c, s = math.cos(th), math.sin(th)
        x = (x0 * c - y0 * s) * (1.0 + g.anisotropy)
        y = (x0 * s + y0 * c) * (1.0 - 0.5 * g.anisotropy)
        f = g.spatial_freq
        if g.warp_amp > 0.01:
            wx = g.warp_amp * np.sin(y * f * 1.7 + t * 0.3)
            wy = g.warp_amp * np.cos(x * f * 1.3 - t * 0.25)
            x, y = x + wx * 0.5, y + wy * 0.5
        r = np.sqrt(x * x + y * y)
        a = np.arctan2(y, x)
        if g.symmetry_k > 1:
            seg = 2.0 * math.pi / g.symmetry_k
            a = np.abs(np.mod(a + seg * 0.5, seg) - seg * 0.5)
            x, y = r * np.cos(a), r * np.sin(a)

        f1 = np.clip(self._basis(g.basis_primary, x, y, r, a, t, f, feats), 0.0, 1.0)
        f2 = np.clip(self._basis(g.basis_secondary, x, y, r, a, t, f * 1.37, feats), 0.0, 1.0)
        mix = g.basis_mix
        w1 = np.clip(f1 * (1.0 - mix) + f2 * mix, 0.0, 1.0).astype(np.float32)
        w2 = np.clip(f1 * f2 * 1.6, 0.0, 1.0).astype(np.float32)

        pal = g.palette_rgb(t)
        if isinstance(audio_feats, dict) and isinstance(audio_feats.get('chronos_palette_rgb'), np.ndarray):
            cpal = audio_feats['chronos_palette_rgb']
            if cpal.shape == pal.shape:
                pal = pal * 0.65 + cpal * 0.35
        c_deep, c_mid, c_glow, c_acc = pal[0], pal[1], pal[2], pal[3]
        sb = feats.get('sub_bass', 0.5)
        et = feats.get('ethereal', 0.6)
        # 注入 AmbientChronosDirector 0.2~0.8Hz 次感知 Anti-Troxler 微動態呼吸波，消除長時間凝視邊緣視盲
        anti_troxler_hz = float(feats.get('anti_troxler_hz', 0.32))
        anti_troxler_wave = 1.0 + 0.045 * math.sin(2.0 * math.pi * anti_troxler_hz * t)
        gain = float(np.clip(excitation_gain * (0.75 + 0.35 * sb + 0.25 * et) * anti_troxler_wave, 0.25, 1.45))
        rgb = (c_deep[None, None, :] * (1.0 - 0.5 * w1[:, :, None])
               + c_mid[None, None, :] * w1[:, :, None]
               + c_glow[None, None, :] * (w2[:, :, None] * 0.85)
               + c_acc[None, None, :] * ((w1 * w2)[:, :, None] ** 2) * 0.6) * gain
        u8 = np.clip(rgb, 8.0, 235.0).astype(np.uint8)
        if cv2 is not None:
            return cv2.resize(u8, (w, h), interpolation=cv2.INTER_CUBIC)
        ys = (np.arange(h) * dh // max(1, h)).astype(np.int32)
        xs = (np.arange(w) * dw // max(1, w)).astype(np.int32)
        return u8[ys][:, xs]


# ──────────────────────────────────────────────────────────────────────────────
# 9. 純特效無限基因組 × 三大導演系統全面合流中樞 (PureFXUnifiedDirectorBridge)
# ──────────────────────────────────────────────────────────────────────────────
class PureFXUnifiedDirectorBridge:
    """
    將「5,000+ 曲目純特效無限基因組 (PureFXSongGenome)」與原有的三大導演系統全面合流：
    1. L1 宏觀電影作者大腦 (LLMDirectorAgent / AuteurWorldviewOntologyEngine)：
       - 24 大前衛電影作者世界觀決策與四幕辯證敘事弧 (Thesis → Antithesis → Crisis → Synthesis)
       - 產出完整相容於 AIDirectorCallSheetWidget 的導演通告單劇本 (director_script)
    2. L2 微觀動態編舞器 (DirectorChoreographer)：
       - Walter Murch「剪輯六法則」評估 (Emotion 51%) 與複合張力曲線 (calculate_composite_tension)
       - ExpressiveModulator 彈道阻尼調變 (u_tension, u_chaos, u_sublime)
       - J-Cut / L-Cut 時間軸微移與 CinedanceShotCompiler 3D 透視光學編譯
    3. L3 慢電影時間雕刻導演 (AmbientChronosDirector)：
       - 12 原胚 × 12 媒介 = 144 哲學母題庫錨定與 12-Tone OKLCH 調色盤融合
       - 塔可夫斯基 20~60s 長鏡頭熔接、6~12s 拓撲同胚算子交叉溶解 (Homeomorphic Operator Cross-Morphing)
       - 3~7s 聲畫異步滑移 (Temporal L-Cut Drift) 與 0.2~0.8Hz Anti-Troxler 次感知微動態
    """
    _shared_ontology_engine = None

    def __init__(
        self,
        genome: PureFXSongGenome,
        audio_telemetry: Optional[Dict[str, Any]] = None,
        total_duration: float = 180.0
    ):
        self.genome = genome
        self.mode = genome.mode
        self.total_duration = max(15.0, float(total_duration))
        self.audio_telemetry = dict(audio_telemetry) if isinstance(audio_telemetry, dict) else {}
        self.audio_telemetry.setdefault("duration", self.total_duration)
        self.audio_telemetry.setdefault(
            "genre", "ambient_drone" if self.mode == "ambient" else "electronic_techno"
        )
        self.audio_telemetry.setdefault(
            "bpm", float(genome.audio_fp.get("bpm", 72.0 if self.mode == "ambient" else 128.0))
        )

        # 初始化三大導演實例（共用 L1 歷史防撞池以確保批次多曲目世界觀零重複）
        from llm_director import AuteurWorldviewOntologyEngine, coalesce_ambient_storyboard_sections
        from director_choreographer import DirectorChoreographer
        from ambient_chronos_director import AmbientChronosDirector

        if PureFXUnifiedDirectorBridge._shared_ontology_engine is None:
            PureFXUnifiedDirectorBridge._shared_ontology_engine = AuteurWorldviewOntologyEngine()
        self.ontology_engine = PureFXUnifiedDirectorBridge._shared_ontology_engine
        self.choreographer = DirectorChoreographer()
        self.chronos_director = AmbientChronosDirector()
        self._coalesce_fn = coalesce_ambient_storyboard_sections

        # 1. 決策 L1 電影作者世界觀 (融合曲目聲學特徵與基因組 u[0..10] 決定性偏置)
        enriched_tel = dict(self.audio_telemetry)
        if self.mode == "ambient":
            enriched_tel["genre"] = "ambient_drone"
            enriched_tel["genre_key"] = "ambient"
        raw_val = float(enriched_tel.get("valence", 0.0))
        raw_aro = float(enriched_tel.get("arousal", 0.22 if self.mode == "ambient" else 0.65))
        raw_ten = float(enriched_tel.get("tension", 0.25 if self.mode == "ambient" else 0.60))
        raw_rou = float(enriched_tel.get("roughness", 0.18 if self.mode == "ambient" else 0.55))
        enriched_tel["valence"] = 0.55 * raw_val + 0.45 * ((genome.u[2] - 0.5) * 1.6)
        enriched_tel["arousal"] = 0.55 * raw_aro + 0.45 * (0.18 + 0.25 * genome.u[3] if self.mode == "ambient" else 0.45 + 0.50 * genome.u[3])
        enriched_tel["tension"] = 0.55 * raw_ten + 0.45 * (0.15 + 0.35 * genome.u[10] if self.mode == "ambient" else 0.40 + 0.55 * genome.u[10])
        enriched_tel["roughness"] = 0.55 * raw_rou + 0.45 * (0.10 + 0.25 * genome.u[8] if self.mode == "ambient" else 0.35 + 0.55 * genome.u[8])
        enriched_tel["bpm"] = float(enriched_tel.get("bpm", 72.0)) + genome.u[0] * 3.7
        if getattr(genome, 'auteur_theme_key', None) and genome.auteur_theme_key in AUTEUR_THEMES:
            self.auteur_theme = AUTEUR_THEMES[genome.auteur_theme_key]
        else:
            self.auteur_theme = self.ontology_engine.resolve_theme(enriched_tel)

        # 2. 決策 L3 AmbientChronosDirector 144 哲學母題與聲畫異步滑移
        motifs_144 = AmbientChronosDirector.CONTEMPLATIVE_MOTIFS
        self.chronos_motif_idx = int((genome.index - 1 + int(genome.u[5] * 144)) % len(motifs_144))
        self.chronos_motif = motifs_144[self.chronos_motif_idx]
        self.chronos_director.current_motif_index = self.chronos_motif_idx
        self.audio_dna_seed = AmbientChronosDirector.compute_audio_dna_seed(
            self.audio_telemetry.get("audio_path", genome.song_key)
        ) ^ (genome.index * 2654435761 & 0xFFFFFFFF)
        self.chronos_oklch = AmbientChronosDirector.derive_track_unique_palette(
            self.chronos_motif["oklch_palette"],
            audio_seed=self.audio_dna_seed,
            chroma_vector=self.audio_telemetry.get("chroma_vector")
        )
        self.chronos_palette_rgb = np.array(
            [oklch_to_srgb255(c[0], min(0.18, float(c[1]) * 2.1 + 0.035), c[2]) for c in self.chronos_oklch],
            dtype=np.float32
        )
        # Ambient 聲畫異步滑移 (Temporal L-Cut Drift: 3.0s ~ 7.0s) 與拓撲同胚過渡時長 (6.0s ~ 12.0s)
        self.temporal_l_cut_drift_sec = (3.0 + 4.0 * genome.u[28]) if self.mode == "ambient" else 0.0
        self.homeomorphic_morph_sec = (
            float(self.chronos_motif.get("morph_duration", 8.0))
            if self.mode == "ambient"
            else (1.5 + 1.5 * genome.u[28])
        )
        self.anti_troxler_hz = 0.22 + 0.48 * _frac(genome.u[30] * 11.0)

        # 3. 規劃全曲分鏡劇本與 L2 微觀動態編舞 (Walter Murch 六法則 + J/L-Cut + Cinedance 3D 光學)
        self.shot_list: List[Dict[str, Any]] = []
        self.intensity_curve: List[float] = []
        self.director_script: Dict[str, Any] = {}
        self._build_unified_director_script()

    def _build_unified_director_script(self):
        raw_sections = self.audio_telemetry.get("storyboard")
        if not raw_sections or not isinstance(raw_sections, list):
            if self.mode == "ambient":
                # 塔可夫斯基長鏡頭章節 (25s ~ 45s)
                sec_labels = ["Intro", "Verse", "Chorus", "Bridge", "Outro"]
                seg_dur = max(18.0, self.total_duration / len(sec_labels))
                raw_sections = [
                    {
                        "section": sec_labels[i % len(sec_labels)],
                        "start": round(i * seg_dur, 2),
                        "end": round(min(self.total_duration, (i + 1) * seg_dur), 2),
                        "duration": round(seg_dur, 2),
                    }
                    for i in range(len(sec_labels))
                ]
            else:
                sec_labels = ["Intro", "Verse", "Build-up", "Drop", "Bridge", "Chorus", "Outro"]
                seg_dur = max(8.0, self.total_duration / len(sec_labels))
                raw_sections = [
                    {
                        "section": sec_labels[i % len(sec_labels)],
                        "start": round(i * seg_dur, 2),
                        "end": round(min(self.total_duration, (i + 1) * seg_dur), 2),
                        "duration": round(seg_dur, 2),
                    }
                    for i in range(len(sec_labels))
                ]

        if self.mode == "ambient" and len(raw_sections) > 3:
            raw_sections = self._coalesce_fn(raw_sections, min_shot_dur=16.0, max_shot_dur=36.0)

        # 將每個樂段的專屬純特效基因算子棧封裝為虛擬視覺單元，交由 DirectorChoreographer 進行 Murch 編舞
        psy_states = (
            ["contemplative_void", "hypnotic_trance", "sublime_transcendence", "oceanic_dissolution"]
            if self.mode == "ambient"
            else ["hypnotic_trance", "kinetic_euphoria", "ecstatic_catharsis", "alienation_void"]
        )
        assigned_units = []
        for idx, sec in enumerate(raw_sections):
            sec_name = sec.get("section", "Verse")
            sec_stack = self.genome.stack_for_section(sec_name)
            assigned_units.append({
                "assigned_module_id": f"PUREFX::{self.genome.genome_id}::{sec_name}",
                "module_name": f"🧬 Pure-FX [{' → '.join(sec_stack[:3])}]",
                "psychological_state": psy_states[idx % len(psy_states)],
                "target_energy": 0.28 if self.mode == "ambient" else (0.85 if sec_name in ("Drop", "Chorus") else 0.52),
                "symbolic_metaphors": [self.auteur_theme["motif"], self.chronos_motif["title"]],
            })

        shot_list, intensity_curve = self.choreographer.plan_cinematic_shots(
            storyboard_sections=raw_sections,
            audio_telemetry=self.audio_telemetry,
            assigned_modules=assigned_units
        )

        # 注入四幕辯證標籤 (Thesis → Antithesis → Crisis → Synthesis)、算子棧與 Chronos 色彩政策
        progression = self.auteur_theme.get("progression", ["起 (Thesis)", "承 (Antithesis)", "轉 (Crisis)", "合 (Synthesis)"])
        num_shots = max(1, len(shot_list))
        for i, shot in enumerate(shot_list):
            stage_idx = min(len(progression) - 1, int((i / max(1, num_shots - 1)) * len(progression)))
            sec_name = shot.get("section_name", "Verse")
            c_meta = shot.get("cinematic_meta", {})
            shot["dialectical_stage"] = progression[stage_idx]
            shot["symbolic_motif"] = self.auteur_theme["motif"]
            shot["chronos_motif_id"] = self.chronos_motif["id"]
            shot["chronos_motif_title"] = self.chronos_motif["title"]
            sec_stack = list(self.genome.stack_for_section(sec_name))
            # 確保相鄰長鏡頭之間具備儲備算子交替演化，讓 6~12s 拓撲同胚過渡產生至少 4 層算子的有機相變
            if i > 0 and self.genome.fx_reserve:
                prev_stack = shot_list[i - 1].get("pure_fx_stack", [])
                res_op = self.genome.fx_reserve[(i - 1) % len(self.genome.fx_reserve)]
                if res_op not in sec_stack:
                    if len(set(sec_stack) | set(prev_stack)) < 4:
                        sec_stack = sec_stack + [res_op]
                    elif sec_stack == prev_stack:
                        sec_stack = sec_stack[:-1] + [res_op]
            shot["pure_fx_stack"] = sec_stack
            shot["end_time"] = round(float(shot["start_time"]) + float(shot["duration"]), 2)
            shot["end_sec"] = shot["end_time"]
            shot["murch_score"] = round(float(c_meta.get("murch_rule_of_six_score", 0.88)), 3)
            shot["cut_style"] = str(c_meta.get("cut_style", "seamless_continuous_drift" if self.mode == "ambient" else "hard_cut"))
            shot["morph_duration"] = round(float(shot.get("morph_duration", self.homeomorphic_morph_sec)), 2)
            shot["anti_troxler_hz"] = round(float(self.anti_troxler_hz), 3)
            if self.mode == "ambient":
                shot["ambient_color_policy"] = {
                    "enabled": True,
                    "palette_name": self.chronos_motif["id"],
                    "palette_oklch": self.chronos_oklch,
                    "chroma_ceiling": 0.068,
                    "target_hue": float(self.genome.base_hue),
                }

        self.shot_list = shot_list
        self.intensity_curve = intensity_curve or [0.3, 0.5, 0.8, 0.4]

        manifesto = self.auteur_theme.get("manifesto", "")
        self.director_script = {
            "pure_fx_mode": True,
            "pure_fx_unified_convergence": True,
            "genome_id": self.genome.genome_id,
            "genome_index": self.genome.index,
            "theme_title": f"{self.auteur_theme['title']} × {self.genome.title}",
            "theme_archetype": self.auteur_theme["title"],
            "genre_cluster": self.auteur_theme.get("genre_cluster", "純特效自激電影作者"),
            "manifesto": manifesto,
            "soul_theme": self.auteur_theme["id"],
            "chronos_motif": self.chronos_motif["title"],
            "chronos_motif_id": self.chronos_motif["id"],
            "chronos_motif_title": self.chronos_motif["title"],
            "symbolic_motif": f"{self.auteur_theme['motif']} · {self.chronos_motif['title']}",
            "motifs": self.auteur_theme.get("motifs", [self.auteur_theme["motif"]]),
            "chromatic_narrative": self.auteur_theme.get("color_arc", ""),
            "color_palette_mood": f"OKLCH {self.genome.harmony_title} (H={self.genome.base_hue:.1f}°)",
            "recommended_fx": list(self.genome.fx_stack) + list(self.genome.fx_reserve),
            "director_statement": (
                f"「{manifesto}」\n"
                f"🧬 無限基因組 [{self.genome.genome_id}] × 塔可夫斯基母題「{self.chronos_motif['title']}」× "
                f"Walter Murch 剪輯六法則全面合流。"
            ),
            "shot_list": self.shot_list,
            "intensity_curve": self.intensity_curve,
        }

    def evaluate_frame(
        self,
        t: float,
        audio_feats: Optional[Dict[str, Any]] = None,
        fallback_section: str = "Verse"
    ) -> Dict[str, Any]:
        """
        在時間戳 t 即時計算三大導演系統的聯合調度決策：
        - 支援 J-Cut / L-Cut 時間軸微移與 Ambient 3~7s 聲畫異步滑移
        - 支援跨鏡頭 6~12s 拓撲同胚算子交叉溶解 (Homeomorphic Operator Cross-Morphing)
        - 支援 ExpressiveModulator (u_tension, u_chaos, u_sublime) 與 Cinedance 3D 光學參數輸出
        """
        feats = dict(audio_feats) if isinstance(audio_feats, dict) else {}
        if not self.shot_list:
            stack = self.genome.stack_for_section(fallback_section)
            weights = self.genome.tidal_weights(t, len(stack), feats)
            return {
                "section_name": fallback_section,
                "active_operators": list(zip(stack, weights)),
                "dialectical_stage": "起 (Thesis)",
                "auteur_theme": self.auteur_theme["title"],
                "chronos_motif": self.chronos_motif["title"],
                "murch_score": 0.88,
                "cut_style": "seamless_continuous_drift",
                "in_homeomorphic_transition": False,
                "transition_progress": 0.0,
                "u_tension": 0.3,
                "u_chaos": 0.1,
                "u_sublime": 0.7,
                "time_dilation_mult": 1.0,
                "morph_depth_mult": 1.0,
                "cinedance_meta": None,
                "chronos_palette_rgb": self.chronos_palette_rgb,
                "anti_troxler_hz": self.anti_troxler_hz,
            }

        # 尋找當前生效分鏡（套用 J-Cut / L-Cut 時間軸微移 timeline_nudge_sec）
        t_mod = t % max(1.0, self.total_duration)
        curr_idx = 0
        for idx, shot in enumerate(self.shot_list):
            c_meta = shot.get("cinematic_meta", {})
            nudge = float(c_meta.get("timeline_nudge_sec", 0.0)) if idx > 0 else 0.0
            s_start = max(0.0, float(shot["start_time"]) + nudge)
            s_end = float(shot["end_time"])
            if s_start <= t_mod <= s_end:
                curr_idx = idx
                break
        else:
            curr_idx = len(self.shot_list) - 1

        curr_shot = self.shot_list[curr_idx]
        curr_sec = curr_shot.get("section_name", fallback_section)
        c_meta = curr_shot.get("cinematic_meta", {})
        exp_uni = curr_shot.get("expressive_uniforms", {})

        # Ambient 聲畫異步滑移：潮汐包絡採樣延遲時間 t_acoustic
        t_tidal = max(0.0, t - self.temporal_l_cut_drift_sec * 0.15) if self.mode == "ambient" else t

        u_tension = float(exp_uni.get("u_tension", c_meta.get("composite_tension", 0.35)))
        u_chaos = float(exp_uni.get("u_chaos", 0.12 if self.mode == "ambient" else 0.45))
        u_sublime = float(exp_uni.get("u_sublime", 0.78 if self.mode == "ambient" else 0.50))

        # 敘事弧 (Narrative Arc) 時間包絡調變
        p_arc = t_mod / max(1.0, self.total_duration)
        arc_type = getattr(self.genome, 'narrative_arc', 'Stillness')
        arc_mod = arc_envelope(arc_type, p_arc, t_mod)
        u_tension = float(np.clip(u_tension * arc_mod.get('tension', 1.0), 0.05, 1.0))
        u_sublime = float(np.clip(u_sublime * arc_mod.get('sublime', 1.0), 0.15, 1.0))

        curr_stack = list(curr_shot.get("pure_fx_stack") or self.genome.stack_for_section(curr_sec))
        curr_weights = self.genome.tidal_weights(
            t_tidal, len(curr_stack), feats,
            depth=0.80 * (0.85 + 0.35 * u_sublime),
            is_beat=bool(feats.get("is_beat", False)),
            beat_energy=float(feats.get("beat_energy", 0.4))
        )

        # 檢查是否處於鏡頭交界之「拓撲同胚算子交叉過渡窗口 (Homeomorphic Morph Window)」
        in_trans = False
        trans_alpha = 0.0
        active_ops_map: Dict[str, float] = {}
        for op_name, w_val in zip(curr_stack, curr_weights):
            active_ops_map[op_name] = float(w_val)

        time_to_end = float(curr_shot["end_time"]) - t_mod
        morph_win = min(self.homeomorphic_morph_sec, float(curr_shot["duration"]) * 0.35)
        next_cinedance_meta = None
        next_stage = None
        if curr_idx + 1 < len(self.shot_list) and 0.0 <= time_to_end <= morph_win and morph_win > 0.1:
            in_trans = True
            u_norm = float(np.clip(1.0 - (time_to_end / morph_win), 0.0, 1.0))
            # C^2 Smootherstep 拓撲同胚平滑曲線
            trans_alpha = u_norm * u_norm * u_norm * (u_norm * (u_norm * 6.0 - 15.0) + 10.0)
            next_shot = self.shot_list[curr_idx + 1]
            next_cinedance_meta = next_shot.get("cinedance_optical_meta")
            next_stage = next_shot.get("dialectical_stage")
            next_sec = next_shot.get("section_name", curr_sec)
            next_stack = list(next_shot.get("pure_fx_stack") or self.genome.stack_for_section(next_sec))
            next_weights = self.genome.tidal_weights(
                t_tidal, len(next_stack), feats,
                depth=0.80 * (0.85 + 0.35 * u_sublime)
            )
            blended_map: Dict[str, float] = {}
            for op_name, w_val in zip(curr_stack, curr_weights):
                blended_map[op_name] = blended_map.get(op_name, 0.0) + float(w_val) * (1.0 - trans_alpha)
            for op_name, w_val in zip(next_stack, next_weights):
                blended_map[op_name] = blended_map.get(op_name, 0.0) + float(w_val) * trans_alpha
            # 取權重最高的前 len(curr_stack)+1 個算子執行，實現無縫同胚演變且不暴增耗時
            sorted_ops = sorted(blended_map.items(), key=lambda kv: kv[1], reverse=True)
            active_operators = [(k, float(v)) for k, v in sorted_ops[: max(4, len(curr_stack) + 1)] if v > 0.05]
        else:
            active_operators = list(active_ops_map.items())

        # 由導演張力曲線動態調變時間膨脹與形態深度乘數
        if self.mode == "ambient":
            td_mult = 0.85 + 0.30 * u_tension
            md_mult = 0.85 + 0.35 * u_sublime
        else:
            td_mult = 0.80 + 0.65 * u_tension + 0.30 * u_chaos
            md_mult = 0.85 + 0.45 * u_tension

        return {
            "shot_index": curr_idx,
            "section_name": curr_sec,
            "composition": getattr(self.genome, "composition", "immersive"),
            "scale_regime": getattr(self.genome, "scale_regime", "landscape"),
            "optical_halo": getattr(self.genome, "optical_halo", "anamorphic_streak"),
            "active_operators": active_operators,
            "dialectical_stage": curr_shot.get("dialectical_stage", "起 (Thesis)"),
            "auteur_theme": self.auteur_theme["title"],
            "chronos_motif": self.chronos_motif["title"],
            "murch_score": float(c_meta.get("murch_score", 0.90)),
            "cut_style": str(c_meta.get("cut_style", "seamless_continuous_drift")),
            "in_homeomorphic_transition": in_trans,
            "transition_progress": round(trans_alpha, 4),
            "u_tension": round(u_tension, 4),
            "u_chaos": round(u_chaos, 4),
            "u_sublime": round(u_sublime, 4),
            "narrative_arc": arc_type,
            "arc_progress": round(p_arc, 4),
            "arc_density_mult": round(float(arc_mod.get("density", 1.0)), 4),
            "arc_light_mult": round(float(arc_mod.get("light", 1.0)), 4),
            "arc_speed_mult": round(float(arc_mod.get("speed", 1.0)), 4),
            "time_dilation_mult": round(td_mult * float(arc_mod.get("speed", 1.0)), 4),
            "morph_depth_mult": round(md_mult, 4),
            "cinedance_meta": curr_shot.get("cinedance_optical_meta"),
            "next_cinedance_meta": next_cinedance_meta,
            "next_dialectical_stage": next_stage,
            "chronos_palette_rgb": self.chronos_palette_rgb,
            "anti_troxler_hz": self.anti_troxler_hz,
        }

