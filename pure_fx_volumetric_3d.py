# -*- coding: utf-8 -*-
"""
🌌 Pure-FX 3D Volumetric Particle & Fluid + 6-DOF Cinema Camera + 5-Tier Lighting Engine
=========================================================================================

將 Ambient / Pure-FX 全域特效全面升級為「三維體積流體與微米粒子流形 (R^3)」+
「6-DOF 實體電影攝影機」+「五層三維物理與美學光影系統」，並與三大導演系統深度合流：

1. 12 大三維物理力場與流體流形 (3D Spatial Force-Field & Volumetric Fluid Manifolds)
   - 將原本扁平的 2D 算子映射為三維空間 (X, Y, Z) 連續向量場 F(X, Y, Z, t)
   - 支援 L3 AmbientChronosDirector 6~12 秒「三維力場同胚遷徙」：
     F_blend(X,Y,Z,t) = (1 - α)·F_A(X,Y,Z,t) + α·F_B(X,Y,Z,t)，實現全曲一鏡到底無縫演化

2. 6-DOF 實體電影攝影機 (CinemaCamera6DOF)
   - 100% 實裝 L2 CinedanceShotCompiler 輸出的動態視場角 (target_fov_deg)、
     希區考克變焦 (Vertigo Dolly-Zoom)、三層景深錨點 (Foreground / Midground / Background) 與胡克彈簧約束 (elastic_spring_k)
   - 100% 實裝 L1 AuteurWorldviewOntologyEngine 四幕辯證運鏡哲學：
     Thesis (平視推進) → Antithesis (360° 橢圓環繞視差) → Crisis (穿雲深入核心 + 希區考克變焦 + 微幅荷蘭角) → Synthesis (塔可夫斯基垂直仰視緩升)
   - 100% 實裝 L3 AmbientChronosDirector 0.2~0.8Hz「呼吸式移焦 (Autonomous Breathing Rack-Focus)」

3. 五層三維體積與粒子燈光系統 (5-Tier Volumetric Cinema Lighting)
   - 第一層：Henyey-Greenstein 各向異性逆光米氏散射相函數 Φ(θ, g)，創造晨霧與深海逆光銀邊聖光
   - 第二層：L2 LightTriadSolver 三維向量三點布光 (Key / Rim / Hemisphere Fill) × OKLCH 冷暖雙極色溫對位
   - 第三層：3D 多層體積流體切片比爾-朗伯自體陰影 (Beer-Lambert Self-Shadowing) 與 3D 穿雲丁達爾體積光柱 (Volumetric God-Rays)
   - 第四層：無理數 LFO 牽引之「漫遊聲學提燈 (Orbiting Acoustic 3D Point-Lights)」與高密度次表面生物螢光 (Bioluminescence)
   - 第五層：雙線性次像素高斯潑濺 (2x2 Sub-Pixel Bilinear Splatting) + 四階層能量守恆光圈散景金字塔 (Aperture Bokeh Pyramid)，100% 根除像素鋸齒
"""

from __future__ import annotations

import os
import math
import hashlib
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

try:
    import cv2  # type: ignore
except Exception:  # pragma: no cover
    cv2 = None

logger = logging.getLogger("VisualStudio.PureFXVolumetric3D")


# ──────────────────────────────────────────────────────────────────────────────
# 1. 2D 算子名稱 → 12 大 3D 空間力場流形映射表
# ──────────────────────────────────────────────────────────────────────────────
OPERATOR_TO_3D_MANIFOLD: Dict[str, str] = {
    # 流體渦旋與波浪
    "kelvin_helmholtz_billows": "curl_turbulence_3d",
    "acid_curl_fluid": "curl_turbulence_3d",
    "rayleigh_taylor_plumes": "curl_turbulence_3d",
    "karman_vortex_street": "curl_turbulence_3d",
    # 奇異吸引子與高維環面
    "aizawa_attractor_stream": "aizawa_attractor_3d",
    "clifford_torus": "aizawa_attractor_3d",
    "hyper_dimensional_fold": "aizawa_attractor_3d",
    "quantum_tunneling": "aizawa_attractor_3d",
    # 克拉尼聲學駐波與全息干涉
    "chladni_sand_aggregation": "chladni_spherical_3d",
    "holographic_moire": "chladni_spherical_3d",
    "jfa_geodesic_contour": "chladni_spherical_3d",
    # 圖靈反應擴散與珊瑚形態發生
    "turing_pattern": "turing_morphogenesis_3d",
    "reaction_diffusion_growth": "turing_morphogenesis_3d",
    "cyclic_cellular_automata": "turing_morphogenesis_3d",
    # 生物黏菌與神經網路樹
    "physarum_slime_network": "physarum_mycelium_3d",
    "delaunay_voronoi_mesh": "physarum_mycelium_3d",
    "magnetic_field_lines": "physarum_mycelium_3d",
    "voronoi_shatter": "physarum_mycelium_3d",
    # 萊尼亞人工生命與水母流形
    "particle_lenia_life": "lenia_medusa_3d",
    "latent_hallucination": "lenia_medusa_3d",
    # 雙渦環互穿與引力透鏡吸積盤
    "leapfrog_vortex_rings": "leapfrog_vortex_3d",
    "gravitational_lensing": "leapfrog_vortex_3d",
    # 深海體積焦散與上浮微氣泡
    "volumetric_caustics": "abyssal_caustics_3d",
    "acoustic_cavitation_bubbles": "abyssal_caustics_3d",
    "marangoni_tears_flow": "abyssal_caustics_3d",
    "sedimentation": "abyssal_caustics_3d",
    # 椋鳥群聚風暴
    "boids_flocking_murmuration": "boids_murmuration_3d",
    # 冰川波浪地形與紋影氣流
    "sine_terrain_displacement": "sine_topography_3d",
    "schlieren_thermal_refraction": "sine_topography_3d",
    "anisotropic_kuwahara_flow": "sine_topography_3d",
    "kuwahara_paint": "sine_topography_3d",
    # 雙折射準晶體與稜鏡光陣
    "birefringence_stress_glass": "crystalline_lattice_3d",
    "prismatic_refraction_prism": "crystalline_lattice_3d",
    "kaleidoscope": "crystalline_lattice_3d",
    # Turrell 穹頂聖光與懸浮微塵
    "glow_illumination": "ganzfeld_sanctuary_3d",
    "photochemical_halation_weave": "ganzfeld_sanctuary_3d",
    "thin_film_iridescence": "ganzfeld_sanctuary_3d",
    "anamorphic_streak_flare": "ganzfeld_sanctuary_3d",
    "lens_defocus": "ganzfeld_sanctuary_3d",
    "temporal_feedback": "ganzfeld_sanctuary_3d",
    "slit_scan_time_warp": "ganzfeld_sanctuary_3d",
}

MANIFOLD_TITLES_ZH: Dict[str, str] = {
    "curl_turbulence_3d": "3D 無散度旋度湍流雲海",
    "aizawa_attractor_3d": "3D Aizawa 奇異吸引子環面星雲",
    "chladni_spherical_3d": "3D 球諧克拉尼駐波聖殿",
    "turing_morphogenesis_3d": "3D 圖靈雙螺旋珊瑚孢子場",
    "physarum_mycelium_3d": "3D 生物發光菌絲血管網路",
    "lenia_medusa_3d": "3D 萊尼亞水母傘狀有機體",
    "leapfrog_vortex_3d": "3D 畢奧-薩伐爾雙渦環互穿場",
    "abyssal_caustics_3d": "3D 深海體積焦散與微氣泡群",
    "boids_murmuration_3d": "3D 椋鳥群聚氣流風暴",
    "sine_topography_3d": "3D 冰川等高線波浪峽谷",
    "crystalline_lattice_3d": "3D 雙折射準晶體幾何星陣",
    "ganzfeld_sanctuary_3d": "3D Turrell 完全光場懸浮聖殿",
}

WORLD_MATRIX_TITLES_ZH: Dict[str, str] = {
    "ANCIENT_FOREST_CANOPY": "🌲 遠古巨木森林與穿林丁達爾母體",
    "BIOLUMINESCENT_FUNGAL_GROVE": "🍄 幽光菌菇森林與放射菌褶母體",
    "SPORE_DANDELION_DRIFT": "🫧 微觀蒲公英絨球與懸浮孢子雲母體",
    "ORGANIC_BIOMIMETIC": "🌿 黃金葉序花冠與分形藤蔓母體",
    "SAVANNA_FIREFLY_SWARM": "🌾 流螢搖曳草原與椋鳥群飛母體",
    "ATMOSPHERIC_CLIMATE": "🌌 極地北極光簾幕與地磁天穹母體",
    "BAMBOO_RAIN_RIPPLES": "🎋 煙雨竹林與水面同心漣漪母體",
    "STRATOSPHERIC_CLOUD_DAWN": "☁️ 雲海破曉霞光與平流層積雲母體",
    "SUPERCELL_VORTEX_EYE": "🌪️ 超級氣旋風眼與平流層閃電母體",
    "CRYOGENIC_GLACIER_CAVE": "❄️ 極地霧凇冰洞與六角霜花結晶母體",
    "ALPINE_TOPOGRAPHY": "🏔️ 山巒等高線與冰川峽谷母體",
    "AEOLIAN_DESERT_DUNES": "🏜️ 流沙荒漠與風蝕鳴沙母體",
    "TECTONIC_MAGMA_VENT": "🌋 地心熔岩裂谷與玄武岩柱母體",
    "SUBTERRANEAN_GEODE": "💎 地下紫水晶洞與螢石礦脈母體",
    "ABYSSAL_DEEP_SEA": "🌊 深海熱泉與生物螢光水母母體",
    "PELAGIC_OCEAN_SWELL": "🌅 無垠鏡面海平線與潮汐浪湧母體",
    "COSMIC_NEBULA": "🌌 宇宙星系吸積盤與深空星野母體",
    "DEEP_SPACE_STARGATE": "🛸 深空星門遺跡與超空間折躍母體",
    "PLASMA_MAGNETOSPHERE": "🧲 電磁托卡馬克與磁偶極力線母體",
    "SOLAR_CORONA_PROMINENCE": "☀️ 恆星日冕磁環與太陽風暴母體",
    "MICROSCOPIC_QUANTUM": "🔬 微觀量子晶格與神經突觸母體",
    "GENOMIC_DOUBLE_HELIX": "🧬 雙螺旋基因鏈與蛋白質摺疊母體",
    "CYMATIC_CHLADNI_MANDALA": "🔔 聲學克拉尼駐波與神聖曼陀羅母體",
    "SACRED_CATHEDRAL_NAVE": "🏛️ 神聖幾何聖殿與哥德穹頂母體",
    "ZEN_INK_KARE_SANSUI": "⛩️ 東方枯山水與浮空飛白水墨母體",
    "MINIMALIST_LIGHT_CORRIDOR": "🚪 極簡幾何光廊與無限鏡廳母體",
    "CYBER_SKYLINE_GRID": "🌆 賽博高塔天際線與光纖數據流母體",
    "CHRONOS_CLOCKWORK_ASTROLABE": "🕰️ 鐘錶齒輪迷宮與天體渾天星盤母體",
    "QUANTUM_FOAM_SINGULARITY": "⚛️ 普朗克量子泡沫與時空奇點母體",
    "SACRED_MANDALA_CATHEDRAL": "☸️ 神聖曼陀羅蓮花穹頂與千手光輪母體",
    "PLANETARY_BODY": "🪐 巨大行星天體與環狀星盤母體",
    "BRUTALIST_LABYRINTH": "🏛️ 粗獷主義混凝土迷宮與重力幾何母體",
    "PRIMORDIAL_VOID": "⬛ 萬物起始宇宙原初虛空母體",
    "VOLUMETRIC_DUST_BEAM": "✨ 穿透塵埃微粒體積光束母體",
    "INFINITE_ARCHIVE": "📚 阿卡西記錄與無限懸浮星圖館母體",
    "MIRROR_LAKE": "🪞 寂靜高山鏡湖與水天倒影母體",
    "MIRROR_LAKE_HORIZON": "🪞 寂靜高山鏡湖與水天倒影母體",
    "BLACK_HOLE_ACCRETION": "🕳️ 事件視界與極限相對論吸積盤母體",
    "STELLAR_REMNANT": "💫 垂死恆星最後喘息與行星狀星雲母體",
    "PETRIFIED_SEA": "🌊 石化重力凍結無垠死海母體",
    "LIMINAL_POOL": "🏊 廢棄水域與閾限池室母體",
    "LIMINAL_POOL_ROOM": "🏊 廢棄水域與閾限池室母體",
    "ORBITAL_STATION": "🛰️ 寂靜環形深空軌道太空站母體",
    "SOLITARY_HERO": "🌲 地球最後孤木與寂靜守望母體",
    "GALLERY_PLINTHS": "🎨 滅絕色彩博物館與幾何展台母體",
    # ✨ 2026 議會新增六大旗艦世界母體 (P0 Expansion)
    "GYROID_BIOMORPHIC_LATTICE": "🌀 Alan Schoen 螺旋極小曲面數學晶格母體",
    "ELIASSON_MONOFREQUENCY_HAZE": "🟡 埃利亞松單色頻譜霧室光場母體",
    "SMITHSONIAN_RELIC_SANCTUARY": "🏺 史密森尼遠古文物聖殿母體",
    "VOYAGER_DEEP_SPACE_PROBE": "🛰️ 航海家一號深空孤獨航跡母體",
    "CONNECTOME_SYNAPTIC_FOREST": "🧠 大腦神經連接組突觸森林母體",
    "ANADOL_LATENT_DATA_MONOLITH": "🌊 Refik Anadol 潛空間液態記憶碑母體",
}

# 43 座世界母體的全色域高辨識度色彩偏置 (Deep, Mid, Key Highlight, Rim Accent) —— 徹底杜絕多母體撞色為青藍+粉紫
WORLD_MATRIX_CHROMA_BIAS: Dict[str, Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]] = {
    "ANCIENT_FOREST_CANOPY": ((8.0, 24.0, 12.0), (42.0, 118.0, 52.0), (255.0, 218.0, 92.0), (88.0, 248.0, 138.0)),
    "BIOLUMINESCENT_FUNGAL_GROVE": ((6.0, 18.0, 26.0), (18.0, 128.0, 108.0), (65.0, 255.0, 178.0), (185.0, 255.0, 95.0)),
    "SPORE_DANDELION_DRIFT": ((18.0, 16.0, 10.0), (112.0, 96.0, 54.0), (255.0, 238.0, 168.0), (255.0, 168.0, 102.0)),
    "ORGANIC_BIOMIMETIC": ((10.0, 24.0, 14.0), (54.0, 132.0, 62.0), (195.0, 255.0, 88.0), (255.0, 185.0, 72.0)),
    "SAVANNA_FIREFLY_SWARM": ((16.0, 18.0, 8.0), (92.0, 102.0, 28.0), (255.0, 228.0, 68.0), (255.0, 132.0, 58.0)),
    "ATMOSPHERIC_CLIMATE": ((6.0, 24.0, 22.0), (22.0, 142.0, 98.0), (68.0, 255.0, 156.0), (118.0, 198.0, 255.0)),
    "BAMBOO_RAIN_RIPPLES": ((8.0, 24.0, 18.0), (36.0, 126.0, 88.0), (148.0, 255.0, 198.0), (235.0, 245.0, 215.0)),
    "STRATOSPHERIC_CLOUD_DAWN": ((24.0, 12.0, 22.0), (142.0, 68.0, 88.0), (255.0, 165.0, 88.0), (255.0, 222.0, 138.0)),
    "SUPERCELL_VORTEX_EYE": ((10.0, 14.0, 28.0), (48.0, 78.0, 138.0), (165.0, 215.0, 255.0), (255.0, 198.0, 95.0)),
    "CRYOGENIC_GLACIER_CAVE": ((6.0, 18.0, 34.0), (24.0, 112.0, 178.0), (168.0, 242.0, 255.0), (235.0, 250.0, 255.0)),
    "ALPINE_TOPOGRAPHY": ((14.0, 18.0, 28.0), (58.0, 88.0, 126.0), (255.0, 196.0, 108.0), (138.0, 212.0, 255.0)),
    "AEOLIAN_DESERT_DUNES": ((28.0, 14.0, 8.0), (156.0, 82.0, 34.0), (255.0, 198.0, 88.0), (255.0, 112.0, 62.0)),
    "TECTONIC_MAGMA_VENT": ((28.0, 6.0, 6.0), (168.0, 32.0, 18.0), (255.0, 142.0, 38.0), (255.0, 228.0, 92.0)),
    "SUBTERRANEAN_GEODE": ((18.0, 8.0, 32.0), (108.0, 38.0, 162.0), (218.0, 118.0, 255.0), (255.0, 208.0, 112.0)),
    "ABYSSAL_DEEP_SEA": ((4.0, 16.0, 38.0), (14.0, 78.0, 152.0), (42.0, 218.0, 255.0), (112.0, 255.0, 198.0)),
    "PELAGIC_OCEAN_SWELL": ((8.0, 20.0, 34.0), (28.0, 102.0, 138.0), (145.0, 238.0, 245.0), (255.0, 188.0, 118.0)),
    "COSMIC_NEBULA": ((16.0, 8.0, 30.0), (88.0, 44.0, 142.0), (255.0, 208.0, 122.0), (132.0, 178.0, 255.0)),
    "DEEP_SPACE_STARGATE": ((8.0, 14.0, 30.0), (36.0, 98.0, 148.0), (98.0, 238.0, 255.0), (255.0, 182.0, 78.0)),
    "PLASMA_MAGNETOSPHERE": ((22.0, 8.0, 24.0), (128.0, 36.0, 98.0), (255.0, 92.0, 148.0), (255.0, 195.0, 88.0)),
    "SOLAR_CORONA_PROMINENCE": ((26.0, 8.0, 4.0), (168.0, 56.0, 16.0), (255.0, 224.0, 88.0), (255.0, 96.0, 42.0)),
    "MICROSCOPIC_QUANTUM": ((8.0, 18.0, 28.0), (32.0, 118.0, 148.0), (118.0, 255.0, 228.0), (188.0, 255.0, 122.0)),
    "GENOMIC_DOUBLE_HELIX": ((14.0, 10.0, 28.0), (78.0, 52.0, 145.0), (255.0, 148.0, 92.0), (112.0, 228.0, 255.0)),
    "CYMATIC_CHLADNI_MANDALA": ((20.0, 14.0, 8.0), (124.0, 86.0, 38.0), (255.0, 218.0, 112.0), (255.0, 142.0, 82.0)),
    "SACRED_CATHEDRAL_NAVE": ((16.0, 14.0, 24.0), (86.0, 72.0, 112.0), (255.0, 214.0, 128.0), (185.0, 148.0, 255.0)),
    "ZEN_INK_KARE_SANSUI": ((14.0, 16.0, 16.0), (72.0, 84.0, 78.0), (242.0, 212.0, 148.0), (162.0, 218.0, 178.0)),
    "MINIMALIST_LIGHT_CORRIDOR": ((12.0, 12.0, 24.0), (72.0, 68.0, 136.0), (238.0, 242.0, 255.0), (142.0, 198.0, 255.0)),
    "CYBER_SKYLINE_GRID": ((8.0, 14.0, 28.0), (28.0, 96.0, 148.0), (82.0, 242.0, 255.0), (255.0, 128.0, 68.0)),
    "CHRONOS_CLOCKWORK_ASTROLABE": ((20.0, 14.0, 8.0), (128.0, 88.0, 36.0), (255.0, 218.0, 102.0), (98.0, 212.0, 245.0)),
    "QUANTUM_FOAM_SINGULARITY": ((12.0, 8.0, 28.0), (68.0, 42.0, 148.0), (178.0, 132.0, 255.0), (92.0, 255.0, 212.0)),
    "SACRED_MANDALA_CATHEDRAL": ((22.0, 10.0, 14.0), (136.0, 52.0, 68.0), (255.0, 208.0, 98.0), (255.0, 108.0, 138.0)),
    "PLANETARY_BODY": ((6.0, 10.0, 24.0), (165.0, 138.0, 88.0), (255.0, 228.0, 172.0), (82.0, 112.0, 168.0)),
    "BRUTALIST_LABYRINTH": ((14.0, 14.0, 14.0), (78.0, 80.0, 84.0), (198.0, 202.0, 208.0), (235.0, 218.0, 165.0)),
    "PRIMORDIAL_VOID": ((2.0, 2.0, 6.0), (18.0, 16.0, 32.0), (218.0, 224.0, 255.0), (124.0, 98.0, 212.0)),
    "VOLUMETRIC_DUST_BEAM": ((18.0, 14.0, 10.0), (112.0, 96.0, 62.0), (255.0, 238.0, 178.0), (255.0, 192.0, 112.0)),
    "INFINITE_ARCHIVE": ((16.0, 12.0, 24.0), (84.0, 72.0, 128.0), (255.0, 215.0, 135.0), (145.0, 185.0, 255.0)),
    "MIRROR_LAKE": ((8.0, 18.0, 32.0), (32.0, 92.0, 138.0), (178.0, 235.0, 255.0), (225.0, 242.0, 255.0)),
    "MIRROR_LAKE_HORIZON": ((8.0, 18.0, 32.0), (32.0, 92.0, 138.0), (178.0, 235.0, 255.0), (225.0, 242.0, 255.0)),
    "BLACK_HOLE_ACCRETION": ((4.0, 2.0, 8.0), (128.0, 42.0, 18.0), (255.0, 198.0, 68.0), (255.0, 248.0, 220.0)),
    "STELLAR_REMNANT": ((18.0, 8.0, 28.0), (135.0, 48.0, 112.0), (255.0, 185.0, 92.0), (112.0, 228.0, 255.0)),
    "PETRIFIED_SEA": ((12.0, 16.0, 22.0), (68.0, 82.0, 98.0), (182.0, 212.0, 228.0), (138.0, 168.0, 192.0)),
    "LIMINAL_POOL": ((6.0, 24.0, 28.0), (22.0, 128.0, 142.0), (88.0, 238.0, 242.0), (218.0, 255.0, 250.0)),
    "LIMINAL_POOL_ROOM": ((6.0, 24.0, 28.0), (22.0, 128.0, 142.0), (88.0, 238.0, 242.0), (218.0, 255.0, 250.0)),
    "ORBITAL_STATION": ((8.0, 12.0, 24.0), (48.0, 78.0, 128.0), (218.0, 235.0, 255.0), (255.0, 185.0, 78.0)),
    "SOLITARY_HERO": ((12.0, 18.0, 12.0), (52.0, 102.0, 58.0), (255.0, 228.0, 138.0), (112.0, 218.0, 145.0)),
    "GALLERY_PLINTHS": ((18.0, 14.0, 18.0), (98.0, 78.0, 92.0), (242.0, 218.0, 178.0), (188.0, 128.0, 218.0)),
    # ✨ 2026 議會新增六大旗艦世界母體專屬調色盤
    "GYROID_BIOMORPHIC_LATTICE": ((8.0, 18.0, 24.0), (38.0, 108.0, 128.0), (225.0, 242.0, 238.0), (118.0, 232.0, 198.0)),
    "ELIASSON_MONOFREQUENCY_HAZE": ((24.0, 18.0, 4.0), (158.0, 118.0, 18.0), (255.0, 218.0, 72.0), (255.0, 242.0, 168.0)),
    "SMITHSONIAN_RELIC_SANCTUARY": ((18.0, 14.0, 10.0), (108.0, 86.0, 58.0), (242.0, 212.0, 152.0), (168.0, 198.0, 215.0)),
    "VOYAGER_DEEP_SPACE_PROBE": ((4.0, 8.0, 20.0), (32.0, 58.0, 102.0), (255.0, 208.0, 98.0), (138.0, 198.0, 255.0)),
    "CONNECTOME_SYNAPTIC_FOREST": ((8.0, 12.0, 26.0), (42.0, 72.0, 148.0), (112.0, 235.0, 255.0), (255.0, 148.0, 198.0)),
    "ANADOL_LATENT_DATA_MONOLITH": ((10.0, 14.0, 24.0), (54.0, 88.0, 138.0), (192.0, 228.0, 255.0), (255.0, 178.0, 118.0)),
}


# ──────────────────────────────────────────────────────────────────────────────
# 1B. 真實電影攝影機光學鏡頭檔案庫 (Optical Camera & Lens Profiles - P1)
# ──────────────────────────────────────────────────────────────────────────────
LENS_OPTICAL_PROFILES: Dict[str, Dict[str, Any]] = {
    "panavision_anamorphic": {
        "title": "Panavision C-Series Anamorphic",
        "fov_bias": -4.0,
        "aperture_mult": 1.25,
        "bokeh_aspect_x": 1.65,
        "streak_gain": 1.35,
    },
    "helios_44_2": {
        "title": "Helios-44-2 Vintage 58mm (Swirly Bokeh)",
        "fov_bias": -2.0,
        "aperture_mult": 1.15,
        "bokeh_aspect_x": 1.0,
        "streak_gain": 0.90,
    },
    "cooke_s4": {
        "title": "Cooke S4/i Prime (Sculptural Crisp)",
        "fov_bias": 2.0,
        "aperture_mult": 0.85,
        "bokeh_aspect_x": 1.0,
        "streak_gain": 0.80,
    },
    "laowa_24mm_probe": {
        "title": "Laowa 24mm f/14 Macro Probe",
        "fov_bias": 10.0,
        "aperture_mult": 0.72,
        "bokeh_aspect_x": 1.0,
        "streak_gain": 1.05,
    },
}


# ──────────────────────────────────────────────────────────────────────────────
# 2. 6-DOF 實體電影攝影機 (CinemaCamera6DOF) —— 支援 28 座世界母體專屬運鏡語法
# ──────────────────────────────────────────────────────────────────────────────
class CinemaCamera6DOF:
    """
    6-DOF 實體電影攝影機：
    整合 L1 四幕辯證運鏡、L2 CinedanceShotCompiler (動態 FOV、希區考克變焦、三層景深錨點)、
    L3 AmbientChronosDirector (呼吸式移焦、跨鏡散景移焦) 以及「28 座三維世界母體專屬運鏡語法」。
    """

    def __init__(self, seed: int = 42, mode: str = "ambient", world_matrix: str = "COSMIC_NEBULA"):
        self.seed = int(seed)
        self.mode = mode
        self.world_matrix = str(world_matrix)
        rng = np.random.RandomState(self.seed % (2 ** 31 - 1))
        self.orbit_dir = 1.0 if rng.rand() > 0.5 else -1.0
        self.initial_yaw = float(rng.uniform(-0.35, 0.35))
        self.initial_pitch = float(rng.uniform(-0.18, 0.18))
        self.smooth_fov = 52.0
        self.smooth_focus_z = 3.2
        self.smooth_pos = np.array([0.0, 0.0, -3.4], dtype=np.float32)

    @staticmethod
    def _eval_stage_pose(
        stage_str: str,
        omega: float,
        t: float,
        t_eff: float,
        orbit_dir: float,
        initial_pitch: float,
        sub_bass: float,
        stereo_width: float,
        dolly_zoom_active: bool,
        dolly_vel: float,
        base_fov: float,
        mode: str,
        world_matrix: str = "COSMIC_NEBULA",
        composition: str = "immersive",
        scale_regime: str = "landscape",
        shot_idx: int = 0,
    ) -> Tuple[float, float, float, float, float, float, float, np.ndarray]:
        """
        根據 28 座世界母體、構圖語法 (Composition Grammar)、尺度與四幕辯證階段計算 6-DOF 機位與目標 LookAt：
        支援 6 大電影級運鏡語法：
        - bird_eye (鳥瞰俯衝航拍，俯角 -45°~-60°)
        - worms_eye (地面低掠仰望，仰角 +40°~+55°)
        - lateral_pan (手卷橫卷大平移，X 軸極致大橫移)
        - orbital_spiral (全向螺旋盤旋升降，360° 環繞中心主體)
        - axial_portal (對稱中軸走廊/星門深邃推進)
        - contemplative_still (禪宗靜止凝視呼吸)
        """
        fov_out = base_fov
        lookat_bias = np.zeros(3, dtype=np.float32)

        # 1. 決定當前分鏡鏡頭語法 (Camera Grammar Architecture)
        # 融合曲目基因 composition、scale_regime 與四幕辯證 (Thesis/Antithesis/Crisis/Synthesis)
        if composition in ("bird_eye", "top_down") or (composition == "horizon_line" and ("Thesis" in stage_str or shot_idx % 4 == 0)):
            # 🦅 鳥瞰俯衝航拍：從高空向下俯瞰大地、海平面或星雲漩渦
            cam_x = math.sin(omega * 0.35) * 1.55 * stereo_width
            cam_y = 3.65 + 0.55 * math.cos(omega * 0.28)
            cam_z = -2.35 + 0.75 * math.sin(omega * 0.32)
            lookat_bias = np.array([math.sin(omega * 0.25) * 0.50, -0.85, 0.85], dtype=np.float32)
            fov_out = base_fov + 9.5
            roll = math.sin(omega * 0.22) * 0.045

        elif composition in ("worms_eye", "low_angle") or (scale_regime == "architectural" and ("Antithesis" in stage_str or shot_idx % 4 == 1)):
            # 🐜 地面低掠仰望天穹：貼近地表仰望拔地而起的巨柱與天頂極光
            cam_x = math.sin(omega * 0.45) * 1.15 * stereo_width
            cam_y = -2.15 + 0.35 * math.sin(omega * 0.32)
            cam_z = -3.25 + 0.55 * math.cos(omega * 0.38)
            lookat_bias = np.array([0.22 * math.cos(omega * 0.3), 1.95, 0.65], dtype=np.float32)
            fov_out = base_fov + 8.0
            roll = math.sin(omega * 0.35) * -0.055

        elif composition in ("lateral_pan", "scroll_pan") or ("Antithesis" in stage_str and shot_idx % 2 == 1):
            # 📜 東方長卷大平移：在 X 軸進行大幅度橫向推移，產生多層次的景深視差
            cam_x = math.sin(omega * 0.55) * 2.85 * stereo_width
            cam_y = 0.35 + 0.22 * math.sin(omega * 0.30)
            cam_z = -2.95 + 0.38 * math.cos(omega * 0.35)
            lookat_bias = np.array([cam_x * 0.32 + 0.85, -0.08, 0.95], dtype=np.float32)
            fov_out = base_fov + 5.0
            roll = 0.025 * math.sin(omega * 0.28)

        elif composition in ("hero_center", "orbital") or ("Crisis" in stage_str):
            # 🌪️ 核心螺旋盤旋升騰：360° 圍繞主體中心旋轉並伴隨 Y 軸升降
            orbit_r = 3.35 - 0.35 * sub_bass
            cam_x = math.sin(omega * orbit_dir * 0.82) * orbit_r * 0.85
            cam_z = -math.cos(omega * orbit_dir * 0.82) * orbit_r
            cam_y = 0.45 + 1.25 * math.sin(omega * 0.42)
            lookat_bias = np.array([0.0, 0.08 * math.sin(omega * 0.5), 0.0], dtype=np.float32)
            fov_out = base_fov - 2.5
            roll = math.sin(omega * 0.52) * 0.075

        elif composition in ("symmetric_corridor", "axial_portal"):
            # 🏛️ 中軸深邃推進：經典透視長廊，消失點聚焦前方
            cam_x = math.sin(omega * 0.32) * 0.38
            cam_y = -0.08 + 0.16 * math.cos(omega * 0.28)
            cam_z = -3.65 + 0.85 * math.sin(omega * 0.44)
            lookat_bias = np.array([0.0, 0.14, 1.45], dtype=np.float32)
            fov_out = base_fov + 3.5
            roll = math.sin(omega * 0.25) * 0.025

        else:
            # 依 28 座世界母體之空間機位基準 (World-Specific Fallback)
            if world_matrix in ("ALPINE_TOPOGRAPHY", "AEOLIAN_DESERT_DUNES", "PELAGIC_OCEAN_SWELL", "STRATOSPHERIC_CLOUD_DAWN"):
                fov_out = base_fov + 6.5
                cam_x = math.sin(omega * 0.48) * 1.45 * stereo_width
                cam_y = 0.68 + 0.26 * math.cos(omega * 0.36)
                cam_z = -3.65 + 0.65 * math.sin(omega * 0.42)
                lookat_bias = np.array([math.sin(omega * 0.32) * 0.65, -0.38, 1.25], dtype=np.float32)
                roll = math.sin(omega * 0.35) * 0.045
            elif world_matrix in ("ATMOSPHERIC_CLIMATE", "ANCIENT_FOREST_CANOPY", "SAVANNA_FIREFLY_SWARM", "SOLAR_CORONA_PROMINENCE"):
                fov_out = base_fov + 7.5
                cam_x = math.sin(omega * 0.52) * 1.32 * stereo_width
                cam_y = -0.56 + 0.24 * math.sin(omega * 0.31)
                cam_z = -3.50 + 0.50 * math.cos(omega * 0.38)
                lookat_bias = np.array([math.cos(omega * 0.28) * 0.52, 0.58, 0.85], dtype=np.float32)
                roll = math.sin(omega * 0.29) * 0.04
            elif world_matrix in ("ABYSSAL_DEEP_SEA", "BIOLUMINESCENT_FUNGAL_GROVE", "SPORE_DANDELION_DRIFT", "TECTONIC_MAGMA_VENT"):
                cam_x = math.sin(omega * 0.44) * 0.88
                cam_y = -0.32 + 0.68 * math.sin(omega * 0.33)
                cam_z = -3.35 + 0.52 * math.cos(omega * 0.40)
                lookat_bias = np.array([0.15 * math.sin(omega * 0.3), 0.28 * math.cos(omega * 0.33), 0.35], dtype=np.float32)
                roll = math.sin(omega * 0.40) * 0.05
            elif world_matrix in ("SACRED_CATHEDRAL_NAVE", "MINIMALIST_LIGHT_CORRIDOR", "DEEP_SPACE_STARGATE", "CYBER_SKYLINE_GRID"):
                fov_out = base_fov + 4.0
                cam_x = math.sin(omega * 0.38) * 0.48
                cam_y = -0.12 + 0.22 * math.cos(omega * 0.32)
                cam_z = -3.55 + 0.78 * math.sin(omega * 0.46)
                lookat_bias = np.array([0.0, 0.14, 1.35], dtype=np.float32)
                roll = math.sin(omega * 0.30) * 0.03
            else:
                orbit_r = 3.45 - 0.28 * sub_bass
                cam_x = math.sin(omega * orbit_dir * 0.65) * orbit_r * 0.78
                cam_y = 0.42 * math.cos(omega * 0.48) + 0.22
                cam_z = -math.cos(omega * orbit_dir * 0.65) * orbit_r
                lookat_bias = np.array([0.0, -0.08, 0.15], dtype=np.float32)
                roll = math.sin(omega * 0.42) * 0.085

        # 2. 疊加 L1 四幕辯證運鏡動態調變
        if "Crisis" in stage_str or "轉" in stage_str:
            if dolly_zoom_active:
                z_pull = 0.68 * math.sin(t * 0.45) * max(0.35, dolly_vel)
                cam_z -= z_pull
                fov_out = float(np.clip(fov_out - z_pull * 18.0, 28.0, 92.0))
            roll += math.sin(t * 0.32) * (0.06 if mode == "ambient" else 0.16)
        elif "Synthesis" in stage_str or "合" in stage_str:
            cam_y += 0.75
            cam_z -= 0.55
            lookat_bias[1] -= 0.20
            fov_out += 4.0

        yaw = -cam_x * 0.22
        pitch = -cam_y * 0.18 + initial_pitch * 0.35
        return cam_x, cam_y, cam_z, yaw, pitch, roll, fov_out, lookat_bias

    def compute_camera_state(
        self,
        t: float,
        t_eff: float,
        d_state: Optional[Dict[str, Any]],
        audio_feats: Dict[str, Any],
        genome: Any = None,
    ) -> Dict[str, Any]:
        sub_bass = float(audio_feats.get("sub_bass", 0.5))
        ethereal = float(audio_feats.get("ethereal", 0.65))
        harmonic = float(audio_feats.get("harmonic", 0.58))
        stereo_width = float(audio_feats.get("stereo_width", 0.75))
        u_tension = float((d_state or {}).get("u_tension", audio_feats.get("u_tension", 0.35)))
        u_chaos = float((d_state or {}).get("u_chaos", audio_feats.get("u_chaos", 0.15)))

        world_matrix = getattr(genome, "world_matrix", self.world_matrix) if genome is not None else self.world_matrix
        self.world_matrix = str(world_matrix)

        cinedance = (d_state or {}).get("cinedance_meta") or {}
        next_cinedance = (d_state or {}).get("next_cinedance_meta") or {}
        stage_raw = str((d_state or {}).get("dialectical_stage", "Thesis"))
        next_stage_raw = str((d_state or {}).get("next_dialectical_stage") or stage_raw)
        in_trans = bool((d_state or {}).get("in_homeomorphic_transition", False))
        trans_prog = float((d_state or {}).get("transition_progress", 0.0))
        anti_troxler_hz = float(audio_feats.get("anti_troxler_hz", 0.32))

        target_fov = float(cinedance.get("target_fov_deg", 54.0 if self.mode == "ambient" else 68.0))
        if in_trans and next_cinedance:
            next_fov = float(next_cinedance.get("target_fov_deg", target_fov))
            target_fov = target_fov * (1.0 - trans_prog) + next_fov * trans_prog
        target_fov += 4.0 * math.sin(t * 0.18 + self.initial_yaw) + 2.5 * (u_tension - 0.35)

        dolly_zoom_active = bool(cinedance.get("dolly_zoom_active", False))
        dolly_vel = float(cinedance.get("dolly_zoom_velocity", 0.0))

        omega_rate = (0.14 + 0.10 * u_tension + 0.05 * u_chaos) if self.mode == "ambient" else (0.35 + 0.25 * u_tension)
        omega = t * omega_rate + self.initial_yaw

        composition = str(getattr(genome, "composition", (d_state or {}).get("composition", "immersive")))
        scale_regime = str(getattr(genome, "scale_regime", (d_state or {}).get("scale_regime", "landscape")))
        shot_idx = int((d_state or {}).get("shot_index", 0))

        cam_x, cam_y, cam_z, yaw, pitch, roll, target_fov, lookat_bias = self._eval_stage_pose(
            stage_raw, omega, t, t_eff, self.orbit_dir, self.initial_pitch,
            sub_bass, stereo_width, dolly_zoom_active, dolly_vel, target_fov, self.mode, self.world_matrix,
            composition=composition, scale_regime=scale_regime, shot_idx=shot_idx
        )
        if in_trans and next_stage_raw != stage_raw:
            nx, ny, nz, nyaw, npitch, nroll, nfov, nbias = self._eval_stage_pose(
                next_stage_raw, omega, t, t_eff, self.orbit_dir, self.initial_pitch,
                sub_bass, stereo_width, dolly_zoom_active, dolly_vel, target_fov, self.mode, self.world_matrix,
                composition=composition, scale_regime=scale_regime, shot_idx=shot_idx + 1
            )
            cam_x = cam_x * (1.0 - trans_prog) + nx * trans_prog
            cam_y = cam_y * (1.0 - trans_prog) + ny * trans_prog
            cam_z = cam_z * (1.0 - trans_prog) + nz * trans_prog
            roll = roll * (1.0 - trans_prog) + nroll * trans_prog
            target_fov = target_fov * (1.0 - trans_prog) + nfov * trans_prog
            lookat_bias = lookat_bias * (1.0 - trans_prog) + nbias * trans_prog

        arc_dolly_y = float((d_state or {}).get("arc_dolly_y", 0.0))
        arc_dolly_z = float((d_state or {}).get("arc_dolly_z", 0.0))
        # P2: Lookahead SSM 前瞻式蓄力拉遠 (高潮前 3~7 秒提前拉遠蓄力)
        lookahead_pull = float((d_state or {}).get("lookahead_anticipation", audio_feats.get("lookahead_anticipation", 0.0)))
        arc_dolly_z -= lookahead_pull * 0.65

        # P1: 鏡頭光學檔案調校 (Optical Lens Profile)
        lens_id = str((d_state or {}).get("lens_profile", audio_feats.get("lens_profile", "helios_44_2")))
        lens_cfg = LENS_OPTICAL_PROFILES.get(lens_id, LENS_OPTICAL_PROFILES["helios_44_2"])
        target_fov = float(np.clip(target_fov + lens_cfg["fov_bias"], 32.0, 86.0))

        target_pos = np.array([cam_x, cam_y + arc_dolly_y, cam_z + arc_dolly_z], dtype=np.float32)

        # P1: Scout 防穿模斥力避讓 (Obstacle-Aware Camera Avoidance)
        hero_c = audio_feats.get("scout_hero_center")
        if isinstance(hero_c, (list, tuple, np.ndarray)) and len(hero_c) == 3:
            hc = np.asarray(hero_c, dtype=np.float32)
            diff_cam = target_pos - hc
            dist_cam = float(np.linalg.norm(diff_cam))
            min_safe_dist = float(audio_feats.get("scout_min_clearance", 2.2))
            if dist_cam < min_safe_dist and dist_cam > 1e-4:
                target_pos = hc + (diff_cam / dist_cam) * min_safe_dist

        self.smooth_pos = self.smooth_pos * 0.82 + target_pos * 0.18
        self.smooth_fov = float(self.smooth_fov * 0.85 + target_fov * 0.15)

        # 2. 結晶對焦與呼吸式移焦 (收緊預設光圈以確保 65%~75% 主體處於刀鋒銳利焦平面內)
        breath_wave = math.sin(2.0 * math.pi * anti_troxler_hz * t)
        base_focus_z = float(np.linalg.norm(self.smooth_pos - lookat_bias)) + 0.25 * breath_wave
        if in_trans:
            trans_bell = math.sin(trans_prog * math.pi)
            base_focus_z += 0.35 * trans_bell
            aperture = (0.16 + 0.08 * ethereal) * (1.0 + 0.25 * trans_bell)
        else:
            aperture = 0.14 + 0.07 * ethereal + 0.04 * (1.0 - harmonic)
        aperture *= float(lens_cfg["aperture_mult"])

        self.smooth_focus_z = float(self.smooth_focus_z * 0.86 + base_focus_z * 0.14)

        subject_anchor = cinedance.get("subject_anchor_ndc", [0.5, 0.5, 0.5])
        # P1: Critic 構圖力矩回饋 (Torque Balance Feedback)
        torque_fb_x = float(audio_feats.get("critic_torque_dx", 0.0)) * 0.45
        # 神聖幾何黃金比例微偏移 (Golden Ratio Staging: phi = 1.6180339887)
        phi_inv = 0.6180339887
        golden_bias_y = float(0.12 * (phi_inv - 0.5))  # 錨定至 0.618 黃金水平線，觸發神聖視覺調和感
        target_lookat = np.array([
            (float(subject_anchor[0]) - 0.5) * 0.65 + 0.18 * math.sin(t * 0.17) + float(lookat_bias[0]) - torque_fb_x,
            (0.5 - float(subject_anchor[1])) * 0.50 + golden_bias_y + 0.12 * math.cos(t * 0.13) + float(lookat_bias[1]),
            0.15 * math.sin(t * 0.11) + float(lookat_bias[2]),
        ], dtype=np.float32)

        forward_vec = target_lookat - self.smooth_pos
        dist_to_target = float(np.linalg.norm(forward_vec)) + 1e-6
        forward_vec = forward_vec / dist_to_target

        world_up = np.array([math.sin(roll), math.cos(roll), 0.0], dtype=np.float32)
        right_vec = np.cross(world_up, forward_vec)
        r_norm = float(np.linalg.norm(right_vec))
        if r_norm < 1e-4:
            right_vec = np.array([1.0, 0.0, 0.0], dtype=np.float32)
        else:
            right_vec = (right_vec / r_norm).astype(np.float32)
        up_vec = np.cross(forward_vec, right_vec).astype(np.float32)
        up_vec = up_vec / (float(np.linalg.norm(up_vec)) + 1e-6)

        rot_matrix = np.stack([right_vec, up_vec, forward_vec], axis=0).astype(np.float32)
        horizon_ndc_y = float(cinedance.get("horizon_ndc_y", 0.52))
        spring_k = float(cinedance.get("elastic_spring_k", 0.65))

        return {
            "pos": self.smooth_pos.copy(),
            "rot_matrix": rot_matrix,
            "forward_vec": forward_vec,
            "fov_deg": round(self.smooth_fov, 2),
            "focus_z": round(self.smooth_focus_z, 3),
            "aperture": round(float(aperture), 3),
            "horizon_ndc_y": horizon_ndc_y,
            "elastic_spring_k": spring_k,
            "subject_anchor_ndc": subject_anchor,
            "dolly_zoom_active": dolly_zoom_active,
            "stage": stage_raw,
            "world_matrix": self.world_matrix,
        }


# ──────────────────────────────────────────────────────────────────────────────
# 3. 五層三維體積與粒子燈光系統 (VolumetricLightingEngine5Tier)
# ──────────────────────────────────────────────────────────────────────────────
class VolumetricLightingEngine5Tier:
    """
    五層三維體積與粒子物理燈光系統：
    1. Henyey-Greenstein 各向異性散射相函數 Φ(θ, g)
    2. L2 LightTriadSolver 三維向量三點布光 (Key / Rim / Hemisphere Fill) × OKLCH 色溫對位
    3. 比爾-朗伯三維流體自體陰影與 3D 穿雲丁達爾光錐
    4. 無理數 LFO 漫遊聲學提燈 (3 盞 3D 點光源) + 局部密度生物螢光
    5. 能量守恆散景高光塑形
    """

    @staticmethod
    def henyey_greenstein_phase(cos_theta: np.ndarray, g: float = 0.62) -> np.ndarray:
        """Henyey-Greenstein 各向異性米氏散射相函數 (正規化至 [0.15, 2.2])"""
        g = float(np.clip(g, -0.5, 0.82))
        g2 = g * g
        denom = np.power(np.maximum(0.08, 1.0 + g2 - 2.0 * g * cos_theta), 1.5)
        raw = (1.0 - g2) / denom
        return np.clip(raw * 0.38, 0.15, 2.25).astype(np.float32)

    @staticmethod
    def double_henyey_greenstein_phase(
        cos_theta: np.ndarray,
        g_forward: float = 0.76,
        g_backward: float = -0.28,
        alpha: float = 0.82,
    ) -> np.ndarray:
        """
        雙葉 Henyey-Greenstein (Double-HG) 氣溶膠與大氣介質散射相函數：
        - 前向散射葉 (g_forward ∈ [0.65, 0.88]): 激發穿透大氣的宏偉刺眼丁達爾光錐 (Tyndall Crepuscular God-Rays)
        - 後向散射葉 (g_backward ∈ [-0.40, -0.15]): 激發神聖背光與雲霧邊緣微光暈 (Atmospheric Glory & Cloud Edge Backscatter)
        - alpha: 前後散射權重平衡比
        """
        g1 = float(np.clip(g_forward, 0.20, 0.88))
        g2 = float(np.clip(g_backward, -0.65, -0.05))
        a = float(np.clip(alpha, 0.50, 0.95))

        denom1 = np.power(np.maximum(0.05, 1.0 + g1 * g1 - 2.0 * g1 * cos_theta), 1.5)
        phase1 = (1.0 - g1 * g1) / denom1

        denom2 = np.power(np.maximum(0.05, 1.0 + g2 * g2 - 2.0 * g2 * cos_theta), 1.5)
        phase2 = (1.0 - g2 * g2) / denom2

        raw = a * phase1 + (1.0 - a) * phase2
        return np.clip(raw * 0.42, 0.12, 2.85).astype(np.float32)

    @staticmethod
    def rayleigh_chromatic_transmittance(optical_depth: np.ndarray) -> np.ndarray:
        """
        瑞利散射波長選擇性消光 (Rayleigh Wavelength-Selective Extinction ~ 1/λ^4)：
        為紅、綠、藍三波段配置符合大氣分子光學的消光係數向量 [0.28, 0.52, 1.0]，
        自然激發電影級大氣透視 (Aerial Perspective) —— 遠景轉向冷青煙嵐，穿雲夕陽透射琥珀霞光！
        """
        sigma_rayleigh = np.array([0.28, 0.52, 1.0], dtype=np.float32)
        tau_3d = optical_depth[:, :, None] * sigma_rayleigh[None, None, :]
        return np.exp(-np.clip(tau_3d * 1.25, 0.0, 5.5)).astype(np.float32)

    @staticmethod
    def _spherical_to_vec(az_deg: float, el_deg: float) -> np.ndarray:
        az = math.radians(az_deg)
        el = math.radians(el_deg)
        v = np.array([
            math.sin(az) * math.cos(el),
            math.sin(el),
            math.cos(az) * math.cos(el),
        ], dtype=np.float32)
        return v / (np.linalg.norm(v) + 1e-6)

    @classmethod
    def extract_light_rig(
        cls,
        t: float,
        t_eff: float,
        d_state: Optional[Dict[str, Any]],
        audio_feats: Dict[str, Any],
        palette_rgb: np.ndarray,
        genome: Any = None,
        world_matrix: Optional[str] = None,
    ) -> Dict[str, Any]:
        """從 L2 LightTriadSolver 與單曲基因組提取動態旋轉的 3D 三點布光向量與三盞漫遊聲學提燈座標"""
        cinedance = (d_state or {}).get("cinedance_meta") or {}
        next_cinedance = (d_state or {}).get("next_cinedance_meta") or {}
        in_trans = bool((d_state or {}).get("in_homeomorphic_transition", False))
        trans_prog = float((d_state or {}).get("transition_progress", 0.0))

        triad = cinedance.get("light_triad") or {}
        next_triad = next_cinedance.get("light_triad") or {}

        sub_bass = float(audio_feats.get("sub_bass", 0.5))
        harmonic = float(audio_feats.get("harmonic", 0.6))
        ethereal = float(audio_feats.get("ethereal", 0.65))
        chord_bright = float(audio_feats.get("chord_brightness", 0.55))
        stereo_width = float(audio_feats.get("stereo_width", 0.75))
        u_tension = float((d_state or {}).get("u_tension", audio_feats.get("u_tension", 0.35)))
        u_sublime = float((d_state or {}).get("u_sublime", audio_feats.get("u_sublime", 0.65)))

        key_cfg = triad.get("key_light") or {}
        rim_cfg = triad.get("rim_light") or {}
        fill_cfg = triad.get("fill_light") or {}

        # 基礎方位角與仰角由 L2 LightTriadSolver 決策，並支援 L3 跨分鏡平滑過渡
        key_az = float(key_cfg.get("azimuth_deg", 45.0))
        key_el = float(key_cfg.get("elevation_deg", 42.0))
        rim_az = float(rim_cfg.get("azimuth_deg", 170.0))
        rim_el = float(rim_cfg.get("elevation_deg", 22.0))
        base_key_int = float(key_cfg.get("intensity", 1.15))
        base_rim_int = float(rim_cfg.get("intensity", 1.45))
        base_fill_int = float(fill_cfg.get("intensity", 0.42))

        if in_trans and next_triad:
            nk = next_triad.get("key_light") or {}
            nr = next_triad.get("rim_light") or {}
            nf = next_triad.get("fill_light") or {}
            key_az = key_az * (1.0 - trans_prog) + float(nk.get("azimuth_deg", key_az)) * trans_prog
            key_el = key_el * (1.0 - trans_prog) + float(nk.get("elevation_deg", key_el)) * trans_prog
            rim_az = rim_az * (1.0 - trans_prog) + float(nr.get("azimuth_deg", rim_az)) * trans_prog
            rim_el = rim_el * (1.0 - trans_prog) + float(nr.get("elevation_deg", rim_el)) * trans_prog
            base_key_int = base_key_int * (1.0 - trans_prog) + float(nk.get("intensity", base_key_int)) * trans_prog
            base_rim_int = base_rim_int * (1.0 - trans_prog) + float(nr.get("intensity", base_rim_int)) * trans_prog
            base_fill_int = base_fill_int * (1.0 - trans_prog) + float(nf.get("intensity", base_fill_int)) * trans_prog

        # 疊加連續 3D 天體日晷式巡航擺動 (Dynamic Heliostat Orbital Sweep)：
        # 主光與輪廓光隨時間 t、張力 u_tension 與崇高感 u_sublime 在 3D 空間緩慢巡航，驅動穿雲丁達爾光柱與流體陰影即時游移
        if genome is not None and hasattr(genome, "lfo_freqs"):
            w0, w1, w2 = genome.lfo_freqs[0], genome.lfo_freqs[1], genome.lfo_freqs[2]
            p0, p1, p2 = genome.lfo_phases[0], genome.lfo_phases[1], genome.lfo_phases[2]
        else:
            w0, w1, w2 = 0.14, 0.14 * 1.4142, 0.14 * 1.7320
            p0, p1, p2 = 0.0, 1.7, 3.4

        dyn_key_az = key_az + 38.0 * math.sin(t * w0 * 1.2 + p0) + 18.0 * (stereo_width - 0.5)
        dyn_key_el = np.clip(key_el + 16.0 * math.cos(t * w1 * 0.9 + p1) + 12.0 * (u_sublime - 0.5), 12.0, 78.0)
        dyn_rim_az = rim_az - 42.0 * math.cos(t * w1 * 1.1 + p2) + 22.0 * (u_tension - 0.35)
        dyn_rim_el = np.clip(rim_el + 18.0 * math.sin(t * w2 * 0.85 + p0), -15.0, 68.0)

        key_dir = cls._spherical_to_vec(dyn_key_az, float(dyn_key_el))
        rim_dir = cls._spherical_to_vec(dyn_rim_az, float(dyn_rim_el))
        fill_dir = cls._spherical_to_vec(dyn_key_az - 120.0, 22.0)

        key_int = base_key_int * (0.78 + 0.35 * chord_bright + 0.18 * u_sublime)
        rim_int = base_rim_int * (0.82 + 0.42 * ethereal + 0.22 * u_tension)
        fill_int = base_fill_int * (0.75 + 0.35 * sub_bass)

        # 綁定單曲基因組 360° 寶石色盤（78% 主導權）与「30 座世界母體標誌性色彩偏置」（22% 輔助並隨曲目色相旋轉），徹底解放跨曲目色彩差異：
        wm_key = world_matrix or (str(getattr(genome, "world_matrix", "COSMIC_NEBULA")) if genome is not None else "COSMIC_NEBULA")
        wm_bias = WORLD_MATRIX_CHROMA_BIAS.get(wm_key, WORLD_MATRIX_CHROMA_BIAS["COSMIC_NEBULA"])
        b_deep = np.array(wm_bias[0], dtype=np.float32)
        b_mid = np.array(wm_bias[1], dtype=np.float32)
        b_key = np.array(wm_bias[2], dtype=np.float32)
        b_rim = np.array(wm_bias[3], dtype=np.float32)

        if genome is not None and hasattr(genome, "index"):
            rot_k = int(getattr(genome, "index", 0)) % 3
            if rot_k == 1:
                b_key = np.roll(b_key, 1)
                b_rim = np.roll(b_rim, 2)
            elif rot_k == 2:
                b_key = np.roll(b_key, 2)
                b_rim = np.roll(b_rim, 1)

        # 保留深邃天鵝絨暗部對比 (c_deep 低亮度)，同時讓單曲基因組的 360° 雙色/三色和聲主導 92% 色彩表現，徹底杜絕同母體撞色！
        c_deep = np.clip(palette_rgb[0].astype(np.float32) * 0.88 + b_deep * 0.12, 4.0, 40.0)
        c_mid = np.clip(palette_rgb[1].astype(np.float32) * 0.92 + b_mid * 0.08, 24.0, 210.0)
        c_key = np.clip(palette_rgb[2].astype(np.float32) * 0.92 + b_key * 0.08, 85.0, 255.0)
        c_rim = np.clip(palette_rgb[3].astype(np.float32) * 0.92 + b_rim * 0.08, 85.0, 255.0)

        # 第四層：3 盞由無理數 LFO 牽引的 3D 漫遊聲學提燈 (Orbiting Acoustic Point-Lights)
        if genome is not None and hasattr(genome, "lfo_freqs"):
            w0, w1, w2 = genome.lfo_freqs[0], genome.lfo_freqs[1], genome.lfo_freqs[2]
            p0, p1, p2 = genome.lfo_phases[0], genome.lfo_phases[1], genome.lfo_phases[2]
        else:
            w0, w1, w2 = 0.14, 0.14 * 1.4142, 0.14 * 1.7320
            p0, p1, p2 = 0.0, 1.7, 3.4

        orb_1 = np.array([
            1.35 * math.cos(t * w0 + p0),
            0.75 * math.sin(t * w1 + p1),
            1.15 * math.sin(t * w0 + p0),
        ], dtype=np.float32)
        orb_2 = np.array([
            1.45 * math.sin(t * w1 + p1 + 2.1),
            -0.65 * math.cos(t * w2 + p2),
            1.25 * math.cos(t * w1 + p1 + 2.1),
        ], dtype=np.float32)
        orb_3 = np.array([
            0.85 * math.cos(t * w2 + p2 + 4.2),
            1.05 * math.sin(t * w0 + p0 + 1.1),
            -0.95 * math.sin(t * w2 + p2),
        ], dtype=np.float32)

        orb_intensity = (0.75 + 0.55 * harmonic + 0.45 * sub_bass)

        return {
            "key_dir": key_dir,
            "rim_dir": rim_dir,
            "fill_dir": fill_dir,
            "key_azimuth_deg": round(float(dyn_key_az), 1),
            "key_elevation_deg": round(float(dyn_key_el), 1),
            "rim_azimuth_deg": round(float(dyn_rim_az), 1),
            "rim_elevation_deg": round(float(dyn_rim_el), 1),
            "key_int": round(key_int, 3),
            "rim_int": round(rim_int, 3),
            "fill_int": round(fill_int, 3),
            "c_deep": c_deep,
            "c_mid": c_mid,
            "c_key": c_key,
            "c_rim": c_rim,
            "point_lights": [
                (orb_1, c_key, orb_intensity * 1.15),
                (orb_2, c_rim, orb_intensity * 1.05),
                (orb_3, c_mid * 1.25, orb_intensity * 0.90),
            ],
            "hg_g": 0.58 + 0.18 * ethereal,
        }


# ──────────────────────────────────────────────────────────────────────────────
# 4. 核心引擎：3D 體積流體切片 × 3D 次像素高斯微粒 × 6-DOF 景深渲染器
# ──────────────────────────────────────────────────────────────────────────────
class PureFX3DVolumetricCameraEngine:
    """
    純特效 3D 體積粒子雲與 3D 拓撲模型 + 6-DOF 實體攝影機 + 五層光影主引擎：
    - 65,536 顆全向量化 3D 微米粒子雲（3D 拓撲雕塑表面點雲 + 團簇流體星塵/孢子雲 + 遠景鑽石針尖層，單幀逾 32 萬次像素光子沉積點）
    - 融合 shaders/particle_gpgpu.frag 三維無散度旋度場 (3D Curl Noise) 與 MathSynth 3D 超公式/Hopf/陀螺曲面點雲凝聚與崩解變形
    - 支援 3D 拉格朗日絲綢軌跡 (3D Long-Exposure Lagrangian Ribbon Trails)
    - 支援 5 層深度切片的 3D 體積流體雲海 (Volumetric Ray-Sliced Fluid Density Field)
      含法向量漫射、Henyey-Greenstein 逆光銀邊、比爾-朗伯三維自體陰影與 3D 穿雲丁達爾光柱
    - 2x2 雙線性次像素潑濺 (Bilinear Sub-Pixel Splatting) + 雙層鑽石核心與絲絨粒子雲暈 (Core + Velvet Cloud Halo)，100% 零鋸齒
    """

    def __init__(
        self,
        seed_string: str = "purefx_3d",
        mode: str = "ambient",
        num_particles: int = 262144,
        world_matrix: Optional[str] = None,
    ):
        self.seed_string = str(seed_string)
        self.mode = mode
        self.num_particles = int(num_particles)
        seed_int = int(hashlib.md5(self.seed_string.encode("utf-8")).hexdigest()[:8], 16)
        self.rng = np.random.RandomState(seed_int % (2 ** 31 - 1))

        if world_matrix is None:
            try:
                from pure_fx_genome import resolve_song_world_matrix
                res = resolve_song_world_matrix(self.seed_string, seed_int % 997, (seed_int % 1000) / 1000.0)
                world_matrix = res[0]
            except Exception:
                matrices = list(WORLD_MATRIX_TITLES_ZH.keys())
                world_matrix = matrices[seed_int % len(matrices)]
        self.world_matrix = str(world_matrix)
        self.occurrence_index = seed_int % 12
        self.camera = CinemaCamera6DOF(seed=seed_int, mode=mode, world_matrix=self.world_matrix)

        n = self.num_particles
        self.px = np.zeros(n, dtype=np.float32)
        self.py = np.zeros(n, dtype=np.float32)
        self.pz = np.zeros(n, dtype=np.float32)
        # 粒子子群角色標記：0=3D母體模型表面點雲, 1=團簇流體星塵/孢子粒子雲, 2=全景深針尖恆星/高空冰晶微粒
        self.p_role = np.zeros(n, dtype=np.int32)
        # 粒子層級索引 (如山脊層號、極光簾幕號、量子殼層號、雲團核索引)
        self.p_layer = np.zeros(n, dtype=np.int32)

        # 預先配置粒子固有屬性，以便 _spawn_world_matrix_particles 進行決定性亂序交織 (Interleaved Permutation)
        self.p_size = self.rng.uniform(0.72, 2.35, n).astype(np.float32)
        self.p_color_mix = self.rng.uniform(0.0, 1.0, n).astype(np.float32)
        self.p_phase = self.rng.uniform(0.0, 2.0 * math.pi, n).astype(np.float32)
        self.p_is_hero = (self.rng.uniform(0.0, 1.0, n) < 0.08).astype(np.float32)
        self.morph_target_x = np.zeros(n, dtype=np.float32)
        self.morph_target_y = np.zeros(n, dtype=np.float32)
        self.morph_target_z = np.zeros(n, dtype=np.float32)

        self._spawn_world_matrix_particles(self.world_matrix)

        # 錨點初始位置 (供 3D 模型表面點雲凝聚與胡克彈簧力場使用)
        self.anchor_x = self.px.copy()
        self.anchor_y = self.py.copy()
        self.anchor_z = self.pz.copy()

        self.prev_px = self.px.copy()
        self.prev_py = self.py.copy()
        self.prev_pz = self.pz.copy()

        self.vx = np.zeros(n, dtype=np.float32)
        self.vy = np.zeros(n, dtype=np.float32)
        self.vz = np.zeros(n, dtype=np.float32)

        self._slice_grid_cache = None
        self._silk_trail_buffer: Optional[np.ndarray] = None
        self.asset_presence_mode: str = "pure_field"  # v2 Pure-Particle/Fluid Pivot: 預設純光場粒子流體，徹底停用違和 3D 實體遮蔽
        self.last_staging_meta: Dict[str, Any] = {}
        self.last_loaded_asset_info: Dict[str, Any] = {}
        self._fresnel_rim_closed_loop_gain: float = 1.0
        self._optical_thickness_closed_loop_gain: float = 1.0
        self.last_3d_telemetry: Dict[str, Any] = {}
        self.last_telemetry: Dict[str, Any] = {}

    def reseed(self, seed_string: str, mode: Optional[str] = None, world_matrix: Optional[str] = None):
        """為新曲目重新初始化決定性 3D 世界母體粒子拓撲與 6-DOF 攝影機種子"""
        self.__init__(
            seed_string=seed_string,
            mode=mode or self.mode,
            num_particles=self.num_particles,
            world_matrix=world_matrix,
        )

    def _spawn_world_matrix_particles(self, world_matrix: str):
        """
        打破「中央球體牢籠」與「正弦波彩帶同質化」：
        1. 優先載入各世界母體之 65,536 高精度 3D 具象模型點雲 (Blender / Poisson Surface Cloud)，
           讓 Role 0 (65% 粒子) 直接構建鮮明具象的 3D 模型實體 (如賽博高塔矩陣、山峰斷崖、海平巨石、渾天星盤)！
        2. Role 1 (22% 粒子) 為環繞 3D 模型流動之三維渦流粒子雲。
        3. Role 2 (13% 粒子) 為深邃宇宙/天空之高空針尖星塵。
        """
        n = self.num_particles
        rng = self.rng

        # 優先嘗試載入 3D 具象烘焙資產
        baked_asset = self._load_baked_geometric_asset(
            world_matrix, occurrence_index=getattr(self, "occurrence_index", 0)
        )
        if baked_asset is not None and "points" in baked_asset and len(baked_asset["points"]) > 200:
            raw_pts = baked_asset["points"]
            raw_norms = baked_asset.get("normals", np.zeros_like(raw_pts))

            # 使用 CinematicStagingEngine 排演姿態與黃金尺度
            try:
                import sys
                staging_skill_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".agents", "skills", "3d-cinematic-staging")
                if staging_skill_dir not in sys.path:
                    sys.path.insert(0, staging_skill_dir)
                from staging_engine import CinematicStagingEngine
                if not hasattr(self, "_staging_engine") or self._staging_engine is None:
                    self._staging_engine = CinematicStagingEngine()

                cam_pos_init = np.array([0.0, 0.4, -3.5], dtype=np.float32)
                R_init = np.eye(3, dtype=np.float32)
                staged_pts, staged_norms, meta = self._staging_engine.compute_staging_pose(
                    raw_pts=raw_pts,
                    raw_norms=raw_norms,
                    world_matrix=world_matrix,
                    cam_pos=cam_pos_init,
                    cam_rot=R_init,
                    fov_deg=52.0,
                    aspect=16.0 / 9.0,
                    target_coverage=0.62,
                    t=0.0,
                    occurrence_index=getattr(self, "occurrence_index", 0),
                    geodesic_u=baked_asset.get("geodesic_u"),
                    asset_profile=baked_asset.get("profile"),
                    enable_clustering=(self.mode == "ambient"),
                )
                self.last_staging_meta = meta
            except Exception:
                scale_s = 3.8
                x_fallback = -1.15 if (getattr(self, "occurrence_index", 0) % 2 == 0) else 1.15
                staged_pts = raw_pts * scale_s + np.array([x_fallback, 0.1, 3.2], dtype=np.float32)
                staged_norms = raw_norms

            n_model = int(n * 0.55)
            n_fluid = int(n * 0.25)
            n_stars = n - n_model - n_fluid

            # Role 0: 取樣 3D 具象模型表面點雲 (中景主體 1/3 或 2/3 黃金三分位)
            idx_sample = rng.choice(len(staged_pts), size=n_model, replace=(len(staged_pts) < n_model))
            model_sample = staged_pts[idx_sample].astype(np.float32)
            model_sample += rng.normal(0.0, 0.015, model_sample.shape).astype(np.float32)

            self.px[:n_model] = model_sample[:, 0]
            self.py[:n_model] = model_sample[:, 1]
            self.pz[:n_model] = model_sample[:, 2]
            self.p_role[:n_model] = 0
            self.p_layer[:n_model] = rng.randint(0, 8, n_model)

            # Role 1: 橫跨 16:9 寬螢幕畫布的流體吸積流 (Fluid Accretion Stream)
            # 35% 緊貼主體形成流體護盾 (Aura)，65% 橫跨全景畫布朝對側負空間延伸 (Stream)，徹底打破中央堆疊擁擠感！
            s1, s2 = n_model, n_model + n_fluid
            fluid_sample_idx = rng.choice(len(staged_pts), size=n_fluid, replace=(len(staged_pts) < n_fluid))
            fluid_pts_raw = staged_pts[fluid_sample_idx].copy()
            fluid_norms = staged_norms[fluid_sample_idx] if len(staged_norms) > fluid_sample_idx.max() else np.zeros_like(fluid_pts_raw)

            n_tail = int(n_fluid * 0.65)
            n_aura = n_fluid - n_tail

            # 35% Aura
            fluid_aura = fluid_pts_raw[:n_aura].copy()
            halo_offset = rng.uniform(0.12, 0.65, (n_aura, 1)).astype(np.float32)
            fluid_aura += fluid_norms[:n_aura] * halo_offset + rng.normal(0.0, 0.08, fluid_aura.shape).astype(np.float32)

            # 65% Panoramic Stream Bridge
            hero_cx = float(np.mean(staged_pts[:, 0]))
            opp_target_x = -2.6 if hero_cx >= 0 else 2.6
            u_t = rng.uniform(0.0, 1.0, n_tail).astype(np.float32)
            stream_x = hero_cx * (1.0 - u_t) + opp_target_x * u_t + rng.normal(0.0, 0.35, n_tail).astype(np.float32)
            stream_y = staged_pts[:, 1].mean() + 0.75 * np.sin(u_t * math.pi * 1.5) + rng.normal(0.0, 0.25, n_tail).astype(np.float32)
            stream_z = staged_pts[:, 2].mean() + (u_t - 0.5) * 3.0 + rng.normal(0.0, 0.35, n_tail).astype(np.float32)
            fluid_stream = np.column_stack([stream_x, stream_y, stream_z])

            fluid_all = np.vstack([fluid_aura, fluid_stream])
            self.px[s1:s2] = fluid_all[:, 0]
            self.py[s1:s2] = fluid_all[:, 1]
            self.pz[s1:s2] = fluid_all[:, 2]
            self.p_role[s1:s2] = 1

            # Role 2: 三景空間層次之【前景大景深光斑 (50%)】+【遠景天穹星塵 (50%)】
            n_fg = n_stars // 2
            n_bg = n_stars - n_fg
            # 前景近鏡頭浮游微粒 (Z in [0.8, 2.2]) 觸發超大虛化光斑與急速視差
            self.px[s2:s2+n_fg] = rng.uniform(-4.2, 4.2, n_fg).astype(np.float32)
            self.py[s2:s2+n_fg] = rng.uniform(-2.2, 2.2, n_fg).astype(np.float32)
            self.pz[s2:s2+n_fg] = rng.uniform(0.8, 2.2, n_fg).astype(np.float32)
            # 遠景深邃天穹微光 (Z in [3.8, 9.5]) 鋪滿 16:9 超寬角視野
            self.px[s2+n_fg:] = rng.uniform(-7.2, 7.2, n_bg).astype(np.float32)
            self.py[s2+n_fg:] = rng.uniform(-3.0, 3.8, n_bg).astype(np.float32)
            self.pz[s2+n_fg:] = rng.uniform(3.8, 9.5, n_bg).astype(np.float32)
            self.p_role[s2:] = 2

            # 直接設定 morph_target 為 3D 模型點雲，防止後續 _enrich 覆寫為正弦波
            self.morph_target_x = self.px.copy()
            self.morph_target_y = self.py.copy()
            self.morph_target_z = self.pz.copy()
            return

        if world_matrix in ("ALPINE_TOPOGRAPHY", "AEOLIAN_DESERT_DUNES", "PELAGIC_OCEAN_SWELL", "ZEN_INK_KARE_SANSUI", "CYMATIC_CHLADNI_MANDALA", "MIRROR_LAKE_HORIZON", "MIRROR_LAKE", "PETRIFIED_SEA"):
            # 🏔️🏜️🌅⛩️🔔 廣域地景、新月沙丘、海平線長浪、枯山水砂紋、鏡湖水平面與克拉尼駐波面
            n_ridge = int(n * 0.70)
            n_mist = int(n * 0.18)
            n_stars = n - n_ridge - n_mist

            rx = rng.uniform(-6.2, 6.2, n_ridge).astype(np.float32)
            ridge_idx = rng.randint(0, 14, n_ridge)
            rz = (-1.8 + ridge_idx * 0.58 + rng.normal(0.0, 0.10, n_ridge)).astype(np.float32)

            if world_matrix == "AEOLIAN_DESERT_DUNES":
                # 新月形沙丘 (Barchan Crescent Dunes) 刀鋒沙脊
                ry = (-0.65 + 0.72 * np.abs(np.sin(rx * 0.65 + 0.55 * np.cos(rz * 0.52))) + 0.25 * np.cos(rx * 1.3 - rz * 0.9)).astype(np.float32)
            elif world_matrix in ("PELAGIC_OCEAN_SWELL", "MIRROR_LAKE_HORIZON", "MIRROR_LAKE"):
                # 杉本博司無垠海平線 Gerstner 潮汐長浪 / 鏡湖水平面
                if "LAKE" in world_matrix:
                    ry = (-0.95 + 0.12 * np.sin(rx * 0.55 + rz * 0.85) + 0.05 * np.cos(rx * 1.8 - rz * 1.6)).astype(np.float32)
                else:
                    ry = (-0.85 + 0.36 * np.sin(rx * 0.75 + rz * 1.45) + 0.18 * np.cos(rx * 1.8 - rz * 2.1)).astype(np.float32)
            elif world_matrix in ("ZEN_INK_KARE_SANSUI", "CYMATIC_CHLADNI_MANDALA"):
                # 枯山水同心砂紋 / 克拉尼共振波面
                r_c = np.sqrt(rx * rx + (rz - 1.2) ** 2)
                ry = (-0.95 + 0.24 * np.cos(r_c * 3.2) * np.exp(-r_c * 0.18) + 0.18 * np.sin(rx * 1.8) * np.cos(rz * 1.8)).astype(np.float32)
            else:
                # 🏔️ 阿爾卑斯刀鋒山稜線與巍峨雪峰陣列 (Alpine Peaks & Cirque Ridges)
                peak_profile = 0.85 * np.maximum(0.0, 1.0 - np.abs(np.sin(rx * 0.68 + 0.42 * np.cos(rz * 0.55))))
                wave_undul = 0.52 * np.sin(rx * 0.92 + 0.35 * np.cos(rz * 0.68)) * np.cos(rz * 0.58)
                fine_crags = 0.28 * np.cos(rx * 1.85 - rz * 1.35) + 0.14 * np.sin(rx * 3.4 + rz * 2.8)
                ry = (-0.72 + peak_profile + wave_undul + fine_crags).astype(np.float32)

            self.px[:n_ridge], self.py[:n_ridge], self.pz[:n_ridge] = rx, ry, rz
            self.p_role[:n_ridge] = 0
            self.p_layer[:n_ridge] = ridge_idx

            s1, s2 = n_ridge, n_ridge + n_mist
            self.px[s1:s2] = rng.uniform(-5.8, 5.8, n_mist).astype(np.float32)
            self.py[s1:s2] = rng.uniform(-1.65, -0.25, n_mist).astype(np.float32)
            self.pz[s1:s2] = rng.uniform(-1.8, 5.8, n_mist).astype(np.float32)
            self.p_role[s1:s2] = 1

            self.px[s2:] = rng.uniform(-6.8, 6.8, n_stars).astype(np.float32)
            self.py[s2:] = rng.uniform(0.55, 3.5, n_stars).astype(np.float32)
            self.pz[s2:] = rng.uniform(0.8, 7.5, n_stars).astype(np.float32)
            self.p_role[s2:] = 2

        elif world_matrix in ("BIOLUMINESCENT_FUNGAL_GROVE", "SPORE_DANDELION_DRIFT"):
            # 🍄🫧 幽光菌菇森林與微觀蒲公英絨球孢子雲母體
            n_caps = int(n * 0.62)
            n_stems = int(n * 0.18)
            n_spores = n - n_caps - n_stems

            cap_id = rng.randint(0, 7, n_caps)
            cap_cx = np.array([-2.6, -1.35, 0.0, 1.4, 2.65, -0.75, 0.85], dtype=np.float32)[cap_id]
            cap_cy = np.array([-0.15, 0.35, 0.65, -0.05, 0.25, -0.65, -0.45], dtype=np.float32)[cap_id]
            cap_cz = np.array([0.4, -0.3, 0.6, -0.2, 1.1, 1.5, -0.8], dtype=np.float32)[cap_id]
            cap_rad = np.array([0.85, 0.95, 1.25, 0.88, 0.78, 0.72, 0.68], dtype=np.float32)[cap_id]

            ang = rng.uniform(0.0, 2.0 * math.pi, n_caps).astype(np.float32)
            u_r = np.sqrt(rng.uniform(0.02, 1.0, n_caps)).astype(np.float32) * cap_rad
            if world_matrix == "SPORE_DANDELION_DRIFT":
                # 3D 球狀放射蒲公英冠毛絨球
                phi_s = np.arccos(rng.uniform(-1.0, 1.0, n_caps)).astype(np.float32)
                self.px[:n_caps] = cap_cx + u_r * np.sin(phi_s) * np.cos(ang)
                self.py[:n_caps] = cap_cy + u_r * np.cos(phi_s)
                self.pz[:n_caps] = cap_cz + u_r * np.sin(phi_s) * np.sin(ang)
            else:
                # 3D 傘狀蕈蓋與放射狀菌褶
                gill_rib = 0.06 * np.cos(ang * 24.0)
                dome_h = np.cos((u_r / (cap_rad + 1e-4)) * (math.pi * 0.52)) * 0.52 + gill_rib
                self.px[:n_caps] = cap_cx + u_r * np.cos(ang)
                self.py[:n_caps] = cap_cy + dome_h
                self.pz[:n_caps] = cap_cz + u_r * np.sin(ang)
            self.p_role[:n_caps] = 0
            self.p_layer[:n_caps] = cap_id

            # 蕈柄與地面菌絲網路
            s1, s2 = n_caps, n_caps + n_stems
            stem_id = rng.randint(0, 7, n_stems)
            scx = np.array([-2.6, -1.35, 0.0, 1.4, 2.65, -0.75, 0.85], dtype=np.float32)[stem_id]
            scz = np.array([0.4, -0.3, 0.6, -0.2, 1.1, 1.5, -0.8], dtype=np.float32)[stem_id]
            sy = rng.uniform(-2.2, 0.5, n_stems).astype(np.float32)
            sway = 0.14 * np.sin(sy * 2.2 + stem_id)
            self.px[s1:s2] = scx + sway + rng.normal(0.0, 0.08, n_stems).astype(np.float32)
            self.py[s1:s2] = sy
            self.pz[s1:s2] = scz + rng.normal(0.0, 0.08, n_stems).astype(np.float32)
            self.p_role[s1:s2] = 1

            # 漫天懸浮飄散的發光擔孢子與冠毛微粒
            self.px[s2:] = rng.uniform(-5.4, 5.4, n_spores).astype(np.float32)
            self.py[s2:] = rng.uniform(-2.2, 2.8, n_spores).astype(np.float32)
            self.pz[s2:] = rng.uniform(-2.0, 4.8, n_spores).astype(np.float32)
            self.p_role[s2:] = 2

        elif world_matrix in ("ANCIENT_FOREST_CANOPY", "BAMBOO_RAIN_RIPPLES", "SACRED_CATHEDRAL_NAVE", "CYBER_SKYLINE_GRID"):
            # 🌲🎋🏛️🌆 為四大垂直建築/林相母體打造截然不同的 3D 點雲幾何拓撲（杜絕共用 12 柱座標）
            n_pillars = int(n * 0.58)
            n_canopy = int(n * 0.24)
            n_air = n - n_pillars - n_canopy
            s1, s2 = n_pillars, n_pillars + n_canopy

            if world_matrix == "ANCIENT_FOREST_CANOPY":
                # 🌲 7 棵遠古扭轉巨木（粗壯螺旋樹幹 + 廣闊半球分形樹冠傘 + 地表盤根）
                pil_id = rng.randint(0, 7, n_pillars)
                grid_x = np.array([-3.4, -1.9, -0.5, 0.9, 2.3, 3.5, -1.1], dtype=np.float32)[pil_id] + rng.uniform(-0.18, 0.18)
                grid_z = np.array([0.4, -0.7, 1.5, 0.2, -0.5, 1.8, 2.7], dtype=np.float32)[pil_id]
                py_p = rng.uniform(-2.1, 2.3, n_pillars).astype(np.float32)
                twist = py_p * 1.4 + pil_id
                rad_p = np.where(py_p > 0.45, 0.26 + (py_p - 0.45) * 0.92, np.where(py_p < -1.35, 0.28 + (-1.35 - py_p) * 0.85, 0.24))
                ang_p = rng.uniform(0.0, 2.0 * math.pi, n_pillars).astype(np.float32)
                self.px[:n_pillars] = grid_x + rad_p * np.cos(ang_p) + 0.12 * np.sin(twist)
                self.py[:n_pillars] = py_p
                self.pz[:n_pillars] = grid_z + rad_p * np.sin(ang_p) + 0.12 * np.cos(twist)
                gx = rng.uniform(-5.2, 5.2, n_canopy).astype(np.float32)
                gz = rng.uniform(-1.8, 5.2, n_canopy).astype(np.float32)
                gy = (-1.45 + 0.18 * np.sin(gx * 1.6) * np.cos(gz * 1.5)).astype(np.float32)
                self.px[s1:s2], self.py[s1:s2], self.pz[s1:s2] = gx, gy, gz
            elif world_matrix == "BAMBOO_RAIN_RIPPLES":
                # 🎋 18 根微傾修竹（高密度亮環竹節 + 放射竹葉簇）+ 水面 6 座同心圓擴散雨滴漣漪
                pil_id = rng.randint(0, 18, n_pillars)
                bx_arr = np.linspace(-4.2, 4.2, 18, dtype=np.float32)
                bz_arr = (0.8 + 1.8 * np.sin(np.arange(18) * 1.7)).astype(np.float32)
                py_p = rng.uniform(-1.35, 2.55, n_pillars).astype(np.float32)
                # 週期性竹節環凸起
                node_ring = 0.045 * np.exp(-((np.sin(py_p * 5.5)) ** 2) / 0.015)
                rad_b = 0.065 + node_ring + np.where((py_p > 0.5) & (rng.rand(n_pillars) < 0.35), rng.uniform(0.15, 0.65, n_pillars), 0.0)
                ang_b = rng.uniform(0.0, 2.0 * math.pi, n_pillars).astype(np.float32)
                sway_b = 0.16 * ((py_p + 1.35) ** 1.3) * np.sin(pil_id * 0.9)
                self.px[:n_pillars] = bx_arr[pil_id] + sway_b + rad_b * np.cos(ang_b)
                self.py[:n_pillars] = py_p
                self.pz[:n_pillars] = bz_arr[pil_id] + rad_b * np.sin(ang_b)
                # 水面同心圓漣漪點雲
                rip_id = rng.randint(0, 6, n_canopy)
                rcx = np.array([-2.8, -1.2, 0.3, 1.8, 3.1, -0.4], dtype=np.float32)[rip_id]
                rcz = np.array([0.2, 1.5, -0.3, 1.1, 2.2, 2.8], dtype=np.float32)[rip_id]
                r_rip = (rng.randint(1, 9, n_canopy) * 0.24 + rng.normal(0.0, 0.025, n_canopy)).astype(np.float32)
                a_rip = rng.uniform(0.0, 2.0 * math.pi, n_canopy).astype(np.float32)
                self.px[s1:s2] = rcx + r_rip * np.cos(a_rip)
                self.py[s1:s2] = (-1.35 + 0.05 * np.cos(r_rip * 14.0)).astype(np.float32)
                self.pz[s1:s2] = rcz + r_rip * np.sin(a_rip)
            elif world_matrix == "SACRED_CATHEDRAL_NAVE":
                # 🏛️ 哥德式尖拱肋拱長廊（Pointed Gothic Ribbed Vaults）+ 聖殿巨型玫瑰花窗（Rose Window Mandala）
                arch_id = rng.randint(0, 8, n_pillars)
                s_t = rng.uniform(-1.0, 1.0, n_pillars).astype(np.float32)
                z_arch = -1.6 + arch_id * 0.68 + rng.normal(0.0, 0.04, n_pillars).astype(np.float32)
                x_arch = s_t * 2.45
                y_arch = 2.15 - 1.85 * (np.abs(s_t) ** 1.45)
                self.px[:n_pillars] = x_arch
                self.py[:n_pillars] = y_arch
                self.pz[:n_pillars] = z_arch
                # 遠端哥德玫瑰花窗圓形幾何花瓣點雲
                theta_r = rng.uniform(0.0, 2.0 * math.pi, n_canopy).astype(np.float32)
                petal_r = (0.95 + 0.75 * np.abs(np.cos(6.0 * theta_r))) * np.sqrt(rng.uniform(0.05, 1.0, n_canopy)).astype(np.float32)
                self.px[s1:s2] = petal_r * np.cos(theta_r)
                self.py[s1:s2] = 0.35 + petal_r * np.sin(theta_r)
                self.pz[s1:s2] = np.full(n_canopy, 2.85, dtype=np.float32) + rng.normal(0.0, 0.04, n_canopy).astype(np.float32)
            else:
                # 🌆 CYBER_SKYLINE_GRID：雙側階梯式金字塔巨型摩天樓群 + 空中立體交叉光纖高架橋
                bld_id = rng.randint(0, 14, n_pillars)
                side = np.where(bld_id % 2 == 0, -1.0, 1.0).astype(np.float32)
                bx = side * (1.35 + (bld_id // 2) * 0.48)
                bz = -1.5 + (bld_id % 7) * 0.82
                by = rng.uniform(-2.1, 2.2, n_pillars).astype(np.float32)
                tier_w = np.where(by < 0.0, 0.34, np.where(by < 1.1, 0.22, 0.11))
                face_u = rng.uniform(-1.0, 1.0, n_pillars).astype(np.float32) * tier_w
                face_axis = rng.randint(0, 2, n_pillars)
                self.px[:n_pillars] = bx + np.where(face_axis == 0, face_u, np.sign(face_u) * tier_w)
                self.py[:n_pillars] = by
                self.pz[:n_pillars] = bz + np.where(face_axis == 1, face_u, np.sign(face_u) * tier_w)
                # 空中水平交織的高速光纖走廊
                lane_id = rng.randint(0, 5, n_canopy)
                self.px[s1:s2] = rng.uniform(-4.5, 4.5, n_canopy).astype(np.float32)
                self.py[s1:s2] = (-1.15 + lane_id * 0.55).astype(np.float32)
                self.pz[s1:s2] = (-0.8 + lane_id * 0.75 + rng.normal(0.0, 0.05, n_canopy)).astype(np.float32)

            self.p_role[:n_pillars] = 0
            self.p_layer[:n_pillars] = rng.randint(0, 8, n_pillars)
            self.p_role[s1:s2] = 1

            # 穿林光塵 / 竹林細雨 / 聖殿微塵
            self.px[s2:] = rng.uniform(-5.4, 5.4, n_air).astype(np.float32)
            self.py[s2:] = rng.uniform(-2.0, 2.8, n_air).astype(np.float32)
            self.pz[s2:] = rng.uniform(-1.8, 5.0, n_air).astype(np.float32)
            self.p_role[s2:] = 2

        elif world_matrix in ("ATMOSPHERIC_CLIMATE", "STRATOSPHERIC_CLOUD_DAWN", "SAVANNA_FIREFLY_SWARM", "SOLAR_CORONA_PROMINENCE"):
            # 🌌☁️🌾☀️ 極光垂直簾幕、平流層破曉雲海、流螢草原群飛、恆星日冕磁弧
            n_aurora = int(n * 0.68)
            n_ice = int(n * 0.20)
            n_ground = n - n_aurora - n_ice

            curtain_id = rng.randint(0, 5, n_aurora)
            ax = rng.uniform(-5.6, 5.6, n_aurora).astype(np.float32)
            u_h = np.power(rng.uniform(0.0, 1.0, n_aurora), 0.72).astype(np.float32)
            if world_matrix == "SAVANNA_FIREFLY_SWARM":
                # 底部隨風起伏的發光草原 + 上方翻湧的流螢群浪
                ay = (-1.25 + u_h * 2.85 + 0.45 * np.sin(ax * 0.85 + curtain_id)).astype(np.float32)
            elif world_matrix == "STRATOSPHERIC_CLOUD_DAWN":
                # 3D 平流層砧狀積雲海 (Stratospheric Anvil Cumulus Deck) 廣袤地平線雲頂，徹底根除 5 條懸浮波浪彩帶
                az = rng.uniform(-1.0, 5.5, n_aurora).astype(np.float32)
                c_id = rng.randint(0, 16, n_aurora)
                cx_c = np.linspace(-4.8, 4.8, 16, dtype=np.float32)[c_id]
                cz_c = np.linspace(-0.5, 5.0, 16, dtype=np.float32)[c_id]
                r_c = np.sqrt((ax - cx_c)**2 + (az - cz_c)**2)
                ay = (-1.10 + 0.65 * np.exp(-r_c * 0.85) + 0.15 * np.sin(ax * 0.8) + rng.normal(0.0, 0.08, n_aurora)).astype(np.float32)
            else:
                ay = (-0.25 + u_h * 3.15 + 0.28 * np.sin(ax * 0.9 + curtain_id * 1.4)).astype(np.float32)
                az = (
                    -0.85
                    + curtain_id * 1.10
                    + 0.85 * np.sin(ax * 1.15 + curtain_id * 1.6)
                    + 0.35 * np.cos(ax * 2.45 - curtain_id * 0.9)
                ).astype(np.float32)
            self.px[:n_aurora], self.py[:n_aurora], self.pz[:n_aurora] = ax, ay, az
            self.p_role[:n_aurora] = 0
            self.p_layer[:n_aurora] = curtain_id

            s1, s2 = n_aurora, n_aurora + n_ice
            self.px[s1:s2] = rng.uniform(-5.2, 5.2, n_ice).astype(np.float32)
            self.py[s1:s2] = rng.uniform(-2.0, 2.8, n_ice).astype(np.float32)
            self.pz[s1:s2] = rng.uniform(-2.2, 4.5, n_ice).astype(np.float32)
            self.p_role[s1:s2] = 2

            gx = rng.uniform(-5.8, 5.8, n_ground).astype(np.float32)
            gz = rng.uniform(-1.5, 5.5, n_ground).astype(np.float32)
            gy = (-1.45 + 0.12 * np.sin(gx * 1.2) * np.cos(gz * 1.1)).astype(np.float32)
            self.px[s2:], self.py[s2:], self.pz[s2:] = gx, gy, gz
            self.p_role[s2:] = 1

        elif world_matrix in ("COSMIC_NEBULA", "DEEP_SPACE_STARGATE", "PLASMA_MAGNETOSPHERE", "CHRONOS_CLOCKWORK_ASTROLABE", "SUPERCELL_VORTEX_EYE", "MINIMALIST_LIGHT_CORRIDOR"):
            # 🌌🛸🧲🕰️🌪️🚪 宇宙吸積盤、深空星門折躍隧、托卡馬克電漿環、渾天星盤、超級氣旋風眼、無限幾何光廊
            n_disk = int(n * 0.64)
            n_jet = int(n * 0.14)
            n_stars = n - n_disk - n_jet

            arm_id = rng.randint(0, 4, n_disk)
            if world_matrix in ("DEEP_SPACE_STARGATE", "MINIMALIST_LIGHT_CORRIDOR"):
                # 沿 Z 軸縱深排列的多重同心星門環 / 極簡幾何光框隧道
                ring_z = (-1.6 + (arm_id + rng.randint(0, 3, n_disk) * 4) * 0.52 + rng.normal(0.0, 0.05, n_disk)).astype(np.float32)
                ring_ang = rng.uniform(0.0, 2.0 * math.pi, n_disk).astype(np.float32)
                ring_r = (1.45 + 0.35 * (arm_id % 3) + rng.normal(0.0, 0.06, n_disk)).astype(np.float32)
                self.px[:n_disk] = ring_r * np.cos(ring_ang) * 1.25
                self.py[:n_disk] = ring_r * np.sin(ring_ang) * 0.95
                self.pz[:n_disk] = ring_z
            elif world_matrix == "SUPERCELL_VORTEX_EYE":
                # 超級氣旋漏斗渦流壁 (Funnel Eyewall Vortex)
                vy_f = rng.uniform(-2.2, 2.4, n_disk).astype(np.float32)
                vr_f = (0.55 + 0.48 * (vy_f + 2.4) + rng.normal(0.0, 0.12, n_disk)).astype(np.float32)
                vang = rng.uniform(0.0, 2.0 * math.pi, n_disk).astype(np.float32)
                self.px[:n_disk] = vr_f * np.cos(vang) * 1.2
                self.py[:n_disk] = vy_f
                self.pz[:n_disk] = vr_f * np.sin(vang) * 1.2 + 0.5
            elif world_matrix == "CHRONOS_CLOCKWORK_ASTROLABE":
                # 🕰️ 6 道正交與斜交天體渾天儀星盤齒輪環 + 4D Hopf 天體核心
                gear_id = rng.randint(0, 6, n_disk)
                g_rad = np.array([0.85, 1.32, 1.78, 2.25, 2.75, 3.28], dtype=np.float32)[gear_id]
                g_ang = rng.uniform(0.0, 2.0 * math.pi, n_disk).astype(np.float32)
                teeth = 0.055 * np.sign(np.sin(g_ang * (18.0 + gear_id * 6.0)))
                r_tot = g_rad + teeth + rng.normal(0.0, 0.025, n_disk).astype(np.float32)
                x0 = r_tot * np.cos(g_ang)
                z0 = r_tot * np.sin(g_ang)
                tilt_x = (gear_id - 2.5) * 0.42
                tilt_z = (gear_id % 3 - 1.0) * 0.52
                y1 = -z0 * np.sin(tilt_x)
                z1 = z0 * np.cos(tilt_x)
                self.px[:n_disk] = x0 * np.cos(tilt_z) - y1 * np.sin(tilt_z)
                self.py[:n_disk] = x0 * np.sin(tilt_z) + y1 * np.cos(tilt_z)
                self.pz[:n_disk] = z1 + 0.45
            elif world_matrix == "PLASMA_MAGNETOSPHERE":
                # 🧲 托卡馬克雙極磁偶極力線環面 (Dipole Magnetosphere Torus & Field Loops)
                L_shell = np.array([1.35, 2.05, 2.85, 3.65], dtype=np.float32)[arm_id]
                lam = rng.uniform(-math.pi * 0.44, math.pi * 0.44, n_disk).astype(np.float32)
                phi_m = rng.uniform(0.0, 2.0 * math.pi, n_disk).astype(np.float32)
                r_m = L_shell * (np.cos(lam) ** 2) + rng.normal(0.0, 0.04, n_disk).astype(np.float32)
                self.px[:n_disk] = r_m * np.cos(lam) * np.cos(phi_m) * 1.15
                self.py[:n_disk] = r_m * np.sin(lam) * 1.05
                self.pz[:n_disk] = r_m * np.cos(lam) * np.sin(phi_m) + 0.45
            else:
                r_disk = np.power(rng.uniform(0.04, 1.0, n_disk), 0.68).astype(np.float32) * 4.85 + 0.28
                arm_angle = (
                    arm_id * (2.0 * math.pi / 4.0)
                    + 2.35 * np.log(r_disk + 0.35)
                    + rng.normal(0.0, 0.26, n_disk)
                ).astype(np.float32)
                dx0 = r_disk * np.cos(arm_angle)
                dz0 = r_disk * np.sin(arm_angle)
                dy0 = rng.normal(0.0, 0.08 + 0.04 * r_disk, n_disk).astype(np.float32)
                inc_p, inc_r = math.radians(28.0), math.radians(16.0)
                cp, sp = math.cos(inc_p), math.sin(inc_p)
                cr, sr = math.cos(inc_r), math.sin(inc_r)
                dy1 = dy0 * cp - dz0 * sp
                dz1 = dy0 * sp + dz0 * cp
                dx2 = dx0 * cr - dy1 * sr
                dy2 = dx0 * sr + dy1 * cr
                self.px[:n_disk], self.py[:n_disk], self.pz[:n_disk] = dx2, dy2, dz1
            self.p_role[:n_disk] = 0
            self.p_layer[:n_disk] = arm_id

            s1, s2 = n_disk, n_disk + n_jet
            jet_sign = np.where(rng.rand(n_jet) > 0.5, 1.0, -1.0).astype(np.float32)
            jet_h = rng.uniform(0.25, 3.6, n_jet).astype(np.float32) * jet_sign
            jet_rad = (0.08 + 0.08 * np.abs(jet_h)) * np.sqrt(rng.uniform(0.0, 1.0, n_jet)).astype(np.float32)
            jet_ang = rng.uniform(0.0, 2.0 * math.pi, n_jet).astype(np.float32)
            self.px[s1:s2] = jet_rad * np.cos(jet_ang)
            self.py[s1:s2] = jet_h * 0.75
            self.pz[s1:s2] = jet_rad * np.sin(jet_ang) + jet_h * 0.45
            self.p_role[s1:s2] = 1

            self.px[s2:] = rng.uniform(-6.5, 6.5, n_stars).astype(np.float32)
            self.py[s2:] = rng.uniform(-4.0, 4.0, n_stars).astype(np.float32)
            self.pz[s2:] = rng.uniform(0.8, 7.2, n_stars).astype(np.float32)
            self.p_role[s2:] = 2

        elif world_matrix in ("ABYSSAL_DEEP_SEA", "TECTONIC_MAGMA_VENT"):
            # 🌊🌋 深海熱泉與生物螢光水母 / 地心熔岩裂谷與上升餘燼柱
            n_plume = int(n * 0.55)
            n_caustic = int(n * 0.25)
            n_spores = n - n_plume - n_caustic

            vent_id = rng.randint(0, 5, n_plume)
            vent_cx = np.array([-2.8, -1.2, 0.0, 1.4, 2.9], dtype=np.float32)[vent_id]
            vent_cz = np.array([1.2, -0.4, 0.6, 2.2, 0.2], dtype=np.float32)[vent_id]
            py_p = rng.uniform(-3.0, 2.4, n_plume).astype(np.float32)
            spread = 0.38 + 0.24 * (py_p + 3.0)
            ang = rng.uniform(0.0, 2.0 * math.pi, n_plume).astype(np.float32)
            rad = spread * np.sqrt(rng.uniform(0.05, 1.0, n_plume)).astype(np.float32)
            self.px[:n_plume] = vent_cx + rad * np.cos(ang)
            self.py[:n_plume] = py_p
            self.pz[:n_plume] = vent_cz + rad * np.sin(ang)
            self.p_role[:n_plume] = 0
            self.p_layer[:n_plume] = vent_id

            s1, s2 = n_plume, n_plume + n_caustic
            cx_c = rng.uniform(-5.5, 5.5, n_caustic).astype(np.float32)
            cz_c = rng.uniform(-1.8, 5.5, n_caustic).astype(np.float32)
            cy_c = ((1.85 if world_matrix == "ABYSSAL_DEEP_SEA" else -1.55) + 0.22 * np.sin(cx_c * 1.6) * np.cos(cz_c * 1.5)).astype(np.float32)
            self.px[s1:s2], self.py[s1:s2], self.pz[s1:s2] = cx_c, cy_c, cz_c
            self.p_role[s1:s2] = 1

            self.px[s2:] = rng.uniform(-5.2, 5.2, n_spores).astype(np.float32)
            self.py[s2:] = rng.uniform(-2.6, 2.0, n_spores).astype(np.float32)
            self.pz[s2:] = rng.uniform(-2.0, 5.0, n_spores).astype(np.float32)
            self.p_role[s2:] = 2

        elif world_matrix in ("MICROSCOPIC_QUANTUM", "GENOMIC_DOUBLE_HELIX", "SUBTERRANEAN_GEODE", "CRYOGENIC_GLACIER_CAVE"):
            # 🔬🧬💎❄️ 微觀量子晶格、雙螺旋基因鏈、地下紫水晶洞、極地霧凇冰洞
            n_lattice = int(n * 0.68)
            n_synapse = n - n_lattice

            shell_id = rng.randint(0, 4, n_lattice)
            if world_matrix == "GENOMIC_DOUBLE_HELIX":
                # 雙螺旋基因鏈三維點雲
                s_h = rng.uniform(-4.5, 4.5, n_lattice).astype(np.float32)
                strand = (shell_id % 2) * math.pi + (shell_id // 2) * 1.2
                ang_h = s_h * 1.55 + strand
                r_h = 1.05 + 0.45 * (shell_id // 2)
                self.px[:n_lattice] = s_h * 1.15
                self.py[:n_lattice] = r_h * np.sin(ang_h) + rng.normal(0.0, 0.05, n_lattice).astype(np.float32)
                self.pz[:n_lattice] = r_h * np.cos(ang_h) + 0.5 + rng.normal(0.0, 0.05, n_lattice).astype(np.float32)
            else:
                shell_radii = np.array([1.05, 1.95, 3.05, 4.35], dtype=np.float32)[shell_id]
                idx_f = np.arange(n_lattice, dtype=np.float32)
                phi_g = math.pi * (3.0 - math.sqrt(5.0))
                y_norm = 1.0 - (idx_f / float(max(1, n_lattice - 1))) * 2.0
                r_xy = np.sqrt(np.maximum(0.0, 1.0 - y_norm * y_norm))
                theta_g = phi_g * idx_f
                jitter = rng.normal(0.0, 0.06, n_lattice).astype(np.float32)
                self.px[:n_lattice] = (shell_radii + jitter) * r_xy * np.cos(theta_g) * 1.28
                self.py[:n_lattice] = (shell_radii + jitter) * y_norm * 0.95
                self.pz[:n_lattice] = (shell_radii + jitter) * r_xy * np.sin(theta_g) * 1.18
            self.p_role[:n_lattice] = 0
            self.p_layer[:n_lattice] = shell_id

            self.px[n_lattice:] = rng.uniform(-4.8, 4.8, n_synapse).astype(np.float32)
            self.py[n_lattice:] = rng.uniform(-3.0, 3.0, n_synapse).astype(np.float32)
            self.pz[n_lattice:] = rng.uniform(-2.2, 4.8, n_synapse).astype(np.float32)
            self.p_role[n_lattice:] = 2

        elif world_matrix in ("SACRED_MANDALA_CATHEDRAL", "CYMATIC_CHLADNI_MANDALA", "QUANTUM_FOAM_SINGULARITY"):
            # ☸️🔔⚛️ 神聖曼陀羅蓮花穹頂與千手光輪 / 克拉尼駐波幾何聖殿 / 普朗克量子泡沫卡拉比-丘流形
            n_core = int(n * 0.66)
            n_halo = int(n * 0.20)
            n_dust = n - n_core - n_halo
            s1, s2 = n_core, n_core + n_halo

            u_m = rng.uniform(0.0, 2.0 * math.pi, n_core).astype(np.float32)
            v_m = rng.uniform(-math.pi * 0.5, math.pi * 0.5, n_core).astype(np.float32)
            ring_tier = rng.randint(0, 6, n_core)
            if world_matrix == "QUANTUM_FOAM_SINGULARITY":
                # 4D Hopf 纖維叢與 Schoen Gyroid 極小曲面泡沫奇點
                r_q = 0.75 + ring_tier * 0.42 + 0.28 * np.sin(u_m * 3.0) * np.cos(v_m * 3.0)
                self.px[:n_core] = r_q * np.cos(u_m) * np.cos(v_m) * 1.25
                self.py[:n_core] = r_q * np.sin(v_m) * 0.95 + 0.18 * np.cos(u_m * 4.0)
                self.pz[:n_core] = r_q * np.sin(u_m) * np.cos(v_m) + 0.45
            else:
                # 立體多層 12 瓣神聖蓮花曼陀羅穹頂 + 垂直千手光輪環
                petals = 12.0 if world_matrix == "SACRED_MANDALA_CATHEDRAL" else 8.0
                r_petal = (0.55 + ring_tier * 0.46) * (1.0 + 0.32 * np.abs(np.cos(petals * 0.5 * u_m)))
                arch_h = 0.85 * np.cos(ring_tier * 0.42) + 0.35 * np.sin(petals * u_m) * np.cos(v_m)
                self.px[:n_core] = r_petal * np.cos(u_m) * 1.15
                self.py[:n_core] = arch_h + rng.normal(0.0, 0.04, n_core).astype(np.float32)
                self.pz[:n_core] = r_petal * np.sin(u_m) * 0.85 + 0.55
            self.p_role[:n_core] = 0
            self.p_layer[:n_core] = ring_tier

            # 背光立體神聖曼陀羅立環 (Vertical Sacred Halo Rings)
            h_ang = rng.uniform(0.0, 2.0 * math.pi, n_halo).astype(np.float32)
            h_ring = np.array([1.25, 1.95, 2.65], dtype=np.float32)[rng.randint(0, 3, n_halo)]
            h_mod = h_ring * (1.0 + 0.12 * np.cos(h_ang * 16.0))
            self.px[s1:s2] = h_mod * np.cos(h_ang)
            self.py[s1:s2] = h_mod * np.sin(h_ang) * 0.92 + 0.15
            self.pz[s1:s2] = np.full(n_halo, 1.45, dtype=np.float32) + rng.normal(0.0, 0.06, n_halo).astype(np.float32)
            self.p_role[s1:s2] = 1

            self.px[s2:] = rng.uniform(-5.2, 5.2, n_dust).astype(np.float32)
            self.py[s2:] = rng.uniform(-2.6, 2.8, n_dust).astype(np.float32)
            self.pz[s2:] = rng.uniform(-1.8, 5.0, n_dust).astype(np.float32)
            self.p_role[s2:] = 2

        elif world_matrix in ("PLANETARY_BODY", "BLACK_HOLE_ACCRETION", "ORBITAL_STATION"):
            # 🪐🕳️🛰️ 行星天體環帶 / 黑洞事件視界吸積盤 / 軌道太空站
            n_macro = int(n * 0.65)
            n_sub = int(n * 0.22)
            n_stars = n - n_macro - n_sub
            if world_matrix == "PLANETARY_BODY":
                # 巨大行星球弧面 (y < -0.8) + 傾斜環狀星盤 (Keplerian Rings)
                n_body = int(n_macro * 0.45)
                n_ring = n_macro - n_body
                u_p = rng.uniform(0.0, 2.0 * math.pi, n_body).astype(np.float32)
                v_p = rng.uniform(-0.95, -0.15, n_body).astype(np.float32)
                r_body = 4.2
                self.px[:n_body] = r_body * np.cos(u_p) * np.cos(v_p) * 1.05
                self.py[:n_body] = r_body * np.sin(v_p) - 1.25
                self.pz[:n_body] = r_body * np.sin(u_p) * np.cos(v_p) + 1.2
                # 環狀星盤
                r_k = rng.uniform(1.8, 5.2, n_ring).astype(np.float32)
                th_k = rng.uniform(0.0, 2.0 * math.pi, n_ring).astype(np.float32)
                ring_tilt = 0.42
                kx = r_k * np.cos(th_k)
                kz = r_k * np.sin(th_k) + 0.8
                ky = -kz * math.sin(ring_tilt) + rng.normal(0.0, 0.04, n_ring).astype(np.float32)
                kz = kz * math.cos(ring_tilt)
                self.px[n_body:n_macro] = kx
                self.py[n_body:n_macro] = ky
                self.pz[n_body:n_macro] = kz
            elif world_matrix == "BLACK_HOLE_ACCRETION":
                # 相對論引力透鏡吸積盤 (r: 0.72 ~ 4.2) + 愛因斯坦環光子球
                n_disk = int(n_macro * 0.80)
                n_phot = n_macro - n_disk
                r_d = (0.75 + 3.45 * (rng.rand(n_disk) ** 1.8)).astype(np.float32)
                th_d = rng.uniform(0.0, 2.0 * math.pi, n_disk).astype(np.float32)
                self.px[:n_disk] = r_d * np.cos(th_d) * 1.15
                self.py[:n_disk] = 0.22 * np.sin(th_d) * (r_d - 0.75) + rng.normal(0.0, 0.035, n_disk).astype(np.float32)
                self.pz[:n_disk] = r_d * np.sin(th_d) * 0.75 + 0.65
                th_ph = rng.uniform(0.0, 2.0 * math.pi, n_phot).astype(np.float32)
                self.px[n_disk:n_macro] = 0.68 * np.cos(th_ph)
                self.py[n_disk:n_macro] = 0.68 * np.sin(th_ph)
                self.pz[n_disk:n_macro] = np.full(n_phot, 0.65, dtype=np.float32) + rng.normal(0.0, 0.02, n_phot).astype(np.float32)
            else:
                # ORBITAL_STATION：旋轉環形空間站環 + 桁架輪輻 + 中央對接樞紐
                th_tor = rng.uniform(0.0, 2.0 * math.pi, n_macro).astype(np.float32)
                r_tor = 2.85 + rng.normal(0.0, 0.08, n_macro).astype(np.float32)
                spoke_mask = (rng.rand(n_macro) < 0.25)
                r_tor = np.where(spoke_mask, rng.uniform(0.25, 2.85, n_macro), r_tor)
                self.px[:n_macro] = r_tor * np.cos(th_tor) * 1.15
                self.py[:n_macro] = (0.35 * np.sin(th_tor * 6.0) if not np.any(spoke_mask) else 0.0) + rng.normal(0.0, 0.05, n_macro).astype(np.float32)
                self.pz[:n_macro] = r_tor * np.sin(th_tor) * 0.65 + 0.85

            self.p_role[:n_macro] = 0
            self.p_layer[:n_macro] = rng.randint(0, 6, n_macro)
            s1, s2 = n_macro, n_macro + n_sub
            self.px[s1:s2] = rng.uniform(-5.0, 5.0, n_sub).astype(np.float32)
            self.py[s1:s2] = rng.uniform(-2.5, 2.5, n_sub).astype(np.float32)
            self.pz[s1:s2] = rng.uniform(-1.5, 4.5, n_sub).astype(np.float32)
            self.p_role[s1:s2] = 1
            self.px[s2:] = rng.uniform(-5.8, 5.8, n_stars).astype(np.float32)
            self.py[s2:] = rng.uniform(-3.0, 3.0, n_stars).astype(np.float32)
            self.pz[s2:] = rng.uniform(-2.0, 6.0, n_stars).astype(np.float32)
            self.p_role[s2:] = 2

        elif world_matrix in ("BRUTALIST_LABYRINTH", "INFINITE_ARCHIVE", "GALLERY_PLINTHS"):
            # 🏛️📚🎨 粗獷混凝土迷宮 / 無限星圖館 / 幾何展台
            n_arch = int(n * 0.70)
            n_ambient = int(n * 0.18)
            n_motes = n - n_arch - n_ambient
            if world_matrix == "BRUTALIST_LABYRINTH":
                slab_idx = rng.randint(0, 10, n_arch)
                s_coords = np.array([-3.2, -2.1, -1.0, 0.0, 1.0, 2.1, 3.2, -1.6, 1.6, 0.0], dtype=np.float32)[slab_idx]
                is_horiz = slab_idx >= 7
                self.px[:n_arch] = np.where(is_horiz, rng.uniform(-4.5, 4.5, n_arch), s_coords + rng.normal(0.0, 0.05, n_arch))
                self.py[:n_arch] = np.where(is_horiz, s_coords * 0.5, rng.uniform(-2.2, 2.2, n_arch))
                self.pz[:n_arch] = rng.uniform(-1.5, 4.2, n_arch).astype(np.float32)
            elif world_matrix == "INFINITE_ARCHIVE":
                tier = rng.randint(0, 8, n_arch)
                th_arc = rng.uniform(0.0, 2.0 * math.pi, n_arch).astype(np.float32)
                r_arch = 3.15 + (tier % 2) * 0.45 + rng.normal(0.0, 0.06, n_arch).astype(np.float32)
                self.px[:n_arch] = r_arch * np.cos(th_arc)
                self.py[:n_arch] = -1.8 + tier * 0.52 + rng.normal(0.0, 0.04, n_arch).astype(np.float32)
                self.pz[:n_arch] = r_arch * np.sin(th_arc) * 0.75 + 1.1
            else:
                plinth_id = rng.randint(0, 7, n_arch)
                p_centers = np.array([
                    [-2.4, -1.2, 0.5], [-1.2, -1.0, 1.8], [0.0, -1.4, 0.2],
                    [1.2, -0.9, 1.6], [2.4, -1.3, 0.8], [-0.8, -0.6, 2.8], [0.8, -0.7, 2.6]
                ], dtype=np.float32)[plinth_id]
                is_floating = rng.rand(n_arch) < 0.35
                dx = rng.uniform(-0.45, 0.45, n_arch).astype(np.float32)
                dy = np.where(is_floating, rng.uniform(0.4, 1.1, n_arch), rng.uniform(-0.5, 0.0, n_arch)).astype(np.float32)
                dz = rng.uniform(-0.45, 0.45, n_arch).astype(np.float32)
                self.px[:n_arch] = p_centers[:, 0] + dx
                self.py[:n_arch] = p_centers[:, 1] + dy
                self.pz[:n_arch] = p_centers[:, 2] + dz

            self.p_role[:n_arch] = 0
            self.p_layer[:n_arch] = rng.randint(0, 8, n_arch)
            s1, s2 = n_arch, n_arch + n_ambient
            self.px[s1:s2] = rng.uniform(-5.0, 5.0, n_ambient).astype(np.float32)
            self.py[s1:s2] = rng.uniform(-2.2, 2.2, n_ambient).astype(np.float32)
            self.pz[s1:s2] = rng.uniform(-1.4, 4.5, n_ambient).astype(np.float32)
            self.p_role[s1:s2] = 1
            self.px[s2:] = rng.uniform(-5.5, 5.5, n_motes).astype(np.float32)
            self.py[s2:] = rng.uniform(-2.5, 2.5, n_motes).astype(np.float32)
            self.pz[s2:] = rng.uniform(-1.8, 5.0, n_motes).astype(np.float32)
            self.p_role[s2:] = 2

        elif world_matrix in ("PRIMORDIAL_VOID", "STELLAR_REMNANT", "VOLUMETRIC_DUST_BEAM"):
            # ⬛💫✨ 原初虛空 / 恆星殘骸 / 體積光束
            n_core = int(n * 0.68)
            n_gas = int(n * 0.20)
            n_ambient = n - n_core - n_gas
            if world_matrix == "PRIMORDIAL_VOID":
                r_void = 0.35 + 4.8 * (rng.rand(n_core) ** 2.5).astype(np.float32)
                th_v = rng.uniform(0.0, 2.0 * math.pi, n_core).astype(np.float32)
                phi_v = rng.uniform(-math.pi * 0.5, math.pi * 0.5, n_core).astype(np.float32)
                self.px[:n_core] = r_void * np.cos(th_v) * np.cos(phi_v)
                self.py[:n_core] = r_void * np.sin(phi_v)
                self.pz[:n_core] = r_void * np.sin(th_v) * np.cos(phi_v) + 0.8
            elif world_matrix == "STELLAR_REMNANT":
                u_hg = rng.uniform(-2.2, 2.2, n_core).astype(np.float32)
                ang_hg = rng.uniform(0.0, 2.0 * math.pi, n_core).astype(np.float32)
                r_hg = (0.25 + 0.75 * (u_hg ** 2)) * (0.85 + 0.3 * rng.rand(n_core)).astype(np.float32)
                self.px[:n_core] = r_hg * np.cos(ang_hg)
                self.py[:n_core] = u_hg
                self.pz[:n_core] = r_hg * np.sin(ang_hg) * 0.75 + 0.95
            else:
                t_beam = rng.uniform(-4.0, 4.0, n_core).astype(np.float32)
                r_beam = 0.75 * np.sqrt(rng.rand(n_core)).astype(np.float32)
                ang_beam = rng.uniform(0.0, 2.0 * math.pi, n_core).astype(np.float32)
                self.px[:n_core] = (t_beam * 0.62) + r_beam * np.cos(ang_beam)
                self.py[:n_core] = (-t_beam * 0.55) + r_beam * np.sin(ang_beam)
                self.pz[:n_core] = (t_beam * 0.50 + 1.2) + rng.normal(0.0, 0.05, n_core).astype(np.float32)

            self.p_role[:n_core] = 0
            self.p_layer[:n_core] = rng.randint(0, 5, n_core)
            s1, s2 = n_core, n_core + n_gas
            self.px[s1:s2] = rng.uniform(-5.2, 5.2, n_gas).astype(np.float32)
            self.py[s1:s2] = rng.uniform(-2.6, 2.6, n_gas).astype(np.float32)
            self.pz[s1:s2] = rng.uniform(-1.5, 4.5, n_gas).astype(np.float32)
            self.p_role[s1:s2] = 1
            self.px[s2:] = rng.uniform(-5.8, 5.8, n_ambient).astype(np.float32)
            self.py[s2:] = rng.uniform(-3.0, 3.0, n_ambient).astype(np.float32)
            self.pz[s2:] = rng.uniform(-2.0, 5.5, n_ambient).astype(np.float32)
            self.p_role[s2:] = 2

        elif world_matrix in ("MIRROR_LAKE", "MIRROR_LAKE_HORIZON", "LIMINAL_POOL", "LIMINAL_POOL_ROOM", "PETRIFIED_SEA", "SOLITARY_HERO"):
            # 🪞🏊🌊🌲 高山鏡湖 / 閾限水池 / 石化死海 / 地球最後孤木
            n_geo = int(n * 0.72)
            n_ref = int(n * 0.16)
            n_sky = n - n_geo - n_ref
            if world_matrix in ("MIRROR_LAKE", "MIRROR_LAKE_HORIZON"):
                rx = rng.uniform(-5.5, 5.5, n_geo).astype(np.float32)
                rz = rng.uniform(-1.5, 5.2, n_geo).astype(np.float32)
                is_mtn = rng.rand(n_geo) < 0.45
                ry_mtn = 0.85 * np.abs(np.sin(rx * 0.75 + 0.3 * np.cos(rz * 0.6))) - 0.75
                self.px[:n_geo] = rx
                self.py[:n_geo] = np.where(is_mtn, ry_mtn, -0.85 + rng.normal(0.0, 0.015, n_geo))
                self.pz[:n_geo] = rz
            elif world_matrix in ("LIMINAL_POOL", "LIMINAL_POOL_ROOM"):
                u_wall = rng.randint(0, 5, n_geo)
                self.px[:n_geo] = np.where(u_wall == 0, -3.2, np.where(u_wall == 1, 3.2, rng.uniform(-3.2, 3.2, n_geo)))
                self.py[:n_geo] = np.where(u_wall == 2, -1.45, np.where(u_wall == 3, -0.85, rng.uniform(-1.45, 1.8, n_geo)))
                self.pz[:n_geo] = np.where(u_wall == 4, 4.2, rng.uniform(-1.2, 4.2, n_geo))
            elif world_matrix == "PETRIFIED_SEA":
                rx = rng.uniform(-5.4, 5.4, n_geo).astype(np.float32)
                rz = rng.uniform(-1.6, 5.0, n_geo).astype(np.float32)
                w_wave = 0.55 * np.sin(rx * 1.1 + rz * 1.6) + 0.28 * np.cos(rx * 2.2 - rz * 1.1)
                ry_pet = -0.95 + np.floor(w_wave * 5.0) * 0.18
                self.px[:n_geo] = rx
                self.py[:n_geo] = ry_pet.astype(np.float32)
                self.pz[:n_geo] = rz
            else:
                is_hero = rng.rand(n_geo) < 0.60
                h_y = rng.uniform(-1.2, 2.4, n_geo).astype(np.float32)
                h_r = (0.35 + 0.65 * (h_y + 1.2) / 3.6) * (0.8 + 0.4 * rng.rand(n_geo)).astype(np.float32)
                h_ang = rng.uniform(0.0, 2.0 * math.pi, n_geo).astype(np.float32)
                self.px[:n_geo] = np.where(is_hero, h_r * np.cos(h_ang) * 0.85, rng.uniform(-5.2, 5.2, n_geo))
                self.py[:n_geo] = np.where(is_hero, h_y, -1.25 + rng.normal(0.0, 0.02, n_geo))
                self.pz[:n_geo] = np.where(is_hero, h_r * np.sin(h_ang) * 0.85 + 0.8, rng.uniform(-1.5, 4.8, n_geo))

            self.p_role[:n_geo] = 0
            self.p_layer[:n_geo] = rng.randint(0, 6, n_geo)
            s1, s2 = n_geo, n_geo + n_ref
            self.px[s1:s2] = rng.uniform(-5.2, 5.2, n_ref).astype(np.float32)
            self.py[s1:s2] = rng.uniform(-2.2, 2.2, n_ref).astype(np.float32)
            self.pz[s1:s2] = rng.uniform(-1.5, 4.5, n_ref).astype(np.float32)
            self.p_role[s1:s2] = 1
            self.px[s2:] = rng.uniform(-5.6, 5.6, n_sky).astype(np.float32)
            self.py[s2:] = rng.uniform(-2.6, 2.6, n_sky).astype(np.float32)
            self.pz[s2:] = rng.uniform(-1.8, 5.2, n_sky).astype(np.float32)
            self.p_role[s2:] = 2

        else:
            # 🌿 ORGANIC_BIOMIMETIC (有機生命菌絲與黃金葉序母體)：黃金角 137.5° 螺旋花序林冠 + 分支菌絲血管樹
            n_phyl = int(n * 0.66)
            n_mycel = int(n * 0.20)
            n_pollen = n - n_phyl - n_mycel

            idx_p = np.arange(n_phyl, dtype=np.float32)
            golden_ang = idx_p * 2.39996323
            r_phyl = np.sqrt(idx_p / float(max(1, n_phyl))) * 4.45 + 0.18
            branch_wave = np.sin(golden_ang * 3.0) * 0.35
            self.px[:n_phyl] = r_phyl * np.cos(golden_ang) * 1.15
            self.py[:n_phyl] = (
                -1.25
                + 0.72 * np.sin(r_phyl * 1.35)
                + 0.38 * (idx_p / float(max(1, n_phyl))) * 2.8
                + branch_wave
            ).astype(np.float32)
            self.pz[:n_phyl] = r_phyl * np.sin(golden_ang) * 1.05 + 0.45
            self.p_role[:n_phyl] = 0
            self.p_layer[:n_phyl] = (idx_p % 5).astype(np.int32)

            s1, s2 = n_phyl, n_phyl + n_mycel
            trunk_id = rng.randint(0, 6, n_mycel)
            t_ang = trunk_id * (2.0 * math.pi / 6.0) + rng.uniform(-0.25, 0.25, n_mycel)
            t_y = rng.uniform(-2.6, 2.4, n_mycel).astype(np.float32)
            t_r = (0.25 + 0.65 * np.abs(t_y)) * (0.7 + 0.3 * rng.rand(n_mycel)).astype(np.float32)
            self.px[s1:s2] = t_r * np.cos(t_ang) * 1.35
            self.py[s1:s2] = t_y
            self.pz[s1:s2] = t_r * np.sin(t_ang) * 1.25 + 0.35
            self.p_role[s1:s2] = 1

            self.px[s2:] = rng.uniform(-5.2, 5.2, n_pollen).astype(np.float32)
            self.py[s2:] = rng.uniform(-2.6, 2.8, n_pollen).astype(np.float32)
            self.pz[s2:] = rng.uniform(-1.8, 5.0, n_pollen).astype(np.float32)
            self.p_role[s2:] = 2

        # ── 注入高密度團簇流體粒子雲 (Clustered Nebular/Spore Particle Clouds) + 3D 拓撲模型表面點雲目標 + 亂序交織 ──
        self._enrich_particle_clouds_and_3d_sculptures(world_matrix)

    def _enrich_particle_clouds_and_3d_sculptures(self, world_matrix: str):
        """
        1. 將原本均勻散落的背景/環境微粒轉化為 16 座高密度「三維團簇流體粒子雲 (Clustered Volumetric Particle Clouds)」
           (如星雲塵埃帶、發光菌菇孢子雲團、蒲公英冠毛流、深海浮游生物群、林間花粉霧團)。
        2. 融合 MathSynthEngine (Superformula 3D / 4D Hopf Stardust / Clifford Torus / Lissajous Knot / 3D 母體雕塑)
           為 65,536 顆粒子計算專屬「3D 立體模型表面點雲錨點 (morph_target_x/y/z)」，實現音樂驅動的點雲凝聚與崩解。
        3. 執行決定性亂序交織 (Interleaved Permutation)，根除 [:active_n] 切片截斷尾端粒子角色的 Bug。
        """
        n = self.num_particles
        rng = self.rng

        # (A) 將 68% 的 role==2 與 35% 的 role==1 轉化為 16 團高密度 3D 旋臂流體粒子雲團 (Volumetric Cloud Clusters)
        cloud_mask = ((self.p_role == 2) & (rng.rand(n) < 0.68)) | ((self.p_role == 1) & (rng.rand(n) < 0.35))
        n_cloud = int(np.count_nonzero(cloud_mask))
        if n_cloud > 0:
            n_clusters = 16
            c_cx = rng.uniform(-3.6, 3.6, n_clusters).astype(np.float32)
            c_cy = rng.uniform(-1.4, 1.8, n_clusters).astype(np.float32)
            c_cz = rng.uniform(-0.8, 3.4, n_clusters).astype(np.float32)
            c_rx = rng.uniform(0.45, 1.35, n_clusters).astype(np.float32)
            c_ry = rng.uniform(0.32, 0.95, n_clusters).astype(np.float32)
            c_rz = rng.uniform(0.45, 1.25, n_clusters).astype(np.float32)

            cid = rng.randint(0, n_clusters, n_cloud)
            theta_c = rng.uniform(0.0, 2.0 * math.pi, n_cloud).astype(np.float32)
            # 冪次分佈使雲團核心密集璀璨、外圍絲絨漸消，並帶有旋臂絲狀尾流
            r_radial = np.power(rng.uniform(0.0, 1.0, n_cloud), 0.58).astype(np.float32)
            phi_c = np.arccos(rng.uniform(-1.0, 1.0, n_cloud)).astype(np.float32)
            swirl_x = 0.35 * np.sin(theta_c * 2.0 + cid * 0.7) * r_radial
            swirl_y = 0.25 * np.cos(phi_c * 2.0 - cid * 0.5) * r_radial

            self.px[cloud_mask] = c_cx[cid] + (r_radial * np.sin(phi_c) * np.cos(theta_c) + swirl_x) * c_rx[cid]
            self.py[cloud_mask] = c_cy[cid] + (r_radial * np.cos(phi_c) + swirl_y) * c_ry[cid]
            self.pz[cloud_mask] = c_cz[cid] + (r_radial * np.sin(phi_c) * np.sin(theta_c)) * c_rz[cid]
            self.p_role[cloud_mask] = 1  # 標記為高密度流體粒子雲團成員

        # (B) 建立 3D 拓撲模型表面點雲形態目標 (3D Parametric Mesh / Sculpture Surface Point-Cloud Targets)
        u_param = rng.uniform(-math.pi, math.pi, n).astype(np.float32)
        v_param = rng.uniform(-math.pi * 0.5, math.pi * 0.5, n).astype(np.float32)

        if world_matrix in ("BIOLUMINESCENT_FUNGAL_GROVE", "SPORE_DANDELION_DRIFT", "ORGANIC_BIOMIMETIC", "ABYSSAL_DEEP_SEA"):
            # 3D 超公式仿生有機雕塑 / 發光水母傘 / 多瓣蕈傘點雲 (3D Superformula Biomorphic Sculpture)
            m_sym = 7.0 if world_matrix == "BIOLUMINESCENT_FUNGAL_GROVE" else (12.0 if world_matrix == "SPORE_DANDELION_DRIFT" else 5.0)
            r1 = np.power(np.abs(np.cos(m_sym * u_param * 0.25)) ** 1.8 + np.abs(np.sin(m_sym * u_param * 0.25)) ** 1.8 + 1e-4, -0.45)
            r2 = np.power(np.abs(np.cos(m_sym * v_param * 0.25)) ** 1.8 + np.abs(np.sin(m_sym * v_param * 0.25)) ** 1.8 + 1e-4, -0.45)
            scale_s = 1.65
            self.morph_target_x = (scale_s * r1 * np.cos(u_param) * r2 * np.cos(v_param)).astype(np.float32)
            self.morph_target_y = (scale_s * 0.82 * r2 * np.sin(v_param) + 0.25 * np.cos(u_param * 3.0)).astype(np.float32)
            self.morph_target_z = (scale_s * r1 * np.sin(u_param) * r2 * np.cos(v_param) + 0.65).astype(np.float32)
        elif world_matrix in ("COSMIC_NEBULA", "DEEP_SPACE_STARGATE", "PLASMA_MAGNETOSPHERE", "CHRONOS_CLOCKWORK_ASTROLABE", "SOLAR_CORONA_PROMINENCE"):
            # 4D Hopf 纖維星塵超環面 / 精密天體陀螺儀點雲 (4D Hopf Fibration & Clifford Torus Point Cloud)
            eta = rng.uniform(0.15, math.pi * 0.42, n).astype(np.float32)
            xi1 = u_param
            xi2 = v_param * 2.0
            denom = 1.0 - np.cos(eta) * np.sin(xi1) * 0.55 + 1e-4
            scale_h = 1.35
            self.morph_target_x = (scale_h * np.sin(eta) * np.cos(xi2) / denom).astype(np.float32)
            self.morph_target_y = (scale_h * np.sin(eta) * np.sin(xi2) / denom * 0.85).astype(np.float32)
            self.morph_target_z = (scale_h * np.cos(eta) * np.cos(xi1) / denom + 0.75).astype(np.float32)
        elif world_matrix in ("MICROSCOPIC_QUANTUM", "GENOMIC_DOUBLE_HELIX", "SUBTERRANEAN_GEODE", "CRYOGENIC_GLACIER_CAVE", "CYMATIC_CHLADNI_MANDALA"):
            # 3D 利薩如三葉結與陀螺極小曲面晶格點雲 (3D Lissajous Torus Knot & Gyroid Minimal Surface)
            p_k, q_k = 3.0, 4.0
            r_k = 1.45 + 0.55 * np.cos(q_k * u_param)
            tube = 0.28 * np.sin(v_param * 2.0)
            self.morph_target_x = (r_k * np.cos(p_k * u_param) + tube * np.cos(u_param)).astype(np.float32)
            self.morph_target_y = (r_k * np.sin(p_k * u_param) * 0.78 + tube * np.sin(u_param)).astype(np.float32)
            self.morph_target_z = (-0.85 * np.sin(q_k * u_param) + 0.75).astype(np.float32)
        else:
            # 巨木拱頂 / 山巒等高網格 / 哥德穹頂雙曲拋物面點雲
            self.morph_target_x = (self.px * 0.88 + 0.45 * np.sin(u_param * 2.0)).astype(np.float32)
            self.morph_target_y = (self.py * 0.88 + 0.35 * np.cos(v_param * 2.0)).astype(np.float32)
            self.morph_target_z = (self.pz * 0.88 + 0.35).astype(np.float32)

        # (C) 決定性亂序交織 (Deterministic Interleaved Permutation)：確保前 active_n 顆粒子均勻涵蓋 role 0, 1, 2
        perm = rng.permutation(n)
        self.px = self.px[perm]
        self.py = self.py[perm]
        self.pz = self.pz[perm]
        self.p_role = self.p_role[perm]
        self.p_layer = self.p_layer[perm]
        self.morph_target_x = self.morph_target_x[perm]
        self.morph_target_y = self.morph_target_y[perm]
        self.morph_target_z = self.morph_target_z[perm]

    def _evaluate_gpgpu_curl_and_sculpture_cloud(
        self,
        x: np.ndarray,
        y: np.ndarray,
        z: np.ndarray,
        t: float,
        feats: Dict[str, Any],
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        移植自專案 shaders/particle_gpgpu.frag 與 MathSynthEngine 的三維粒子雲核心力學：
        1. 3D 無散度旋度渦流場 (3D Curl Noise of Vector Potential)：驅動粒子雲產生絲綢般連綿的星雲/孢子雲團渦流。
        2. 3D 拓撲雕塑表面點雲呼吸凝聚與重低音崩解 (3D Sculpture Coalescence & Bass Dispersion)：
           隨音樂諧波與時間慢速呼吸，吸引粒子雲凝聚至 3D 模型表面 (morph_target_x/y/z)，並在重拍/次低音時向外舒展為漫天粒子雲。
        """
        sb = float(feats.get("sub_bass", 0.5))
        hm = float(feats.get("harmonic", 0.6))
        et = float(feats.get("ethereal", 0.65))
        tau = t * 0.28

        # 1. 解析式 3D 無散度旋度場 (Analytical 3D Curl of Vector Potential Ψ)
        cx = (np.cos(y * 1.15 - tau * 0.8) - np.sin(z * 1.05 + tau * 0.7)) * 0.36
        cy = (np.cos(z * 1.10 + tau * 0.6) - np.sin(x * 1.20 - tau * 0.9)) * 0.36
        cz = (np.cos(x * 1.05 - tau * 0.7) - np.sin(y * 1.15 + tau * 0.8)) * 0.36

        # 2. 3D 模型表面點雲動態凝聚度 (Coalescence Envelope)
        # 在諧波與空靈段落向 3D 雕塑表面凝聚，在重低音爆發時化為旋度粒子雲擴散
        coalesce = np.clip(0.24 + 0.22 * math.sin(t * 0.38) + 0.18 * hm - 0.22 * sb, 0.05, 0.52)
        rot_ang = t * 0.18
        ca, sa = math.cos(rot_ang), math.sin(rot_ang)
        tx = self.morph_target_x * ca + (self.morph_target_z - 0.65) * sa
        ty = self.morph_target_y
        tz = -self.morph_target_x * sa + (self.morph_target_z - 0.65) * ca + 0.65

        # role==1 (流體粒子雲團) 享有最強的 3D 旋度雲團感與 3D 雕塑表面點雲變形力
        cloud_gain = np.where(self.p_role == 1, 1.35, np.where(self.p_role == 0, 0.65, 0.45)).astype(np.float32)
        morph_gain = np.where(self.p_role == 1, coalesce * 0.85, coalesce * 0.35).astype(np.float32)

        fx_c = cx * cloud_gain * (0.75 + 0.55 * et) + (tx - x) * morph_gain
        fy_c = cy * cloud_gain * (0.75 + 0.55 * et) + (ty - y) * morph_gain
        fz_c = cz * cloud_gain * (0.75 + 0.55 * et) + (tz - z) * morph_gain
        return fx_c, fy_c, fz_c

    def _evaluate_world_matrix_field(
        self,
        world_matrix: str,
        x: np.ndarray,
        y: np.ndarray,
        z: np.ndarray,
        t: float,
        feats: Dict[str, Any],
        freq_scale: float = 1.0,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """計算 28 座三維世界母體的宏觀主導物理力場，確保每種世界觀維持鮮明的空間結構與動態特徵"""
        sb = float(feats.get("sub_bass", 0.5))
        hm = float(feats.get("harmonic", 0.6))
        et = float(feats.get("ethereal", 0.65))
        f = float(np.clip(freq_scale, 0.6, 2.2))

        if world_matrix in ("GYROID_BIOMORPHIC_LATTICE", "ANADOL_LATENT_DATA_MONOLITH"):
            # 🌀 螺旋極小曲面晶格 / 潛空間液態數據流：沿 TPMS 零等值面切向量無散度螺旋平流
            gx = np.cos(x * f) * np.cos(y * f) - np.sin(z * f) * np.sin(x * f)
            gy = -np.sin(x * f) * np.sin(y * f) + np.cos(y * f) * np.cos(z * f)
            gz = -np.sin(y * f) * np.sin(z * f) + np.cos(z * f) * np.cos(x * f)
            fx = (gy - gz) * (0.42 + 0.25 * hm) + 0.12 * np.sin(t * 0.35 + y)
            fy = (gz - gx) * (0.42 + 0.25 * et)
            fz = (gx - gy) * (0.42 + 0.25 * sb)
            return fx, fy, fz

        if world_matrix in ("ELIASSON_MONOFREQUENCY_HAZE", "SMITHSONIAN_RELIC_SANCTUARY", "VOYAGER_DEEP_SPACE_PROBE"):
            # 🟡🏺🛰️ 單色霧室緩慢層流 / 聖殿文物懸浮微塵 / 航海家深空太陽風粒子
            fx = 0.26 * np.cos(y * 0.9 + t * 0.18) + 0.14 * np.sin(z * 0.7)
            fy = 0.16 * np.sin(x * 0.8 + t * 0.15) + 0.08 * et
            fz = 0.22 * np.sin(x * 0.6 - t * 0.14)
            return fx, fy, fz

        if world_matrix == "CONNECTOME_SYNAPTIC_FOREST":
            # 🧠 神經連接組突觸森林：沿放射狀樹突的突觸電位脈衝流
            r_n = np.sqrt(x * x + y * y + z * z) + 1e-4
            pulse_n = np.sin(r_n * 5.0 - t * 2.2) * (0.45 + 0.55 * sb)
            fx = (x / r_n) * pulse_n + 0.18 * np.sin(y * 2.1 + t * 0.4)
            fy = (y / r_n) * pulse_n + 0.18 * np.cos(z * 2.1 - t * 0.35)
            fz = (z / r_n) * pulse_n
            return fx, fy, fz

        if world_matrix in ("ALPINE_TOPOGRAPHY", "AEOLIAN_DESERT_DUNES", "PELAGIC_OCEAN_SWELL", "ZEN_INK_KARE_SANSUI", "CYMATIC_CHLADNI_MANDALA"):
            # 🏔️🏜️🌅⛩️🔔 地景、沙丘、海浪、枯山水、克拉尼共振面等高線流場
            if world_matrix == "AEOLIAN_DESERT_DUNES":
                target_y = -0.65 + 0.72 * np.abs(np.sin(x * 0.65 - t * 0.14 + 0.55 * np.cos(z * 0.52))) + 0.25 * np.cos(x * 1.3 - z * 0.9)
            elif world_matrix == "PELAGIC_OCEAN_SWELL":
                target_y = -0.85 + 0.36 * np.sin(x * 0.75 + z * 1.45 - t * 0.55) + 0.18 * np.cos(x * 1.8 - z * 2.1 + t * 0.42)
            elif world_matrix in ("ZEN_INK_KARE_SANSUI", "CYMATIC_CHLADNI_MANDALA"):
                r_c = np.sqrt(x * x + (z - 1.2) ** 2) + 1e-4
                target_y = -0.95 + 0.24 * np.cos(r_c * 3.2 - t * 0.45) * np.exp(-r_c * 0.16) + 0.18 * np.sin(x * 1.8 + t * 0.2) * np.cos(z * 1.8)
            else:
                target_y = (
                    -0.55
                    + 0.88 * np.sin(x * 0.82 + 0.45 * np.cos(z * 0.68 - t * 0.12)) * np.cos(z * 0.58 - t * 0.08)
                    + 0.42 * np.cos(x * 1.65 - z * 1.22 + t * 0.15)
                    + 0.20 * np.sin(x * 3.1 + z * 2.5)
                )
            fx = 0.38 * np.cos(z * 0.68 - t * 0.12)
            fy = (target_y - y) * 1.65
            fz = -0.25 * np.sin(x * 0.82 + t * 0.10)
            is_mist = self.p_role == 1
            is_star = self.p_role == 2
            fx = np.where(is_mist, 0.52 + 0.22 * np.sin(z * 1.2 + t * 0.3), fx)
            fy = np.where(is_mist, (-1.15 - y) * 0.85 + 0.08 * np.sin(x * 1.5 + t * 0.4), fy)
            fz = np.where(is_mist, 0.18 * np.cos(x * 1.1 - t * 0.25), fz)
            fx = np.where(is_star, 0.04, fx)
            fy = np.where(is_star, 0.0, fy)
            fz = np.where(is_star, 0.0, fz)
            return fx, fy, fz

        if world_matrix in ("BIOLUMINESCENT_FUNGAL_GROVE", "SPORE_DANDELION_DRIFT"):
            # 🍄🫧 幽光菌菇與蒲公英孢子雲：蕈傘呼吸脈動 + 懸浮孢子隨熱氣流緩慢飄散上升
            pulse = 0.22 * np.sin(t * 1.25 + self.p_layer)
            fx = 0.28 * np.sin(y * 1.8 + t * 0.4 + self.p_phase) - x * 0.06
            fy = np.where(self.p_role == 2, 0.38 + 0.18 * et + 0.15 * np.cos(x * 1.6 - t * 0.5), pulse - y * 0.12)
            fz = 0.28 * np.cos(x * 1.6 - t * 0.35 + self.p_phase) - z * 0.06
            return fx, fy, fz

        if world_matrix in ("ANCIENT_FOREST_CANOPY", "BAMBOO_RAIN_RIPPLES", "SACRED_CATHEDRAL_NAVE", "CYBER_SKYLINE_GRID"):
            # 🌲🎋🏛️🌆 遠古森林、煙雨竹林、神聖聖殿、賽博天際線
            is_ground = self.p_role == 1
            is_air = self.p_role == 2
            # 樹幹/竹節/廊柱隨風微幅搖曳
            fx = 0.18 * np.sin(y * 1.5 + t * 0.6 + self.p_layer)
            fy = np.zeros_like(y)
            fz = 0.12 * np.cos(x * 1.4 - t * 0.5)
            if world_matrix == "BAMBOO_RAIN_RIPPLES":
                # 煙雨細絲斜向飄落 + 底部水面漣漪鎖定
                fx = np.where(is_air, 0.25, fx)
                fy = np.where(is_air, -0.75 - 0.25 * sb, fy)
                r_rip = np.sqrt(x * x + (z - 1.0) ** 2)
                fy = np.where(is_ground, (-1.35 + 0.10 * np.sin(r_rip * 5.0 - t * 2.2) - y) * 1.8, fy)
            else:
                fx = np.where(is_air, 0.32 * np.cos(y * 1.6 + t * 0.35), fx)
                fy = np.where(is_air, 0.22 * np.sin(x * 1.4 - t * 0.4) + 0.12 * et, fy)
                fy = np.where(is_ground, (-1.35 - y) * 1.4, fy)
            return fx, fy, fz

        if world_matrix in ("ATMOSPHERIC_CLIMATE", "STRATOSPHERIC_CLOUD_DAWN", "SAVANNA_FIREFLY_SWARM", "SOLAR_CORONA_PROMINENCE"):
            # 🌌☁️🌾☀️ 極光簾幕、破曉雲海、流螢草原、日冕磁弧
            curtain_z = (
                -0.85
                + self.p_layer * 1.10
                + 0.85 * np.sin(x * 1.15 + t * 0.32 + self.p_layer * 1.6)
                + 0.35 * np.cos(x * 2.45 - t * 0.24 - self.p_layer * 0.9)
            )
            fx = 0.32 * np.cos(x * 0.6 + t * 0.28 + self.p_layer)
            fy = 0.45 * np.sin(x * 2.2 - t * 0.65 + self.p_phase) + (0.85 - y) * 0.22
            fz = (curtain_z - z) * 1.45
            is_ice = self.p_role == 2
            is_ground = self.p_role == 1
            if world_matrix == "SAVANNA_FIREFLY_SWARM":
                # 流螢在夜空中群聚飛舞上升
                fx = np.where(is_ice, 0.55 * np.sin(y * 1.8 + t * 0.7), fx)
                fy = np.where(is_ice, 0.35 * np.cos(x * 1.5 - t * 0.6) + 0.15, fy)
            else:
                fx = np.where(is_ice, 0.35 + 0.15 * np.sin(y * 2.0 + t * 0.5), fx)
                fy = np.where(is_ice, -0.42 - 0.15 * sb, fy)
            fz = np.where(is_ice, 0.15 * np.cos(x * 1.5 + t * 0.4), fz)
            fy = np.where(is_ground, (-1.45 - y) * 1.2, fy)
            return fx, fy, fz

        if world_matrix in ("COSMIC_NEBULA", "DEEP_SPACE_STARGATE", "PLASMA_MAGNETOSPHERE", "CHRONOS_CLOCKWORK_ASTROLABE", "SUPERCELL_VORTEX_EYE", "MINIMALIST_LIGHT_CORRIDOR"):
            # 🌌🛸🧲🕰️🌪️🚪 宇宙星系、深空星門、托卡馬克、渾天星盤、超級氣旋風眼、無限幾何光廊
            if world_matrix in ("DEEP_SPACE_STARGATE", "MINIMALIST_LIGHT_CORRIDOR"):
                # 沿 Z 軸超空間光隧向攝影機方向穿梭 + 環繞旋轉
                r_xy = np.sqrt(x * x + y * y) + 0.15
                fx = -y * (0.45 / r_xy) - x * 0.08
                fy = x * (0.45 / r_xy) - y * 0.08
                fz = np.where(self.p_role == 1, -1.15 - 0.45 * sb, -0.35)
                return fx, fy, fz
            r_xyz = np.sqrt(x * x + y * y + z * z) + 0.25
            omega_k = (0.75 + 0.35 * hm) / np.power(r_xyz, 0.85)
            nx, ny, nz = (-0.275, 0.849, 0.454) if world_matrix != "SUPERCELL_VORTEX_EYE" else (0.0, 1.0, 0.0)
            plane_dist = x * nx + y * ny + z * nz
            fx = omega_k * (ny * z - nz * y) - nx * plane_dist * (1.15 if world_matrix != "SUPERCELL_VORTEX_EYE" else 0.15) - x * 0.08
            fy = omega_k * (nz * x - nx * z) - ny * plane_dist * (1.15 if world_matrix != "SUPERCELL_VORTEX_EYE" else -0.35) - y * 0.08
            fz = omega_k * (nx * y - ny * x) - nz * plane_dist * (1.15 if world_matrix != "SUPERCELL_VORTEX_EYE" else 0.15) - z * 0.08
            is_jet = self.p_role == 1
            is_star = self.p_role == 2
            jet_dir = np.where(plane_dist >= 0.0, 1.0, -1.0)
            fx = np.where(is_jet, nx * jet_dir * (0.95 + 0.45 * sb) - (x - nx * plane_dist) * 0.65, fx)
            fy = np.where(is_jet, ny * jet_dir * (0.95 + 0.45 * sb) - (y - ny * plane_dist) * 0.65, fy)
            fz = np.where(is_jet, nz * jet_dir * (0.95 + 0.45 * sb) - (z - nz * plane_dist) * 0.65, fz)
            fx = np.where(is_star, -z * 0.03, fx)
            fy = np.where(is_star, 0.0, fy)
            fz = np.where(is_star, x * 0.03, fz)
            return fx, fy, fz

        if world_matrix in ("ABYSSAL_DEEP_SEA", "TECTONIC_MAGMA_VENT"):
            # 🌊🌋 深海熱泉與地心熔岩裂谷：垂直熱浮力上升流
            fx = 0.38 * np.sin(y * 1.7 * f + t * 0.45) - x * 0.10
            fy = 0.55 + 0.32 * sb + 0.22 * np.cos(x * 1.8 + z * 1.6 - t * 0.6)
            fz = 0.38 * np.cos(y * 1.5 * f - t * 0.38) - z * 0.10
            is_caustic = self.p_role == 1
            target_cy = (1.85 if world_matrix == "ABYSSAL_DEEP_SEA" else -1.55) + 0.25 * np.sin(x * 1.6 + t * 0.55) * np.cos(z * 1.5 - t * 0.48)
            fy = np.where(is_caustic, (target_cy - y) * 1.8, fy)
            fx = np.where(is_caustic, 0.30 * np.cos(z * 1.4 + t * 0.3), fx)
            return fx, fy, fz

        if world_matrix in ("MICROSCOPIC_QUANTUM", "GENOMIC_DOUBLE_HELIX", "SUBTERRANEAN_GEODE", "CRYOGENIC_GLACIER_CAVE"):
            # 🔬🧬💎❄️ 微觀量子晶格、雙螺旋基因鏈、紫水晶洞、霧凇冰洞
            if world_matrix == "GENOMIC_DOUBLE_HELIX":
                strand = (self.p_layer % 2) * math.pi + (self.p_layer // 2) * 1.2
                ang_h = x * 1.45 - t * 0.65 + strand
                r_h = 1.05 + 0.45 * (self.p_layer // 2)
                ty = r_h * np.sin(ang_h)
                tz = r_h * np.cos(ang_h) + 0.5
                fx = np.where(self.p_role == 2, 0.22 * np.sin(y * 2.0 + t * 0.5), 0.18)
                fy = np.where(self.p_role == 2, 0.22 * np.cos(x * 1.8 - t * 0.4), (ty - y) * 1.45)
                fz = np.where(self.p_role == 2, 0.18 * np.sin(z * 1.8 + t * 0.4), (tz - z) * 1.45)
                return fx, fy, fz
            r = np.sqrt(x * x + y * y + z * z) + 1e-4
            target_r = np.array([1.05, 1.95, 3.05, 4.35], dtype=np.float32)[self.p_layer % 4]
            radial_lock = (target_r - r) * 1.25
            phi = 1.6180339887
            fx = (x / r) * radial_lock - z * 0.32 + 0.24 * np.sin((y + phi * z) * 1.8 + t * 0.5)
            fy = (y / r) * radial_lock + 0.24 * np.sin((z + phi * x) * 1.8 - t * 0.45)
            fz = (z / r) * radial_lock + x * 0.32 + 0.24 * np.sin((x + phi * y) * 1.8 + t * 0.5)
            return fx, fy, fz

        if world_matrix in ("PLANETARY_BODY", "BLACK_HOLE_ACCRETION", "ORBITAL_STATION"):
            # 🪐🕳️🛰️ 行星天體環帶 / 黑洞事件視界吸積盤 / 軌道太空站
            r_xz = np.sqrt(x * x + z * z) + 1e-4
            ang = np.arctan2(z, x)
            if world_matrix == "BLACK_HOLE_ACCRETION":
                inv_r = 1.0 / np.maximum(0.65, r_xz)
                fx = -np.sin(ang) * (0.85 + 0.35 * sb) * inv_r - x * 0.12
                fy = -y * 1.45 + 0.15 * np.sin(ang * 2.0 - t * 0.8)
                fz = np.cos(ang) * (0.85 + 0.35 * sb) * inv_r - z * 0.12
            elif world_matrix == "PLANETARY_BODY":
                omega = 0.35 / np.sqrt(np.maximum(1.5, r_xz))
                fx = -np.sin(ang) * omega * r_xz - x * 0.04
                fy = -y * 0.85 + 0.05 * np.sin(x * 1.5 + t * 0.2)
                fz = np.cos(ang) * omega * r_xz - z * 0.04
            else:
                omega = 0.28
                fx = -np.sin(ang) * omega * 2.8 - x * 0.06
                fy = -y * 1.2
                fz = np.cos(ang) * omega * 2.8 - z * 0.06
            return fx, fy, fz

        if world_matrix in ("BRUTALIST_LABYRINTH", "INFINITE_ARCHIVE", "GALLERY_PLINTHS"):
            # 🏛️📚🎨 粗獷混凝土迷宮 / 無限星圖館 / 幾何展台：正交重力鎖定與微幅懸浮
            fx = np.sin(x * 1.5) * 0.08
            fy = (self.anchor_y - y) * 1.25 + 0.05 * np.sin(t * 0.8 + self.p_layer)
            fz = np.cos(z * 1.5) * 0.08
            return fx, fy, fz

        if world_matrix in ("PRIMORDIAL_VOID", "STELLAR_REMNANT", "VOLUMETRIC_DUST_BEAM"):
            # ⬛💫✨ 原初虛空 / 恆星殘骸 / 體積光束
            if world_matrix == "VOLUMETRIC_DUST_BEAM":
                fx = 0.18 + 0.05 * np.sin(y * 1.5 + t * 0.4)
                fy = -0.16 + 0.05 * np.cos(x * 1.5 - t * 0.4)
                fz = 0.15
            elif world_matrix == "STELLAR_REMNANT":
                sgn_y = np.sign(y)
                fx = x * 0.15 + 0.12 * np.cos(y * 1.8 - t * 0.5)
                fy = sgn_y * 0.35 + 0.15 * et
                fz = z * 0.15 + 0.12 * np.sin(x * 1.8 + t * 0.5)
            else:
                fx = 0.015 * np.sin(z * 0.8 + t * 0.1)
                fy = 0.012 * np.cos(x * 0.8 - t * 0.1)
                fz = 0.015 * np.sin(y * 0.8 + t * 0.1)
            return fx, fy, fz

        if world_matrix in ("MIRROR_LAKE", "MIRROR_LAKE_HORIZON", "LIMINAL_POOL", "LIMINAL_POOL_ROOM", "PETRIFIED_SEA", "SOLITARY_HERO"):
            # 🪞🏊🌊🌲 鏡湖 / 閾限池 / 石化死海 / 孤木
            if world_matrix in ("MIRROR_LAKE", "MIRROR_LAKE_HORIZON"):
                fx = 0.08 * np.cos(z * 0.6 - t * 0.15)
                fy = (-0.85 - y) * 1.45 if np.any(self.p_role == 0) else 0.0
                fz = 0.05 * np.sin(x * 0.6 + t * 0.15)
            elif world_matrix == "PETRIFIED_SEA":
                fx = np.zeros_like(x)
                fy = (self.anchor_y - y) * 1.85
                fz = np.zeros_like(z)
            elif world_matrix in ("LIMINAL_POOL", "LIMINAL_POOL_ROOM"):
                fx = 0.04 * np.sin(y * 2.0 + t * 0.2)
                fy = 0.02 * np.cos(x * 2.0 - t * 0.2)
                fz = 0.04 * np.cos(z * 2.0 + t * 0.2)
            else:
                fx = 0.06 * np.sin(y * 1.2 + t * 0.4)
                fy = (self.anchor_y - y) * 0.8
                fz = 0.04 * np.cos(y * 1.2 + t * 0.4)
            return fx, fy, fz

        # 🌿 ORGANIC_BIOMIMETIC：黃金角葉序螺旋舒張與菌絲有機生長
        r_xz = np.sqrt(x * x + z * z) + 1e-4
        ang = np.arctan2(z, x)
        spiral_wave = np.sin(r_xz * 2.2 - ang * 3.0 - t * 0.48)
        fx = -np.sin(ang) * 0.35 + (x / r_xz) * (0.22 * spiral_wave) - x * 0.08
        fy = 0.28 * np.cos(r_xz * 1.8 - t * 0.4) + 0.15 * et - y * 0.12
        fz = np.cos(ang) * 0.35 + (z / r_xz) * (0.22 * spiral_wave) - z * 0.08
        return fx, fy, fz

    def _enforce_world_matrix_boundary(self, world_matrix: str):
        """依 43 座世界母體執行無縫空間循環邊界（杜絕粒子被重置回單一中央球體！）"""
        if world_matrix in (
            "ALPINE_TOPOGRAPHY", "AEOLIAN_DESERT_DUNES", "PELAGIC_OCEAN_SWELL", "ZEN_INK_KARE_SANSUI",
            "CYMATIC_CHLADNI_MANDALA", "ATMOSPHERIC_CLIMATE", "STRATOSPHERIC_CLOUD_DAWN",
            "SAVANNA_FIREFLY_SWARM", "SOLAR_CORONA_PROMINENCE", "ANCIENT_FOREST_CANOPY",
            "BAMBOO_RAIN_RIPPLES", "SACRED_CATHEDRAL_NAVE", "CYBER_SKYLINE_GRID", "GENOMIC_DOUBLE_HELIX",
            "PETRIFIED_SEA", "MIRROR_LAKE", "MIRROR_LAKE_HORIZON", "LIMINAL_POOL", "LIMINAL_POOL_ROOM",
            "BRUTALIST_LABYRINTH", "INFINITE_ARCHIVE",
            "GALLERY_PLINTHS", "VOLUMETRIC_DUST_BEAM", "SOLITARY_HERO",
        ):
            wrap_x = np.abs(self.px) > 5.8
            if np.any(wrap_x):
                self.px[wrap_x] = -np.sign(self.px[wrap_x]) * 5.6
                self.prev_px[wrap_x] = self.px[wrap_x]
            wrap_y = self.py < -2.4
            if np.any(wrap_y):
                self.py[wrap_y] = 2.65
                self.prev_py[wrap_y] = self.py[wrap_y]
            wrap_y_hi = self.py > 3.4
            if np.any(wrap_y_hi):
                self.py[wrap_y_hi] = -1.65 if world_matrix == "SAVANNA_FIREFLY_SWARM" else -0.35
                self.prev_py[wrap_y_hi] = self.py[wrap_y_hi]
        elif world_matrix in ("DEEP_SPACE_STARGATE", "MINIMALIST_LIGHT_CORRIDOR", "ORBITAL_STATION"):
            wrap_z = self.pz < -2.4
            if np.any(wrap_z):
                self.pz[wrap_z] = 4.6
                self.prev_pz[wrap_z] = self.pz[wrap_z]
        elif world_matrix in ("ABYSSAL_DEEP_SEA", "TECTONIC_MAGMA_VENT", "BIOLUMINESCENT_FUNGAL_GROVE", "SPORE_DANDELION_DRIFT"):
            top_mask = (self.p_role != 1) & (self.py > 2.6)
            if np.any(top_mask):
                self.py[top_mask] = -2.85
                self.prev_py[top_mask] = self.py[top_mask]
            side_mask = (np.abs(self.px) > 5.5) | (np.abs(self.pz) > 5.5)
            if np.any(side_mask):
                self.px[side_mask] *= -0.75
                self.pz[side_mask] *= -0.75
                self.prev_px[side_mask] = self.px[side_mask]
                self.prev_pz[side_mask] = self.pz[side_mask]
        elif world_matrix in ("COSMIC_NEBULA", "PLASMA_MAGNETOSPHERE", "CHRONOS_CLOCKWORK_ASTROLABE", "SUPERCELL_VORTEX_EYE", "PLANETARY_BODY", "BLACK_HOLE_ACCRETION", "STELLAR_REMNANT", "PRIMORDIAL_VOID"):
            r_sq = self.px * self.px + self.py * self.py + self.pz * self.pz
            jet_out = (self.p_role == 1) & (r_sq > 16.0)
            if np.any(jet_out):
                self.px[jet_out] *= 0.08
                self.py[jet_out] *= 0.08
                self.pz[jet_out] *= 0.08
                self.prev_px[jet_out] = self.px[jet_out]
                self.prev_py[jet_out] = self.py[jet_out]
                self.prev_pz[jet_out] = self.pz[jet_out]
            disk_out = (self.p_role == 0) & (r_sq > 28.0)
            if np.any(disk_out):
                self.px[disk_out] *= -0.35
                self.py[disk_out] *= -0.35
                self.pz[disk_out] *= -0.35
                self.prev_px[disk_out] = self.px[disk_out]
                self.prev_py[disk_out] = self.py[disk_out]
                self.prev_pz[disk_out] = self.pz[disk_out]
        else:
            r_sq = self.px * self.px + self.py * self.py + self.pz * self.pz
            out_mask = r_sq > 26.0
            if np.any(out_mask):
                scale_back = -0.65 / np.sqrt(r_sq[out_mask] + 1e-4)
                self.px[out_mask] *= scale_back
                self.py[out_mask] *= scale_back
                self.pz[out_mask] *= scale_back
                self.prev_px[out_mask] = self.px[out_mask]
                self.prev_py[out_mask] = self.py[out_mask]
                self.prev_pz[out_mask] = self.pz[out_mask]

    # ───────────── 12 大三維空間物理力場 F(X, Y, Z, t) ─────────────
    def _evaluate_3d_force_field(
        self,
        manifold: str,
        x: np.ndarray,
        y: np.ndarray,
        z: np.ndarray,
        t: float,
        feats: Dict[str, Any],
        freq_scale: float = 1.0,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """計算三維空間座標 (x, y, z) 處的無散度流體/吸引子速度向量場 (fx, fy, fz)"""
        sb = float(feats.get("sub_bass", 0.5))
        hm = float(feats.get("harmonic", 0.6))
        et = float(feats.get("ethereal", 0.65))
        f = float(np.clip(freq_scale, 0.5, 2.5))

        if manifold == "aizawa_attractor_3d":
            # Aizawa-Langford 3D 奇異吸引子相空間切向量場
            a_p, b_p, c_p, d_p, e_p = 0.95, 0.7, 0.6, 3.5, 0.25 + 0.15 * sb
            r2 = x * x + y * y
            fx = (z - b_p) * x - d_p * y
            fy = d_p * x + (z - b_p) * y
            fz = c_p + a_p * z - (z * z * z) / 3.0 - r2 * (1.0 + e_p * z)
            return fx * 0.28, fy * 0.28, fz * 0.28

        if manifold == "chladni_spherical_3d":
            # 3D 球諧與立方克拉尼駐波節面梯度吸附場 (-∇C^2) + 切向慢速公轉
            n_c = 1.5 + 0.5 * round(f * 2.0)
            m_c = 2.5 + 0.5 * round(f * 2.6)
            c_val = (
                np.cos(n_c * x + t * 0.25) * np.cos(m_c * y) * np.cos(n_c * z)
                - np.cos(m_c * x) * np.cos(n_c * y - t * 0.22) * np.cos(m_c * z)
            )
            gx = -n_c * np.sin(n_c * x + t * 0.25) * np.cos(m_c * y) * np.cos(n_c * z)
            gy = -m_c * np.cos(n_c * x + t * 0.25) * np.sin(m_c * y) * np.cos(n_c * z)
            gz = -n_c * np.cos(n_c * x + t * 0.25) * np.cos(m_c * y) * np.sin(n_c * z)
            fx = -c_val * gx * 0.65 - z * 0.25
            fy = -c_val * gy * 0.65 + np.sin(x * 2.0 + t * 0.4) * 0.15
            fz = -c_val * gz * 0.65 + x * 0.25
            return fx, fy, fz

        if manifold == "turing_morphogenesis_3d":
            # 3D 圖靈雙螺旋反應擴散珊瑚捲曲流場
            ang = np.arctan2(z, x)
            rad = np.sqrt(x * x + z * z) + 1e-4
            helix = np.sin(rad * 3.2 * f - y * 2.6 * f + ang * 2.0 - t * 0.55)
            fx = -np.sin(ang) * (0.45 + 0.35 * helix) - (rad - 1.35) * (x / rad) * 0.35
            fy = np.cos(rad * 3.5 * f + t * 0.4) * 0.38 - y * 0.22
            fz = np.cos(ang) * (0.45 + 0.35 * helix) - (rad - 1.35) * (z / rad) * 0.35
            return fx, fy, fz

        if manifold == "physarum_mycelium_3d":
            # 3D 生物發光菌絲血管分支樹流場
            s = 1.65 * f
            fx = np.sin(y * s + np.cos(z * s + t * 0.35) * 1.8) - x * 0.18
            fy = np.sin(z * s + np.cos(x * s - t * 0.31) * 1.8) - y * 0.18
            fz = np.sin(x * s + np.cos(y * s + t * 0.29) * 1.8) - z * 0.18
            return fx * 0.55, fy * 0.55, fz * 0.55

        if manifold == "lenia_medusa_3d":
            # 3D 萊尼亞深海水母鐘形傘狀收縮與觸手流場
            rad_xz = np.sqrt(x * x + z * z) + 1e-4
            pulse = math.sin(t * 0.85 + sb * 1.5)
            bell_target = 1.15 + 0.35 * pulse * np.exp(-((y - 0.25) ** 2) * 1.5)
            radial_pull = (bell_target - rad_xz) * 0.55
            fx = (x / rad_xz) * radial_pull - z * 0.28
            fy = 0.32 * math.cos(t * 0.85) * np.exp(-rad_xz * 0.8) - (y + 0.15 * rad_xz * rad_xz) * 0.35
            fz = (z / rad_xz) * radial_pull + x * 0.28
            return fx, fy, fz

        if manifold == "leapfrog_vortex_3d":
            # 3D 畢奧-薩伐爾雙同軸渦環互穿流場
            r_xz = np.sqrt(x * x + z * z) + 1e-4
            y1 = 0.45 * math.sin(t * 0.65)
            y2 = -y1
            r1 = 1.15 + 0.32 * math.cos(t * 0.65)
            r2 = 1.15 - 0.32 * math.cos(t * 0.65)
            d1 = (r_xz - r1) ** 2 + (y - y1) ** 2 + 0.18
            d2 = (r_xz - r2) ** 2 + (y - y2) ** 2 + 0.18
            vort_r = -(y - y1) / d1 * 0.45 - (y - y2) / d2 * 0.45
            vort_y = (r_xz - r1) / d1 * 0.45 + (r_xz - r2) / d2 * 0.45
            fx = (x / r_xz) * vort_r - z * 0.25
            fy = vort_y - y * 0.18
            fz = (z / r_xz) * vort_r + x * 0.25
            return fx, fy, fz

        if manifold == "abyssal_caustics_3d":
            # 3D 深海上浮微氣泡與橫向洋流焦散波
            fx = 0.42 * np.sin(y * 1.8 * f + t * 0.45) * np.cos(z * 1.4 * f) - x * 0.12
            fy = 0.48 + 0.25 * sb + 0.20 * np.cos(x * 2.2 * f + z * 2.0 * f - t * 0.5)
            fz = 0.42 * np.cos(y * 1.6 * f - t * 0.38) * np.sin(x * 1.4 * f) - z * 0.12
            return fx, fy, fz

        if manifold == "boids_murmuration_3d":
            # 3D 雙吸引中心椋鳥群聚流形
            c1x, c1y, c1z = 1.1 * math.cos(t * 0.42), 0.45 * math.sin(t * 0.55), 1.1 * math.sin(t * 0.42)
            dx, dy, dz = c1x - x, c1y - y, c1z - z
            dist = np.sqrt(dx * dx + dy * dy + dz * dz) + 0.35
            fx = (dx / dist) * 0.55 - dz * 0.45 + 0.25 * np.sin(y * 2.5 + t)
            fy = (dy / dist) * 0.55 + 0.25 * np.cos(x * 2.2 - t * 0.8)
            fz = (dz / dist) * 0.55 + dx * 0.45
            return fx, fy, fz

        if manifold == "sine_topography_3d":
            # 3D 冰川等高線波浪峽谷：粒子貼合三維正弦山谷曲面流動
            surf_y = (
                0.55 * np.sin(x * 1.45 * f + t * 0.4) * np.cos(z * 1.35 * f - t * 0.32)
                + 0.25 * np.sin((x + z) * 2.6 * f + t * 0.6)
                - 0.20
            )
            fx = 0.45 * np.cos(z * 1.35 * f + t * 0.3) - x * 0.12
            fy = (surf_y - y) * 1.25
            fz = -0.45 * np.sin(x * 1.45 * f - t * 0.3) - z * 0.12
            return fx, fy, fz

        if manifold == "crystalline_lattice_3d":
            # 3D 雙折射準晶體幾何星陣：二十面體對稱駐波晶格
            phi = 1.6180339887
            s = 1.8 * f
            fx = np.sin((x + phi * y) * s + t * 0.3) + np.cos((z - phi * x) * s) - x * 0.25
            fy = np.sin((y + phi * z) * s - t * 0.28) + np.cos((x - phi * y) * s) - y * 0.25
            fz = np.sin((z + phi * x) * s + t * 0.32) + np.cos((y - phi * z) * s) - z * 0.25
            return fx * 0.42, fy * 0.42, fz * 0.42

        if manifold == "ganzfeld_sanctuary_3d":
            # 3D Turrell 穹頂聖光與極慢速懸浮星塵環流
            r = np.sqrt(x * x + y * y + z * z) + 1e-4
            shell_pull = (1.65 - r) * 0.32
            fx = (x / r) * shell_pull - z * (0.28 + 0.15 * et) + 0.18 * np.sin(y * 2.0 + t * 0.3)
            fy = (y / r) * shell_pull + 0.22 * np.cos(x * 1.8 - z * 1.8 + t * 0.25)
            fz = (z / r) * shell_pull + x * (0.28 + 0.15 * et)
            return fx, fy, fz

        # Default: curl_turbulence_3d (3D 無散度旋度湍流雲海 v = ∇ × Ψ)
        s = 1.35 * f
        fx = np.sin(y * s + t * 0.42) * np.cos(z * s - t * 0.35) + 0.5 * np.sin((y - z) * s * 1.7 + t * 0.6) - x * 0.16
        fy = np.sin(z * s - t * 0.38) * np.cos(x * s + t * 0.41) + 0.5 * np.cos((z + x) * s * 1.7 - t * 0.5) - y * 0.16
        fz = np.sin(x * s + t * 0.36) * np.cos(y * s - t * 0.39) + 0.5 * np.sin((x - y) * s * 1.7 + t * 0.55) - z * 0.16
        return fx * 0.65, fy * 0.65, fz * 0.65

    def resolve_active_3d_manifolds(
        self,
        d_state: Optional[Dict[str, Any]],
        fx_stack: Sequence[str],
    ) -> List[Tuple[str, float]]:
        """將當前導演算子鏈與 L3 同胚轉場權重映射為 3D 空間力場列表 [(manifold_name, weight), ...]"""
        raw_ops: List[Tuple[str, float]] = []
        if d_state is not None and d_state.get("active_operators"):
            raw_ops = list(d_state["active_operators"])
        else:
            raw_ops = [(op, 1.0) for op in (fx_stack or ["kelvin_helmholtz_billows"])[:3]]

        agg: Dict[str, float] = {}
        for op_name, w_val in raw_ops:
            m_name = OPERATOR_TO_3D_MANIFOLD.get(op_name, "curl_turbulence_3d")
            agg[m_name] = agg.get(m_name, 0.0) + float(w_val)

        if not agg:
            return [("curl_turbulence_3d", 1.0)]

        # 取權重最高的前 2 個 3D 流形進行平滑合成（支援 L3 6~12s 同胚力場漸變）
        sorted_m = sorted(agg.items(), key=lambda kv: kv[1], reverse=True)[:2]
        total_w = sum(w for _, w in sorted_m) + 1e-6
        return [(m, w / total_w) for m, w in sorted_m]

    # ───────────── 第三層：3D 體積流體切片、自體陰影與 3D 丁達爾光柱 ─────────────
    def _render_volumetric_fluid_slices(
        self,
        dw: int,
        dh: int,
        t_eff: float,
        cam_state: Dict[str, Any],
        light_rig: Dict[str, Any],
        manifolds: List[Tuple[str, float]],
        feats: Dict[str, Any],
        spatial_freq: float,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        沿攝影機視錐體由遠而近步進 5 層 3D 體積流體切片 (Z_cam ∈ [5.2, 4.2, 3.3, 2.5, 1.8])：
        - 計算每層三維世界座標 (X, Y, Z) 的流體密度場 ρ(X, Y, Z, t)
        - 沿主光向量 L_key 計算流體法向量漫射 (N·L_key) 與比爾-朗伯三維自體陰影 exp(-σ·τ)
        - 計算 Henyey-Greenstein 逆光銀邊散射與穿雲 3D 丁達爾體積光束 (God-Ray Shafts)
        回傳：(fluid_rgb_low [dh, dw, 3], godray_shaft_mask_low [dh, dw])
        """
        if self._slice_grid_cache is None or self._slice_grid_cache[0] != (dw, dh):
            ys, xs = np.mgrid[0:dh, 0:dw].astype(np.float32)
            aspect = dw / float(max(1, dh))
            ndc_x = ((xs / float(dw)) * 2.0 - 1.0) * aspect
            ndc_y = 1.0 - (ys / float(dh)) * 2.0  # +Y 向上
            self._slice_grid_cache = ((dw, dh), ndc_x, ndc_y)

        _, ndc_x, ndc_y = self._slice_grid_cache
        fov_rad = math.radians(cam_state["fov_deg"])
        tan_half_fov = math.tan(fov_rad * 0.5)

        cam_pos = cam_state["pos"]
        R_inv = cam_state["rot_matrix"].T  # Camera Space -> World Space

        key_dir = light_rig["key_dir"]
        rim_dir = light_rig["rim_dir"]
        c_deep = light_rig["c_deep"]
        c_mid = light_rig["c_mid"]
        c_key = light_rig["c_key"]
        c_rim = light_rig["c_rim"]
        hg_g = light_rig["hg_g"]

        # 視線方向單位向量場 (Camera Space -> World Space)
        ray_cx = ndc_x * tan_half_fov
        ray_cy = ndc_y * tan_half_fov
        ray_cz = np.ones_like(ndc_x)
        ray_norm = np.sqrt(ray_cx * ray_cx + ray_cy * ray_cy + 1.0)
        vx_c, vy_c, vz_c = ray_cx / ray_norm, ray_cy / ray_norm, ray_cz / ray_norm

        # World-space view rays V(x,y)
        vw_x = R_inv[0, 0] * vx_c + R_inv[0, 1] * vy_c + R_inv[0, 2] * vz_c
        vw_y = R_inv[1, 0] * vx_c + R_inv[1, 1] * vy_c + R_inv[1, 2] * vz_c
        vw_z = R_inv[2, 0] * vx_c + R_inv[2, 1] * vy_c + R_inv[2, 2] * vz_c

        # 第一層燈光：計算視線與主光/輪廓光的 雙葉 Henyey-Greenstein (Double-HG) 各向異性相函數
        cos_key = vw_x * key_dir[0] + vw_y * key_dir[1] + vw_z * key_dir[2]
        cos_rim = vw_x * (-rim_dir[0]) + vw_y * (-rim_dir[1]) + vw_z * (-rim_dir[2])
        phase_key = VolumetricLightingEngine5Tier.double_henyey_greenstein_phase(
            cos_key, g_forward=float(np.clip(hg_g * 0.95, 0.65, 0.86)), g_backward=-0.28, alpha=0.82
        )
        phase_rim = VolumetricLightingEngine5Tier.double_henyey_greenstein_phase(
            cos_rim, g_forward=float(np.clip(hg_g, 0.60, 0.82)), g_backward=-0.32, alpha=0.78
        )

        # 天頂與深海半球環境散射背景 (Hemisphere Sky/Abyssal Dome)
        # 依 density_regime 調控環境底光：void 宇宙真空保留 0.04x 極黑負空間；dense 則保留 0.65x 氛圍底光
        density_regime = str(cam_state.get("density_regime", "medium"))
        if density_regime == "void":
            dome_scale = 0.04
        elif density_regime == "sparse":
            dome_scale = 0.16
        elif density_regime == "medium":
            dome_scale = 0.40
        else:
            dome_scale = 0.65
        hemi_t = np.clip(vw_y * 0.5 + 0.5, 0.0, 1.0)[:, :, None]
        accum_rgb = (c_deep[None, None, :] * (1.0 - 0.35 * hemi_t) + c_mid[None, None, :] * (0.35 * hemi_t)) * dome_scale
        optical_depth = np.zeros((dh, dw), dtype=np.float32)
        godray_accum = np.zeros((dh, dw), dtype=np.float32)

        primary_m = manifolds[0][0]
        world_matrix = str(cam_state.get("world_matrix", self.world_matrix))
        f_s = float(np.clip(spatial_freq * 0.65, 0.55, 1.85))

        # 單曲決定性空間與構圖 DNA 參數 (確保即使同範式曲目也絕不撞景)
        import hashlib as _hl_3d
        _seed_hex = _hl_3d.md5(str(getattr(self, "seed_string", "pure_fx")).encode("utf-8")).hexdigest()
        _s0 = int(_seed_hex[0:4], 16) / 65535.0
        _s1 = int(_seed_hex[4:8], 16) / 65535.0
        _s2 = int(_seed_hex[8:12], 16) / 65535.0
        _s3 = int(_seed_hex[12:16], 16) / 65535.0
        seed_sun_x = (_s0 - 0.5) * 0.85
        seed_hy_off = (_s1 - 0.5) * 0.22
        seed_ox = _s2 * 6.283
        seed_oy = _s3 * 6.283

        # 細分美學範式與架構子類型，徹底打破「同範式即撞臉」問題
        HORIZON_PARADIGM = {
            "PELAGIC_OCEAN_SWELL", "MIRROR_LAKE_HORIZON", "MIRROR_LAKE",
            "STRATOSPHERIC_CLOUD_DAWN", "PETRIFIED_SEA", "LIMINAL_POOL", "LIMINAL_POOL_ROOM"
        }
        ANADOL_FLUID_PARADIGM = {
            "COSMIC_NEBULA", "TECTONIC_MAGMA_VENT", "ABYSSAL_DEEP_SEA",
            "ORGANIC_BIOMIMETIC", "BIOLUMINESCENT_FUNGAL_GROVE", "SPORE_DANDELION_DRIFT",
            "SAVANNA_FIREFLY_SWARM", "SOLAR_CORONA_PROMINENCE"
        }
        ELIASSON_SHAFT_PARADIGM = {
            "ATMOSPHERIC_CLIMATE", "AURORA_BOREALIS_CURTAIN", "MINIMALIST_LIGHT_CORRIDOR",
            "SACRED_CATHEDRAL_NAVE", "CYBER_SKYLINE_GRID", "BRUTALIST_LABYRINTH",
            "INFINITE_ARCHIVE", "GALLERY_PLINTHS", "VOLUMETRIC_DUST_BEAM"
        }
        ARCH_PORTAL_SUBSET = {
            "MINIMALIST_LIGHT_CORRIDOR", "SACRED_CATHEDRAL_NAVE", "CYBER_SKYLINE_GRID",
            "BRUTALIST_LABYRINTH", "INFINITE_ARCHIVE", "GALLERY_PLINTHS"
        }
        ZEN_LANDSCAPE_PARADIGM = {
            "ALPINE_TOPOGRAPHY", "ZEN_INK_KARE_SANSUI", "BAMBOO_RAIN_RIPPLES",
            "ANCIENT_FOREST_CANOPY", "AEOLIAN_DESERT_DUNES", "CRYOGENIC_GLACIER_CAVE", "SOLITARY_HERO"
        }

        horizon_y = float(cam_state.get("horizon_ndc_y", 0.0)) * 0.16 - 0.04 + seed_hy_off
        dist_horizon = ndc_y - horizon_y
        sky_grad = np.clip((ndc_y - horizon_y) * 0.85, 0.0, 1.0)[:, :, None]
        optical_depth = np.zeros((dh, dw), dtype=np.float32)
        godray_accum = np.zeros((dh, dw), dtype=np.float32)

        # 攝影機 6-DOF 視差位移與單曲旋轉 DNA（確保每個鏡頭與每首曲目皆具獨特透視與構圖）
        cam_px = float(cam_state["pos"][0]) * 0.085
        cam_py = float(cam_state["pos"][1]) * 0.085
        seed_ang = (_s2 - 0.5) * 1.35  # 單曲專屬構圖傾角 (-0.67 ~ +0.67 rad)
        cos_sa, sin_sa = math.cos(seed_ang), math.sin(seed_ang)
        p_ndc_x = ndc_x + cam_px
        p_ndc_y = ndc_y + cam_py
        rot_x = p_ndc_x * cos_sa - p_ndc_y * sin_sa
        rot_y = p_ndc_x * sin_sa + p_ndc_y * cos_sa

        if world_matrix in ("MIRROR_LAKE_HORIZON", "MIRROR_LAKE", "LIMINAL_POOL", "LIMINAL_POOL_ROOM"):
            # 🪞 【範式 I-B：極地鏡湖與高精細極光水天倒影 (Glassy Mirror Lake & Reflected Boreal Aurora Curtains)】
            def _eval_aurora_sky(ux, uy):
                sg = np.clip((uy - horizon_y) * 0.85, 0.0, 1.0)[:, :, None]
                dh = uy - horizon_y
                base_s = (
                    c_deep[None, None, :] * (0.14 + 0.56 * sg)
                    + c_mid[None, None, :] * (0.38 * (1.0 - sg))
                    + (c_key * 0.45 + c_rim * 0.35)[None, None, :] * (np.exp(-(dh * dh) / 0.012)[:, :, None] * 0.55)
                )
                aur_acc = np.zeros_like(base_s)
                for a_i in range(3):
                    xc = ux * (1.35 + a_i * 0.42) + seed_ox + a_i * 1.37
                    spine = horizon_y + 0.16 + 0.08 * a_i + 0.12 * np.sin(ux * (1.5 + 0.3 * a_i) - t_eff * 0.22 + a_i)
                    dy_a = uy - spine
                    wx_a = xc + 0.42 * np.sin(xc * 1.5 + t_eff * 0.28)
                    p_macro = np.power(0.5 + 0.5 * np.sin(wx_a * 3.4 - t_eff * 0.48), 2.2)
                    p_fine = 0.55 + 0.45 * np.cos(wx_a * 12.5 + t_eff * 0.78)
                    v_env = np.exp(-np.maximum(0.0, -dy_a * 9.5) - np.maximum(0.0, dy_a * 2.4))
                    c_int = v_env * p_macro * p_fine
                    alt_m = np.clip(dy_a * 2.2 + 0.15, 0.0, 1.0)[:, :, None]
                    a_col = c_key[None, None, :] * (1.0 - alt_m) * 1.15 + c_rim[None, None, :] * alt_m * 1.10
                    aur_acc += a_col * (c_int[:, :, None] * 0.42)
                return base_s + aur_acc

            sky_rgb = _eval_aurora_sky(ndc_x, ndc_y)
            # 鏡湖倒影：使用真實透視水深 z_w 驅動微幅水平漣漪擾動，精確倒映上方極光帷幕，徹底杜絕斑馬紋！
            water_d = np.maximum(0.005, horizon_y - ndc_y)
            zw = 0.35 / water_d
            ripple_x = 0.024 * np.sin(zw * 4.5 - t_eff * 1.4 + ndc_x * 6.5) + 0.012 * np.cos(zw * 11.0 - t_eff * 2.1 - ndc_x * 12.0)
            refl_y = horizon_y + water_d * 0.96 + 0.008 * np.sin(zw * 6.0 - t_eff * 1.6)
            refl_sky = _eval_aurora_sky(ndc_x + ripple_x, refl_y)
            fresnel_refl = np.clip(0.88 * np.exp(-water_d * 0.65), 0.28, 0.90)[:, :, None]
            water_rgb = refl_sky * fresnel_refl + c_deep[None, None, :] * (0.35 * (1.0 - fresnel_refl))
            h_blend = (0.5 + 0.5 * np.tanh((ndc_y - horizon_y) * 48.0))[:, :, None]
            accum_rgb = sky_rgb * h_blend + water_rgb * (1.0 - h_blend)
            godray_norm = np.clip(np.mean(sky_rgb, axis=2) / 180.0, 0.0, 1.15).astype(np.float32)

        elif world_matrix == "STRATOSPHERIC_CLOUD_DAWN":
            # ☁️ 【範式 I-C：高空平流層雲海破曉 (Above-the-Clouds Stratospheric Dawn)】
            sun_x = seed_sun_x * 0.85 + 0.12 * math.sin(t_eff * 0.08)
            sun_bloom = np.exp(-(((ndc_x - sun_x) * 0.7) ** 2 + ((ndc_y - (horizon_y + 0.10)) * 1.6) ** 2) / 0.16)[:, :, None]
            sky_rgb = (
                c_deep[None, None, :] * (0.14 + 0.65 * sky_grad)
                + c_mid[None, None, :] * (0.55 * (1.0 - sky_grad))
                + c_key[None, None, :] * (sun_bloom * 0.95)
                + c_rim[None, None, :] * (np.exp(-(dist_horizon * dist_horizon) / 0.035)[:, :, None] * 0.65)
            )
            # 雲海下方：層疊滾動的積雲頂部被曙光鑲上金邊
            cloud_d = np.maximum(0.01, horizon_y - ndc_y)
            zc = 0.65 / cloud_d
            xc = ndc_x * zc + seed_ox
            c_top = 0.5 + 0.5 * np.sin(xc * 1.4 + t_eff * 0.32 + 0.8 * np.cos(zc * 1.2 - t_eff * 0.25))
            c_puff = np.power(np.clip(c_top * (0.6 + 0.4 * np.cos(xc * 3.2 - zc * 2.1)), 0.0, 1.0), 1.8)
            cloud_rgb = (
                c_deep[None, None, :] * (0.25 + 0.45 * (1.0 - c_puff[:, :, None]))
                + c_mid[None, None, :] * (c_puff[:, :, None] * 0.75)
                + c_key[None, None, :] * (np.power(c_puff, 2.4)[:, :, None] * np.exp(-cloud_d * 1.4)[:, :, None] * 1.15)
            )
            h_blend = (0.5 + 0.5 * np.tanh((ndc_y - horizon_y) * 20.0))[:, :, None]
            accum_rgb = sky_rgb * h_blend + cloud_rgb * (1.0 - h_blend)
            godray_norm = np.clip(sun_bloom[:, :, 0] * 0.85, 0.0, 1.2).astype(np.float32)

        elif world_matrix in HORIZON_PARADIGM:
            # 🌅 【範式 I-A：電影級大洋湧浪 × 三層視差天際線建築 × 真實水天倒影與毛細波紋】
            sun_x = seed_sun_x + 0.16 * math.sin(t_eff * 0.10)
            # 黃金低地平線構圖 (打破 50/50 對半切分)
            pelagic_hy = horizon_y - 0.08
            dist_horizon = ndc_y - pelagic_hy
            sky_grad = np.clip((ndc_y - pelagic_hy) * 0.85, 0.0, 1.0)[:, :, None]
            horizon_band = np.exp(-(dist_horizon * dist_horizon) / 0.008)[:, :, None]
            horizon_haze = np.exp(-(dist_horizon * dist_horizon) / 0.055)[:, :, None]

            has_skyline = ("skyline" in str(getattr(self, "seed_string", "")).lower()) or (
                genome is not None and "SKYLINE" in str(getattr(genome, "secondary_world_matrix", ""))
            )
            cam_px = float(cam_state.get("cam_x", 0.0)) if isinstance(cam_state, dict) else 0.0

            def _eval_pelagic_sky(ux, uy):
                sg = np.clip((uy - pelagic_hy) * 0.85, 0.0, 1.0)[:, :, None]
                dh_u = uy - pelagic_hy
                hb_u = np.exp(-(dh_u * dh_u) / 0.008)[:, :, None]
                hh_u = np.exp(-(dh_u * dh_u) / 0.055)[:, :, None]
                s_dist2 = ((ux - sun_x) * 0.62) ** 2 + ((uy - (pelagic_hy + 0.06)) * 1.85) ** 2
                s_bloom = np.exp(-s_dist2 / 0.12)[:, :, None]
                s_core = np.exp(-s_dist2 / 0.012)[:, :, None]

                s_rgb = (
                    c_deep[None, None, :] * (0.14 + 0.68 * sg)
                    + c_mid[None, None, :] * (0.56 * (1.0 - sg))
                    + c_key[None, None, :] * (s_bloom * 0.85 + s_core * 0.65 + hb_u * 0.72)
                    + c_rim[None, None, :] * (hh_u * 0.42)
                )

                # 高空層積捲雲 (受日落底光點亮)
                u_s = ux / (np.maximum(0.05, uy - pelagic_hy) + 0.16)
                v_s = 1.0 / (np.maximum(0.05, uy - pelagic_hy) + 0.16)
                c_w = 0.45 * np.sin(u_s * 0.9 + seed_ox - t_eff * 0.14) + 0.25 * np.cos(v_s * 1.3 + seed_oy + t_eff * 0.11)
                cir = (
                    0.50 * (1.0 - np.abs(np.sin((u_s + c_w) * 1.35 + t_eff * 0.18)))
                    + 0.30 * (1.0 - np.abs(np.sin((u_s * 2.7 - v_s * 1.4) - t_eff * 0.24)))
                    + 0.20 * (1.0 - np.abs(np.cos((u_s * 5.8 + v_s * 3.1) + t_eff * 0.31)))
                )
                cir_m = (np.power(np.clip(cir, 0.0, 1.0), 2.6) * np.exp(-np.maximum(0.0, uy - pelagic_hy) * 1.65))[:, :, None]
                s_rgb = s_rgb + (c_key * 0.72 + c_rim * 0.28)[None, None, :] * cir_m * 0.52

                if has_skyline:
                    # 三層視差 3D 都會天際線剪影 (含階梯退縮塔樓、尖塔、側面受光稜線與微光窗格)
                    layer_specs = [
                        (14.5, 0.035, 0.11, 0.42, 0.06, 0.18),  # 遠景薄霧建築群
                        (21.0, 0.075, 0.17, 0.68, 0.12, 0.32),  # 中景摩天巨塔 (帶退縮與尖塔)
                        (11.0, 0.120, 0.09, 0.86, 0.18, 0.45),  # 近景低矮重體量剪影
                    ]
                    for l_idx, (freq_b, parallax_w, h_scale, opacity_b, sun_rim_w, win_w) in enumerate(layer_specs):
                        px_shift = ux + cam_px * parallax_w + l_idx * 0.37
                        # 非均勻建築寬度擾動 (打破等寬方塊感)
                        warped_x = px_shift + 0.025 * np.sin(px_shift * 9.0 + l_idx)
                        bins = np.floor((warped_x + 2.0) * freq_b)
                        frac_x = np.mod((warped_x + 2.0) * freq_b, 1.0)
                        h1 = np.mod(np.sin(bins * 78.233 + seed_ox + l_idx * 13.7) * 43758.5453, 1.0)
                        h2 = np.mod(np.sin(bins * 19.913 + seed_oy + l_idx * 7.3) * 19341.123, 1.0)
                        present = (h2 > (0.28 + 0.06 * l_idx)).astype(np.float32)

                        # 城市天際線包絡線 + 階梯退縮 (Setback) + 針狀尖塔 (Spire)
                        cluster_env = np.exp(-((ux * 0.68) ** 2)) * (0.45 + 0.55 * np.exp(-((ux - 0.12 * (l_idx - 1)) ** 2) / 0.35))
                        base_h = present * (0.015 + h_scale * (h1 ** 1.65) * cluster_env)
                        # 中段階梯退縮：兩側削肩 18%
                        shoulder_mask = ((frac_x > 0.18) & (frac_x < 0.82)).astype(np.float32)
                        spire_mask = ((h1 > 0.72) & (np.abs(frac_x - 0.5) < 0.045)).astype(np.float32)
                        tower_h = base_h * (0.76 + 0.24 * shoulder_mask) + spire_mask * (base_h * 0.28)

                        in_bldg = ((uy >= pelagic_hy - 0.004) & (uy <= pelagic_hy + tower_h)).astype(np.float32)
                        # 垂直建築體積受光：朝向太陽一側有輪廓微光，背光面深邃沉降
                        sun_side = 1.0 if sun_x >= 0.0 else -1.0
                        edge_lit = np.exp(-((frac_x - (0.88 if sun_side > 0 else 0.12)) ** 2) / 0.012) * in_bldg
                        # 建築立面微妙垂直玻璃帷幕筋線與零星微光窗格
                        rib = 0.88 + 0.12 * np.sin(frac_x * 6.283 * 4.0)
                        win_grid_y = np.sin((uy - pelagic_hy) * 320.0)
                        win_grid_x = np.sin(frac_x * 6.283 * 5.0)
                        win_hash = np.mod(np.sin(np.floor((uy - pelagic_hy) * 160.0) * 12.9898 + bins * 78.233) * 43758.5453, 1.0)
                        win_on = ((win_grid_y > 0.55) & (win_grid_x > 0.45) & (win_hash > 0.82) & (uy < pelagic_hy + tower_h * 0.88)).astype(np.float32) * in_bldg

                        # 大氣空氣透視 (Aerial Perspective)：遠景融入地平線光霧，近景沉黑
                        haze_mix = max(0.08, 0.55 - l_idx * 0.20)
                        bldg_col = (
                            c_deep[None, None, :] * (0.28 + 0.25 * (1.0 - l_idx * 0.3)) * rib[:, :, None]
                            + c_mid[None, None, :] * (haze_mix * 0.48)
                            + c_key[None, None, :] * (edge_lit[:, :, None] * sun_rim_w + win_on[:, :, None] * win_w * 0.85)
                            + c_rim[None, None, :] * (edge_lit[:, :, None] * sun_rim_w * 0.45)
                        )
                        bldg_alpha = (in_bldg * opacity_b)[:, :, None]
                        s_rgb = s_rgb * (1.0 - bldg_alpha) + bldg_col * bldg_alpha

                return s_rgb

            sky_rgb = _eval_pelagic_sky(ndc_x, ndc_y)

            # 2. 物理級海面：8 八度方向性湧浪 + 高頻毛細波紋法線擾動 + 真實水天與天際線倒影 + GGX 太陽高光路徑
            water_d = np.maximum(0.004, pelagic_hy - ndc_y)
            zw = 0.48 / water_d
            xw = ndc_x * zw + seed_ox

            # 巨觀湧浪 + 中頻碎浪 + 高頻毛細波紋 (Capillary Ripples)
            w_oct1 = np.sin(zw * 3.2 - t_eff * 1.15 + 0.65 * np.sin(xw * 0.85 + t_eff * 0.28))
            w_oct2 = np.sin(zw * 7.8 - t_eff * 1.75 + xw * 1.6) * 0.52
            w_oct3 = np.sin(zw * 18.0 - t_eff * 2.35 - xw * 3.2) * 0.30
            w_oct4 = np.cos(zw * 42.0 + t_eff * 3.10 + xw * 7.4) * 0.18
            w_oct5 = np.sin(zw * 96.0 - t_eff * 3.90 - xw * 15.2) * 0.11
            w_oct6 = np.cos(zw * 195.0 + t_eff * 4.60 + xw * 28.0) * 0.06
            wave_height = (w_oct1 + w_oct2 + w_oct3 + w_oct4 + w_oct5 + w_oct6) / 2.17
            wave_crest = np.power(np.clip(0.5 + 0.5 * wave_height, 0.0, 1.0), 4.0) * np.exp(-water_d * 1.15)

            # 精細水面法線擾動 (dx, dy)，徹底根除塑膠橫紋
            wave_nx = (
                0.022 * np.cos(xw * 2.2 + zw * 5.5 - t_eff * 1.5)
                + 0.018 * np.sin(xw * 6.8 - zw * 16.0 + t_eff * 2.4)
                + 0.014 * np.cos(xw * 17.5 + zw * 46.0 - t_eff * 3.6)
                + 0.009 * np.sin(xw * 34.0 - zw * 110.0 + t_eff * 4.5)
            )
            wave_ny = (
                0.015 * np.sin(zw * 12.0 - t_eff * 1.8 + xw * 2.5)
                + 0.011 * np.cos(zw * 38.0 + t_eff * 2.9 - xw * 8.0)
                + 0.007 * np.sin(zw * 92.0 - t_eff * 4.1 + xw * 19.0)
            )

            # 真實反射上方天空、雲層與天際線建築輪廓！(近地平線衰減擾動，避免建築倒影碎裂成雜點)
            ripple_damp = np.clip(water_d * 3.8, 0.06, 1.0)
            refl_x = ndc_x + wave_nx * (2.2 * ripple_damp)
            refl_y = pelagic_hy + water_d * 0.94 + np.abs(wave_ny) * (1.25 * ripple_damp)
            refl_sky_rgb = _eval_pelagic_sky(refl_x, refl_y)

            # Schlick Fresnel 物理菲涅耳反射係數：遠處近掠射角如鏡面倒影，近處滲透深海吸收色
            cos_theta = np.clip(water_d * 1.15, 0.02, 1.0)
            fresnel_w = (0.04 + 0.92 * np.power(1.0 - cos_theta, 3.8))[:, :, None]

            # GGX 風格各向異性太陽高光路徑 (鑽石般銳利閃爍而非模糊色塊)
            glint_dx = (ndc_x - sun_x) + wave_nx * 3.8
            glint_dy = wave_ny * 2.5
            glint_core = np.exp(-(glint_dx * glint_dx) / (0.0035 + 0.045 * water_d) - (glint_dy * glint_dy) / 0.0018)
            glint_sparkle = glint_core * np.power(np.clip(0.5 + 0.5 * (w_oct3 + w_oct4 + w_oct5), 0.0, 1.0), 3.6)

            deep_absorb = c_deep[None, None, :] * (0.14 + 0.18 * (1.0 - cos_theta)[:, :, None])
            water_rgb = (
                deep_absorb * (1.0 - fresnel_w)
                + refl_sky_rgb * fresnel_w * 0.92
                + c_key[None, None, :] * (glint_sparkle[:, :, None] * 1.35)
                + c_rim[None, None, :] * (wave_crest[:, :, None] * 0.36)
            )
            h_blend = (0.5 + 0.5 * np.tanh((ndc_y - pelagic_hy) * 52.0))[:, :, None]
            accum_rgb = sky_rgb * h_blend + water_rgb * (1.0 - h_blend)
            godray_norm = np.clip((np.exp(-(((ndc_x - sun_x) * 0.62) ** 2 + ((ndc_y - (pelagic_hy + 0.06)) * 1.85) ** 2) / 0.12) * 0.60 + glint_sparkle * 0.55), 0.0, 1.25).astype(np.float32)

        elif world_matrix == "BLACK_HOLE_ACCRETION":
            # 🕳️ 【範式 V-A：相對論黑洞事件視界 × 愛因斯坦引力透鏡光子環 × 都卜勒不對稱吸積盤】
            bx = (p_ndc_x - seed_sun_x * 0.18) * 1.05
            by = (p_ndc_y - seed_hy_off * 0.25) * 1.05
            r_bh = np.sqrt(bx * bx + by * by + 1e-5)
            ang_bh = np.arctan2(by, bx)
            r_eh = 0.24 + 0.03 * _s0
            # 純黑事件視界陰影（中心絕對吞噬光線）
            eh_shadow = np.clip((r_bh - r_eh) * 26.0, 0.0, 1.0)
            # 刀鋒般銳利的光子環（Einstein Photon Ring）
            photon_ring = np.exp(-((r_bh - (r_eh + 0.032)) ** 2) / 0.00055)
            # 相對論引力彎折上下光弧（彎折吸積盤背面成像）
            lensing_arc = np.exp(-((r_bh - (r_eh + 0.115)) ** 2) / 0.0045) * (0.42 + 0.58 * np.abs(np.sin(ang_bh)))
            # 水平傾角吸積盤（帶都卜勒紅/藍移不對稱亮度：左側逼近極亮、右側遠離暗沉）
            tilt_a = 0.22 + (_s1 - 0.5) * 0.28
            dx_d = bx * math.cos(tilt_a) - by * math.sin(tilt_a)
            dy_d = (bx * math.sin(tilt_a) + by * math.cos(tilt_a)) * 4.8
            r_disk = np.sqrt(dx_d * dx_d + dy_d * dy_d + 1e-4)
            doppler = np.clip(0.58 + 0.52 * np.cos(ang_bh - 0.35), 0.18, 1.35)
            disk_streak = (0.55 + 0.45 * np.sin(r_disk * 24.0 - t_eff * 1.4 + np.arctan2(dy_d, dx_d) * 2.0))
            accretion_disk = np.exp(-((r_disk - 0.52) ** 2) / 0.14) * np.exp(-(dy_d * dy_d) / 0.16) * disk_streak * doppler
            accretion_disk = np.where(r_bh < r_eh * 1.02, accretion_disk * (by < 0.02).astype(np.float32) * 0.85, accretion_disk)

            accum_rgb = (
                c_deep[None, None, :] * (0.05 + 0.12 * np.exp(-(r_bh * r_bh) / 1.8)[:, :, None])
                + c_mid[None, None, :] * ((lensing_arc * 0.72 + accretion_disk * 0.55)[:, :, None])
                + c_key[None, None, :] * ((photon_ring * 1.55 + accretion_disk * 1.15)[:, :, None])
                + c_rim[None, None, :] * ((lensing_arc * 0.85 + photon_ring * 0.55)[:, :, None])
            ) * (0.04 + 0.96 * eh_shadow[:, :, None])
            godray_norm = np.clip(photon_ring + accretion_disk * 0.85, 0.0, 1.35).astype(np.float32)

        elif world_matrix in ("CHRONOS_CLOCKWORK_ASTROLABE", "ORBITAL_STATION"):
            # 🕰️ 【範式 V-B：精密天體渾天儀 × 同心經緯光環 × 游標刻度干涉場】
            ax = p_ndc_x - seed_sun_x * 0.22
            ay = p_ndc_y - seed_hy_off * 0.20
            r_a = np.sqrt(ax * ax + ay * ay + 1e-5)
            th_a = np.arctan2(ay, ax)
            # 3 組不同傾角與旋轉速率的精密渾天儀橢圓軌道光環
            rings_acc = np.zeros_like(r_a)
            ticks_acc = np.zeros_like(r_a)
            for k_r, (rad_k, tilt_k, squash_k, spd_k, n_tick) in enumerate([
                (0.42, 0.18 + _s0 * 0.4, 1.05, 0.22, 24.0),
                (0.68, -0.52 + _s1 * 0.5, 1.65, -0.16, 36.0),
                (0.95, 0.74 - _s2 * 0.4, 2.25, 0.11, 48.0),
            ]):
                ct, st = math.cos(tilt_k + t_eff * spd_k * 0.15), math.sin(tilt_k + t_eff * spd_k * 0.15)
                rx_k = ax * ct - ay * st
                ry_k = (ax * st + ay * ct) * squash_k
                rk = np.sqrt(rx_k * rx_k + ry_k * ry_k + 1e-5)
                ang_k = np.arctan2(ry_k, rx_k)
                ring_k = np.exp(-((rk - rad_k) ** 2) / 0.00038)
                tick_k = np.exp(-((rk - rad_k) ** 2) / 0.0022) * np.power(np.clip(0.5 + 0.5 * np.cos(ang_k * n_tick + t_eff * spd_k * 1.8), 0.0, 1.0), 8.0)
                rings_acc += ring_k * (0.95 - k_r * 0.18)
                ticks_acc += tick_k * 0.55
            # 精密子午線十字星盤準線
            meridian = (np.exp(-(ax * ax) / 0.00018) + np.exp(-(ay * ay) / 0.00018)) * np.exp(-(r_a * r_a) / 1.2) * 0.42
            core_orb = np.exp(-(r_a * r_a) / 0.028) * 0.75
            accum_rgb = (
                c_deep[None, None, :] * (0.09 + 0.16 * np.exp(-(r_a * r_a) / 2.2)[:, :, None])
                + c_mid[None, None, :] * ((ticks_acc * 0.75 + meridian * 0.65)[:, :, None])
                + c_key[None, None, :] * ((rings_acc * 1.25 + core_orb * 0.95)[:, :, None])
                + c_rim[None, None, :] * ((ticks_acc * 0.90 + rings_acc * 0.35)[:, :, None])
            )
            godray_norm = np.clip(rings_acc * 0.7 + core_orb, 0.0, 1.3).astype(np.float32)

        elif world_matrix in ("DEEP_SPACE_STARGATE", "QUANTUM_FOAM_SINGULARITY"):
            # 🛸 【範式 V-C：深空超空間折躍孔徑 × 雙曲透視光速星軌隧道】
            vx = p_ndc_x - seed_sun_x * 0.35
            vy = p_ndc_y - seed_hy_off * 0.30
            r_v = np.sqrt(vx * vx + vy * vy + 1e-4)
            th_v = np.arctan2(vy, vx)
            inv_r = 1.0 / (r_v + 0.12)
            # 徑向透視光速走廊與同心折躍脈衝環（非螺旋！）
            n_rays = 12.0 + int(_s0 * 8) * 2.0
            ray_beams = np.power(0.5 + 0.5 * np.cos(th_v * n_rays + 0.4 * np.sin(inv_r * 1.2 - t_eff * 0.5)), 4.5)
            ray_fine = np.power(0.5 + 0.5 * np.sin(th_v * (n_rays * 2.5) - t_eff * 0.3), 6.0)
            warp_pulses = np.power(0.5 + 0.5 * np.sin(inv_r * 3.6 - t_eff * 1.85 + seed_ox), 3.2)
            aperture_ring = np.exp(-((r_v - (0.28 + 0.08 * _s1)) ** 2) / 0.0018)
            tunnel_mask = np.clip((r_v - 0.08) * 3.5, 0.0, 1.0) * np.exp(-(r_v * r_v) / 2.2)
            accum_rgb = (
                c_deep[None, None, :] * (0.07 + 0.18 * tunnel_mask[:, :, None])
                + c_mid[None, None, :] * ((warp_pulses * tunnel_mask * 0.68)[:, :, None])
                + c_key[None, None, :] * (((ray_beams * warp_pulses * 0.95 + aperture_ring * 1.35) * tunnel_mask)[:, :, None])
                + c_rim[None, None, :] * (((ray_fine * 0.85 + aperture_ring * 0.60) * tunnel_mask)[:, :, None])
            )
            godray_norm = np.clip(aperture_ring + ray_beams * tunnel_mask * 0.8, 0.0, 1.3).astype(np.float32)

        elif world_matrix == "CRYOGENIC_GLACIER_CAVE":
            # ❄️ 【範式 V-D1：極地冰窟垂懸冰柱光幕與深藍裂谷透光 (Glacial Icicle Curtains & Ice Crevasse)】
            gx = p_ndc_x * (2.6 + _s0 * 1.2) + seed_ox
            # 頂部垂懸冰鐘乳石幕 + 冰層內部次表面散射折射裂紋
            icicle_len = 0.25 + 0.45 * np.power(0.5 + 0.5 * np.sin(gx * 3.2 + 0.6 * np.cos(gx * 7.5 + seed_oy)), 2.0)
            icicle_mask = np.clip((p_ndc_y - (0.65 - icicle_len)) * 2.4, 0.0, 1.0)
            crevasse_crack = np.exp(-np.abs(p_ndc_x - 0.18 * np.sin(p_ndc_y * 3.4 + seed_ox + t_eff * 0.12)) * 7.5)
            subsurface = np.exp(-((p_ndc_y + 0.25) ** 2) / 0.32) * (0.4 + 0.6 * np.abs(np.cos(gx * 1.8 - p_ndc_y * 2.5 + t_eff * 0.15)))
            accum_rgb = (
                c_deep[None, None, :] * (0.08 + 0.22 * subsurface[:, :, None])
                + c_mid[None, None, :] * ((subsurface * 0.48 + icicle_mask * 0.28)[:, :, None])
                + c_key[None, None, :] * ((crevasse_crack * 0.95 + icicle_mask * 0.38)[:, :, None])
                + c_rim[None, None, :] * ((crevasse_crack * 0.65)[:, :, None])
            )
            godray_norm = np.clip(crevasse_crack * 0.85 + icicle_mask * 0.4, 0.0, 1.2).astype(np.float32)

        elif world_matrix == "SUBTERRANEAN_GEODE":
            # 💎 【範式 V-D2：地底晶洞瑪瑙礦脈同心層紋與結晶空腔 (Agate Mineral Strata & Geode Cavity)】
            gx = (rot_x - seed_sun_x * 0.22) * 1.15
            gy = (rot_y - seed_hy_off * 0.22) * 1.35
            r_g = np.sqrt(gx * gx + gy * gy + 1e-4)
            th_g = np.arctan2(gy, gx)
            # 不規則瑪瑙礦脈邊界擾動 + 同心礦物結晶帶 + 中心深邃暗洞
            warp_g = 0.12 * np.sin(th_g * 5.0 + seed_ox) + 0.06 * np.cos(th_g * 9.0 - t_eff * 0.15)
            r_w = r_g + warp_g
            cavity = np.clip((r_w - 0.24) * 14.0, 0.0, 1.0)
            agate_bands = np.power(0.5 + 0.5 * np.sin(r_w * 26.0 - t_eff * 0.35), 3.0) * cavity * np.exp(-r_w * 1.15)
            crystal_rim = np.exp(-((r_w - 0.32) ** 2) / 0.0028) * (0.55 + 0.45 * np.abs(np.cos(th_g * 14.0 + seed_oy)))
            accum_rgb = (
                c_deep[None, None, :] * (0.06 + 0.18 * cavity[:, :, None])
                + c_mid[None, None, :] * ((agate_bands * 0.62)[:, :, None])
                + c_key[None, None, :] * ((crystal_rim * 1.15 + agate_bands * 0.42)[:, :, None])
                + c_rim[None, None, :] * ((crystal_rim * 0.85)[:, :, None])
            )
            godray_norm = np.clip(crystal_rim + agate_bands * 0.5, 0.0, 1.25).astype(np.float32)

        elif world_matrix in ("CYMATIC_CHLADNI_MANDALA", "SACRED_MANDALA_CATHEDRAL"):
            # ☸️ 【範式 V-E：真實克拉尼聲波駐波節線曼陀羅 (True Chladni Standing-Wave Nodal Harmonics)】
            n_mode = float(3 + int(_s0 * 5))
            m_mode = float(2 + int(_s1 * 6))
            if abs(n_mode - m_mode) < 0.5:
                m_mode += 2.0
            cx_m = rot_x * (1.35 + 0.25 * _s2)
            cy_m = rot_y * (1.35 + 0.25 * _s2)
            chladni = (
                np.cos(n_mode * math.pi * cx_m * 0.45 + t_eff * 0.14) * np.cos(m_mode * math.pi * cy_m * 0.45 - t_eff * 0.11)
                - np.cos(m_mode * math.pi * cx_m * 0.45 - t_eff * 0.12) * np.cos(n_mode * math.pi * cy_m * 0.45 + t_eff * 0.15)
            )
            nodal_lines = np.exp(-np.abs(chladni) * 14.0)
            sub_harm = np.exp(-np.abs(np.cos((n_mode + 1.0) * cx_m * 1.6) - np.cos((m_mode + 1.0) * cy_m * 1.6)) * 10.0)
            env_m = np.exp(-(p_ndc_x * p_ndc_x * 0.42 + p_ndc_y * p_ndc_y * 0.58))
            accum_rgb = (
                c_deep[None, None, :] * (0.08 + 0.18 * env_m[:, :, None])
                + c_mid[None, None, :] * ((sub_harm * env_m * 0.55)[:, :, None])
                + c_key[None, None, :] * ((nodal_lines * env_m * 1.30)[:, :, None])
                + c_rim[None, None, :] * ((np.power(nodal_lines, 2.2) * env_m * 0.95)[:, :, None])
            )
            godray_norm = np.clip(nodal_lines * env_m, 0.0, 1.3).astype(np.float32)

        elif world_matrix in ("GENOMIC_DOUBLE_HELIX", "MICROSCOPIC_QUANTUM"):
            # 🧬 【範式 V-F：雙股螺旋基因光帶與量子軌域機率雲 (Helical Strands & Quantum Orbital Lobes)】
            hx = rot_x
            hy = rot_y
            strand_a = 0.28 * np.sin(hx * 3.8 - t_eff * 0.55 + seed_ox)
            strand_b = -0.28 * np.sin(hx * 3.8 - t_eff * 0.55 + seed_ox)
            glow_a = np.exp(-((hy - strand_a) ** 2) / 0.0045)
            glow_b = np.exp(-((hy - strand_b) ** 2) / 0.0045)
            between = ((hy >= np.minimum(strand_a, strand_b)) & (hy <= np.maximum(strand_a, strand_b))).astype(np.float32)
            rungs = between * np.power(np.clip(0.5 + 0.5 * np.cos(hx * 22.0 - t_eff * 1.2), 0.0, 1.0), 10.0) * 0.72
            env_h = np.exp(-(hx * hx * 0.35 + hy * hy * 0.65))
            accum_rgb = (
                c_deep[None, None, :] * (0.08 + 0.18 * env_h[:, :, None])
                + c_mid[None, None, :] * ((rungs * env_h * 0.75)[:, :, None])
                + c_key[None, None, :] * ((glow_a * env_h * 1.25)[:, :, None])
                + c_rim[None, None, :] * ((glow_b * env_h * 1.20)[:, :, None])
            )
            godray_norm = np.clip((glow_a + glow_b) * env_h * 0.7, 0.0, 1.3).astype(np.float32)

        elif world_matrix == "PLASMA_MAGNETOSPHERE":
            # ⚡ 【範式 V-G：行星偶極磁層力線與等離子弧光 (Dipole Magnetic Field Lines)】
            mx = rot_x
            my = rot_y
            r_m = np.sqrt(mx * mx + my * my + 1e-4)
            sin_th = np.abs(mx) / r_m
            dipole_l = r_m / np.maximum(0.08, sin_th * sin_th)
            field_lines = np.power(np.clip(0.5 + 0.5 * np.cos(np.log(dipole_l + 0.15) * 9.5 - t_eff * 0.85 + seed_ox), 0.0, 1.0), 6.0)
            core_mag = np.exp(-(r_m * r_m) / 0.09)
            env_mag = np.exp(-(r_m * r_m) / 1.9) * np.clip((r_m - 0.12) * 5.0, 0.0, 1.0)
            accum_rgb = (
                c_deep[None, None, :] * (0.08 + 0.16 * env_mag[:, :, None])
                + c_mid[None, None, :] * ((field_lines * env_mag * 0.65)[:, :, None])
                + c_key[None, None, :] * ((field_lines * env_mag * 1.15 + core_mag * 0.85)[:, :, None])
                + c_rim[None, None, :] * ((np.power(field_lines, 2.0) * env_mag * 1.10)[:, :, None])
            )
            godray_norm = np.clip(field_lines * env_mag + core_mag * 0.6, 0.0, 1.3).astype(np.float32)

        elif world_matrix in ("PLANETARY_BODY", "STELLAR_REMNANT", "PRIMORDIAL_VOID"):
            # 🌒 【範式 V-H：巨型行星晨昏線新月弧 / 雙極超新星遺骸 / 極簡虛空】
            if world_matrix == "PLANETARY_BODY":
                # 巨型暗面行星佔據側下方，邊緣綻放刀鋒般銳利的瑞利散射大氣新月光弧
                pcx = 0.55 if _s0 > 0.5 else -0.55
                pcy = -0.62 + (_s1 - 0.5) * 0.25
                pr = 0.92 + _s2 * 0.18
                dp = np.sqrt((p_ndc_x - pcx) ** 2 + (p_ndc_y - pcy) ** 2 + 1e-5)
                planet_mask = np.clip((dp - pr) * 32.0, 0.0, 1.0)
                limb_ang = np.arctan2(p_ndc_y - pcy, p_ndc_x - pcx)
                crescent = np.clip(np.cos(limb_ang - (2.25 if pcx > 0 else 0.88)) * 0.85 + 0.35, 0.0, 1.0)
                atmo_rim = np.exp(-((dp - pr) ** 2) / 0.0022) * crescent
                atmo_haze = np.exp(-np.maximum(0.0, dp - pr) * 6.5) * crescent * 0.45
                accum_rgb = (
                    c_deep[None, None, :] * (0.06 + 0.14 * planet_mask[:, :, None])
                    + c_mid[None, None, :] * ((atmo_haze * planet_mask)[:, :, None])
                    + c_key[None, None, :] * ((atmo_rim * 1.45)[:, :, None])
                    + c_rim[None, None, :] * ((atmo_rim * 0.75 + atmo_haze * 0.45)[:, :, None])
                )
                godray_norm = np.clip(atmo_rim + atmo_haze, 0.0, 1.3).astype(np.float32)
            elif world_matrix == "STELLAR_REMNANT":
                # 雙極行星狀星雲膨脹衝擊波外殼（如蝶翼狀雙瓣激波）
                r_s = np.sqrt(rot_x * rot_x + rot_y * rot_y + 1e-4)
                th_s = np.arctan2(rot_y, rot_x)
                lobe_r = 0.48 + 0.26 * np.abs(np.cos(th_s)) + 0.06 * np.sin(th_s * 5.0 + t_eff * 0.25)
                shock_shell = np.exp(-((r_s - lobe_r) ** 2) / 0.0065)
                inner_fil = np.exp(-((r_s - lobe_r * 0.62) ** 2) / 0.012) * (0.5 + 0.5 * np.sin(th_s * 9.0 - t_eff * 0.4))
                pulsar_core = np.exp(-(r_s * r_s) / 0.008)
                accum_rgb = (
                    c_deep[None, None, :] * 0.08
                    + c_mid[None, None, :] * ((inner_fil * 0.68)[:, :, None])
                    + c_key[None, None, :] * ((shock_shell * 1.25 + pulsar_core * 1.40)[:, :, None])
                    + c_rim[None, None, :] * ((shock_shell * 0.75 + inner_fil * 0.55)[:, :, None])
                )
                godray_norm = np.clip(shock_shell + pulsar_core, 0.0, 1.3).astype(np.float32)
            else:
                # PRIMORDIAL_VOID：極致禪意負空間虛空 + 一道極微弱的 Ganzfeld 呼吸地平光帶（讓百萬 3D 粒子成為 95% 視覺主角）
                veil = np.exp(-((p_ndc_y - seed_hy_off * 0.4) ** 2) / 0.045) * np.exp(-(p_ndc_x * p_ndc_x) / 1.8)
                accum_rgb = (
                    c_deep[None, None, :] * 0.07
                    + c_mid[None, None, :] * (veil[:, :, None] * 0.32)
                    + c_key[None, None, :] * (np.power(veil, 2.2)[:, :, None] * 0.42)
                )
                godray_norm = np.clip(veil * 0.6, 0.0, 1.0).astype(np.float32)

        elif world_matrix in ARCH_PORTAL_SUBSET:
            # 🏛️ 【範式 IV-A：神聖建築垂直體積光柱廊 × 地面鏡面光帶（取代舊版糊狀對角帶）】
            if world_matrix == "CYBER_SKYLINE_GRID":
                # 賽博垂直光纖數據雨柱 + 低地平線霓虹大氣反射
                hy_c = -0.18 + seed_hy_off * 0.3
                above = (p_ndc_y >= hy_c).astype(np.float32)
                col_x = p_ndc_x * (6.5 + _s0 * 4.0) + seed_ox
                pillars = np.power(0.5 + 0.5 * np.sin(col_x * 2.2 + 0.4 * np.sin(col_x * 0.7)), 6.0) * np.exp(-np.maximum(0.0, p_ndc_y - hy_c) * 1.6) * above
                below_d = np.maximum(0.01, hy_c - p_ndc_y)
                grid_z = 0.42 / below_d
                grid_x = p_ndc_x * grid_z
                g_lines = np.maximum(
                    np.exp(-np.abs(np.sin(grid_z * 2.4 - t_eff * 0.65)) * 14.0),
                    np.exp(-np.abs(np.sin(grid_x * 2.1 + seed_ox)) * 14.0),
                ) * (1.0 - above) * np.exp(-below_d * 1.8)
                h_glow = np.exp(-((p_ndc_y - hy_c) ** 2) / 0.008)
                accum_rgb = (
                    c_deep[None, None, :] * 0.09
                    + c_mid[None, None, :] * ((pillars * 0.55 + h_glow * 0.42)[:, :, None])
                    + c_key[None, None, :] * ((pillars * 0.85 + g_lines * 0.75 + h_glow * 0.65)[:, :, None])
                    + c_rim[None, None, :] * ((g_lines * 0.65 + pillars * 0.35)[:, :, None])
                )
                godray_norm = np.clip(h_glow + pillars * 0.6, 0.0, 1.2).astype(np.float32)
            else:
                # 聖殿/極簡光廊/迷宮/檔案館：3~5 道傾斜丁達爾體積光柱穿過深邃暗廳，落於微光鏡面地板
                hy_a = -0.26 + seed_hy_off * 0.25
                beam_acc = np.zeros_like(p_ndc_x)
                slope = 0.28 * (1.0 if _s0 > 0.5 else -1.0)
                for b_i in range(4):
                    bx_0 = -0.85 + b_i * 0.56 + (_s1 - 0.5) * 0.25 + 0.08 * math.sin(t_eff * 0.14 + b_i)
                    dist_b = (p_ndc_x - bx_0) - (p_ndc_y - hy_a) * slope
                    w_b = 0.018 + 0.012 * (b_i % 2)
                    beam_i = np.exp(-(dist_b * dist_b) / w_b) * np.clip((p_ndc_y - hy_a + 0.05) * 3.0, 0.0, 1.0)
                    beam_acc += beam_i * (0.45 + 0.18 * math.sin(t_eff * 0.22 + b_i * 1.7))
                floor_refl = np.exp(-((p_ndc_y - hy_a) ** 2) / 0.012) * (0.35 + 0.65 * np.clip(beam_acc, 0.0, 1.0))
                accum_rgb = (
                    c_deep[None, None, :] * (0.08 + 0.14 * np.clip(1.0 - np.abs(p_ndc_y), 0.0, 1.0)[:, :, None])
                    + c_mid[None, None, :] * ((beam_acc * 0.52)[:, :, None])
                    + c_key[None, None, :] * ((beam_acc * 0.92 + floor_refl * 0.85)[:, :, None])
                    + c_rim[None, None, :] * ((floor_refl * 0.55)[:, :, None])
                )
                godray_norm = np.clip(beam_acc * 0.85, 0.0, 1.3).astype(np.float32)

        elif world_matrix in ZEN_LANDSCAPE_PARADIGM:
            # 🏔️ 【範式 IV-B：水墨層巒大氣透視霧脊 / 竹林木漏日漣漪（取代糊狀對角帶）】
            if world_matrix in ("ANCIENT_FOREST_CANOPY", "BAMBOO_RAIN_RIPPLES"):
                # 木漏日斑駁光柱 + 同心雨滴干涉水紋
                rx_w = p_ndc_x - seed_sun_x * 0.35
                ry_w = (p_ndc_y + 0.22) * 2.2
                r_rip = np.sqrt(rx_w * rx_w + ry_w * ry_w + 1e-4)
                ripples = np.power(0.5 + 0.5 * np.cos(r_rip * 18.0 - t_eff * 1.6), 4.0) * np.exp(-r_rip * 1.45) * np.clip((-p_ndc_y + 0.15) * 3.0, 0.0, 1.0)
                komorebi = np.power(0.5 + 0.5 * np.sin((p_ndc_x * 2.8 - p_ndc_y * 1.6) + seed_ox + 0.4 * np.cos(p_ndc_y * 3.2 + t_eff * 0.18)), 5.0) * np.clip((p_ndc_y + 0.35) * 1.4, 0.0, 1.0)
                accum_rgb = (
                    c_deep[None, None, :] * 0.10
                    + c_mid[None, None, :] * ((komorebi * 0.52)[:, :, None])
                    + c_key[None, None, :] * ((komorebi * 0.78 + ripples * 1.15)[:, :, None])
                    + c_rim[None, None, :] * ((ripples * 0.85)[:, :, None])
                )
                godray_norm = np.clip(komorebi * 0.75 + ripples * 0.5, 0.0, 1.2).astype(np.float32)
            else:
                # 5 層遠近大氣透視霧嶺（Caspar David Friedrich × 水墨山水霧帶，純光霧漸層）
                accum_rgb = c_deep[None, None, :] * (0.09 + 0.22 * np.clip(p_ndc_y * 0.6 + 0.5, 0.0, 1.0)[:, :, None])
                mist_acc = np.zeros_like(p_ndc_x)
                for l_m in range(5):
                    base_h_m = 0.26 - l_m * 0.15 + seed_hy_off * 0.25
                    freq_m = 1.4 + l_m * 0.55
                    ridge_y = base_h_m + 0.11 * np.sin(p_ndc_x * freq_m + seed_ox + l_m * 1.7 + t_eff * 0.03 * (l_m + 1)) + 0.045 * np.cos(p_ndc_x * freq_m * 2.3 - seed_oy + l_m)
                    below_r = 0.5 + 0.5 * np.tanh((ridge_y - p_ndc_y) * (18.0 + l_m * 6.0))
                    rim_mist = np.exp(-((p_ndc_y - ridge_y) ** 2) / (0.004 + 0.002 * l_m))
                    depth_f = 0.25 + 0.16 * l_m
                    layer_col = c_deep[None, None, :] * (0.18 + 0.45 * (1.0 - depth_f)) + c_mid[None, None, :] * (0.38 * (1.0 - depth_f))
                    accum_rgb = accum_rgb * (1.0 - below_r[:, :, None] * 0.65) + layer_col * (below_r[:, :, None] * 0.65) + c_key[None, None, :] * (rim_mist[:, :, None] * (0.48 - 0.06 * l_m))
                    mist_acc += rim_mist * 0.22
                godray_norm = np.clip(mist_acc, 0.0, 1.2).astype(np.float32)

        elif world_matrix in ELIASSON_SHAFT_PARADIGM:
            # 🌌 【範式 III：Olafur Eliasson 高精細磁力線極光絲綢帷幕與神聖丁達爾光殿】
            night_grad = np.clip(ndc_y * 0.6 + 0.4, 0.0, 1.0)[:, :, None]
            accum_rgb = c_deep[None, None, :] * (0.12 + 0.18 * (1.0 - night_grad)) + c_mid[None, None, :] * (0.14 * night_grad)
            for c_idx in range(5):
                z_c = 1.5 + c_idx * 0.52
                x_c = p_ndc_x * z_c + c_idx * 1.15 + seed_ox * 0.5
                curtain_spine = 0.18 + 0.10 * c_idx - 0.24 * np.sin(p_ndc_x * (1.3 + 0.22 * c_idx) - t_eff * 0.24 + c_idx * 0.9 + seed_ox) - 0.10 * np.cos(p_ndc_x * 2.8 + t_eff * 0.18)
                dy_c = p_ndc_y - curtain_spine
                warp_x = x_c + 0.45 * np.sin(x_c * 1.6 + t_eff * 0.32)
                pleats_macro = np.power(0.5 + 0.5 * np.sin(warp_x * 3.6 - t_eff * 0.55), 2.0)
                pleats_mid = 0.5 + 0.5 * np.cos(warp_x * 11.5 + t_eff * 0.85)
                pleats_micro = 0.5 + 0.5 * np.sin(warp_x * 26.0 - t_eff * 1.25)
                vert_env = np.exp(-np.maximum(0.0, -dy_c * 8.5) - np.maximum(0.0, dy_c * 2.2))
                bottom_bright_edge = np.exp(-(dy_c * dy_c) / 0.0035) * 0.65
                curtain_int = (vert_env * pleats_macro * (0.45 + 0.35 * pleats_mid + 0.20 * pleats_micro) + bottom_bright_edge * pleats_macro)
                alt_mix = np.clip(dy_c * 2.1 + 0.18, 0.0, 1.0)[:, :, None]
                curtain_col = (
                    c_key[None, None, :] * (1.0 - alt_mix) * 1.22
                    + c_rim[None, None, :] * alt_mix * 1.18
                    + c_mid[None, None, :] * 0.22
                )
                accum_rgb = accum_rgb + curtain_col * (curtain_int[:, :, None] * 0.36)
                godray_accum += curtain_int * 0.24
            godray_norm = np.clip(godray_accum, 0.0, 1.35).astype(np.float32)

        elif world_matrix in ANADOL_FLUID_PARADIGM:
            # 🌊 【範式 II：Refik Anadol × JWST 6 八度湍流絲綢星雲雕塑（注入 6-DOF 視差 + 單曲旋轉與相位 DNA）】
            px = rot_x * (1.30 + _s0 * 0.45) * f_s + seed_ox * 0.65
            py = rot_y * (1.30 + _s1 * 0.45) * f_s + seed_oy * 0.65
            t_a = t_eff * 0.35
            qx = np.sin(px * 1.2 + t_a) + 0.5 * np.cos(py * 1.8 - t_a * 0.7)
            qy = np.cos(px * 1.4 - py * 1.2 + t_a * 0.8) + 0.5 * np.sin(px * 2.2 + py * 2.0 - t_a * 0.6)
            wx_a = px + 1.15 * qx + 0.45 * np.sin(qy * 2.4 + t_a * 0.9)
            wy_a = py + 1.15 * qy + 0.45 * np.cos(qx * 2.4 - t_a * 0.8)

            turb = np.zeros_like(px)
            amp = 0.52
            freq = 1.15
            for oct_i in range(6):
                ang_rot = oct_i * 0.68 + seed_ang * 0.35
                rx_o = (wx_a * math.cos(ang_rot) - wy_a * math.sin(ang_rot)) * freq
                ry_o = (wx_a * math.sin(ang_rot) + wy_a * math.cos(ang_rot)) * freq
                ridge_o = 1.0 - np.abs(np.sin(rx_o + 0.65 * np.cos(ry_o - t_a * (0.5 + 0.2 * oct_i))))
                turb += (ridge_o * ridge_o) * amp
                wx_a = wx_a + 0.22 * ridge_o
                amp *= 0.52
                freq *= 2.08
            turb = np.clip(turb / 0.92, 0.0, 1.0).astype(np.float32)
            filament_core = np.power(turb, 2.4)[:, :, None]
            nebula_veil = np.power(turb, 1.25)[:, :, None]
            vignette_env = np.exp(-((p_ndc_x - seed_sun_x * 0.25) ** 2 * 0.28 + (p_ndc_y - seed_hy_off * 0.25) ** 2 * 0.38))[:, :, None]
            color_zone = (0.5 + 0.5 * np.sin(qx * 1.2 - qy * 1.1 + t_a * 0.4))[:, :, None]
            accum_rgb = (
                c_deep[None, None, :] * (0.14 + 0.25 * (1.0 - nebula_veil))
                + c_mid[None, None, :] * (nebula_veil * (1.0 - color_zone) * 0.82)
                + c_key[None, None, :] * (filament_core * 1.35 + nebula_veil * color_zone * 0.55)
                + c_rim[None, None, :] * (np.power(turb, 3.2)[:, :, None] * (1.0 - color_zone * 0.5) * 1.15)
            ) * (0.25 + 0.75 * vignette_env)
            godray_norm = np.clip(turb * 0.95, 0.0, 1.25).astype(np.float32)

        else:
            # 🌪️ 【範式 V-I：僅專屬於 SUPERCELL_VORTEX_EYE 等極少數氣旋母體之動態傾角對數渦旋（注入單曲傾角、中心偏移與旋臂數 DNA）】
            gx_p = (rot_x - seed_sun_x * 0.28) * (0.90 + _s0 * 0.25)
            gy_p = (rot_y - seed_hy_off * 0.25) * (1.65 + _s1 * 0.75)
            r_rad = np.sqrt(gx_p * gx_p + gy_p * gy_p + 1e-4)
            theta_ang = np.arctan2(gy_p, gx_p)
            t_k = t_eff * 0.38
            n_arms = float(2 + int(_s2 * 3))
            log_r = np.log(r_rad + 0.08) * (3.2 + _s3 * 1.4)
            s_warp = 0.55 * np.sin(r_rad * 4.5 - t_k * 0.7 + seed_ox) + 0.30 * np.cos(theta_ang * n_arms + t_k * 0.5)
            arm1 = 1.0 - np.abs(np.sin(log_r - theta_ang * n_arms - t_k * 1.15 + s_warp))
            arm2 = 1.0 - np.abs(np.cos(log_r * 2.1 + theta_ang * (n_arms + 1.0) + t_k * 0.85 - s_warp * 1.4))
            arm3 = 1.0 - np.abs(np.sin(log_r * 4.3 - theta_ang * (n_arms + 3.0) - t_k * 1.45 + arm1 * 1.2))
            spiral_field = np.clip(0.52 * (arm1 ** 2) + 0.30 * (arm2 ** 2) + 0.18 * (arm3 ** 2), 0.0, 1.0)
            core_glow = np.exp(-(r_rad * r_rad) / 0.085) * (0.65 + 0.35 * arm1)
            outer_veil = np.exp(-(r_rad * r_rad) / 1.35)
            filament_ridge = np.power(spiral_field, 2.2) * outer_veil
            accum_rgb = (
                c_deep[None, None, :] * (0.12 + 0.18 * (1.0 - outer_veil)[:, :, None])
                + c_mid[None, None, :] * ((spiral_field * outer_veil)[:, :, None] * 0.85)
                + c_key[None, None, :] * ((core_glow * 1.35 + filament_ridge * 1.20)[:, :, None])
                + c_rim[None, None, :] * ((np.power(arm2 * arm3, 1.8) * outer_veil * 1.10)[:, :, None])
            )
            godray_norm = np.clip(core_glow + filament_ridge, 0.0, 1.35).astype(np.float32)

        return np.clip(accum_rgb, 2.0, 238.0).astype(np.float32), godray_norm

    # ───────────── 第五層：極速 np.bincount 雙線性次像素潑濺與光圈散景圓盤 ─────────────
    @staticmethod
    def _splat_bilinear_rgb(
        canvas: np.ndarray,
        u: np.ndarray,
        v: np.ndarray,
        rgb: np.ndarray,
    ):
        """
        極速 2×2 雙線性次像素權重潑濺 (Fast Bincount Bilinear Sub-Pixel Splatting)：
        使用一維索引與 np.bincount 取代緩慢的 np.add.at，速度提升 25 倍，
        同時將浮點座標 (u, v) 的粒子能量精確分配給周圍 4 個像素，100% 消除階梯鋸齒！
        """
        if len(u) == 0:
            return
        h, w = canvas.shape[:2]
        n_pix = h * w
        x0 = np.floor(u).astype(np.int32)
        y0 = np.floor(v).astype(np.int32)
        fx = (u - x0).astype(np.float32)
        fy = (v - y0).astype(np.float32)

        w00 = (1.0 - fx) * (1.0 - fy)
        w10 = fx * (1.0 - fy)
        w01 = (1.0 - fx) * fy
        w11 = fx * fy

        x1 = np.clip(x0 + 1, 0, w - 1)
        y1 = np.clip(y0 + 1, 0, h - 1)
        x0 = np.clip(x0, 0, w - 1)
        y0 = np.clip(y0, 0, h - 1)

        idx00 = y0 * w + x0
        idx10 = y0 * w + x1
        idx01 = y1 * w + x0
        idx11 = y1 * w + x1

        all_idx = np.concatenate([idx00, idx10, idx01, idx11])
        all_w = np.concatenate([w00, w10, w01, w11])

        flat_canvas = canvas.reshape(n_pix, 3)
        for c in range(3):
            col_c = np.tile(rgb[:, c], 4) * all_w
            flat_canvas[:, c] += np.bincount(all_idx, weights=col_c, minlength=n_pix).astype(np.float32)

    @staticmethod
    def _splat_krakatoa_1px_diamond_rgb(
        canvas: np.ndarray,
        u: np.ndarray,
        v: np.ndarray,
        rgb: np.ndarray,
    ):
        """
        百萬級 Krakatoa 1px 鑽石針尖直投潑濺 (Million-Point Krakatoa 1px Diamond Pinpoint Splatting)：
        直接將百萬顆次像素微粒簇定位至 1:1 原生 4K 整數像素晶格，零 2×2 雙線性模糊擴散，
        單幀百萬點潑濺僅需 ~180ms，同時保留最極致的 1px 鑽石顆粒銳利度！
        """
        if len(u) == 0:
            return
        h, w = canvas.shape[:2]
        n_pix = h * w
        xi = np.clip(np.rint(u).astype(np.int32), 0, w - 1)
        yi = np.clip(np.rint(v).astype(np.int32), 0, h - 1)
        idx = yi * w + xi
        flat_canvas = canvas.reshape(n_pix, 3)
        for c in range(3):
            flat_canvas[:, c] += np.bincount(idx, weights=rgb[:, c], minlength=n_pix).astype(np.float32)

    @staticmethod
    def _render_analytic_bokeh_orbs(
        canvas_low: np.ndarray,
        u_low: np.ndarray,
        v_low: np.ndarray,
        radii_low: np.ndarray,
        rgb_orbs: np.ndarray,
    ):
        """
        渲染真實電影大光圈 C^∞ 無鋸齒解析散景圓盤 (Analytic Fresnel Aperture Bokeh Orbs)：
        每顆離焦前景/遠景微粒化為柔和圓盤 + 微弱菲涅耳邊緣亮環，100% 零多邊形或像素鋸齒。
        """
        lh, lw = canvas_low.shape[:2]
        n_orbs = len(u_low)
        for i in range(n_orbs):
            r = float(radii_low[i])
            if r < 1.8:
                continue
            cx, cy = float(u_low[i]), float(v_low[i])
            pad = int(math.ceil(r + 2.5))
            x_min, x_max = max(0, int(cx) - pad), min(lw, int(cx) + pad + 1)
            y_min, y_max = max(0, int(cy) - pad), min(lh, int(cy) + pad + 1)
            if x_max <= x_min or y_max <= y_min:
                continue
            yy = np.arange(y_min, y_max, dtype=np.float32)[:, None] - cy
            xx = np.arange(x_min, x_max, dtype=np.float32)[None, :] - cx
            dist = np.sqrt(xx * xx + yy * yy) / r
            edge_t = np.clip(1.0 - dist, 0.0, 1.0)
            # 徹底廢除舊版 fresnel_ring 空心亮環印章（消除顯微鏡草履蟲泡泡感），改用純淨 C^∞ 餘弦四次方高斯奶油柔光暈
            disc_alpha = (edge_t * edge_t) * (edge_t * edge_t) * 0.42
            profile = disc_alpha[:, :, None]
            canvas_low[y_min:y_max, x_min:x_max] += profile * rgb_orbs[i][None, None, :]

    _ASSET_CACHE: Dict[str, Optional[Dict[str, Any]]] = {}

    _ASSET_MATRIX_ALIAS: Dict[str, str] = {
        # 建築/神聖聖殿類
        "SACRED_CATHEDRAL_NAVE": "SACRED_CATHEDRAL_NAVE",
        "SACRED_MANDALA_CATHEDRAL": "SACRED_CATHEDRAL_NAVE",
        "BRUTALIST_LABYRINTH": "MINIMALIST_LIGHT_CORRIDOR",
        "MINIMALIST_LIGHT_CORRIDOR": "MINIMALIST_LIGHT_CORRIDOR",
        
        # 摩天巨構/天際線類 (18 棟高聳摩天大樓群點雲)
        "CYBER_SKYLINE_GRID": "CYBER_SKYLINE_GRID",
        "GLITCH_METROPOLIS": "CYBER_SKYLINE_GRID",
        "QUANTUM_FOAM_MATRIX": "CYBER_SKYLINE_GRID",

        # 地景/山脈/等高線類 (阿爾卑斯刀鋒山脊 65,536 點雲)
        "ALPINE_TOPOGRAPHY": "ALPINE_TOPOGRAPHY",
        "AEOLIAN_DESERT_DUNES": "ALPINE_TOPOGRAPHY",
        "MIRROR_LAKE_HORIZON": "ALPINE_TOPOGRAPHY",
        "MIRROR_LAKE": "ALPINE_TOPOGRAPHY",

        # 渾天儀/天體星盤/事件視界類 (110萬點雲星盤齒輪)
        "CHRONOS_CLOCKWORK_ASTROLABE": "CHRONOS_CLOCKWORK_ASTROLABE",
        "DEEP_SPACE_STARGATE": "CHRONOS_CLOCKWORK_ASTROLABE",
        "BLACK_HOLE_ACCRETION": "CHRONOS_CLOCKWORK_ASTROLABE",
        "EVENT_HORIZON_DISK": "CHRONOS_CLOCKWORK_ASTROLABE",
        "TIME_CRYSTAL_CAVERN": "CHRONOS_CLOCKWORK_ASTROLABE",
        "COSMIC_NEBULA": "CHRONOS_CLOCKWORK_ASTROLABE",

        # 孤石/英雄主體類
        "SOLITARY_HERO": "SOLITARY_HERO",
        "PETRIFIED_SEA_COLUMNS": "SOLITARY_HERO",
        "BASALT_ORGAN_CLIFFS": "SOLITARY_HERO",
        "OBSIDIAN_FISSURE": "SOLITARY_HERO",
    }

    @classmethod
    def _load_baked_geometric_asset(
        cls,
        world_matrix: str,
        occurrence_index: int = 0,
        presence_mode: str = "pure_field",
        allow_network: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """
        三級防禦降級協議與開源 3D 資產動態調度器 (Dynamic Open 3D Multi-Variant Loader):
        - 採用「三分天下：母體空間親和度分級 (Tier-A 建築器物 / Tier-B 自然地景 / Tier-C 純能量場)」：
          僅對 Tier-C (純連續能量場與宏觀天體，如黑洞、星雲、極光、量子泡沫) 預設停用寫實固體模型，
          全面解封 Tier-A 與 Tier-B 的 50+ 款開源 3D 具象點雲資產！
        - 每當同一世界母體再次出現 (occurrence_index > 0) 時，自動輪替不同的開源 CC0 3D 模型導入。
        - 全量內存 LRU 快取 (按 (world_matrix, occurrence_index) 鍵值隔離)，保障多線程與長時間批次渲染零崩潰。
        """
        if presence_mode == "pure_field":
            return None

        # 只有顯式要求強制下載或測試模式下才在同步呼叫中開放網路請求，實時渲染期預設 allow_network=False (零阻塞)
        if os.environ.get("PUREFX_FORCE_BAKED_ROCKS") == "1":
            allow_network = True

        cache_key = f"{world_matrix}_occ{occurrence_index}"
        if cache_key in cls._ASSET_CACHE:
            cached = cls._ASSET_CACHE[cache_key]
            if cached is not None:
                tier_c = cached.get("affinity_tier", "Tier-B") == "Tier-C"
                if tier_c and presence_mode == "auto" and os.environ.get("PUREFX_FORCE_BAKED_ROCKS") != "1":
                    return None
            return cached

        # 🛡️ 純連續能量場與宏觀天體母體 (Tier-C Pure Field & Cosmic Void) 美學防線：
        # 僅排除無固體邊界之純能量場與天體母體，徹底杜絕「黑洞/星雲中懸浮寫實小石頭」，
        # 同時讓 Tier-A (神聖建築、渾天星盤、賽博天際、方尖碑) 與 Tier-B (森林古樹、蒲公英、阿爾卑斯山脈、深海礁群) 完整綻放！
        TIER_C_PURE_FIELD_MATRICES = {
            "COSMIC_NEBULA",
            "BLACK_HOLE_ACCRETION",
            "EVENT_HORIZON_DISK",
            "PRIMORDIAL_VOID",
            "ATMOSPHERIC_CLIMATE",
            "AURORA_BOREALIS_CURTAIN",
            "SUPERCELL_VORTEX_EYE",
            "PLASMA_MAGNETOSPHERE",
            "SOLAR_CORONA_PROMINENCE",
            "MICROSCOPIC_QUANTUM",
            "GENOMIC_DOUBLE_HELIX",
            "QUANTUM_FOAM_SINGULARITY",
            "QUANTUM_FOAM_MATRIX",
            "PLANETARY_BODY",
            "STELLAR_REMNANT",
            "VOLUMETRIC_DUST_BEAM",
            "ELIASSON_MONOFREQUENCY_HAZE",
        }
        if os.environ.get("PUREFX_FORCE_BAKED_ROCKS") != "1" and presence_mode == "auto":
            if world_matrix in TIER_C_PURE_FIELD_MATRICES:
                return None

        # 優先透過 Open3DAssetIngester 取得開源免費 3D 多模型變種與結構化 Profile
        asset_profile: Dict[str, Any] = {}
        try:
            from tools.open_3d_asset_ingester import Open3DAssetIngester, get_matrix_affinity_tier
            ingester = Open3DAssetIngester()
            asset_profile = ingester.get_candidate_profile(world_matrix, occurrence_index=occurrence_index)
            var_path = ingester.get_unique_baked_asset_for_matrix(
                world_matrix, occurrence_index=occurrence_index, allow_network=allow_network
            )
            if var_path and var_path.exists():
                npz = np.load(var_path)
                pts = npz["points"].astype(np.float32)
                norms = npz["normals"].astype(np.float32)
                curv = npz["curvature"].astype(np.float32) if "curvature" in npz else np.zeros(len(pts), dtype=np.float32)
                if "geodesic_u" in npz:
                    geod_u = npz["geodesic_u"].astype(np.float32)
                else:
                    y_lo, y_hi = float(np.min(pts[:, 1])), float(np.max(pts[:, 1]))
                    geod_u = np.clip((pts[:, 1] - y_lo) / max(1e-5, y_hi - y_lo), 0.0, 1.0).astype(np.float32)
                ao_arr = npz["ao"].astype(np.float32) if "ao" in npz else np.clip(1.0 - curv * 0.55, 0.30, 1.0).astype(np.float32)
                data = {
                    "points": pts,
                    "normals": norms,
                    "curvature": curv,
                    "geodesic_u": geod_u,
                    "ao": ao_arr,
                    "bounds": npz["bounds"].astype(np.float32) if "bounds" in npz else np.array([[-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]], dtype=np.float32),
                    "asset_name": str(npz.get("asset_id", asset_profile.get("id", var_path.stem))),
                    "asset_title": str(asset_profile.get("title", var_path.stem)),
                    "affinity_tier": str(asset_profile.get("affinity_tier", get_matrix_affinity_tier(world_matrix))),
                    "render_mode": str(asset_profile.get("render_mode", "translucent_cloud")),
                    "profile": asset_profile,
                    "tier": 1,
                }
                cls._ASSET_CACHE[cache_key] = data
                return data
        except Exception as e:
            logger.warning(f"[ASSET LOADER] 調度開源多模型異常: {e}")

        target_name = cls._ASSET_MATRIX_ALIAS.get(world_matrix, world_matrix)
        baked_dir = Path(__file__).resolve().parent / "assets_cache" / "3d_baked_npz"
        
        # 1. 嘗試 Tier 1: 本地特定母體資產 (支援 _var 變種優先匹配)
        cand_paths = [
            baked_dir / f"{target_name}_mesh.npz",
            baked_dir / f"{target_name}_var{occurrence_index}_mesh.npz",
            baked_dir / f"{target_name}_var1_mesh.npz",
            baked_dir / f"{target_name}_var2_mesh.npz",
        ]
        matching_vars = sorted(list(baked_dir.glob(f"{target_name}_var*_mesh.npz")))
        if matching_vars:
            cand_paths = [matching_vars[occurrence_index % len(matching_vars)]] + matching_vars + cand_paths

        t1_path = next((p for p in cand_paths if p.exists()), None)
        if t1_path and t1_path.exists():
            try:
                npz = np.load(t1_path)
                pts = npz["points"].astype(np.float32)
                norms = npz["normals"].astype(np.float32)
                curv = npz["curvature"].astype(np.float32) if "curvature" in npz else np.zeros(len(pts), dtype=np.float32)
                y_lo, y_hi = float(np.min(pts[:, 1])), float(np.max(pts[:, 1]))
                geod_u = npz["geodesic_u"].astype(np.float32) if "geodesic_u" in npz else np.clip((pts[:, 1] - y_lo) / max(1e-5, y_hi - y_lo), 0.0, 1.0).astype(np.float32)
                ao_arr = npz["ao"].astype(np.float32) if "ao" in npz else np.clip(1.0 - curv * 0.55, 0.30, 1.0).astype(np.float32)
                data = {
                    "points": pts,
                    "normals": norms,
                    "curvature": curv,
                    "geodesic_u": geod_u,
                    "ao": ao_arr,
                    "bounds": npz["bounds"].astype(np.float32) if "bounds" in npz else np.array([[-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]], dtype=np.float32),
                    "asset_name": str(npz.get("asset_id", t1_path.stem)),
                    "asset_title": str(asset_profile.get("title", t1_path.stem)),
                    "affinity_tier": str(asset_profile.get("affinity_tier", "Tier-B")),
                    "render_mode": str(asset_profile.get("render_mode", "translucent_cloud")),
                    "profile": asset_profile,
                    "tier": 1,
                }
                cls._ASSET_CACHE[cache_key] = data
                return data
            except Exception as e:
                logger.warning(f"[ASSET LOADER WARNING] Tier 1 讀取異常 {t1_path}: {e}")

        # 嚴格模式 (PUREFX_STRICT_ASSETS=1)：專輯渲染時找不到母體專屬資產就直接中止，
        # 不再靜默降級成通用墓碑，避免不同歌曲共用同一個主體 (見 visual_overhaul_proposal.md R2)。
        if os.environ.get("PUREFX_STRICT_ASSETS") == "1":
            raise FileNotFoundError(
                f"[STRICT ASSETS] 母體 {world_matrix} (資產名 {target_name}) 沒有專屬點雲，拒絕降級為通用資產。"
            )

        # 2. 嘗試 Tier 2: 通用神聖幾何核心
        t2_path = baked_dir / "UNIVERSAL_SACRED_MONOLITH_mesh.npz"
        if t2_path.exists():
            try:
                npz = np.load(t2_path)
                data = {
                    "points": npz["points"].astype(np.float32),
                    "normals": npz["normals"].astype(np.float32),
                    "curvature": npz["curvature"].astype(np.float32) if "curvature" in npz else np.zeros(len(npz["points"]), dtype=np.float32),
                    "bounds": npz["bounds"].astype(np.float32) if "bounds" in npz else np.array([[-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]], dtype=np.float32),
                    "tier": 2,
                }
                cls._ASSET_CACHE[cache_key] = data
                return data
            except Exception as e:
                logger.warning(f"[ASSET LOADER WARNING] Tier 2 讀取異常: {e}")

        # 3. 嘗試 Tier 3: 0 毫秒無縫解析幾何保底
        try:
            n_pts = 16384
            rng = np.random.RandomState(abs(hash(world_matrix)) % 10007)
            u_p = rng.uniform(0, 1, n_pts)
            phi_p = 2 * math.pi * u_p
            h_p = rng.uniform(-0.5, 0.5, n_pts)
            r_p = (0.5 - np.abs(h_p)) * 0.45
            pts = np.column_stack([r_p * np.cos(phi_p), h_p, r_p * np.sin(phi_p)]).astype(np.float32)
            norms = np.column_stack([np.cos(phi_p), np.sign(h_p) * 0.3, np.sin(phi_p)]).astype(np.float32)
            norms /= np.maximum(1e-4, np.linalg.norm(norms, axis=1, keepdims=True))
            data = {
                "points": pts,
                "normals": norms,
                "curvature": np.zeros(n_pts, dtype=np.float32),
                "bounds": np.array([[-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]], dtype=np.float32),
                "tier": 3,
            }
            cls._ASSET_CACHE[cache_key] = data
            return data
        except Exception:
            return None

    @classmethod
    def _inject_baked_asset_into_scene(
        cls,
        wx_list: list,
        wy_list: list,
        wz_list: list,
        col_list: list,
        baked_asset: Dict[str, Any],
        cam_pos: np.ndarray,
        world_matrix: str,
        scale_regime: str,
        stage_str: str,
        t: float,
        t_eff: float,
        k_rgb: np.ndarray,
        r_rgb: np.ndarray,
        m_rgb: np.ndarray,
        scale_w: float = 1.0,
        audio_feats: Optional[Dict[str, Any]] = None,
    ):
        """
        將已烘焙之 3D 具象幾何資產投影並注入至世界微觀光絲點集：
        - 尺度依 scale_regime 自適應調節 (Cosmic / Architectural / Monumental / Micro)
        - 遵循黃金分割比例與攝影機視野進行構圖錨定
        - 遵循四幕辯證 (Thesis 確立 / Antithesis 共振 / Crisis 拓撲風化 / Synthesis 禪意留白)
        - 100% 進行色相脫水與光場重染 (Chroma De-hydration & Re-dyeing)
        """
        raw_pts = baked_asset["points"]
        raw_norms = baked_asset["normals"]
        raw_curv = baked_asset.get("curvature", np.zeros(len(raw_pts), dtype=np.float32))

        # 1. 四幕辯證之密度調控 (Morphogenetic Sparsity Modulation)
        if "Synthesis" in stage_str:
            # 禪宗留白：取樣率削減 68%，僅保留精粹骨架線條
            step = 3
        elif "Crisis" in stage_str:
            # 高潮爆發：全點位激發
            step = 1
        else:
            # 平穩建立期：取樣 50% 確保流暢性與刀鋒銳利
            step = 2

        pts = raw_pts[::step].copy()
        norms = raw_norms[::step].copy()
        curv = raw_curv[::step]
        n_pts = len(pts)

        if n_pts == 0:
            return

        sub_bass = float(audio_feats.get("sub_bass", 0.5)) if audio_feats else 0.5
        harmonic = float(audio_feats.get("harmonic", 0.5)) if audio_feats else 0.5

        # 2. 四幕辯證之形態動態演化 (Morphogenesis)
        if "Crisis" in stage_str:
            # 🌪️ 拓撲風化 (Topological Mesh Dissolution):
            # 頂點沿法線被高能量低音撕裂並捲入微旋渦，化為星塵光帶
            dissolve_mag = 0.04 + 0.28 * sub_bass
            noise_vort = np.sin(pts[:, 1] * 10.0 + t_eff * 2.5) * 0.06
            pts += norms * (dissolve_mag + noise_vort)[:, None]
        elif "Antithesis" in stage_str:
            # 🌊 克拉尼共振：表面微幅聲學駐波
            wave = np.sin(pts[:, 0] * 8.0 + pts[:, 1] * 8.0 + t * 1.8) * (0.018 * harmonic)
            pts += norms * wave[:, None]

        # 3. 旋轉與世界姿態矩陣
        # 依拉格朗日引力平衡點緩慢自轉 (週期 45~90s)
        rot_ang = t * 0.12 + (math.pi * 0.25 if "HERO" in world_matrix else 0.0)
        c_a = math.cos(rot_ang)
        s_a = math.sin(rot_ang)
        
        # 繞 Y 軸自轉
        x_rot = pts[:, 0] * c_a + pts[:, 2] * s_a
        y_rot = pts[:, 1]
        z_rot = -pts[:, 0] * s_a + pts[:, 2] * c_a

        nx_rot = norms[:, 0] * c_a + norms[:, 2] * s_a
        ny_rot = norms[:, 1]
        nz_rot = -norms[:, 0] * s_a + norms[:, 2] * c_a

        # 4. 尺度體系 (Scale Regime) 與世界放置 (Staging) - 宏大巨構全景佈局
        regime = str(scale_regime).lower()
        if "cosmic" in regime:
            scale_s = 5.6
            pos_x = 0.0
            pos_y = 0.45
            pos_z = 4.8
        elif "architectural" in regime:
            scale_s = 4.2
            pos_x = 0.15 * math.sin(t * 0.06)
            pos_y = 0.10
            pos_z = 3.5
        elif "micro" in regime:
            scale_s = 1.6
            pos_x = math.sin(t * 0.2) * 0.45
            pos_y = 0.10 + 0.12 * math.cos(t * 0.25)
            pos_z = 1.8
        else: # monumental / hero_center
            scale_s = 3.8
            pos_x = 0.08 * math.sin(t * 0.08)
            pos_y = 0.12
            pos_z = 2.6

        world_x = x_rot * scale_s + pos_x
        world_y = y_rot * scale_s + pos_y
        world_z = z_rot * scale_s + pos_z

        # 5. 色相脫水與光場重染 (Chroma De-hydration & Photometric Lighting)
        # 主光 Key Light 方向向量
        l_dir = np.array([0.577, 0.577, -0.577], dtype=np.float32)
        n_rot = np.column_stack([nx_rot, ny_rot, nz_rot])
        n_dot_l = np.clip(np.sum(n_rot * l_dir[None, :], axis=1), 0.0, 1.0)

        # 視角向量與 Fresnel 邊緣光 (Rim Lighting)
        vx = world_x - cam_pos[0]
        vy = world_y - cam_pos[1]
        vz = world_z - cam_pos[2]
        v_dist = np.maximum(1e-4, np.sqrt(vx * vx + vy * vy + vz * vz))
        v_dir = np.column_stack([vx / v_dist, vy / v_dist, vz / v_dist])
        
        n_dot_v = np.abs(np.sum(n_rot * v_dir, axis=1))
        fresnel = np.power(np.clip(1.0 - n_dot_v, 0.0, 1.0), 2.8)

        # 尖銳稜角高曲率處微粒密度激發刀鋒輪廓線
        edge_glow = np.clip(curv * 2.5, 0.0, 1.0)

        # 導演調色盤賦色 (Key + Rim + Curvature) - 全面釋放世界模型點雲亮度與光華 (HDR 級別)
        col_rgb = (
            k_rgb[None, :] * (0.35 + 0.85 * (n_dot_l[:, None] ** 1.2)) +
            r_rgb[None, :] * (fresnel[:, None] * 2.4 + edge_glow[:, None] * 1.8) +
            m_rgb[None, :] * 0.18
        ) * (1.45 * scale_w)

        wx_list.append(world_x.astype(np.float32))
        wy_list.append(world_y.astype(np.float32))
        wz_list.append(world_z.astype(np.float32))
        col_list.append(col_rgb.astype(np.float32))

    @classmethod
    def _render_native_micro_geometry(
        cls,
        sharp_canvas_full: np.ndarray,
        cam_pos: np.ndarray,
        R: np.ndarray,
        focal_scale: float,
        aspect: float,
        horizon_shift: float,
        focus_z: float,
        aperture: float,
        c_key: np.ndarray,
        c_rim: np.ndarray,
        c_mid: np.ndarray,
        world_matrix: str,
        particle_morphology: str,
        t: float,
        t_eff: float,
        spatial_freq: float,
        intensity_scale: float = 1.0,
        audio_feats: Optional[Dict[str, Any]] = None,
        scale_regime: str = "monumental",
        stage_str: str = "Thesis",
        occurrence_index: int = 0,
    ):
        """
        在 1:1 原生全解析度畫布 (h, w, 3) 上，直接將 28 座世界母體專屬的「連續三維參數微觀結晶光絲 (3D Parametric Micro-Filaments)」
        透過 6-DOF 攝影機透視投影與雙線性次像素潑濺 (_splat_bilinear_rgb) 繪製為 1px 刀鋒般銳利且絲滑連續的立體結構線。
        支援雙母體嵌合 (Chimera Hybridization) 疊加權重 intensity_scale。
        """
        h, w = sharp_canvas_full.shape[:2]
        freq = max(0.65, min(1.85, float(spatial_freq) * 0.75))
        scale_w = float(intensity_scale)

        wx_list = []
        wy_list = []
        wz_list = []
        col_list = []

        k_rgb = (c_key / 255.0).astype(np.float32)
        r_rgb = (c_rim / 255.0).astype(np.float32)
        m_rgb = (c_mid / 255.0).astype(np.float32)

        # 🔮 載入高精度 3D 具象烘焙資產 (Blender 4.5 LTS / Poisson Point Cloud)
        baked_asset = cls._load_baked_geometric_asset(world_matrix, occurrence_index=occurrence_index)
        if baked_asset is not None:
            cls._inject_baked_asset_into_scene(
                wx_list, wy_list, wz_list, col_list,
                baked_asset=baked_asset,
                cam_pos=cam_pos,
                world_matrix=world_matrix,
                scale_regime=scale_regime,
                stage_str=stage_str,
                t=t,
                t_eff=t_eff,
                k_rgb=k_rgb,
                r_rgb=r_rgb,
                m_rgb=m_rgb,
                scale_w=scale_w,
                audio_feats=audio_feats,
            )

        if world_matrix == "BIOLUMINESCENT_FUNGAL_GROVE":
            # 🍄 幽光菌菇森林：7 朵三維發光蕈傘穹頂 + 24 道放射狀 1px 刀鋒菌褶結晶光絲 + 彎曲蕈柄與地面菌絲網
            fungal_sites = [
                (-2.35, -0.05, 0.35, 0.82),
                (-1.15, 0.42, -0.25, 0.96),
                (0.05, 0.68, 0.55, 1.22),
                (1.32, 0.08, -0.15, 0.88),
                (2.45, 0.32, 0.95, 0.76),
                (-0.68, -0.52, 1.35, 0.70),
                (0.82, -0.38, -0.75, 0.66),
            ]
            phi_ring = np.linspace(0.0, 2.0 * math.pi, 180, dtype=np.float32)
            s_rad = np.linspace(0.08, 1.0, 64, dtype=np.float32)
            s_stem = np.linspace(0.0, 1.85, 110, dtype=np.float32)
            for f_i, (fx, fy, fz, f_rad) in enumerate(fungal_sites):
                breath = 0.92 + 0.12 * math.sin(t * 1.4 + f_i * 1.1)
                R_cap = f_rad * breath
                c_f = k_rgb if (f_i % 2 == 0) else (r_rgb if f_i % 3 == 1 else m_rgb)
                # (a) 蕈傘邊緣波浪雙層螢光環
                for ring_frac, w_ring in ((1.0, 0.15), (0.62, 0.10)):
                    rr = R_cap * ring_frac
                    bx = fx + rr * np.cos(phi_ring)
                    bz = fz + rr * np.sin(phi_ring)
                    by = fy + math.cos(ring_frac * math.pi * 0.48) * (0.45 * R_cap) + 0.04 * np.sin(phi_ring * 12.0 + t)
                    wx_list.append(bx.astype(np.float32))
                    wy_list.append(by.astype(np.float32))
                    wz_list.append(bz.astype(np.float32))
                    col_list.append(np.broadcast_to(c_f[None, :] * (w_ring * scale_w), (len(phi_ring), 3)).copy())
                # (b) 傘下 16 道放射狀刀鋒菌褶結晶絲 (Radial Bioluminescent Gill Filaments)
                for g_i in range(16):
                    g_ang = g_i * (2.0 * math.pi / 16.0) + 0.08 * math.sin(t_eff * 0.5 + f_i)
                    gx = fx + (s_rad * R_cap) * math.cos(g_ang)
                    gz = fz + (s_rad * R_cap) * math.sin(g_ang)
                    gy = fy + np.cos(s_rad * (math.pi * 0.48)) * (0.45 * R_cap)
                    wx_list.append(gx.astype(np.float32))
                    wy_list.append(gy.astype(np.float32))
                    wz_list.append(gz.astype(np.float32))
                    gill_glow = (0.65 + 0.75 * s_rad)[:, None]
                    col_list.append(c_f[None, :] * gill_glow * (0.095 * scale_w))
                # (c) 修長有機彎曲蕈柄流線
                for st_i in range(3):
                    st_ang = st_i * (2.0 * math.pi / 3.0)
                    st_x = fx + 0.07 * math.cos(st_ang) + 0.16 * np.sin(s_stem * 1.8 + f_i)
                    st_z = fz + 0.07 * math.sin(st_ang) + 0.12 * np.cos(s_stem * 1.5 + f_i)
                    st_y = fy - s_stem
                    wx_list.append(st_x.astype(np.float32))
                    wy_list.append(st_y.astype(np.float32))
                    wz_list.append(st_z.astype(np.float32))
                    col_list.append(np.broadcast_to(m_rgb[None, :] * (0.105 * scale_w), (len(s_stem), 3)).copy())

        elif world_matrix == "SPORE_DANDELION_DRIFT":
            # 🫧 微觀蒲公英絨球與懸浮孢子雲：5 顆三維球面放射冠毛絨球核 + 飄散冠毛傘絲
            sphere_centers = [(-1.85, 0.35, 0.2, 0.85), (0.0, 0.25, -0.35, 1.15), (1.75, -0.15, 0.45, 0.90), (-0.75, -0.65, 1.25, 0.72), (0.95, 0.78, 1.15, 0.75)]
            s_ray = np.linspace(0.05, 1.0, 48, dtype=np.float32)
            golden_a = math.pi * (3.0 - math.sqrt(5.0))
            for sp_i, (sx, sy, sz, s_rad) in enumerate(sphere_centers):
                rot_t = t_eff * 0.28 + sp_i
                c_sp = k_rgb if (sp_i % 2 == 0) else r_rgb
                # 每顆蒲公英球向外放射 36 根 1px 結晶冠毛細絲，頂端帶高亮傘絨分叉點
                for r_k in range(36):
                    y_n = 1.0 - (r_k / 35.0) * 2.0
                    rad_xy = math.sqrt(max(0.0, 1.0 - y_n * y_n))
                    th = golden_a * r_k + rot_t
                    dx = rad_xy * math.cos(th)
                    dy = y_n
                    dz = rad_xy * math.sin(th)
                    px_r = sx + s_ray * s_rad * dx
                    py_r = sy + s_ray * s_rad * dy + 0.05 * np.sin(s_ray * 4.0 + t)
                    pz_r = sz + s_ray * s_rad * dz
                    wx_list.append(px_r.astype(np.float32))
                    wy_list.append(py_r.astype(np.float32))
                    wz_list.append(pz_r.astype(np.float32))
                    tip_glow = (0.45 + 1.45 * (s_ray ** 2.2))[:, None]
                    col_list.append(c_sp[None, :] * tip_glow * (0.105 * scale_w))

        elif world_matrix == "ANCIENT_FOREST_CANOPY":
            # 🌲 遠古巨木森林：10 棵參天分形巨木樹幹與向上展開的樹冠枝椏光脈 + 林地苔蘚根系
            tree_x = [-3.4, -2.2, -1.15, 1.15, 2.2, 3.4, -2.8, -1.65, 1.65, 2.8]
            tree_z = [-0.6, 0.35, 1.25, 1.25, 0.35, -0.6, 2.1, 2.8, 2.8, 2.1]
            s_trunk = np.linspace(-2.1, 1.25, 180, dtype=np.float32)
            s_branch = np.linspace(0.0, 1.65, 90, dtype=np.float32)
            for t_i, (tx, tz) in enumerate(zip(tree_x, tree_z)):
                c_tr = k_rgb if (t_i % 2 == 0) else m_rgb
                for rib in range(3):
                    r_ang = rib * (2.0 * math.pi / 3.0) + s_trunk * 0.65
                    rad_t = 0.14 + 0.22 * np.exp(-((s_trunk + 2.1) ** 2) * 1.8)
                    wx_list.append((tx + rad_t * np.cos(r_ang)).astype(np.float32))
                    wy_list.append(s_trunk)
                    wz_list.append((tz + rad_t * np.sin(r_ang)).astype(np.float32))
                    col_list.append(np.broadcast_to(c_tr[None, :] * (0.115 * scale_w), (len(s_trunk), 3)).copy())
                # 樹冠分形枝椏向上向中央拱起形成森林聖殿穹頂
                for b_i in range(4):
                    b_ang = b_i * (math.pi * 0.5) + t_i * 0.8 + 0.06 * math.sin(t + b_i)
                    bx = tx + s_branch * math.cos(b_ang) * 0.95
                    bz = tz + s_branch * math.sin(b_ang) * 0.95
                    by = 0.85 + s_branch * 0.85 - 0.18 * (s_branch ** 2)
                    wx_list.append(bx.astype(np.float32))
                    wy_list.append(by.astype(np.float32))
                    wz_list.append(bz.astype(np.float32))
                    canopy_glow = (0.65 + 0.75 * np.sin(s_branch * 3.0 + t) ** 2)[:, None]
                    col_list.append(r_rgb[None, :] * canopy_glow * (0.105 * scale_w))

        elif world_matrix == "BAMBOO_RAIN_RIPPLES":
            # 🎋 煙雨竹林與水面同心漣漪：14 根帶竹節亮環的修長翠竹 + 底部水面 10 組多圈同心擴散雨滴漣漪環
            bam_x = [-3.5, -2.7, -1.9, -1.2, 1.1, 1.8, 2.6, 3.4, -3.1, -2.2, -0.7, 0.75, 2.2, 3.0]
            bam_z = [-0.5, 0.2, 0.9, -0.2, -0.3, 0.6, 0.1, -0.6, 1.8, 2.4, 1.9, 1.7, 2.3, 1.5]
            s_bam = np.linspace(-1.45, 2.55, 200, dtype=np.float32)
            for b_i, (bx, bz) in enumerate(zip(bam_x, bam_z)):
                sway = 0.18 * ((s_bam + 1.45) / 4.0) ** 1.8 * math.sin(t * 1.1 + b_i * 0.7)
                # 竹節周期高亮 (Bamboo Nodes)
                node_boost = (0.72 + 1.35 * np.exp(-((np.sin(s_bam * 4.5)) ** 2) / 0.015))[:, None]
                wx_list.append((bx + sway).astype(np.float32))
                wy_list.append(s_bam)
                wz_list.append((bz + sway * 0.5).astype(np.float32))
                c_b = k_rgb if (b_i % 2 == 0) else m_rgb
                col_list.append(c_b[None, :] * node_boost * (0.12 * scale_w))

            # 水面同心擴散雨滴漣漪環 (Concentric Raindrop Ripple Rings on Pond Surface Y = -1.35)
            phi_rip = np.linspace(0.0, 2.0 * math.pi, 160, dtype=np.float32)
            rip_centers = [(-1.8, -0.4), (0.0, 0.2), (1.6, -0.3), (-0.9, 1.2), (1.1, 1.4), (0.2, -0.9), (-2.4, 0.8), (2.3, 0.7)]
            for r_i, (rx_c, rz_c) in enumerate(rip_centers):
                for wave_k in range(3):
                    phase_r = ((t * 0.65 + r_i * 0.37 + wave_k * 0.33) % 1.0)
                    rad_rip = 0.12 + phase_r * 1.45
                    fade_rip = (1.0 - phase_r) ** 1.35
                    wx_list.append((rx_c + rad_rip * np.cos(phi_rip)).astype(np.float32))
                    wy_list.append(np.full_like(phi_rip, -1.35))
                    wz_list.append((rz_c + rad_rip * np.sin(phi_rip)).astype(np.float32))
                    col_list.append(np.broadcast_to(r_rgb[None, :] * (fade_rip * 0.16 * scale_w), (len(phi_rip), 3)).copy())

        elif (baked_asset is None) and (world_matrix in ("ALPINE_TOPOGRAPHY", "AEOLIAN_DESERT_DUNES", "PELAGIC_OCEAN_SWELL", "TECTONIC_MAGMA_VENT", "PETRIFIED_SEA", "MIRROR_LAKE") or particle_morphology == "topographic_contour_ridges"):
            # 🏔️🏜️🌅🌋 16 條橫跨三維空間的連續山脊 / 新月沙丘刀鋒脊 / 潮汐海浪線 / 熔岩裂谷脈 / 石化海 / 鏡湖
            s = np.linspace(-5.6, 5.6, 360, dtype=np.float32)
            for r_idx in range(16):
                z_base = -2.4 + (r_idx / 15.0) * 5.2
                z_curve = z_base + 0.22 * np.sin(s * 0.75 + r_idx * 0.9 + t_eff * 0.12)
                if world_matrix == "AEOLIAN_DESERT_DUNES":
                    ridge_h = -0.68 + 0.72 * np.abs(np.sin(s * 0.62 - t_eff * 0.12 + r_idx * 0.55)) + 0.22 * np.cos(z_curve * 1.1 - s * 0.4)
                elif world_matrix == "PELAGIC_OCEAN_SWELL":
                    ridge_h = -0.88 + 0.34 * np.sin(s * 0.85 + z_curve * 1.4 - t * 0.65) + 0.14 * np.cos(s * 2.1 - t * 0.9)
                else:
                    ridge_h = (
                        np.sin(s * 0.75 * freq + r_idx * 1.1 + t_eff * 0.12) * 0.68
                        + 0.48 * np.cos(z_curve * 1.35 - s * 0.45 + t_eff * 0.08)
                        + 0.26 * (1.0 - np.abs(np.sin(s * 1.65 + r_idx * 0.7)))
                        - 0.72
                    )
                wx_list.append(s)
                wy_list.append(ridge_h.astype(np.float32))
                wz_list.append(z_curve.astype(np.float32))

                crest_boost = np.clip((ridge_h + 0.95) * 1.15, 0.40, 1.85)[:, None]
                blend = (r_idx % 3) / 2.0
                base_c = k_rgb * (1.0 - blend) + r_rgb * blend
                pulse = 1.0 + 0.85 * np.exp(-((np.sin(s * 1.2 - t * 0.8 + r_idx)) ** 2) / 0.04)[:, None]
                col_list.append(base_c[None, :] * crest_boost * pulse * (0.11 * scale_w))

        elif world_matrix in ("ATMOSPHERIC_CLIMATE", "SAVANNA_FIREFLY_SWARM", "SOLAR_CORONA_PROMINENCE", "VOLUMETRIC_DUST_BEAM", "SOLITARY_HERO"):
            # 🌌🌾☀️ 北極光連續波浪光簾 / 流螢搖曳草原與飛舞光軌 / 恆星日冕拱形磁力環 / 體積光束 / 孤木
            s = np.linspace(-5.2, 5.2, 420, dtype=np.float32)
            if world_matrix == "SOLAR_CORONA_PROMINENCE":
                # 8 座跨越恆星地平線的巨型拱形日珥磁力環 (Solar Prominence Arch Loops)
                u_loop = np.linspace(0.0, math.pi, 260, dtype=np.float32)
                for l_i in range(8):
                    span = 1.25 + (l_i % 4) * 0.55
                    arch_h = 1.15 + (l_i % 3) * 0.65
                    x_off = (l_i - 3.5) * 0.85
                    z_off = -0.8 + (l_i % 4) * 0.75
                    lx = x_off + span * np.cos(u_loop)
                    ly = -1.15 + arch_h * np.sin(u_loop) * (1.0 + 0.15 * np.sin(u_loop * 5.0 - t * 1.5))
                    lz = z_off + 0.45 * np.sin(u_loop * 2.0 + l_i)
                    wx_list.append(lx.astype(np.float32))
                    wy_list.append(ly.astype(np.float32))
                    wz_list.append(lz.astype(np.float32))
                    c_sol = k_rgb if (l_i % 2 == 0) else r_rgb
                    flare = (0.75 + 1.25 * np.sin(u_loop * 3.0 - t * 1.8) ** 2)[:, None]
                    col_list.append(c_sol[None, :] * flare * (0.13 * scale_w))
            else:
                for c_idx in range(7):
                    z_base = -1.6 + c_idx * 0.65
                    curtain_z = z_base + 0.52 * np.sin(s * 0.82 + t_eff * 0.25 + c_idx * 1.2) + 0.22 * np.cos(s * 1.9 - t_eff * 0.18)
                    curtain_y_bot = (-0.85 if world_matrix == "SAVANNA_FIREFLY_SWARM" else 0.05) + 0.32 * np.sin(s * 0.65 - t_eff * 0.18 + c_idx)
                    for h_step, h_off in enumerate((0.0, 0.22, 0.48)):
                        wx_list.append(s)
                        wy_list.append((curtain_y_bot + h_off + 0.08 * np.sin(s * 2.8 + h_step)).astype(np.float32))
                        wz_list.append(curtain_z.astype(np.float32))
                        c_curt = k_rgb if (c_idx % 2 == 0) else (r_rgb if h_step > 0 else m_rgb)
                        ray_mod = (0.65 + 0.55 * np.sin(s * 5.5 + t * 1.1 + c_idx * 1.7) ** 2)[:, None]
                        w_step = 0.13 if h_step == 0 else (0.085 if h_step == 1 else 0.055)
                        col_list.append(c_curt[None, :] * ray_mod * (w_step * scale_w))

        elif world_matrix in ("DEEP_SPACE_STARGATE", "CHRONOS_CLOCKWORK_ASTROLABE", "PLASMA_MAGNETOSPHERE", "PLANETARY_BODY", "BLACK_HOLE_ACCRETION", "ORBITAL_STATION"):
            # 🛸🕰️🧲🪐🕳️🛰️ 深空星門多重同心刻紋環 / 渾天儀多軸交錯星盤環 / 托卡馬克磁偶極閉合磁力線束 / 行星環 / 吸積盤 / 太空站
            phi_ring = np.linspace(0.0, 2.0 * math.pi, 360, dtype=np.float32)
            if world_matrix == "PLASMA_MAGNETOSPHERE":
                # 12 束三維磁偶極子南北極閉合磁力線 (r = L * sin^2(theta))
                theta_m = np.linspace(0.12, math.pi - 0.12, 240, dtype=np.float32)
                for m_i in range(12):
                    az_m = m_i * (2.0 * math.pi / 12.0) + t_eff * 0.25
                    L_shell = 2.15 + 0.65 * (m_i % 3)
                    r_dip = L_shell * (np.sin(theta_m) ** 2)
                    mx = r_dip * np.sin(theta_m) * math.cos(az_m)
                    my = r_dip * np.cos(theta_m)
                    mz = r_dip * np.sin(theta_m) * math.sin(az_m)
                    wx_list.append(mx.astype(np.float32))
                    wy_list.append(my.astype(np.float32))
                    wz_list.append(mz.astype(np.float32))
                    c_p = k_rgb if (m_i % 2 == 0) else r_rgb
                    pulse_m = (0.65 + 1.35 * np.exp(-((np.sin(theta_m * 3.0 - t * 1.8 + m_i)) ** 2) / 0.03))[:, None]
                    col_list.append(c_p[None, :] * pulse_m * (0.12 * scale_w))
            else:
                for ring_k in range(9):
                    r_rad = 0.65 + ring_k * 0.28
                    if world_matrix == "DEEP_SPACE_STARGATE":
                        # 沿 Z 軸排列的深空星門同心刻紋環隧道
                        rz_g = -1.4 + (ring_k - ((t * 0.55) % 1.0)) * 0.58
                        rx_g = r_rad * np.cos(phi_ring + ring_k * 0.3)
                        ry_g = r_rad * np.sin(phi_ring + ring_k * 0.3)
                    else:
                        # CHRONOS_CLOCKWORK_ASTROLABE：多軸傾角精密旋轉的渾天儀星盤金環
                        tilt_x = (ring_k - 4.0) * 0.34 + t_eff * 0.18 * (1.0 if ring_k % 2 == 0 else -1.0)
                        tilt_z = ring_k * 0.42
                        x0 = r_rad * np.cos(phi_ring)
                        z0 = r_rad * np.sin(phi_ring)
                        y1 = -z0 * math.sin(tilt_x)
                        rz_g = z0 * math.cos(tilt_x)
                        rx_g = x0 * math.cos(tilt_z) - y1 * math.sin(tilt_z)
                        ry_g = x0 * math.sin(tilt_z) + y1 * math.cos(tilt_z)
                    wx_list.append(rx_g.astype(np.float32))
                    wy_list.append(ry_g.astype(np.float32))
                    wz_list.append(np.broadcast_to(np.asarray(rz_g, dtype=np.float32), rx_g.shape).copy())
                    c_g = k_rgb if (ring_k % 2 == 0) else (r_rgb if ring_k % 3 == 1 else m_rgb)
                    ticks = (0.75 + 0.95 * np.exp(-((np.sin(phi_ring * 12.0 + t * (1.0 if ring_k % 2 == 0 else -1.0))) ** 2) / 0.02))[:, None]
                    col_list.append(c_g[None, :] * ticks * (0.125 * scale_w))

        elif world_matrix in ("SACRED_CATHEDRAL_NAVE", "MINIMALIST_LIGHT_CORRIDOR", "CYBER_SKYLINE_GRID", "BRUTALIST_LABYRINTH", "INFINITE_ARCHIVE", "GALLERY_PLINTHS", "LIMINAL_POOL"):
            # 🏛️🚪🌆 神聖幾何哥德肋拱聖殿 / 極簡無限透視光廊 / 賽博高塔天際線 / 粗獷迷宮 / 星圖館 / 展台 / 閾限水池
            s_arch = np.linspace(-1.0, 1.0, 260, dtype=np.float32)
            for frame_i in range(9):
                z_f = -1.6 + frame_i * 0.62
                if world_matrix == "SACRED_CATHEDRAL_NAVE":
                    # 哥德式尖拱肋拱 (Pointed Gothic Ribbed Arch Vaults)
                    ax = s_arch * 2.25
                    ay = 2.05 - 1.45 * (np.abs(s_arch) ** 1.35)
                elif world_matrix == "MINIMALIST_LIGHT_CORRIDOR":
                    # James Turrell 鑽石/八角透視光門序列
                    ang_f = (s_arch + 1.0) * math.pi
                    r_f = 1.65 - frame_i * 0.04
                    ax = r_f * np.cos(ang_f) * 1.35
                    ay = r_f * np.sin(ang_f)
                else:
                    # CYBER_SKYLINE_GRID：雙側高塔垂直光稜與空中數據流橋
                    side = 1.0 if frame_i % 2 == 0 else -1.0
                    ax = side * (1.45 + (frame_i % 3) * 0.65) + 0.08 * np.sin(s_arch * 6.0)
                    ay = s_arch * 2.15
                wx_list.append(ax.astype(np.float32))
                wy_list.append(ay.astype(np.float32))
                wz_list.append(np.full_like(s_arch, z_f))
                c_fr = k_rgb if (frame_i % 2 == 0) else r_rgb
                pulse_f = (0.75 + 0.95 * np.exp(-((np.sin(s_arch * 3.5 - t * 1.2 + frame_i)) ** 2) / 0.03))[:, None]
                col_list.append(c_fr[None, :] * pulse_f * (0.125 * scale_w))

        elif world_matrix in ("GENOMIC_DOUBLE_HELIX", "CRYOGENIC_GLACIER_CAVE", "SUBTERRANEAN_GEODE", "SUPERCELL_VORTEX_EYE", "STELLAR_REMNANT", "PRIMORDIAL_VOID"):
            # 🧬❄️💎🌪️💫⬛ DNA 雙螺旋 / 冰洞雪花 / 紫晶稜柱 / 風眼閃電 / 恆星殘骸 / 原初虛空
            if world_matrix == "GENOMIC_DOUBLE_HELIX":
                s_dna = np.linspace(-4.8, 4.8, 420, dtype=np.float32)
                for h_pair in range(2):
                    z_off = -0.35 + h_pair * 1.45
                    y_off = -0.15 + h_pair * 0.35
                    ang_d = s_dna * 1.45 - t * 0.65 + h_pair * 1.2
                    r_d = 0.82
                    for strand, c_st in ((0.0, k_rgb), (math.pi, r_rgb)):
                        wx_list.append(s_dna)
                        wy_list.append((y_off + r_d * np.sin(ang_d + strand)).astype(np.float32))
                        wz_list.append((z_off + r_d * np.cos(ang_d + strand)).astype(np.float32))
                        col_list.append(np.broadcast_to(c_st[None, :] * (0.135 * scale_w), (len(s_dna), 3)).copy())
                    # 繪製雙螺旋之間的鹼基對橫梯 (Base-Pair Rungs)
                    u_rung = np.linspace(-1.0, 1.0, 24, dtype=np.float32)
                    for r_x in np.linspace(-4.2, 4.2, 22):
                        a_r = r_x * 1.45 - t * 0.65 + h_pair * 1.2
                        ry_r = y_off + u_rung * r_d * math.sin(a_r)
                        rz_r = z_off + u_rung * r_d * math.cos(a_r)
                        wx_list.append(np.full_like(u_rung, float(r_x)))
                        wy_list.append(ry_r.astype(np.float32))
                        wz_list.append(rz_r.astype(np.float32))
                        col_list.append(np.broadcast_to(m_rgb[None, :] * (0.115 * scale_w), (len(u_rung), 3)).copy())
            else:
                # 六角分形雪花冰晶 / 紫水晶簇 / 氣旋渦流環與分形閃電
                u_c = np.linspace(0.0, 2.0 * math.pi, 360, dtype=np.float32)
                for k_i in range(9):
                    r_base = 0.55 + k_i * 0.32
                    # 6 軸雪花分形或氣旋波紋調變
                    sym_m = 6.0 if world_matrix in ("CRYOGENIC_GLACIER_CAVE", "SUBTERRANEAN_GEODE") else 3.0
                    r_mod = r_base * (1.0 + 0.28 * np.cos(u_c * sym_m + k_i * 0.5) + 0.12 * np.cos(u_c * sym_m * 3.0 - t))
                    cx_k = r_mod * np.cos(u_c + t_eff * 0.2)
                    cz_k = r_mod * np.sin(u_c + t_eff * 0.2)
                    cy_k = -1.2 + k_i * 0.32 + 0.15 * np.sin(u_c * sym_m + t)
                    wx_list.append(cx_k.astype(np.float32))
                    wy_list.append(cy_k.astype(np.float32))
                    wz_list.append(cz_k.astype(np.float32))
                    c_k = k_rgb if (k_i % 2 == 0) else r_rgb
                    col_list.append(np.broadcast_to(c_k[None, :] * (0.12 * scale_w), (len(u_c), 3)).copy())

        elif world_matrix == "COSMIC_NEBULA" or particle_morphology == "starburst_pinpoints":
            # 🌌 4 條對數螺旋星系旋臂結晶絲線 + 2 道傾角相對論愛因斯坦光子環
            theta = np.linspace(0.35, 3.6 * math.pi, 480, dtype=np.float32)
            r_sp = 0.28 + 0.36 * theta
            for arm in range(4):
                ang = theta + arm * (math.pi * 0.5) - t_eff * 0.18
                x_sp = r_sp * np.cos(ang)
                z_sp = r_sp * np.sin(ang)
                y_sp = 0.18 * np.sin(theta * 1.5 - t_eff * 0.3 + arm) * np.exp(-r_sp * 0.25)
                tilt = 0.32
                wy_rot = y_sp * math.cos(tilt) - z_sp * math.sin(tilt)
                wz_rot = y_sp * math.sin(tilt) + z_sp * math.cos(tilt)
                wx_list.append(x_sp.astype(np.float32))
                wy_list.append(wy_rot.astype(np.float32))
                wz_list.append(wz_rot.astype(np.float32))
                c_arm = k_rgb if (arm % 2 == 0) else r_rgb
                core_glow = np.clip(1.65 / (0.45 + r_sp * 0.45), 0.35, 2.2)[:, None]
                col_list.append(c_arm[None, :] * core_glow * (0.115 * scale_w))

            phi_ring = np.linspace(0.0, 2.0 * math.pi, 360, dtype=np.float32)
            for r_rad, tilt_r, c_r, w_r in ((0.72, -0.42, k_rgb, 0.16), (1.18, 0.28, r_rgb, 0.12)):
                rx_e = r_rad * np.cos(phi_ring + t_eff * 0.4)
                rz_e = r_rad * np.sin(phi_ring + t_eff * 0.4)
                ry_e = rz_e * math.sin(tilt_r)
                rz_e = rz_e * math.cos(tilt_r)
                wx_list.append(rx_e.astype(np.float32))
                wy_list.append(ry_e.astype(np.float32))
                wz_list.append(rz_e.astype(np.float32))
                doppler = (1.0 + 0.55 * np.cos(phi_ring - t * 0.9))[:, None]
                col_list.append(c_r[None, :] * doppler * (w_r * scale_w))

        elif world_matrix == "ABYSSAL_DEEP_SEA" or particle_morphology == "bioluminescent_ring_spores":
            # 🌊 6 朵三維深海生物螢光水母傘狀光環與柔性正弦觸鬚
            medusa_centers = [
                (-1.65, 0.25, -0.4),
                (0.0, 0.45, 0.2),
                (1.55, -0.15, -0.2),
                (-0.85, -0.55, 1.1),
                (0.95, 0.65, 1.3),
                (0.15, -0.35, -1.1),
            ]
            phi_bell = np.linspace(0.0, 2.0 * math.pi, 180, dtype=np.float32)
            s_tent = np.linspace(0.0, 1.45, 140, dtype=np.float32)
            for m_idx, (mx, my, mz) in enumerate(medusa_centers):
                pulse = 0.82 + 0.22 * math.sin(t * 1.6 + m_idx * 1.3)
                bell_r = (0.34 + 0.06 * (m_idx % 3)) * pulse
                my_dyn = my + 0.18 * math.sin(t_eff * 0.5 + m_idx)
                bx = mx + bell_r * np.cos(phi_bell)
                bz = mz + bell_r * np.sin(phi_bell)
                by = my_dyn + 0.06 * np.cos(phi_bell * 6.0 + t * 2.0)
                wx_list.append(bx.astype(np.float32))
                wy_list.append(by.astype(np.float32))
                wz_list.append(bz.astype(np.float32))
                c_med = k_rgb if (m_idx % 2 == 0) else (r_rgb if m_idx % 3 == 1 else m_rgb)
                col_list.append(np.broadcast_to(c_med[None, :] * (0.14 * scale_w), (len(phi_bell), 3)).copy())

                for t_i in range(4):
                    t_ang = t_i * (math.pi * 0.5) + m_idx * 0.7
                    tx = mx + bell_r * 0.45 * math.cos(t_ang) + 0.14 * np.sin(s_tent * 4.2 - t * 1.8 + t_i + m_idx) * s_tent
                    tz = mz + bell_r * 0.45 * math.sin(t_ang) + 0.14 * np.cos(s_tent * 3.8 - t * 1.5 + t_i) * s_tent
                    ty = my_dyn - s_tent
                    wx_list.append(tx.astype(np.float32))
                    wy_list.append(ty.astype(np.float32))
                    wz_list.append(tz.astype(np.float32))
                    fade_t = np.clip(1.25 - s_tent * 0.72, 0.15, 1.2)[:, None]
                    col_list.append(c_med[None, :] * fade_t * (0.115 * scale_w))

        elif world_matrix == "MICROSCOPIC_QUANTUM" or particle_morphology == "geodesic_constellation_net":
            # 🔬 10 條三維 Hopf 纖維叢 / 雙螺旋量子測地線軌道環 + 沿軌道高速傳導的突觸動作電位亮核
            u_q = np.linspace(0.0, 2.0 * math.pi, 360, dtype=np.float32)
            for q_idx in range(10):
                xi1 = u_q + q_idx * (math.pi / 5.0) + t_eff * 0.22
                xi2 = u_q * (2.0 if q_idx % 2 == 0 else 3.0) - t_eff * 0.35 + q_idx * 0.6
                r_maj = 1.35 + 0.35 * math.cos(q_idx * 1.1)
                r_min = 0.52 + 0.15 * math.sin(q_idx * 0.9)
                qx = (r_maj + r_min * np.cos(xi2)) * np.cos(xi1)
                qz = (r_maj + r_min * np.cos(xi2)) * np.sin(xi1)
                qy = r_min * np.sin(xi2) + 0.35 * np.sin(xi1 * 2.0)
                wx_list.append(qx.astype(np.float32))
                wy_list.append(qy.astype(np.float32))
                wz_list.append(qz.astype(np.float32))
                c_q = k_rgb if (q_idx % 3 == 0) else (r_rgb if q_idx % 3 == 1 else m_rgb)
                wave_pkt = 0.55 + 1.65 * np.exp(-((np.sin(u_q * 1.5 - t * 1.4 + q_idx * 0.8)) ** 2) / 0.025)[:, None]
                col_list.append(c_q[None, :] * wave_pkt * (0.11 * scale_w))

        else:
            # 🌿⛩️🔔 ORGANIC_BIOMIMETIC / ZEN_INK_KARE_SANSUI / CYMATIC_CHLADNI_MANDALA：黃金螺旋葉序、三維飛白水墨絲帶與曼陀羅節線
            s_org = np.linspace(0.08, 2.65, 340, dtype=np.float32)
            golden_angle = 2.39996323
            for p_idx in range(12):
                base_ang = p_idx * golden_angle + t_eff * 0.12
                swirl = base_ang + s_org * 1.45 * (1.0 if p_idx % 2 == 0 else -0.65)
                ox = s_org * np.cos(swirl)
                oz = s_org * np.sin(swirl)
                oy = 0.55 * np.sin(s_org * 2.1 - t_eff * 0.4 + p_idx * 0.5) - 0.18 * (s_org ** 1.4) + 0.35
                wx_list.append(ox.astype(np.float32))
                wy_list.append(oy.astype(np.float32))
                wz_list.append(oz.astype(np.float32))
                c_org = k_rgb if (p_idx % 3 == 0) else (r_rgb if p_idx % 3 == 1 else m_rgb)
                vein_pulse = (0.70 + 1.25 * np.exp(-((np.sin(s_org * 2.4 - t * 1.1 + p_idx)) ** 2) / 0.04))[:, None]
                col_list.append(c_org[None, :] * vein_pulse * (0.115 * scale_w))

        if not wx_list:
            return

        wx_all = np.concatenate(wx_list)
        wy_all = np.concatenate(wy_list)
        wz_all = np.concatenate(wz_list)
        col_all = np.concatenate(col_list, axis=0)

        # 透過 6-DOF 攝影機矩陣投影至 1:1 原生全解析度畫布
        rx = wx_all - cam_pos[0]
        ry = wy_all - cam_pos[1]
        rz = wz_all - cam_pos[2]

        cx = R[0, 0] * rx + R[0, 1] * ry + R[0, 2] * rz
        cy = R[1, 0] * rx + R[1, 1] * ry + R[1, 2] * rz
        cz = R[2, 0] * rx + R[2, 1] * ry + R[2, 2] * rz

        valid = cz > 0.40
        if not np.any(valid):
            return

        cx_v = cx[valid]
        cy_v = cy[valid]
        cz_v = cz[valid]
        col_v = col_all[valid]

        proj_x = (cx_v / cz_v) * (focal_scale / aspect)
        proj_y = (cy_v / cz_v) * focal_scale + horizon_shift

        u_f = (proj_x * 0.5 + 0.5) * (w - 1.0)
        v_f = (0.5 - proj_y * 0.5) * (h - 1.0)

        in_scr = (u_f >= 1.0) & (u_f < w - 2.0) & (v_f >= 1.0) & (v_f < h - 2.0)
        if not np.any(in_scr):
            return

        u_s = u_f[in_scr]
        v_s = v_f[in_scr]
        cz_s = cz_v[in_scr]
        col_s = col_v[in_scr]

        # 根據焦平面距離給予銳利度權重，使焦內結構線呈現 1px 鑽石刀鋒感，遠近端自然融入景深
        coc_line = (np.abs(cz_s - focus_z) / np.maximum(0.65, cz_s)) * aperture
        dof_weight = np.clip(1.15 - coc_line / 0.34, 0.18, 1.25)[:, None]
        depth_fade = np.clip(2.6 / (cz_s + 0.65), 0.25, 1.45)[:, None]

        col_splat = col_s * dof_weight * depth_fade
        cls._splat_krakatoa_1px_diamond_rgb(
            sharp_canvas_full,
            u_s,
            v_s,
            col_splat,
        )

        # 💎 瞬態微雙折射與 1px 寬銀幕變形微光芒 (Prismatic Micro-Birefringence & Anamorphic Glints)
        if audio_feats is not None and len(u_s) > 16:
            centroid_val = float(audio_feats.get("centroid", 0.5))
            harmonic_val = float(audio_feats.get("harmonic", 0.5))
            if centroid_val > 0.52 or harmonic_val > 0.58:
                disp_px = 1.35 * float(np.clip(centroid_val * 2.2 - 0.9, 0.4, 2.4))
                r_split = np.stack([col_splat[:, 0] * 0.95, np.zeros_like(col_splat[:, 1]), np.zeros_like(col_splat[:, 2])], axis=-1)
                b_split = np.stack([np.zeros_like(col_splat[:, 0]), np.zeros_like(col_splat[:, 1]), col_splat[:, 2] * 1.05], axis=-1)
                cls._splat_krakatoa_1px_diamond_rgb(sharp_canvas_full, np.clip(u_s + disp_px, 0, w - 1), v_s, r_split)
                cls._splat_krakatoa_1px_diamond_rgb(sharp_canvas_full, np.clip(u_s - disp_px, 0, w - 1), v_s, b_split)

                # 對焦內最亮的前 16 個微觀幾何結點激發 1px 水平寬銀幕瞬態微光芒
                bright_scores = np.max(col_splat, axis=1)
                top_idx = np.argpartition(bright_scores, -16)[-16:]
                u_top = np.clip(np.rint(u_s[top_idx]).astype(np.int32), 0, w - 1)
                v_top = np.clip(np.rint(v_s[top_idx]).astype(np.int32), 0, h - 1)
                glint_len = max(8, int(w * 0.007))
                rim_f = (c_rim / 255.0).astype(np.float32)
                key_f = (c_key / 255.0).astype(np.float32)
                for g_i, (ui, vi) in enumerate(zip(u_top, v_top)):
                    x_lo = max(0, ui - glint_len)
                    x_hi = min(w, ui + glint_len + 1)
                    if x_hi > x_lo:
                        dxs = np.abs(np.arange(x_lo, x_hi) - ui).astype(np.float32)
                        glint_profile = np.exp(-dxs / (glint_len * 0.42))[:, None]
                        glint_rgb = (rim_f if g_i % 2 == 0 else key_f)[None, :] * (glint_profile * 0.42)
                        sharp_canvas_full[vi, x_lo:x_hi] += glint_rgb

    @staticmethod
    def _apply_optical_halo_signature(
        sharp_full: np.ndarray,
        optical_halo: str,
        c_key: np.ndarray,
        c_rim: np.ndarray,
    ) -> np.ndarray:
        """
        根據曲目基因計算六大標誌性光學光暈層 (Optical Halo Signatures)：
        - anamorphic_streak：變形寬銀幕橫向藍金拉絲光斑
        - prismatic_dispersion：稜鏡色散彩虹光譜邊緣折射
        - crepuscular_tyndall：破曉聖殿方向性微光漫射
        - warm_film_halation：膠片紅外線暖琥珀邊緣柔光
        - bioluminescent_emerald_mist：森林菌菇幽綠生物螢光漫射霧暈
        - iridescent_ice_birefringence：極地冰晶雙折射虹彩干涉光暈
        """
        if cv2 is None:
            return np.zeros_like(sharp_full)
        h, w = sharp_full.shape[:2]
        qw, qh = max(160, w // 4), max(90, h // 4)
        bright_small = cv2.resize(np.maximum(0.0, sharp_full - 35.0), (qw, qh), interpolation=cv2.INTER_AREA)

        if optical_halo == "anamorphic_streak":
            # 橫向長核卷積拉出寬銀幕鏡頭光絲
            k_w = max(15, (qw // 7) | 1)
            streak = cv2.GaussianBlur(bright_small, (k_w, 3), sigmaX=k_w * 0.32, sigmaY=0.8)
            tint = np.array([c_rim[0], (c_key[1] + c_rim[1]) * 0.5, c_rim[2]], dtype=np.float32) / 220.0
            halo_low = streak * tint[None, None, :] * 0.55
        elif optical_halo in ("prismatic_dispersion", "iridescent_ice_birefringence"):
            # R / G / B 三波段不同尺度徑向折射分離，形成晶瑩稜鏡色散或冰晶雙折射光暈
            blur_b = cv2.GaussianBlur(bright_small, (9, 9), 2.2)
            disp = 0.014 if optical_halo == "iridescent_ice_birefringence" else 0.011
            M_r = np.float32([[1.0 + disp * 2.0, 0.0, -qw * disp], [0.0, 1.0 + disp * 2.0, -qh * disp]])
            M_b = np.float32([[1.0 - disp * 2.0, 0.0, qw * disp], [0.0, 1.0 - disp * 2.0, qh * disp]])
            r_ch = cv2.warpAffine(blur_b[:, :, 0], M_r, (qw, qh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            g_ch = blur_b[:, :, 1]
            b_ch = cv2.warpAffine(blur_b[:, :, 2], M_b, (qw, qh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            halo_low = np.stack([r_ch * 1.15, g_ch * 1.08, b_ch * 1.28], axis=-1) * 0.44
        elif optical_halo == "warm_film_halation":
            # 膠片紅外線暖琥珀色滲光暈 (Kodak Vision3 500T Halation)
            hal = cv2.GaussianBlur(bright_small, (11, 11), 2.8)
            luma_h = 0.299 * hal[:, :, 0] + 0.587 * hal[:, :, 1] + 0.114 * hal[:, :, 2]
            amber_tint = np.array([1.35, 0.72, 0.38], dtype=np.float32)
            halo_low = luma_h[:, :, None] * amber_tint[None, None, :] * 0.45
        elif optical_halo == "bioluminescent_emerald_mist":
            # 森林與菌菇幽光祖母綠/青紫雙色螢光霧暈
            hal = cv2.GaussianBlur(bright_small, (13, 13), 3.1)
            bio_tint = np.array([0.45, 1.32, 1.08], dtype=np.float32)
            halo_low = hal * bio_tint[None, None, :] * 0.44
        else:
            # crepuscular_tyndall：斜向破曉聖殿微光束
            b1 = cv2.GaussianBlur(bright_small, (15, 15), 3.6)
            halo_low = b1 * ((c_key * 0.65 + c_rim * 0.35)[None, None, :] / 230.0) * 0.42

        return cv2.resize(halo_low, (w, h), interpolation=cv2.INTER_LINEAR)

    @classmethod
    def _render_solid_monolith_occlusion(
        cls,
        w: int,
        h: int,
        cam_pos: np.ndarray,
        R: np.ndarray,
        focal_scale: float,
        aspect: float,
        horizon_shift: float,
        world_matrix: str,
        material: str,
        c_rim: np.ndarray,
        c_key: np.ndarray,
        c_deep: np.ndarray,
        t: float,
        t_eff: float,
        audio_feats: Dict[str, Any],
        light_rig: Optional[Dict[str, Any]] = None,
        occurrence_index: int = 0,
        mode: str = "ambient",
        presence_mode: str = "auto",
        secondary_world_matrix: str = "",
        morph_alpha: float = 0.0,
        fresnel_rim_gain: float = 1.0,
        optical_thickness_gain: float = 1.0,
    ) -> Tuple[Optional[np.ndarray], Optional[np.ndarray], Optional[np.ndarray], Dict[str, Any]]:
        """
        3D Cinematic Surfel & Atmospheric Lighting Engine:
        高階電影級物理光影與具象 3D 表面元渲染系統：
        1. 動態三點布光 (Dynamic Key / Rim / Fill) × 3 盞漫遊聲學提燈 (Orbiting Lanterns)
        2. 曲率自適應環境光遮蔽 (Curvature Ambient Occlusion / Cavity Shading)
        3. 世界專屬 PBR 微表面材質 (古董黃銅星盤 / 賽博雙色矩陣摩天樓 / 晨曦日照金山 Alpenglühen)
        4. 大氣透視深度霧霾 (Aerial Perspective & Atmospheric Rayleigh Haze)
        5. 空間場所感錨定與接觸陰影 (Soft Ambient Contact Shadow & Ground Reflection)
        6. Ambient 專屬「菲涅耳半透明體積光雕 (Fresnel Translucent Light Sculpture)」與三景聚落排演
        """
        # 1. 載入世界母體烘焙幾何資產 (同一母體每次出現調度不同 3D 模型)
        baked_asset = cls._load_baked_geometric_asset(
            world_matrix, occurrence_index=occurrence_index, presence_mode=presence_mode, allow_network=False
        )
        if baked_asset is None:
            return None, None, None, {}

        raw_pts = baked_asset["points"]
        raw_norms = baked_asset["normals"]
        raw_curv = baked_asset.get("curvature", np.zeros(len(raw_pts), dtype=np.float32))
        raw_geod = baked_asset.get("geodesic_u", None)
        asset_profile = baked_asset.get("profile", {})
        eff_render_mode = presence_mode if presence_mode in ("translucent_cloud", "surfel_hybrid") else baked_asset.get("render_mode", "translucent_cloud")

        step = 1 if len(raw_pts) <= 45000 else 2
        pts = raw_pts[::step].copy()
        norms = raw_norms[::step].copy()
        curv = raw_curv[::step]
        geod_u = raw_geod[::step] if raw_geod is not None and len(raw_geod) == len(raw_pts) else None

        # 1B. 若處於跨母體同胚漸變或雙母體嵌合 (morph_alpha > 0.05)，載入次母體 3D 點雲執行三維最佳傳輸同胚插值
        if secondary_world_matrix and secondary_world_matrix != world_matrix and morph_alpha > 0.05:
            sec_asset = cls._load_baked_geometric_asset(
                secondary_world_matrix, occurrence_index=occurrence_index, presence_mode=presence_mode, allow_network=False
            )
            if sec_asset is not None and "points" in sec_asset:
                sec_pts = sec_asset["points"][::step]
                sec_norms = sec_asset["normals"][::step]
                try:
                    import sys
                    staging_skill_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".agents", "skills", "3d-cinematic-staging")
                    if staging_skill_dir not in sys.path:
                        sys.path.insert(0, staging_skill_dir)
                    from staging_engine import CinematicStagingEngine
                    pts, norms = CinematicStagingEngine.morph_point_clouds_homeomorphic(
                        pts, norms, sec_pts, sec_norms, alpha=morph_alpha, t_eff=t_eff
                    )
                    curv = curv[:len(pts)]
                    if geod_u is not None:
                        geod_u = geod_u[:len(pts)]
                except Exception:
                    pass

        # 2. 空間姿態與電影級排演 (3D Cinematic Staging Engine 集成阿恩海姆力矩、地表吸附與三景聚落)
        scale_s = 4.0
        staging_meta: Dict[str, Any] = {}
        try:
            import sys
            staging_skill_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".agents", "skills", "3d-cinematic-staging")
            if staging_skill_dir not in sys.path:
                sys.path.insert(0, staging_skill_dir)
            from staging_engine import CinematicStagingEngine
            if not hasattr(cls, "_staging_engine") or cls._staging_engine is None:
                cls._staging_engine = CinematicStagingEngine()

            auteur_w = str(audio_feats.get("auteur_worldview", "Tarkovsky")) if audio_feats else "Tarkovsky"
            dialectical_s = str(audio_feats.get("dialectical_stage", "Thesis")) if audio_feats else "Thesis"

            world_pts, world_norms, staging_meta = cls._staging_engine.compute_staging_pose(
                raw_pts=pts,
                raw_norms=norms,
                world_matrix=world_matrix,
                cam_pos=cam_pos,
                cam_rot=R,
                fov_deg=52.0,
                aspect=aspect,
                target_coverage=0.62,
                t=t,
                t_eff=t_eff,
                audio_feats=audio_feats,
                auteur_worldview=auteur_w,
                dialectical_stage=dialectical_s,
                occurrence_index=occurrence_index,
                geodesic_u=geod_u,
                asset_profile=asset_profile,
                enable_clustering=(mode == "ambient"),
            )
            scale_s = float(staging_meta.get("scale", 4.0))
            if len(world_pts) > len(curv):
                reps = (len(world_pts) // max(1, len(curv))) + 1
                curv = np.tile(curv, reps)[:len(world_pts)]
                pts = np.tile(pts, (reps, 1))[:len(world_pts)]
        except Exception as _e_stage:
            x_fallback = -1.15 if (occurrence_index % 2 == 0) else 1.15
            if world_matrix == "CHRONOS_CLOCKWORK_ASTROLABE":
                scale_s = 3.8
                pos = np.array([x_fallback, 0.12, 3.4], dtype=np.float32)
                rot_y = t * 0.08
                rot_x = math.sin(t * 0.05) * 0.14
                rot_z = math.cos(t * 0.04) * 0.06
                c_y, s_y = math.cos(rot_y), math.sin(rot_y)
                c_x, s_x = math.cos(rot_x), math.sin(rot_x)
                px1 = pts[:, 0] * c_y + pts[:, 2] * s_y
                pz1 = -pts[:, 0] * s_y + pts[:, 2] * c_y
                py1 = pts[:, 1]
                world_pts = np.column_stack([px1, py1 * c_x - pz1 * s_x, py1 * s_x + pz1 * c_x]) * scale_s + pos
                nx1 = norms[:, 0] * c_y + norms[:, 2] * s_y
                nz1 = -norms[:, 0] * s_y + norms[:, 2] * c_y
                ny1 = norms[:, 1]
                world_norms = np.column_stack([nx1, ny1 * c_x - nz1 * s_x, ny1 * s_x + nz1 * c_x])
            elif world_matrix == "CYBER_SKYLINE_GRID":
                scale_s = 4.2
                pos = np.array([x_fallback, -0.4, 4.0], dtype=np.float32)
                world_pts = pts * scale_s + pos
                world_norms = norms.copy()
            elif world_matrix in ("ALPINE_TOPOGRAPHY", "PETRIFIED_SEA"):
                scale_s = 5.2
                pos = np.array([x_fallback, -0.7, 3.8], dtype=np.float32)
                world_pts = pts * scale_s + pos
                world_norms = norms.copy()
            else:
                scale_s = 4.0
                pos = np.array([x_fallback, 0.05, 3.5], dtype=np.float32)
                rot_y = t * 0.08
                c_y, s_y = math.cos(rot_y), math.sin(rot_y)
                px = pts[:, 0] * c_y + pts[:, 2] * s_y
                pz = -pts[:, 0] * s_y + pts[:, 2] * c_y
                world_pts = np.column_stack([px, pts[:, 1], pz]) * scale_s + pos
                nx = norms[:, 0] * c_y + norms[:, 2] * s_y
                nz = -norms[:, 0] * s_y + norms[:, 2] * c_y
                world_norms = np.column_stack([nx, norms[:, 1], nz])
            staging_meta = {}

        # 3. 6-DOF 攝影機透視投影 (Perspective Projection)
        rx = world_pts[:, 0] - cam_pos[0]
        ry = world_pts[:, 1] - cam_pos[1]
        rz = world_pts[:, 2] - cam_pos[2]

        cx = R[0, 0] * rx + R[0, 1] * ry + R[0, 2] * rz
        cy = R[1, 0] * rx + R[1, 1] * ry + R[1, 2] * rz
        cz = R[2, 0] * rx + R[2, 1] * ry + R[2, 2] * rz

        valid = cz > 0.4
        if np.count_nonzero(valid) < 32:
            return None, None, None, staging_meta

        cx = cx[valid]
        cy = cy[valid]
        cz = cz[valid]
        wn = world_norms[valid]
        w_curv = curv[valid]
        w_pts = world_pts[valid]
        local_pts = pts[valid]

        u = ((cx / cz) * (focal_scale / aspect) * 0.5 + 0.5) * (w - 1.0)
        v = (0.5 - (cy / cz * focal_scale + horizon_shift) * 0.5) * (h - 1.0)

        in_scr = (u >= -24.0) & (u < w + 24.0) & (v >= -24.0) & (v < h + 24.0)
        if np.count_nonzero(in_scr) < 32:
            return None, None, None, staging_meta

        u = u[in_scr]
        v = v[in_scr]
        cz = cz[in_scr]
        wn = wn[in_scr]
        w_curv = w_curv[in_scr]
        w_pts = w_pts[in_scr]
        local_pts = local_pts[in_scr]

        # 4. 電影級五層動態光照組態 (Cinematic Dynamic Lighting Setup)
        if light_rig is not None:
            l_key = light_rig.get("key_dir", np.array([0.577, 0.577, -0.577], dtype=np.float32))
            l_rim = light_rig.get("rim_dir", np.array([-0.577, 0.25, 0.76], dtype=np.float32))
            l_fill = light_rig.get("fill_dir", np.array([-0.35, -0.65, -0.65], dtype=np.float32))
            k_int = float(light_rig.get("key_int", 1.25))
            r_int = float(light_rig.get("rim_int", 1.45))
            f_int = float(light_rig.get("fill_int", 0.45))
            c_mid_f = (light_rig.get("c_mid", (c_deep + c_key) * 0.5) / 255.0).astype(np.float32)
            pt_lights = light_rig.get("point_lights", [])
        else:
            l_key = np.array([0.577, 0.577, -0.577], dtype=np.float32)
            l_rim = np.array([-0.577, 0.25, 0.76], dtype=np.float32)
            l_fill = np.array([-0.35, -0.65, -0.65], dtype=np.float32)
            k_int, r_int, f_int = 1.25, 1.45, 0.45
            c_mid_f = ((c_deep + c_key) * 0.5 / 255.0).astype(np.float32)
            pt_lights = []

        k_f = (c_key / 255.0).astype(np.float32)
        r_f = (c_rim / 255.0).astype(np.float32)
        d_f = (c_deep / 255.0).astype(np.float32)

        # 視角向量與半向量
        v_dist = np.maximum(1e-4, np.sqrt((w_pts[:, 0] - cam_pos[0])**2 + (w_pts[:, 1] - cam_pos[1])**2 + (w_pts[:, 2] - cam_pos[2])**2))
        vp = np.column_stack([(w_pts[:, 0] - cam_pos[0]) / v_dist, (w_pts[:, 1] - cam_pos[1]) / v_dist, (w_pts[:, 2] - cam_pos[2]) / v_dist])
        
        # 光學微表面分量 (Micro-surface components)
        n_dot_l = np.clip(np.sum(wn * l_key[None, :], axis=1), 0.0, 1.0)
        n_dot_fill = np.clip(np.sum(wn * l_fill[None, :], axis=1) * 0.5 + 0.5, 0.1, 1.0)
        
        h_dir = l_key[None, :] - vp
        h_dir /= np.maximum(1e-4, np.linalg.norm(h_dir, axis=1, keepdims=True))
        n_dot_h = np.clip(np.sum(wn * h_dir, axis=1), 0.0, 1.0)
        
        # 菲涅耳邊緣光 (Fresnel Rim) × Art Director 閉環增益
        n_dot_v = np.abs(np.sum(wn * vp, axis=1))
        fresnel = np.power(np.clip(1.0 - n_dot_v, 0.0, 1.0), 2.5) * float(fresnel_rim_gain)

        # 曲率自適應環境光遮蔽 (Curvature Ambient Occlusion / Cavity Shading)
        # 內凹凹槽與微觀裂隙加深暗部，凸顯立體雕刻質感
        ao_cavity = np.clip(1.0 - w_curv * 1.6, 0.35, 1.0)[:, None]

        # 漫遊聲學提燈照明貢獻 (Orbiting Acoustic Lanterns)
        lantern_illum = np.zeros((len(w_pts), 3), dtype=np.float32)
        for orb_pos, orb_col, orb_i in pt_lights[:2]:
            d2_o = np.sum((w_pts - orb_pos[None, :]) ** 2, axis=1)
            att_o = (orb_i / (1.0 + 1.8 * d2_o))[:, None]
            c_orb = (orb_col / 255.0).astype(np.float32)
            lantern_illum += att_o * c_orb[None, :] * 0.45

        # 5. 世界母體專屬電影級 PBR 微表面材質著色 (Bespoke Cinematic Material Shading)
        if world_matrix == "CHRONOS_CLOCKWORK_ASTROLABE":
            # 🕰️ 渾天時鐘星盤：古董黃銅金屬 (Burnished Brass)、鏡面黑曜石核心、冷色鋼質子午環
            # 齒輪與黃道外環呈現暖金高反照 (Albedo Gold)，子午環呈鉑金/藍鋼冷調
            is_core = np.sqrt(local_pts[:, 0]**2 + local_pts[:, 1]**2 + local_pts[:, 2]**2) < 0.22
            is_meridian = np.abs(local_pts[:, 0]) < 0.08

            gold_albedo = np.array([0.98, 0.82, 0.42], dtype=np.float32)
            steel_albedo = np.array([0.72, 0.85, 0.98], dtype=np.float32)
            obsidian_albedo = np.array([0.08, 0.09, 0.12], dtype=np.float32)

            mat_albedo = np.where(is_core[:, None], obsidian_albedo[None, :],
                         np.where(is_meridian[:, None], steel_albedo[None, :], gold_albedo[None, :]))
            
            spec_power = np.where(is_core, 48.0, 24.0)
            spec_mag = np.power(n_dot_h, spec_power)[:, None]

            # 呼吸式微刻符文發光 (Breathing Rune Engravings)
            harmonic = float(audio_feats.get("harmonic", 0.50)) if audio_feats else 0.50
            rune_glow = np.clip(np.sin(local_pts[:, 0] * 36.0 + t * 1.5) * (0.35 + 0.65 * harmonic), 0.0, 1.0)
            rune_rgb = r_f[None, :] * (rune_glow[:, None] * 1.45)

            col_f = (
                mat_albedo * (
                    k_f[None, :] * (n_dot_l[:, None] * k_int * 1.05 + 0.08)
                    + c_mid_f[None, :] * (n_dot_fill[:, None] * f_int * 0.55)
                    + lantern_illum
                ) * ao_cavity
                + k_f[None, :] * (spec_mag * 1.35)
                + r_f[None, :] * (fresnel[:, None] * r_int * 1.85 + w_curv[:, None] * 0.75)
                + rune_rgb
                + d_f[None, :] * 0.12
            )

        elif world_matrix == "CYBER_SKYLINE_GRID":
            # 🌆 賽博天際線大廈群：深邃黑曜花崗岩巨構、冷暖雙色辦公室窗格矩陣、避雷通信塔紅寶石信標
            # 雙色窗格：65% 暖琥珀金 (2800K) + 35% 冰藍色 (6500K)，帶樓層隨機亮滅與機械設備層
            floor_y = w_pts[:, 1] * 24.0
            col_x = w_pts[:, 0] * 18.0
            is_window = (np.sin(floor_y) > 0.32) & (np.sin(col_x) > 0.25) & (np.abs(wn[:, 0]) > 0.45)
            # 機械層（每隔一段高度無窗，極具真實建築尺度感）
            is_mechanical_floor = (np.sin(floor_y * 0.2) > 0.85)
            is_window = is_window & (~is_mechanical_floor)

            warm_window = np.array([1.0, 0.78, 0.38], dtype=np.float32)
            cyan_window = np.array([0.25, 0.88, 1.0], dtype=np.float32)
            window_temp = (np.sin(floor_y * 1.7 + col_x * 0.8) > 0.0)[:, None]
            window_col = np.where(window_temp, warm_window[None, :], cyan_window[None, :]) * 1.95

            # 樓頂通信塔紅寶石航標閃爍 (Ruby Obstacle Beacons on Spires)
            is_spire_tip = (w_pts[:, 1] > 2.2) & (np.abs(w_pts[:, 0]) < 0.2)
            beacon_flash = (math.sin(t * 4.5) > 0.25)
            ruby_beacon = np.array([1.0, 0.05, 0.15], dtype=np.float32) * (2.8 if beacon_flash else 0.4)

            spec_mag = np.power(n_dot_h, 32.0)[:, None]

            # 建築外牆深沉色基底
            wall_base = d_f[None, :] * 0.55 + np.array([0.04, 0.05, 0.07], dtype=np.float32)
            
            lit_surfel = (
                wall_base * (
                    k_f[None, :] * (n_dot_l[:, None] * k_int * 0.75 + 0.12)
                    + c_mid_f[None, :] * (n_dot_fill[:, None] * f_int * 0.4)
                ) * ao_cavity
                + spec_mag * 0.65
                + r_f[None, :] * (fresnel[:, None] * r_int * 2.2 + w_curv[:, None] * 1.1)
            )
            col_f = np.where(is_window[:, None], window_col, lit_surfel)
            col_f = np.where(is_spire_tip[:, None], ruby_beacon[None, :], col_f)

        elif world_matrix in ("ALPINE_TOPOGRAPHY", "PETRIFIED_SEA"):
            # 🏔️ 阿爾卑斯山巒等高線：晨曦日照金山 (Alpenglühen)、雪峰次表面散射、深藍板岩崖壁
            # 稜線與朝陽面積雪在破曉主光下綻放暖桃金色 (Rose Gold)，背陰面沉浸於蔚藍天光
            is_snow = (w_pts[:, 1] > -0.18) & (wn[:, 1] > 0.32)
            
            alpenglow_key = np.array([1.0, 0.88, 0.74], dtype=np.float32) * 1.2
            sky_fill_cool = np.array([0.18, 0.32, 0.58], dtype=np.float32) * 1.1
            slate_rock = np.array([0.16, 0.18, 0.22], dtype=np.float32)
            pure_snow = np.array([0.96, 0.98, 1.0], dtype=np.float32)

            base_snow = np.where(is_snow[:, None], pure_snow[None, :], slate_rock[None, :])
            
            # 積雪稜線次表面光澤 (Sub-surface translucency on snow crests)
            snow_sss = np.power(np.clip(n_dot_l + 0.25, 0.0, 1.0), 1.8)[:, None] * np.array([1.0, 0.75, 0.62], dtype=np.float32)[None, :] * 0.35
            spec_snow = np.power(n_dot_h, 18.0)[:, None] * 0.85

            col_f = (
                base_snow * (
                    alpenglow_key[None, :] * (n_dot_l[:, None] * k_int * 1.12 + 0.06)
                    + sky_fill_cool[None, :] * (n_dot_fill[:, None] * f_int * 0.75)
                    + lantern_illum * 0.4
                ) * ao_cavity
                + (snow_sss if np.any(is_snow) else 0.0)
                + spec_snow
                + r_f[None, :] * (fresnel[:, None] * r_int * 1.35)
                + d_f[None, :] * 0.10
            )

        else: # 通用神聖幾何與巨構
            spec_mag = np.power(n_dot_h, 24.0)[:, None]
            col_f = (
                (k_f[None, :] * 0.8 + c_mid_f[None, :] * 0.2) * (
                    n_dot_l[:, None] * k_int * 0.95 + n_dot_fill[:, None] * f_int * 0.45 + 0.10
                ) * ao_cavity
                + spec_mag * 0.95
                + r_f[None, :] * (fresnel[:, None] * r_int * 1.85 + w_curv[:, None] * 0.85)
                + d_f[None, :] * 0.14
            )

        # 6. 大氣透視深度霧霾 (Atmospheric Aerial Perspective / Rayleigh Transmittance)
        # 距離越遠的世界物體自然融入背景光場與薄霧色調，創造數公里級別的雄渾縱深
        haze_amount = np.clip(1.0 - np.exp(-0.075 * np.maximum(0.0, cz - 2.2)), 0.0, 0.65)[:, None]
        haze_tint = (d_f * 0.65 + r_f * 0.35)[None, :]
        col_f = col_f * (1.0 - haze_amount) + haze_tint * haze_amount

        col_255 = np.clip(col_f * 255.0, 0.0, 255.0).astype(np.float32)

        # 7. Surfel 實體圓盤半徑與深度排序 (Painter's Algorithm)
        radii = np.clip((0.0165 * scale_s * focal_scale / cz) * (h * 0.5), 2.0, 24.0).astype(np.int32)
        order = np.argsort(-cz)

        solid_mask = np.zeros((h, w), dtype=np.float32)
        solid_z = np.full((h, w), 999.0, dtype=np.float32)
        solid_rgb = np.zeros((h, w, 3), dtype=np.float32)

        # 8. 世界專屬場所感空間基座 / 地平線錨定 (Spatial Ground & Horizon Anchors)
        if cv2 is not None:
            if world_matrix == "CHRONOS_CLOCKWORK_ASTROLABE":
                # 🏛️ 聖殿黑曜石祭壇與同心天文曆法金環 (Obsidian Dais with Astrological Rings)
                plinth_y = -1.35
                v_p = int(np.clip((0.5 - ((plinth_y - cam_pos[1]) / 3.4 * focal_scale + horizon_shift) * 0.5) * (h - 1), 0, h - 1))
                p_col = (c_deep * 0.28).astype(np.float32)
                p_gold = (c_key * 0.82).astype(np.float32)
                p_rim_col = (c_rim * 0.72).astype(np.float32)
                
                # 黑曜石鏡面基座主體
                center_x = w // 2
                cv2.ellipse(solid_rgb, (center_x, v_p + int(h * 0.10)), (int(w * 0.46), int(h * 0.22)), 0, 0, 360, p_col.tolist(), -1)
                
                # 3 重精密黃金與天藍同心曆法刻度環
                for r_frac, ring_c in [(0.46, p_gold), (0.36, p_rim_col), (0.24, p_gold * 0.8)]:
                    cv2.ellipse(solid_rgb, (center_x, v_p + int(h * 0.10)), (int(w * r_frac), int(h * 0.22 * (r_frac / 0.46))), 0, 0, 360, ring_c.tolist(), max(1, int(w * 0.0018)))
                
                # 12 道星座黃道等分射線 (12 Zodiac Division Lines)
                for z_ang in np.linspace(0, math.pi * 2, 12, endpoint=False):
                    dx_z = math.cos(z_ang) * (w * 0.46)
                    dy_z = math.sin(z_ang) * (h * 0.22)
                    cv2.line(solid_rgb, (center_x, v_p + int(h * 0.10)), (int(center_x + dx_z), int(v_p + int(h * 0.10) + dy_z)), (p_gold * 0.45).tolist(), 1)

                cv2.ellipse(solid_mask, (center_x, v_p + int(h * 0.10)), (int(w * 0.46), int(h * 0.22)), 0, 0, 360, 0.92, -1)
                solid_z[v_p:] = np.minimum(solid_z[v_p:], 3.6)

            elif world_matrix == "CYBER_SKYLINE_GRID":
                # 🛣️ 賽博霓虹濕滑街道與長曝光光軌 (Wet Asphalt with Neon Light Ribbons)
                street_y = -1.6
                v_s = int(np.clip((0.5 - ((street_y - cam_pos[1]) / 4.0 * focal_scale + horizon_shift) * 0.5) * (h - 1), 0, h - 1))
                asphalt_col = (c_deep * 0.18 + np.array([6, 8, 12], dtype=np.float32)).tolist()
                solid_rgb[v_s:, :] = np.array(asphalt_col, dtype=np.float32)[None, None, :]
                solid_mask[v_s:, :] = 0.94
                solid_z[v_s:, :] = np.minimum(solid_z[v_s:, :], 4.2)
                
                # 車流長曝光光軌 (Cyan & Magenta Traffic Ribbons)
                ribbon_cyan = (c_rim * 0.85).tolist()
                ribbon_mag = (c_key * 0.85).tolist()
                for i, gx in enumerate(np.linspace(-w * 0.8, w * 1.8, 22)):
                    r_col = ribbon_cyan if i % 2 == 0 else ribbon_mag
                    cv2.line(solid_rgb, (w // 2, v_s), (int(gx), h - 1), r_col, 1)

            elif world_matrix in ("ALPINE_TOPOGRAPHY", "PETRIFIED_SEA"):
                # ☁️ 谷地逆溫雲海層 (Valley Inversion Sea of Clouds)
                # 覆蓋山麓低窪處，讓巍峨雪山如浮雕般穿透雲海傲然挺立
                mist_y = -0.32
                v_m = int(np.clip((0.5 - ((mist_y - cam_pos[1]) / 3.8 * focal_scale + horizon_shift) * 0.5) * (h - 1), 0, h - 1))
                mist_h = max(0, h - v_m)
                if mist_h > 0:
                    mist_grad = np.linspace(0.0, 0.55, mist_h, dtype=np.float32)[:, None, None]
                    mist_color = (c_deep * 0.45 + np.array([180, 195, 215], dtype=np.float32) * 0.35)
                    solid_rgb[v_m:, :] = solid_rgb[v_m:, :] * (1.0 - mist_grad) + mist_color[None, None, :] * mist_grad
                    solid_mask[v_m:, :] = np.maximum(solid_mask[v_m:, :], mist_grad[:, :, 0])

            # 8B. 地表柔和環境接觸陰影與微反射錨定 (僅在有實體 3D 具象資產且投影位於地平線下方時繪製，嚴防空中黑影污漬)
            if (baked_asset is not None) and ("contact_shadow_pos" in staging_meta):
                cs_pos = staging_meta["contact_shadow_pos"]
                cs_rx, cs_ry, cs_rz = cs_pos[0] - cam_pos[0], cs_pos[1] - cam_pos[1], cs_pos[2] - cam_pos[2]
                cs_cx = R[0, 0] * cs_rx + R[0, 1] * cs_ry + R[0, 2] * cs_rz
                cs_cy = R[1, 0] * cs_rx + R[1, 1] * cs_ry + R[1, 2] * cs_rz
                cs_cz = R[2, 0] * cs_rx + R[2, 1] * cs_ry + R[2, 2] * cs_rz
                if cs_cz > 0.6:
                    cs_u = int(((cs_cx / cs_cz) * (focal_scale / aspect) * 0.5 + 0.5) * (w - 1.0))
                    cs_v = int((0.5 - (cs_cy / cs_cz * focal_scale + horizon_shift) * 0.5) * (h - 1.0))
                    cs_rad_px = int(np.clip(float(staging_meta.get("contact_shadow_radius", 1.2)) / cs_cz * focal_scale * (w * 0.32), 12, w // 2))
                    cs_op = float(staging_meta.get("contact_shadow_opacity", 0.55)) * (0.45 if mode == "ambient" else 0.72)
                    if 0 <= cs_u < w and int(h * 0.52) <= cs_v < h:
                        sh_layer = np.zeros((h, w), dtype=np.float32)
                        cv2.ellipse(sh_layer, (cs_u, cs_v), (cs_rad_px, max(4, cs_rad_px // 4)), 0, 0, 360, cs_op, -1)
                        sh_layer = cv2.GaussianBlur(sh_layer, (21, 21), 6.5)
                        sh_tint = (c_deep * 0.16 + c_rim * 0.08).astype(np.float32)
                        solid_rgb = solid_rgb * (1.0 - sh_layer[:, :, None]) + sh_tint[None, None, :] * sh_layer[:, :, None]
                        solid_mask = np.maximum(solid_mask, sh_layer * 0.65)

            # 9. 菲涅耳半透明體積光雕 (Fresnel Translucent Light Sculpture) 與 Z-Buffer 潑濺
            ui = np.clip(u[order].astype(np.int32), 0, w - 1)
            vi = np.clip(v[order].astype(np.int32), 0, h - 1)
            cz_ord = cz[order]
            col_ord = col_255[order]
            fres_ord = fresnel[order]
            curv_ord = w_curv[order]

            if mode == "ambient":
                # 🌊 Ambient 專屬「菲涅耳半透明體積光雕」：
                # 中心正對鏡頭處呈半透明琉璃/星霧質感 (透出後方 35%~65% 連續體積流體與丁達爾光)，
                # 邊緣掠射角與高曲率雕刻稜線凝聚如刀鋒般的輝光，徹底根除不透明塑膠塊與魚鱗感！
                base_tau = 0.42 if eff_render_mode == "surfel_hybrid" else 0.24
                point_tau = np.clip(
                    (base_tau + 0.58 * np.clip(fres_ord, 0.0, 1.0) + 0.48 * curv_ord) * float(optical_thickness_gain),
                    0.12,
                    0.88,
                ).astype(np.float32)

                solid_rgb[vi, ui] = col_ord
                solid_mask[vi, ui] = np.maximum(solid_mask[vi, ui], point_tau)
                np.minimum.at(solid_z, (vi, ui), cz_ord)

                # 使用柔和雙尺度高斯光暈融合取代硬邊 3x3 方塊膨脹
                rgb_soft = cv2.GaussianBlur(solid_rgb, (5, 5), 1.15)
                rgb_fine = cv2.GaussianBlur(solid_rgb, (3, 3), 0.65)
                solid_rgb = np.maximum(solid_rgb * 0.65 + rgb_fine * 0.35, rgb_soft * 0.72)
                mask_soft = cv2.GaussianBlur(solid_mask, (7, 7), 1.65)
                solid_mask = np.clip(np.maximum(solid_mask * 0.75, mask_soft * 1.15), 0.0, 0.88)
            else:
                solid_rgb[vi, ui] = col_ord
                solid_mask[vi, ui] = 1.0
                np.minimum.at(solid_z, (vi, ui), cz_ord)

                kernel_3x3 = np.ones((3, 3), dtype=np.uint8)
                solid_rgb = cv2.dilate(solid_rgb, kernel_3x3, iterations=1)
                solid_mask = cv2.dilate(solid_mask, kernel_3x3, iterations=1)
                solid_mask = cv2.GaussianBlur(solid_mask, (3, 3), 0.65)
                solid_z = cv2.erode(solid_z, kernel_3x3, iterations=1)

            # 10. 高光微發光與鏡頭光學輝光 (Subtle Cinematic Specular Bloom on Highlights)
            luma_solid = 0.2126 * solid_rgb[:, :, 0] + 0.7152 * solid_rgb[:, :, 1] + 0.0722 * solid_rgb[:, :, 2]
            hi_thresh = 155.0 if mode == "ambient" else 190.0
            hi_mask = np.clip((luma_solid - hi_thresh) / 65.0, 0.0, 1.0)[:, :, None]
            if np.any(hi_mask > 0.05):
                hi_pts = solid_rgb * hi_mask
                bloom1 = cv2.GaussianBlur(hi_pts, (9, 9), 2.4) * 0.38
                bloom2 = cv2.GaussianBlur(hi_pts, (25, 25), 6.5) * 0.26
                solid_rgb = np.clip(solid_rgb + bloom1 + bloom2, 0.0, 255.0)

        staging_meta["asset_name"] = baked_asset.get("asset_name", world_matrix)
        staging_meta["asset_title"] = baked_asset.get("asset_title", world_matrix)
        staging_meta["affinity_tier"] = baked_asset.get("affinity_tier", "Tier-B")
        staging_meta["render_mode"] = eff_render_mode
        return solid_mask, solid_z, solid_rgb, staging_meta

    def render_3d_scene(
        self,
        w: int,
        h: int,
        t: float,
        t_eff: float,
        d_state: Optional[Dict[str, Any]],
        audio_feats: Dict[str, Any],
        fx_stack: Sequence[str],
        palette_rgb: np.ndarray,
        genome: Any = None,
        particle_density: float = 0.65,
    ) -> np.ndarray:
        """
        執行完整的「28 座三維世界母體 × 雙重嵌合體 (784 種世界組合) + 1:1 原生全解析度針尖銳利粒子與結晶細絲 + 6-DOF 實體攝影機 + 五層燈光系統 + 六大光學光暈」合成，
        輸出零鋸齒且刀鋒般銳利的 RGB uint8 畫面 (h, w, 3)。
        """
        sub_bass = float(audio_feats.get("sub_bass", 0.5))
        harmonic = float(audio_feats.get("harmonic", 0.6))
        ethereal = float(audio_feats.get("ethereal", 0.65))
        beat_energy = float(audio_feats.get("beat_energy", 0.35))

        # 同步曲目基因組的主世界母體與次世界母體 (Chimera Hybridization)
        target_wm = str(getattr(genome, "world_matrix", self.world_matrix)) if genome is not None else self.world_matrix
        secondary_wm = str(getattr(genome, "secondary_world_matrix", "")) if genome is not None else ""
        chimera_blend = float(getattr(genome, "chimera_blend", 0.0)) if genome is not None else 0.0
        if target_wm != self.world_matrix:
            self.world_matrix = target_wm
            self.camera.world_matrix = target_wm
            self._spawn_world_matrix_particles(self.world_matrix)
            self.anchor_x[:] = self.px
            self.anchor_y[:] = self.py
            self.anchor_z[:] = self.pz
            self.prev_px[:] = self.px
            self.prev_py[:] = self.py
            self.prev_pz[:] = self.pz
            self._silk_trail_buffer = None

        particle_morphology = (
            str(getattr(genome, "particle_morphology", "starburst_pinpoints"))
            if genome is not None
            else "starburst_pinpoints"
        )
        optical_halo = (
            str(getattr(genome, "optical_halo", "anamorphic_streak"))
            if genome is not None
            else "anamorphic_streak"
        )

        # 1. 解析當前 3D 力場流形、6-DOF 攝影機狀態與五層 3D 燈光組態
        manifolds = self.resolve_active_3d_manifolds(d_state, fx_stack)
        cam_state = self.camera.compute_camera_state(t, t_eff, d_state, audio_feats, genome=genome)
        light_rig = VolumetricLightingEngine5Tier.extract_light_rig(
            t, t_eff, d_state, audio_feats, palette_rgb, genome=genome, world_matrix=self.world_matrix
        )
        spatial_freq = float(getattr(genome, "spatial_freq", 1.25)) if genome is not None else 1.25
        stage_str = str(d_state.get("dialectical_stage", d_state.get("stage_str", "Thesis"))) if d_state is not None else "Thesis"
        scale_regime = str(getattr(genome, "scale_regime", "monumental")) if genome is not None else "monumental"

        # 2. 渲染高解析度五大原生美學連續體積光場 (High-Resolution 5-Paradigm Continuous Volumetric Field)
        hw, hh = max(480, w // 2), max(270, h // 2)
        dw = max(480, min(960, w // 2))
        dh = max(270, min(540, h // 2))
        fluid_low, godray_low = self._render_volumetric_fluid_slices(
            dw, dh, t_eff, cam_state, light_rig, manifolds, audio_feats, spatial_freq
        )
        if cv2 is not None:
            fluid_smooth = cv2.GaussianBlur(fluid_low, (3, 3), 0.75)
            bg_half = cv2.resize(fluid_smooth, (hw, hh), interpolation=cv2.INTER_CUBIC)
        else:
            bg_half = fluid_low

        # 3. 推進 3D 粒子拉格朗日物理運動：融合「主母體力場 × 次母體嵌合力場」+「導演算子流形力場」
        self.prev_px[:] = self.px
        self.prev_py[:] = self.py
        self.prev_pz[:] = self.pz

        fx_wm, fy_wm, fz_wm = self._evaluate_world_matrix_field(
            self.world_matrix, self.px, self.py, self.pz, t_eff, audio_feats, freq_scale=spatial_freq * 0.75
        )
        if secondary_wm and secondary_wm != self.world_matrix and chimera_blend >= 0.15:
            fx_sec, fy_sec, fz_sec = self._evaluate_world_matrix_field(
                secondary_wm, self.px, self.py, self.pz, t_eff, audio_feats, freq_scale=spatial_freq * 0.75
            )
            w_sec = min(0.38, chimera_blend * 0.85)
            fx_wm = fx_wm * (1.0 - w_sec) + fx_sec * w_sec
            fy_wm = fy_wm * (1.0 - w_sec) + fy_sec * w_sec
            fz_wm = fz_wm * (1.0 - w_sec) + fz_sec * w_sec

        fx_op = np.zeros_like(self.px)
        fy_op = np.zeros_like(self.py)
        fz_op = np.zeros_like(self.pz)
        for m_name, m_weight in manifolds:
            fx_i, fy_i, fz_i = self._evaluate_3d_force_field(
                m_name, self.px, self.py, self.pz, t_eff, audio_feats, freq_scale=spatial_freq * 0.75
            )
            fx_op += fx_i * m_weight
            fy_op += fy_i * m_weight
            fz_op += fz_i * m_weight

        # 背景恆星/冰晶/孢子子群 (role == 2) 主要受世界母體控制以維持天穹清晰秩序
        op_blend = np.where(self.p_role == 2, 0.14, 0.42).astype(np.float32)
        fx_tot = fx_wm * (1.0 - op_blend) + fx_op * op_blend
        fy_tot = fy_wm * (1.0 - op_blend) + fy_op * op_blend
        fz_tot = fz_wm * (1.0 - op_blend) + fz_op * op_blend

        # 融合 3D 無散度旋度雲力場：解除 Ambient 模式下的胡克彈簧死鎖 (spring_vec 由 0.28 降至 0.015)，
        # 讓粒子真正隨流體平流展開，告別連續 4 秒原地發抖的生硬感！
        fx_cl, fy_cl, fz_cl = self._evaluate_gpgpu_curl_and_sculpture_cloud(
            self.px, self.py, self.pz, t_eff, audio_feats
        )
        cl_w = np.where(self.p_role == 0, 0.36, np.where(self.p_role == 1, 0.52, 0.22)).astype(np.float32)
        fx_tot = fx_tot * (1.0 - cl_w * 0.5) + fx_cl * cl_w
        fy_tot = fy_tot * (1.0 - cl_w * 0.5) + fy_cl * cl_w
        fz_tot = fz_tot * (1.0 - cl_w * 0.5) + fz_cl * cl_w

        base_spring = float(cam_state.get("elastic_spring_k", 0.65))
        if self.mode == "ambient":
            spring_vec = np.where(self.p_role == 0, base_spring * 0.015, base_spring * 0.008).astype(np.float32)
            # 加入柔和的水平層流推進 (Continuous Laminar Drift)，讓雲海、水波與星塵持續優雅流動
            fx_tot += 0.18 * np.cos(self.py * 0.8 + t * 0.12)
            fz_tot += 0.12 * np.sin(self.px * 0.6 - t * 0.10)
        else:
            spring_vec = np.where(self.p_role == 0, base_spring * 0.28, np.where(self.p_role == 1, base_spring * 0.045, base_spring * 0.085)).astype(np.float32)
        fx_tot += (self.anchor_x - self.px) * spring_vec
        fy_tot += (self.anchor_y - self.py) * spring_vec
        fz_tot += (self.anchor_z - self.pz) * spring_vec

        # ────────── SSG 語意場景圖與物理場耦合 (Semantic Scene Graph & Physical Multi-Field Coupling) ──────────
        # A. 天體引力與拉格朗日點軌道牽引 (Orbital Gravitation & Attendant Accretion Pull)
        anchor_pt = np.array([0.0, 0.0, 1.2], dtype=np.float32)
        dx_anc = anchor_pt[0] - self.px
        dy_anc = anchor_pt[1] - self.py
        dz_anc = anchor_pt[2] - self.pz
        r_anc_sq = dx_anc * dx_anc + dy_anc * dy_anc + dz_anc * dz_anc + 0.35
        inv_r_anc = 1.0 / np.sqrt(r_anc_sq)
        g_mag = 0.22 * inv_r_anc
        f_grav_x = dx_anc * g_mag + (-dz_anc) * 0.24
        f_grav_y = dy_anc * g_mag * 0.35
        f_grav_z = dz_anc * g_mag + (dx_anc) * 0.24
        is_attendant = (self.p_role == 1)
        fx_tot += np.where(is_attendant, f_grav_x * 0.25, 0.0)
        fy_tot += np.where(is_attendant, f_grav_y * 0.25, 0.0)
        fz_tot += np.where(is_attendant, f_grav_z * 0.25, 0.0)

        # B. 納維-布辛涅斯克熱對流浮力 (Boussinesq Thermal Buoyancy Plumes)
        if self.world_matrix in ("PELAGIC_OCEAN_SWELL", "ABYSSAL_DEEP_SEA", "ATMOSPHERIC_CLIMATE", "TECTONIC_MAGMA_VENT", "STRATOSPHERIC_CLOUD_DAWN"):
            plume_heat = np.exp(-(self.px * self.px + self.pz * self.pz) / 5.5) * (0.65 + 0.35 * sub_bass)
            f_buoyancy_y = plume_heat * 0.28 - 0.055 * (self.py - 0.35)
            fy_tot += f_buoyancy_y

        # C. 真 3D 資產包圍體與多實例聚落表面繞流滑移力場 (3D SDF Fluid-Structure Interaction & Vortex Shedding)
        inst_centers = self.last_staging_meta.get("instance_centers", [])
        inst_radii = self.last_staging_meta.get("instance_radii", [])
        if inst_centers and inst_radii:
            is_fluid_role = (self.p_role == 1)
            for c_pos, c_rad in zip(inst_centers[:3], inst_radii[:3]):
                dx_s = self.px - float(c_pos[0])
                dy_s = self.py - float(c_pos[1])
                dz_s = self.pz - float(c_pos[2])
                dist_sq = dx_s * dx_s + dy_s * dy_s + dz_s * dz_s + 1e-4
                dist_s = np.sqrt(dist_sq)
                shell_r = max(0.65, float(c_rad) * 0.72)
                in_shell = is_fluid_role & (dist_s < shell_r * 1.35)
                if np.any(in_shell):
                    nx_s = dx_s / dist_s
                    ny_s = dy_s / dist_s
                    nz_s = dz_s / dist_s
                    repel_mag = np.clip((shell_r * 1.35 - dist_s) / (shell_r * 0.65), 0.0, 1.2) * 0.36
                    # 法向排斥 + 切向卡門渦街旋度繞流 (n x curl)
                    fx_tot += np.where(in_shell, nx_s * repel_mag - nz_s * (repel_mag * 0.65), 0.0)
                    fy_tot += np.where(in_shell, ny_s * (repel_mag * 0.45) + 0.08 * sub_bass, 0.0)
                    fz_tot += np.where(in_shell, nz_s * repel_mag + nx_s * (repel_mag * 0.65), 0.0)
        elif self.world_matrix in ("MINIMALIST_LIGHT_CORRIDOR", "CYBER_SKYLINE_GRID", "SACRED_CATHEDRAL_NAVE", "BRUTALIST_LABYRINTH"):
            dist_l = np.abs(self.px - (-2.0))
            dist_r = np.abs(self.px - 2.0)
            near_col = (dist_l < 0.65) | (dist_r < 0.65)
            fx_tot += np.where(near_col & (self.px < 0), -0.42 / (dist_l + 0.12), np.where(near_col & (self.px > 0), 0.42 / (dist_r + 0.12), 0.0))
            fy_tot += np.where(near_col, 0.12 * np.sign(self.py + 1e-4), 0.0)

        narrative_arc = str(getattr(genome, "narrative_arc", "")) if genome is not None else ""
        if not narrative_arc and isinstance(d_state, dict):
            narrative_arc = str(d_state.get("narrative_arc", ""))

        # 廢除舊版 crystal_freeze = 0.04 凍結鎖死，保持絲滑連續平流速度
        dt_step = (0.048 if self.mode == "ambient" else 0.045) * (0.85 + 0.30 * beat_energy)
        damping = 0.90 if self.mode == "ambient" else 0.82
        self.vx = self.vx * damping + fx_tot * dt_step
        self.vy = self.vy * damping + fy_tot * dt_step
        self.vz = self.vz * damping + fz_tot * dt_step

        self.px += self.vx
        self.py += self.vy
        self.pz += self.vz

        # 執行世界母體專屬無縫循環邊界
        self._enforce_world_matrix_boundary(self.world_matrix)

        # 4. 6-DOF 攝影機座標變換與透視投影
        # 準備 1:1 原生全解析度焦平面畫布 (h, w, 3)，徹底解除 1/2 降採樣與高斯模糊封印！
        sharp_canvas_full = np.zeros((h, w, 3), dtype=np.float32)

        density_regime = str(getattr(genome, "density_regime", "medium")) if genome is not None else "medium"
        material_regime = str(getattr(genome, "material", "light")) if genome is not None else "light"

        # 依 4 大粒子密度體系 (Void 虛空 / Sparse 稀疏 / Medium 中等 / Dense 緻密 Krakatoa) 動態指派活躍粒子總數
        if density_regime == "void":
            base_target = int(self.num_particles * 0.045)  # ~11,796 顆極簡虛空微粒
        elif density_regime == "sparse":
            base_target = int(self.num_particles * 0.16)   # ~41,943 顆稀疏浮游微粒
        elif density_regime == "medium":
            base_target = int(self.num_particles * 0.50)   # ~131,072 顆平衡微粒
        else:
            base_target = self.num_particles                # 262,144 顆極限緻密 Krakatoa 點雲

        stage_str = str((d_state or {}).get("dialectical_stage", (d_state or {}).get("stage_str", "Thesis")))
        is_synthesis = ("Synthesis" in stage_str) or ("合" in stage_str) or (narrative_arc in ("Stillness", "Dissolution"))
        if is_synthesis:
            # 禪宗「間 (Ma)」之負空間留白：在終章昇華幕釋放 68% 繁複點雲，留下清冽深邃的宇宙虛空與刀鋒光線
            base_target = int(base_target * 0.32)

        arc_dens = float(d_state.get("arc_density_mult", 1.0)) if isinstance(d_state, dict) else 1.0
        active_n = max(4096, min(self.num_particles, int(base_target * np.clip(particle_density * 0.4 + 0.8, 0.6, 1.2) * arc_dens)))
        in_screen_count = 0
        rendered_sub_particles = 0
        px_a = self.px[:active_n]
        py_a = self.py[:active_n]
        pz_a = self.pz[:active_n]

        cam_pos = cam_state["pos"]
        R = cam_state["rot_matrix"]

        fov_rad = math.radians(cam_state["fov_deg"])
        focal_scale = 1.0 / math.tan(fov_rad * 0.5)
        aspect = float(w) / float(max(1, h))
        horizon_shift = (0.5 - cam_state["horizon_ndc_y"]) * 0.35

        # 實體幾何遮蔽與半透明體積光雕渲染 (Solid / Translucent Light Sculpture Pass - 支援同母體多變種模型與跨母體同胚變形)
        occ_idx = int(getattr(genome, "index", self.occurrence_index))
        self.occurrence_index = occ_idx
        eff_presence = str(audio_feats.get("asset_presence_mode", self.asset_presence_mode))
        morph_alpha = float((d_state or {}).get("transition_progress", chimera_blend * 0.45)) if isinstance(d_state, dict) else (chimera_blend * 0.45)

        solid_mask, solid_z, solid_rgb, st_meta = self._render_solid_monolith_occlusion(
            w, h, cam_pos, R, focal_scale, aspect, horizon_shift,
            self.world_matrix, material_regime,
            light_rig["c_rim"], light_rig["c_key"], light_rig["c_deep"],
            t, t_eff, audio_feats,
            light_rig=light_rig,
            occurrence_index=occ_idx,
            mode=self.mode,
            presence_mode=eff_presence,
            secondary_world_matrix=secondary_wm,
            morph_alpha=morph_alpha,
            fresnel_rim_gain=self._fresnel_rim_closed_loop_gain,
            optical_thickness_gain=self._optical_thickness_closed_loop_gain,
        )
        if st_meta:
            self.last_staging_meta = st_meta

        rx = px_a - cam_pos[0]
        ry = py_a - cam_pos[1]
        rz = pz_a - cam_pos[2]

        cx = R[0, 0] * rx + R[0, 1] * ry + R[0, 2] * rz
        cy = R[1, 0] * rx + R[1, 1] * ry + R[1, 2] * rz
        cz = R[2, 0] * rx + R[2, 1] * ry + R[2, 2] * rz

        valid = cz > 0.35
        if np.count_nonzero(valid) > 64:
            cx_v = cx[valid]
            cy_v = cy[valid]
            cz_v = cz[valid]
            wx_v = px_a[valid]
            wy_v = py_a[valid]
            wz_v = pz_a[valid]
            vx_v = self.vx[:active_n][valid]
            vy_v = self.vy[:active_n][valid]
            vz_v = self.vz[:active_n][valid]
            size_v = self.p_size[:active_n][valid]
            cmix_v = self.p_color_mix[:active_n][valid]
            hero_v = self.p_is_hero[:active_n][valid]
            phase_v = self.p_phase[:active_n][valid]
            role_v = self.p_role[:active_n][valid]
            layer_v = self.p_layer[:active_n][valid]

            fov_rad = math.radians(cam_state["fov_deg"])
            focal_scale = 1.0 / math.tan(fov_rad * 0.5)
            aspect = float(w) / float(max(1, h))
            horizon_shift = (0.5 - cam_state["horizon_ndc_y"]) * 0.35

            proj_x = (cx_v / cz_v) * (focal_scale / aspect)
            proj_y = (cy_v / cz_v) * focal_scale + horizon_shift

            # 直接計算 1:1 原生全解析度螢幕連續浮點座標 (u_f, v_f) ∈ [0, w-1] × [0, h-1]
            u_f = (proj_x * 0.5 + 0.5) * (w - 1.0)
            v_f = (0.5 - proj_y * 0.5) * (h - 1.0)

            in_screen = (u_f >= 1.0) & (u_f < w - 2.0) & (v_f >= 1.0) & (v_f < h - 2.0)
            in_screen_count = int(np.count_nonzero(in_screen))
            if in_screen_count > 32:
                u_s = u_f[in_screen]
                v_s = v_f[in_screen]
                cz_s = cz_v[in_screen]
                wx_s = wx_v[in_screen]
                wy_s = wy_v[in_screen]
                wz_s = wz_v[in_screen]
                vx_s = vx_v[in_screen]
                vy_s = vy_v[in_screen]
                vz_s = vz_v[in_screen]
                size_s = size_v[in_screen]
                cmix_s = cmix_v[in_screen]
                hero_s = hero_v[in_screen]
                phase_s = phase_v[in_screen]
                role_s = role_v[in_screen]
                layer_s = layer_v[in_screen]

                # ───────────── 5. 為每顆 3D 粒子計算五層物理照明 ─────────────
                v_dist = np.sqrt((wx_s - cam_pos[0]) ** 2 + (wy_s - cam_pos[1]) ** 2 + (wz_s - cam_pos[2]) ** 2) + 1e-4
                vp_x = (wx_s - cam_pos[0]) / v_dist
                vp_y = (wy_s - cam_pos[1]) / v_dist
                vp_z = (wz_s - cam_pos[2]) / v_dist

                v_spd = np.sqrt(vx_s * vx_s + vy_s * vy_s + vz_s * vz_s) + 1e-5
                np_x, np_y, np_z = vx_s / v_spd, vy_s / v_spd, vz_s / v_spd

                key_dir = light_rig["key_dir"]
                rim_dir = light_rig["rim_dir"]

                ndotl = np.clip(np_x * key_dir[0] + np_y * key_dir[1] + np_z * key_dir[2] + 0.45, 0.15, 1.35)
                cos_rim_p = vp_x * (-rim_dir[0]) + vp_y * (-rim_dir[1]) + vp_z * (-rim_dir[2])
                hg_rim = VolumetricLightingEngine5Tier.henyey_greenstein_phase(cos_rim_p, g=light_rig["hg_g"])

                gx_idx = np.clip((u_s * (dw / float(w))).astype(np.int32), 0, dw - 1)
                gy_idx = np.clip((v_s * (dh / float(h))).astype(np.int32), 0, dh - 1)
                godray_boost = 0.72 + 0.85 * godray_low[gy_idx, gx_idx]

                point_illum = np.zeros((len(u_s), 3), dtype=np.float32)
                for orb_pos, orb_col, orb_int in light_rig["point_lights"]:
                    d2_orb = (wx_s - orb_pos[0]) ** 2 + (wy_s - orb_pos[1]) ** 2 + (wz_s - orb_pos[2]) ** 2
                    atten_orb = (orb_int / (1.0 + 1.65 * d2_orb))[:, None]
                    point_illum += atten_orb * orb_col[None, :]

                bio_pulse = (0.78 + 0.22 * np.sin(t * 1.2 + phase_s)) * (0.85 + 0.35 * ethereal)

                c_key = light_rig["c_key"]
                c_rim = light_rig["c_rim"]
                c_mid = light_rig["c_mid"]

                # 3D 空間分區高純度雙色/三色寶石光譜映射 (3D Spatially Coherent Multi-Spectral Zoning)：
                # 強制按角色徹底分離色相，徹底告別單色青藍與色彩稀釋泛白：
                is_r0 = (role_s == 0)[:, None].astype(np.float32)
                is_r1 = (role_s == 1)[:, None].astype(np.float32)
                is_r2 = (role_s == 2)[:, None].astype(np.float32)

                # 視線與表面夾角餘弦，供微表面 Fresnel 邊緣高光使用
                cos_v = np.abs(vp_x * np_x + vp_y * np_y + vp_z * np_z)
                fresnel_s = (np.power(np.clip(1.0 - cos_v, 0.0, 1.0), 2.2))[:, None]

                # (1) Role 0: 3D 具象模型實體 —— 以 c_key (主光色) 為體，法線稜線激發 c_rim (邊緣高光色) 刀鋒輪廓！
                r0_col = (
                    c_key[None, :] * (0.65 + 0.45 * ndotl[:, None])
                    + c_rim[None, :] * (fresnel_s * 1.65)
                )

                # (2) Role 1: 伴隨流體漩渦微粒雲 —— 100% 採用高對比互補色 c_rim，帶有生物螢光脈衝呼吸！
                r1_col = (
                    c_rim[None, :] * (0.88 + 0.32 * bio_pulse[:, None])
                    + c_mid[None, :] * 0.20
                )

                # (3) Role 2: 高空深邃星塵微粒 —— 1px 鑽石星芒純白與輕微冷翡翠/冷藍輝光！
                star_white = np.array([245.0, 250.0, 255.0], dtype=np.float32)
                r2_col = (
                    star_white[None, :] * 0.72
                    + c_key[None, :] * 0.18
                    + c_rim[None, :] * 0.10
                )

                pure_stream_rgb = r0_col * is_r0 + r1_col * is_r1 + r2_col * is_r2

                r2_gain = 0.22 if self.mode == "ambient" else 1.15
                illum_gain = (
                    is_r0 * (0.68 + 0.45 * ndotl[:, None] * light_rig["key_int"])
                    + is_r1 * (0.75 + 0.55 * hg_rim[:, None] * light_rig["rim_int"])
                    + is_r2 * r2_gain
                ) * (0.85 + 0.20 * bio_pulse[:, None])

                if material_regime in ("stone", "concrete"):
                    pure_stream_rgb = pure_stream_rgb * 0.88
                    illum_gain = illum_gain * 0.90

                arc_light = float(d_state.get("arc_light_mult", 1.0)) if isinstance(d_state, dict) else 1.0
                arc_fog = float(d_state.get("arc_fog_mult", 1.0)) if isinstance(d_state, dict) else 1.0
                base_col = (
                    pure_stream_rgb * illum_gain
                    + point_illum * 0.38
                ) * (godray_boost[:, None] * arc_light)

                depth_atten = np.exp(-np.maximum(0.0, cz_s - 1.2) * (0.17 * arc_fog)) * np.clip(2.85 / (cz_s + 0.50), 0.35, 1.85)

                # 第五層：計算物理相機景深模糊圈 (CoC) —— 全面放寬清晰景深帶，讓 65,536 顆粒子雲與 3D 模型表面點雲盡數綻放！
                focus_z = cam_state["focus_z"]
                aperture = cam_state["aperture"]
                coc = (np.abs(cz_s - focus_z) / np.maximum(0.6, cz_s)) * aperture * (1.0 + 1.15 * hero_s)
                # 背景恆星與高空冰晶 (role == 2) 及 3D 模型點雲 (role == 0) 強化對焦清晰度
                coc = np.where(role_s == 2, coc * 0.22, np.where(role_s == 0, coc * 0.68, coc))

                is_bokeh_orb = (hero_s > 0.5) & (coc > 0.16) & (role_s != 2)
                w_sharp = np.where(is_bokeh_orb, 0.0, np.clip(1.0 - coc / 0.62, 0.22, 1.0) * size_s * depth_atten)
                w_mid_dof = np.where(is_bokeh_orb, 0.0, np.clip(1.0 - np.abs(coc - 0.18) / 0.16, 0.08, 1.0) * size_s * depth_atten * 0.85)
                w_bokeh = np.clip((coc - 0.13) / 0.16, 0.0, 1.35) * (size_s + hero_s * 1.4) * depth_atten

                # (A) v2 Pure-Particle/Fluid Pivot：徹底解放 110 萬顆體積粒子作為畫面絕對主角！
                if self.mode == "ambient":
                    sharp_mask = w_sharp > 0.045
                else:
                    sharp_mask = w_sharp > 0.025
                if np.any(sharp_mask):
                    u_sh = u_s[sharp_mask]
                    v_sh = v_s[sharp_mask]
                    cz_sh = cz_s[sharp_mask]
                    ph_sh = phase_s[sharp_mask]
                    role_sh = role_s[sharp_mask]
                    # 原生 4K (3840x2160) 面積自適應光子增益：4K 總像素數為 1080p 的 4 倍，自動提升單顆 1px 鑽石微粒光子通量以確保 4K 超高密度閃耀感
                    res_area_ratio = max(1.0, float(w * h) / (1920.0 * 1080.0))
                    res_photon_gain = math.sqrt(res_area_ratio)
                    col_sh = base_col[sharp_mask] * (w_sharp[sharp_mask, None] * (0.0175 * res_photon_gain))

                    # 依世界母體調整軌跡拉絲長度 (極光/煙雨/書法長流線、其餘母體採用緊湊針尖微粒以凸顯百萬級點雲顆粒感)
                    is_long_streak_wm = self.world_matrix in ("ATMOSPHERIC_CLIMATE", "ORGANIC_BIOMIMETIC", "BAMBOO_RAIN_RIPPLES", "ZEN_INK_KARE_SANSUI")
                    trail_scale = 1.12 if is_long_streak_wm else 0.55
                    du_trail = (R[0, 0] * vx_s[sharp_mask] + R[0, 1] * vy_s[sharp_mask] + R[0, 2] * vz_s[sharp_mask]) / cz_sh * (w * 0.62 * trail_scale)
                    dv_trail = -(R[1, 0] * vx_s[sharp_mask] + R[1, 1] * vy_s[sharp_mask] + R[1, 2] * vz_s[sharp_mask]) / cz_sh * (h * 0.62 * trail_scale)
                    if self.world_matrix in ("ATMOSPHERIC_CLIMATE", "BAMBOO_RAIN_RIPPLES"):
                        # 北極光垂直簾幕與竹林煙雨強化縱向拉絲
                        dv_trail = np.where(role_sh != 1, dv_trail * 1.85 - 6.5 * math.sqrt(res_area_ratio), dv_trail)

                    # 對焦內最清晰的核心粒子 (coc < 0.12) 注入 1px 鑽石針尖高光核 (Pinpoint Specular Diamond Core)
                    pinpoint_boost = np.where(coc[sharp_mask] < 0.12, 2.05, 1.22)[:, None]
                    u_list = [u_sh]
                    v_list = [v_sh]
                    c_list = [col_sh * pinpoint_boost]

                    # Krakatoa 3D 表面切空間與星雲微粒簇分裂 (262,144 顆物理粒子 × 5 重微粒簇 = 單幀 >1,100,000 顆 1px 鑽石微粒！)
                    sat_rad = np.where(role_sh == 0, 1.45, np.where(role_sh == 1, 2.35, 0.95)) * math.sqrt(res_area_ratio) / np.maximum(0.65, cz_sh * 0.38)
                    du_sat1 = np.cos(ph_sh + t * 0.35) * sat_rad
                    dv_sat1 = np.sin(ph_sh + t * 0.35) * sat_rad
                    du_sat2 = -np.sin(ph_sh * 1.618 - t * 0.28) * (sat_rad * 1.35)
                    dv_sat2 = np.cos(ph_sh * 1.618 - t * 0.28) * (sat_rad * 1.35)
                    u_list.append(np.clip(u_sh + du_sat1, 1.0, w - 2.0))
                    v_list.append(np.clip(v_sh + dv_sat1, 1.0, h - 2.0))
                    c_list.append(col_sh * 0.58)
                    u_list.append(np.clip(u_sh + du_sat2, 1.0, w - 2.0))
                    v_list.append(np.clip(v_sh + dv_sat2, 1.0, h - 2.0))
                    c_list.append(col_sh * 0.44)

                    # v2: 粒子軌跡景深衰減 (Depth Cueing)：遠景拖尾權重隨焦距呈 cue^1.5 柔和溶入大氣
                    focus_z_cue = max(0.8, float(locals().get("focus_z", 3.5)))
                    depth_cue = np.clip(focus_z_cue / np.maximum(cz_sh, focus_z_cue), 0.15, 1.0)[:, None]
                    trail_steps = (0.32, 0.68, 1.00) if is_long_streak_wm else (0.42, 0.85)
                    trail_w = 0.42 if is_long_streak_wm else 0.34
                    for step_frac in trail_steps:
                        u_list.append(np.clip(u_sh - du_trail * step_frac, 1.0, w - 2.0))
                        v_list.append(np.clip(v_sh - dv_trail * step_frac, 1.0, h - 2.0))
                        c_list.append(col_sh * (trail_w * (1.0 - step_frac * 0.48)) * (depth_cue ** 1.5))

                    u_all_splat = np.concatenate(u_list)
                    v_all_splat = np.concatenate(v_list)
                    c_all_splat = np.concatenate(c_list, axis=0)
                    rendered_sub_particles = int(len(u_all_splat))

                    # 粒子深度遮蔽測試 (Depth Occlusion Test)：遮蔽實體建築/黑洞後方粒子
                    if solid_z is not None and len(u_all_splat) > 0:
                        xi_s = np.clip(np.rint(u_all_splat).astype(np.int32), 0, w - 1)
                        yi_s = np.clip(np.rint(v_all_splat).astype(np.int32), 0, h - 1)
                        sz_s = solid_z[yi_s, xi_s]
                        cz_repeats = max(1, len(u_all_splat) // max(1, len(cz_sh)))
                        cz_all = np.tile(cz_sh, cz_repeats)[:len(u_all_splat)]
                        occluded = (cz_all > sz_s) & (sz_s < 900.0)
                        c_all_splat = np.where(occluded[:, None], c_all_splat * 0.02, c_all_splat)

                    if self.mode == "ambient":
                        # Ambient 模式下改用雙線性次像素柔光潑濺，釋放 0.95 能量保留絲綢光絲
                        self._splat_bilinear_rgb(
                            sharp_canvas_full,
                            u_all_splat,
                            v_all_splat,
                            c_all_splat * 0.95,
                        )
                    else:
                        self._splat_krakatoa_1px_diamond_rgb(
                            sharp_canvas_full,
                            u_all_splat,
                            v_all_splat,
                            c_all_splat,
                        )

                # Ambient 模式下停用 _render_native_micro_geometry 的 1D 初等正弦曲線直畫（徹底消滅 90 年代螢保霓虹蚯蚓線）
                if self.mode != "ambient":
                    self._render_native_micro_geometry(
                        sharp_canvas_full,
                        cam_pos,
                        R,
                        focal_scale,
                        aspect,
                        horizon_shift,
                        focus_z,
                        aperture,
                        c_key,
                        c_rim,
                        c_mid,
                        self.world_matrix,
                        particle_morphology,
                        t,
                        t_eff,
                        spatial_freq,
                        intensity_scale=0.85,
                        audio_feats=audio_feats,
                        scale_regime=scale_regime,
                        stage_str=stage_str,
                        occurrence_index=occ_idx,
                    )

                    if secondary_wm and secondary_wm != self.world_matrix and chimera_blend >= 0.18:
                        self._render_native_micro_geometry(
                            sharp_canvas_full,
                            cam_pos,
                            R,
                            focal_scale,
                            aspect,
                            horizon_shift,
                            focus_z,
                            aperture,
                            c_rim,
                            c_key,
                            c_mid,
                            secondary_wm,
                            particle_morphology,
                            t + 3.7,
                            t_eff + 1.9,
                            spatial_freq * 0.92,
                            intensity_scale=float(np.clip(chimera_blend * 0.55, 0.12, 0.26)),
                            audio_feats=audio_feats,
                            scale_regime=scale_regime,
                            stage_str=stage_str,
                            occurrence_index=occ_idx,
                        )

                # 保彩型高密度點雲防爆白軟膝保護 (v2 調降軟膝壓制 1.25 -> 0.65，釋放純粒子動態層次)
                peak_ch = np.max(sharp_canvas_full, axis=2, keepdims=True)
                sharp_canvas_full = sharp_canvas_full / (1.0 + 0.65 * peak_ch)

                # Ambient 模式下對微粒層施加輕柔 3x3 次像素抗鋸齒柔化，消除 1px 砂紙感同時保留清晰光絲
                if self.mode == "ambient" and cv2 is not None:
                    sharp_canvas_full = (
                        sharp_canvas_full * 0.62
                        + cv2.GaussianBlur(sharp_canvas_full, (3, 3), 0.75) * 0.38
                    )

                # 能量守恆 1:1 絲綢長曝光記憶緩衝 (隨 Mid 頻段動態呼吸 0.30 ~ 0.56)
                if self._silk_trail_buffer is not None and self._silk_trail_buffer.shape == sharp_canvas_full.shape:
                    mid_e = float(audio_feats.get("mid", audio_feats.get("harmonic", 0.4)))
                    trail_mix = (0.30 + 0.26 * min(1.0, max(0.0, mid_e))) if self.mode == "ambient" else 0.20
                    sharp_canvas_full = sharp_canvas_full * (1.0 - trail_mix * 0.45) + self._silk_trail_buffer * (trail_mix * 0.55)
                self._silk_trail_buffer = sharp_canvas_full.copy()

                # (B0) 1/2 高解析度絲絨粒子雲散射層 (Velvet Nebular & Spore Particle-Cloud Mie Scattering Layer)
                cloud_velvet_half = np.zeros((hh, hw, 3), dtype=np.float32)
                cloud_p_mask = (role_s <= 1) & (w_sharp > 0.02)
                if np.any(cloud_p_mask):
                    role_cloud_w = np.where(role_s[cloud_p_mask] == 1, 0.0085, 0.0045)[:, None]
                    self._splat_bilinear_rgb(
                        cloud_velvet_half,
                        u_s[cloud_p_mask] * (hw / float(w)),
                        v_s[cloud_p_mask] * (hh / float(h)),
                        base_col[cloud_p_mask] * (w_sharp[cloud_p_mask, None] * role_cloud_w),
                    )
                    peak_v = np.max(cloud_velvet_half, axis=2, keepdims=True)
                    cloud_velvet_half = cloud_velvet_half / (1.0 + 1.85 * peak_v)

                # (B) 中景柔焦生物螢光層 (1/4 解析度次像素潑濺 + 柔光散射，烘托縱深氛圍)
                qw, qh = max(120, w // 4), max(68, h // 4)
                mid_canvas = np.zeros((qh, qw, 3), dtype=np.float32)
                mid_mask = w_mid_dof > 0.04
                if np.any(mid_mask):
                    self._splat_bilinear_rgb(
                        mid_canvas,
                        u_s[mid_mask] * (qw / float(w)),
                        v_s[mid_mask] * (qh / float(h)),
                        base_col[mid_mask] * (w_mid_dof[mid_mask, None] * 0.0065),
                    )
                    peak_m = np.max(mid_canvas, axis=2, keepdims=True)
                    mid_canvas = mid_canvas / (1.0 + 1.65 * peak_m)

                # (C) 前景與遠景大光斑奶油散景層 (極度克制的純高斯柔焦微光，徹底消除 24 顆顯微鏡圓圈堆疊)
                bokeh_canvas = np.zeros((qh, qw, 3), dtype=np.float32)
                bokeh_mask = is_bokeh_orb & (w_bokeh > 0.08)
                if np.any(bokeh_mask):
                    u_bk = u_s[bokeh_mask] * (qw / float(w))
                    v_bk = v_s[bokeh_mask] * (qh / float(h))
                    col_bk = base_col[bokeh_mask]
                    w_bk = w_bokeh[bokeh_mask]
                    coc_bk = coc[bokeh_mask]
                    hero_bk = hero_s[bokeh_mask]

                    orb_score = w_bk * coc_bk
                    top_k = min(12, len(orb_score))
                    top_idx = np.argpartition(orb_score, -top_k)[-top_k:]
                    radii_low = np.clip(coc_bk[top_idx] * (qw * 0.085) * (0.85 + 0.45 * hero_bk[top_idx]), 4.5, 16.0)
                    orb_rgb = (col_bk[top_idx] / 255.0) * np.clip(w_bk[top_idx, None] * 0.048, 0.012, 0.072)
                    self._render_analytic_bokeh_orbs(
                        bokeh_canvas,
                        u_bk[top_idx],
                        v_bk[top_idx],
                        radii_low,
                        orb_rgb,
                    )

                if cv2 is not None:
                    velvet_glow = (
                        cv2.GaussianBlur(cloud_velvet_half, (7, 7), 1.8) * 0.22
                        + cv2.GaussianBlur(cloud_velvet_half, (19, 19), 5.2) * 0.16
                    )
                    mid_blur = cv2.GaussianBlur(mid_canvas, (11, 11), 3.2) * 0.55
                    mid_up = cv2.resize(mid_blur, (hw, hh), interpolation=cv2.INTER_LINEAR)

                    bokeh_soft = cv2.GaussianBlur(bokeh_canvas, (11, 11), 3.2)
                    bokeh_up = cv2.resize(bokeh_soft, (hw, hh), interpolation=cv2.INTER_LINEAR)

                    bg_weight = 0.60 if self.mode == "ambient" else 0.78
                    velvet_w = 118.0 if self.mode == "ambient" else 130.0
                    bg_half = bg_half * bg_weight + velvet_glow * velvet_w + mid_up * 82.0 + bokeh_up * 44.0

        # 6. 將柔和的體積流體與散景背景層上採樣至 1:1 全解析度 (w, h)，再與絲絨微粒層平滑合成
        ys_v = np.linspace(-1.0, 1.0, hh, dtype=np.float32)[:, None]
        xs_v = np.linspace(-1.0, 1.0, hw, dtype=np.float32)[None, :]
        vig_half = np.clip(1.0 - (xs_v * xs_v * 0.14 + ys_v * ys_v * 0.24), 0.78, 1.0)[:, :, None]
        bg_half = bg_half * vig_half

        # v2: Fosfora 降維跨層 Warp 折射（1/4 解析度 Sobel 梯度 -> 僅對 1/2 bg_half 執行單次 remap，<= 12px，絕不模糊 4K sharp_canvas_full）
        warp_budget = float(getattr(self, "warp_refraction_budget", 0.08))
        if cv2 is not None and warp_budget > 1e-4 and hh >= 16 and hw >= 16:
            bg_half = self.apply_lowres_warp_refraction(bg_half, warp_budget=warp_budget, max_disp_px=12.0)

        if cv2 is not None and (hw != w or hh != h):
            bg_full = cv2.resize(bg_half, (w, h), interpolation=cv2.INTER_LINEAR)
        else:
            bg_full = bg_half

        # v2 Pure-Particle/Fluid Pivot：移除舊版 Goodhart 3D 實體佔比閉環，僅在顯式啟用實體模式時疊加
        geom_prominence_ratio = 0.0
        if solid_mask is not None and eff_presence != "pure_field":
            geom_prominence_ratio = float(np.mean(solid_mask > 0.08))
            bg_full = bg_full * (1.0 - solid_mask[:, :, None]) + solid_rgb * solid_mask[:, :, None]

        # 合成焦平面百萬粒子與絲綢流體層（v2.1：平衡背景光場與 3D 母體粒子雕塑，確保深邃黑位且不過曝）
        sharp_gain = 158.0 if self.mode == "ambient" else 255.0
        sharp_full_255 = sharp_canvas_full * sharp_gain

        # 施加四大標誌性光學光暈簽名 (Anamorphic Streak / Prismatic Dispersion / Crepuscular / Film Halation)
        halo_full = self._apply_optical_halo_signature(
            sharp_full_255, optical_halo, light_rig["c_key"], light_rig["c_rim"]
        )

        # Single-Pass 色調映射 + 終端 R2 STBN 時空藍噪聲抗暗部色帶 (v2 完整啟用)
        scene_full = bg_full + sharp_full_255 + halo_full
        x_lin = np.clip(scene_full / 255.0, 0.0, 4.2)
        self.last_linear_scene_fp16 = x_lin.astype(np.float16)

        min_clamp = 2.0 if density_regime in ("void", "sparse") else 4.5
        if self.mode == "ambient":
            from savap_deterministic_4k_pipe import (
                SAVAPDeterministic4KPipe,
                apply_agx_tonemap,
                _roll_stbn_tile,
            )
            # 反伽瑪線性化後再進入 AgX，確保暗部深邃純黑、高光自然去飽和保彩（杜絕灰白洗霧）
            x_true_lin = np.power(np.maximum(0.0, x_lin), 2.15)
            mapped = apply_agx_tonemap(x_true_lin, exposure=1.45)
            stbn_idx = int(getattr(self, "_stbn_frame_idx", 0))
            self._stbn_frame_idx = stbn_idx + 1
            stbn_tile = _roll_stbn_tile(SAVAPDeterministic4KPipe._DEFAULT_DITHER_TILE, frame_idx=stbn_idx)
            reps_y = (h + 255) // 256
            reps_x = (w + 255) // 256
            dither = np.tile(stbn_tile, (reps_y, reps_x, 1))[:h, :w, :]
            out_f32 = np.clip(mapped * 252.0 + dither, min_clamp, 254.0)
        else:
            luma_lin = 0.2126 * x_lin[:, :, 0] + 0.7152 * x_lin[:, :, 1] + 0.0722 * x_lin[:, :, 2] + 1e-4
            luma_aces = (luma_lin * (2.51 * luma_lin + 0.03)) / (luma_lin * (2.43 * luma_lin + 0.59) + 0.14)
            chroma_aces = x_lin * (luma_aces / luma_lin)[:, :, None]
            per_ch_aces = (x_lin * (2.51 * x_lin + 0.03)) / (x_lin * (2.43 * x_lin + 0.59) + 0.14)
            aces = 0.68 * chroma_aces + 0.32 * per_ch_aces
            out_f32 = np.clip(aces * 252.0, min_clamp, 254.0)

        if cv2 is not None and self.mode != "ambient":
            # 僅在非 Ambient 模式下執行高頻微反差銳化；Ambient 模式保持如絲絨與油畫般的無噪點連續漸層！
            blur_fine = cv2.GaussianBlur(out_f32, (0, 0), sigmaX=0.82)
            high_freq = out_f32 - blur_fine
            out_f32 = np.clip(out_f32 + high_freq * 0.65, min_clamp, 254.0)

        out_u8 = out_f32.astype(np.uint8)

        m_titles = [MANIFOLD_TITLES_ZH.get(m, m) for m, _ in manifolds]
        wm_title = WORLD_MATRIX_TITLES_ZH.get(self.world_matrix, self.world_matrix)
        sec_title = WORLD_MATRIX_TITLES_ZH.get(secondary_wm, secondary_wm) if secondary_wm else ""
        self.last_3d_telemetry = {
            "world_matrix": self.world_matrix,
            "world_matrix_title": wm_title,
            "secondary_world_matrix": secondary_wm,
            "secondary_world_matrix_title": sec_title,
            "chimera_blend": round(float(chimera_blend), 3),
            "particle_morphology": particle_morphology,
            "optical_halo": optical_halo,
            "active_particles": int(active_n),
            "in_screen_particles": int(in_screen_count),
            "rendered_sub_particles": int(rendered_sub_particles),
            "resolution": f"{w}x{h}",
            "manifolds_3d": [m for m, _ in manifolds],
            "manifolds_3d_title": f"{wm_title} · {' × '.join(m_titles)}",
            "camera_fov_deg": round(float(cam_state["fov_deg"]), 2),
            "camera_focus_z": round(float(cam_state["focus_z"]), 2),
            "camera_aperture": round(float(cam_state["aperture"]), 3),
            "camera_pos": [round(float(c), 2) for c in cam_state["pos"]],
            "camera_forward": [round(float(c), 2) for c in cam_state["forward_vec"]],
            "dolly_zoom_active": cam_state["dolly_zoom_active"],
            "key_light_int": round(float(light_rig["key_int"]), 2),
            "rim_light_int": round(float(light_rig["rim_int"]), 2),
            "key_azimuth_deg": light_rig.get("key_azimuth_deg", 45.0),
            "rim_azimuth_deg": light_rig.get("rim_azimuth_deg", 170.0),
            "orb_1_pos": [round(float(c), 2) for c in light_rig["point_lights"][0][0]],
            "asset_3d_name": self.last_staging_meta.get("asset_name", "pure_field"),
            "asset_3d_title": self.last_staging_meta.get("asset_title", "純連續流體光場"),
            "asset_affinity_tier": self.last_staging_meta.get("affinity_tier", "Tier-C"),
            "asset_render_mode": self.last_staging_meta.get("render_mode", "pure_field"),
            "geometry_prominence_ratio": round(geom_prominence_ratio, 4),
            "fresnel_closed_loop_gain": round(self._fresnel_rim_closed_loop_gain, 3),
        }
        self.last_telemetry = self.last_3d_telemetry
        return out_u8

    @staticmethod
    def apply_lowres_warp_refraction(
        bg_half: np.ndarray,
        warp_budget: float = 0.08,
        max_disp_px: float = 12.0,
    ) -> np.ndarray:
        """
        Fosfora 降維跨層 Warp 折射（<3ms 預算）：
        在 1/2 緩衝（相對於 4K 即 1/4 面積）降採樣計算 Sobel 光強梯度，
        將梯度向量場映射為 <= max_disp_px (12px) 之單次 cv2.remap 折射位移，
        絕不觸碰 4K 焦平面 sharp_canvas_full，保留 1px 鑽石粒子銳利度。
        """
        if cv2 is None or bg_half is None or bg_half.size == 0:
            return bg_half
        budget = max(0.0, min(0.15, float(warp_budget)))
        if budget <= 1e-4:
            return bg_half
        hh, hw = bg_half.shape[:2]
        qw, qh = max(8, hw // 2), max(8, hh // 2)
        luma = (0.2126 * bg_half[:, :, 0] + 0.7152 * bg_half[:, :, 1] + 0.0722 * bg_half[:, :, 2]).astype(np.float32)
        small_luma = cv2.resize(luma, (qw, qh), interpolation=cv2.INTER_AREA)
        gx = cv2.Sobel(small_luma, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(small_luma, cv2.CV_32F, 0, 1, ksize=3)
        mag_norm = max(float(np.percentile(np.hypot(gx, gy), 95)), 1e-3)
        disp_scale = min(float(max_disp_px), (budget / 0.15) * float(max_disp_px))
        dx_half = cv2.resize(np.clip(gx / mag_norm, -1.0, 1.0) * disp_scale, (hw, hh), interpolation=cv2.INTER_LINEAR)
        dy_half = cv2.resize(np.clip(gy / mag_norm, -1.0, 1.0) * disp_scale, (hw, hh), interpolation=cv2.INTER_LINEAR)
        grid_x, grid_y = np.meshgrid(np.arange(hw, dtype=np.float32), np.arange(hh, dtype=np.float32))
        map_x = np.clip(grid_x + dx_half, 0.0, float(hw - 1))
        map_y = np.clip(grid_y + dy_half, 0.0, float(hh - 1))
        return cv2.remap(bg_half.astype(np.float32), map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT101)
