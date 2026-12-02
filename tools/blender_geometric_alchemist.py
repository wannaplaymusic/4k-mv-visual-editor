#!/usr/bin/env python3
"""
=============================================================================
4K MV Visual Integration Editor - Blender Geometric Alchemist
=============================================================================
模組職責：
- 離線/背景執行 Blender 4.5.14 LTS Headless，將程序化 3D 幾何或外部資產 (glTF/OBJ)
  轉換為標準化泊松表面點雲與凸包遮蔽體。
- 嚴格座標標準化：原點置中 $(0, 0, 0)$，最大尺度歸一化至 $1.0\text{m}$，+Y 向上對齊。
- 輸出高密度泊松表面點雲 (points, normals, curvature) 壓縮儲存為 .npz。
- 具備純 Python 離線解析幾何降級保底，即使未安裝 Blender 亦能生成基礎神聖幾何資產。
=============================================================================
"""

import os
import sys
import math
import subprocess
import argparse
from pathlib import Path
from typing import Dict, Any, Tuple, Optional, List
import numpy as np

# 專案路徑設定
WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
BAKED_NPZ_DIR = WORKSPACE_ROOT / "assets_cache" / "3d_baked_npz"
RAW_MODELS_DIR = WORKSPACE_ROOT / "assets_cache" / "3d_raw_models"

BLENDER_CANDIDATES = [
    "/Applications/Blender.app/Contents/MacOS/Blender",
    "/usr/local/bin/blender",
    "blender",
]


def find_blender_binary() -> Optional[str]:
    """尋找可用之 Blender 可執行檔路徑"""
    for candidate in BLENDER_CANDIDATES:
        p = Path(candidate)
        if p.exists() and os.access(str(p), os.X_OK):
            return str(p)
    # Check PATH
    import shutil
    which_b = shutil.which("blender")
    if which_b:
        return which_b
    return None


# ============================================================================
# Blender 內部執行部分 (由 Blender Python 解譯器執行)
# ============================================================================

def _is_running_inside_blender() -> bool:
    try:
        import bpy
        return True
    except ImportError:
        return False


if _is_running_inside_blender():
    import bpy
    import bmesh
    from mathutils import Vector

    def _reset_blender_scene():
        """重置 Blender 場景並清除所有預設幾何"""
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def _build_sacred_cathedral_nave_mesh() -> bpy.types.Object:
        """
        ⛪ 哥德大教堂中殿 (Sacred Cathedral Nave):
        包含 8 座修長束柱 (Bundle Columns)、尖肋拱頂 (Pointed Ribbed Vaults) 與玫瑰窗輪廓
        """
        _reset_blender_scene()
        
        # 1. 建立兩側各 4 根束柱
        pillars = []
        for side in (-1.0, 1.0):
            for i in range(4):
                z_pos = (i - 1.5) * 1.8
                x_pos = side * 1.6
                
                # 束柱基座與多束細柱 (Clustered Shafts)
                bpy.ops.mesh.primitive_cylinder_add(
                    vertices=16,
                    radius=0.18,
                    depth=3.2,
                    location=(x_pos, 0.0, z_pos)
                )
                col = bpy.context.active_object
                pillars.append(col)
                
                # 柱頭放射肋拱基底 (Vault Springing)
                for a in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
                    ox = x_pos + 0.14 * math.cos(a)
                    oz = z_pos + 0.14 * math.sin(a)
                    bpy.ops.mesh.primitive_cylinder_add(
                        vertices=8,
                        radius=0.06,
                        depth=3.2,
                        location=(ox, 0.0, oz)
                    )
                    pillars.append(bpy.context.active_object)
        
        # 2. 建立天頂尖肋拱頂 (Pointed Vault Ribs)
        for i in range(4):
            z_pos = (i - 1.5) * 1.8
            # 尖拱由左右兩個偏心半圓交匯而成 (Ogive arch)
            for side in (-1.0, 1.0):
                bpy.ops.mesh.primitive_torus_add(
                    major_radius=1.6,
                    minor_radius=0.05,
                    major_segments=24,
                    minor_segments=8,
                    location=(side * 0.8, 1.6, z_pos),
                    rotation=(math.pi * 0.5, 0.0, 0.0)
                )
                arch = bpy.context.active_object
                pillars.append(arch)

        # 3. 端點巨型玫瑰窗外圈 (Rose Window Tracery)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=1.2,
            minor_radius=0.08,
            major_segments=32,
            minor_segments=8,
            location=(0.0, 1.5, 3.6),
            rotation=(0.0, 0.0, 0.0)
        )
        pillars.append(bpy.context.active_object)

        # 合併所有部件為單一 Mesh
        bpy.ops.object.select_all(action='SELECT')
        bpy.context.view_layer.objects.active = pillars[0]
        bpy.ops.object.join()
        return bpy.context.active_object

    def _build_chronos_clockwork_astrolabe_mesh() -> bpy.types.Object:
        """
        🕰️ 渾天時鐘星盤 (Chronos Clockwork Astrolabe):
        包含 3 重同心黃道經緯環 (Equatorial / Meridian Rings) 與中心天體核心
        """
        _reset_blender_scene()
        parts = []

        # 1. 外層赤道黃道帶 (Equatorial Ring with Gear Teeth)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=1.8,
            minor_radius=0.07,
            major_segments=48,
            minor_segments=12,
            location=(0.0, 0.0, 0.0),
            rotation=(math.pi * 0.12, math.pi * 0.08, 0.0)
        )
        parts.append(bpy.context.active_object)

        # 齒輪外齒陣列 (32 顆精細棘齒)
        for g_i in range(32):
            ang = g_i * (2.0 * math.pi / 32.0)
            gx = 1.85 * math.cos(ang)
            gy = 1.85 * math.sin(ang)
            bpy.ops.mesh.primitive_cube_add(
                size=0.12,
                location=(gx, gy, 0.0),
                rotation=(0.0, 0.0, ang)
            )
            parts.append(bpy.context.active_object)

        # 2. 中層子午圈環 (Meridian Colure Ring)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=1.5,
            minor_radius=0.06,
            major_segments=40,
            minor_segments=10,
            location=(0.0, 0.0, 0.0),
            rotation=(math.pi * 0.5, math.pi * 0.25, 0.0)
        )
        parts.append(bpy.context.active_object)

        # 3. 內層二至圈環 (Solstitial Ring)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=1.2,
            minor_radius=0.05,
            major_segments=36,
            minor_segments=8,
            location=(0.0, 0.0, 0.0),
            rotation=(0.0, math.pi * 0.45, math.pi * 0.15)
        )
        parts.append(bpy.context.active_object)

        # 4. 中心天球核心 (Celestial Central Sun Core)
        bpy.ops.mesh.primitive_ico_sphere_add(
            subdivisions=3,
            radius=0.45,
            location=(0.0, 0.0, 0.0)
        )
        parts.append(bpy.context.active_object)

        # 5. 貫穿極軸指針 (Polar Axis Spindle)
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=12,
            radius=0.04,
            depth=4.2,
            location=(0.0, 0.0, 0.0),
            rotation=(math.pi * 0.25, math.pi * 0.15, 0.0)
        )
        parts.append(bpy.context.active_object)

        bpy.ops.object.select_all(action='SELECT')
        bpy.context.view_layer.objects.active = parts[0]
        bpy.ops.object.join()
        return bpy.context.active_object

    def _build_minimalist_light_corridor_mesh() -> bpy.types.Object:
        """
        🏛️ 極簡光之門扉 (Minimalist Tadao Ando Light Corridor):
        清水模巨型柱梁門框、中央垂直刀鋒光隙、遞進式基座階梯
        """
        _reset_blender_scene()
        parts = []

        # 左右兩側清水模厚重門壁
        for side in (-1.0, 1.0):
            bpy.ops.mesh.primitive_cube_add(
                size=1.0,
                location=(side * 1.15, 0.0, 0.0),
                scale=(0.85, 3.2, 0.6)
            )
            parts.append(bpy.context.active_object)

        # 頂部水平巨石橫梁 (Monumental Lintel)
        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(0.0, 1.85, 0.0),
            scale=(3.2, 0.55, 0.65)
        )
        parts.append(bpy.context.active_object)

        # 底部三層踏步基座 (Stepped Plinth)
        for step_i in range(3):
            bpy.ops.mesh.primitive_cube_add(
                size=1.0,
                location=(0.0, -1.65 - step_i * 0.18, 0.0),
                scale=(3.6 + step_i * 0.4, 0.15, 1.6 + step_i * 0.4)
            )
            parts.append(bpy.context.active_object)

        bpy.ops.object.select_all(action='SELECT')
        bpy.context.view_layer.objects.active = parts[0]
        bpy.ops.object.join()
        return bpy.context.active_object

    def _build_cyber_skyline_grid_mesh() -> bpy.types.Object:
        """
        🌆 賽博天際線大廈群 (Cyber Skyline Grid):
        7 棟階梯式粗獷退縮巨構摩天大樓、通訊天線尖頂、跨樓層空橋走廊
        """
        _reset_blender_scene()
        parts = []

        tower_configs = [
            (-2.6, 0.0, 0.0, 0.75, 4.2, 0.75),
            (-1.6, 0.0, 0.3, 0.65, 3.6, 0.65),
            (-0.7, 0.0, -0.2, 0.55, 4.8, 0.55),
            (0.1, 0.0, 0.1, 0.85, 5.5, 0.85),
            (1.0, 0.0, -0.1, 0.60, 3.9, 0.60),
            (1.9, 0.0, 0.2, 0.70, 4.4, 0.70),
            (2.8, 0.0, -0.3, 0.80, 4.9, 0.80),
        ]
        for tx, ty, tz, sx, sy, sz in tower_configs:
            # 主塔樓
            bpy.ops.mesh.primitive_cube_add(
                size=1.0,
                location=(tx, ty, tz),
                scale=(sx, sy, sz)
            )
            parts.append(bpy.context.active_object)
            # 頂部退縮階梯 (Setback)
            bpy.ops.mesh.primitive_cube_add(
                size=1.0,
                location=(tx, ty + sy * 0.55, tz),
                scale=(sx * 0.65, sy * 0.25, sz * 0.65)
            )
            parts.append(bpy.context.active_object)
            # 頂部通信針塔 (Spire)
            bpy.ops.mesh.primitive_cylinder_add(
                vertices=8,
                radius=0.04,
                depth=sy * 0.45,
                location=(tx, ty + sy * 0.75, tz)
            )
            parts.append(bpy.context.active_object)

        # 兩條高空互聯天橋 (Skybridges)
        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(-1.15, 0.85, 0.05),
            scale=(1.4, 0.12, 0.18)
        )
        parts.append(bpy.context.active_object)
        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(1.45, 1.25, 0.05),
            scale=(1.3, 0.12, 0.18)
        )
        parts.append(bpy.context.active_object)

        bpy.ops.object.select_all(action='SELECT')
        bpy.context.view_layer.objects.active = parts[0]
        bpy.ops.object.join()
        return bpy.context.active_object

    def _build_solitary_hero_mesh() -> bpy.types.Object:
        """
        🗿 孤寂英雄碑 (Solitary Hero Monolith / Obelisk):
        古老四棱方尖碑、錐形金字塔頂 (Pyramidion)、倒角凹槽符文槽
        """
        _reset_blender_scene()
        parts = []

        # 錐度四方碑柱主體 (Tapered Shaft)
        bpy.ops.mesh.primitive_cone_add(
            vertices=4,
            radius1=0.65,
            radius2=0.42,
            depth=4.2,
            location=(0.0, 0.0, 0.0)
        )
        parts.append(bpy.context.active_object)

        # 頂部方尖錐頂 (Pyramidion Capstone)
        bpy.ops.mesh.primitive_cone_add(
            vertices=4,
            radius1=0.42,
            radius2=0.0,
            depth=0.75,
            location=(0.0, 2.475, 0.0)
        )
        parts.append(bpy.context.active_object)

        # 雙層厚重碑座
        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(0.0, -2.25, 0.0),
            scale=(1.6, 0.35, 1.6)
        )
        parts.append(bpy.context.active_object)
        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(0.0, -2.55, 0.0),
            scale=(2.2, 0.25, 2.2)
        )
        parts.append(bpy.context.active_object)

        bpy.ops.object.select_all(action='SELECT')
        bpy.context.view_layer.objects.active = parts[0]
        bpy.ops.object.join()
        return bpy.context.active_object

    def _build_universal_sacred_monolith_mesh() -> bpy.types.Object:
        """
        ✨ 通用神聖幾何核心 (Universal Sacred Monolith - Tier 2 Fallback):
        星狀八面體 (Stellated Octahedron / Merkabah) 嵌套於正二十面體光環骨架內
        """
        _reset_blender_scene()
        parts = []

        # 核心八面體 (Octahedron)
        bpy.ops.mesh.primitive_cone_add(
            vertices=4,
            radius1=1.0,
            radius2=0.0,
            depth=1.414,
            location=(0.0, 0.707, 0.0)
        )
        parts.append(bpy.context.active_object)
        bpy.ops.mesh.primitive_cone_add(
            vertices=4,
            radius1=1.0,
            radius2=0.0,
            depth=1.414,
            location=(0.0, -0.707, 0.0),
            rotation=(math.pi, 0.0, 0.0)
        )
        parts.append(bpy.context.active_object)

        # 外層二十面體線框 (Icosahedron Cage)
        bpy.ops.mesh.primitive_ico_sphere_add(
            subdivisions=1,
            radius=1.85,
            location=(0.0, 0.0, 0.0)
        )
        ico = bpy.context.active_object
        # 轉換為線框 (Wireframe modifier)
        mod = ico.modifiers.new(name="Wireframe", type='WIREFRAME')
        mod.thickness = 0.04
        bpy.ops.object.modifier_apply(modifier="Wireframe")
        parts.append(ico)

        bpy.ops.object.select_all(action='SELECT')
        bpy.context.view_layer.objects.active = parts[0]
        bpy.ops.object.join()
        return bpy.context.active_object

    def _sample_mesh_surface_poisson(
        obj: bpy.types.Object,
        target_point_count: int = 65536
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """
        將 Blender Object 之網格三角化、歸一化座標，並以面積權重分層抽樣表面點雲。
        回傳：
        - points: (N, 3) float32
        - normals: (N, 3) float32
        - curvature: (N,) float32
        - bounds: (2, 3) float32
        - occlusion_hull: (M, 3) float32
        """
        # 確保網格三角化 (Triangulation)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.faces.ensure_lookup_table()
        bm.verts.ensure_lookup_table()

        # 1. 座標中心化與尺度歸一化
        raw_verts = np.array([v.co for v in bm.verts], dtype=np.float32)
        min_b = np.min(raw_verts, axis=0)
        max_b = np.max(raw_verts, axis=0)
        center = (min_b + max_b) * 0.5
        extent = np.max(max_b - min_b)
        scale_factor = 1.0 / max(1e-4, extent)

        center_vec = Vector((float(center[0]), float(center[1]), float(center[2])))
        scale_f = float(scale_factor)
        for v in bm.verts:
            v.co = (v.co - center_vec) * scale_f

        bm.normal_update()

        # 2. 計算各三角形面積
        faces = list(bm.faces)
        num_faces = len(faces)
        face_areas = np.zeros(num_faces, dtype=np.float64)
        face_v0 = np.zeros((num_faces, 3), dtype=np.float32)
        face_v1 = np.zeros((num_faces, 3), dtype=np.float32)
        face_v2 = np.zeros((num_faces, 3), dtype=np.float32)
        face_norm = np.zeros((num_faces, 3), dtype=np.float32)

        for f_idx, f in enumerate(faces):
            face_areas[f_idx] = max(1e-8, f.calc_area())
            face_v0[f_idx] = f.verts[0].co
            face_v1[f_idx] = f.verts[1].co
            face_v2[f_idx] = f.verts[2].co
            face_norm[f_idx] = f.normal

        tot_area = np.sum(face_areas)
        probs = face_areas / tot_area

        # 3. 面積加權分層取樣 (Stratified Surface Sampling)
        rng = np.random.RandomState(42)
        chosen_faces = rng.choice(num_faces, size=target_point_count, p=probs)

        # 重心座標均勻抽樣 (Barycentric Coordinates)
        r1 = rng.uniform(0.0, 1.0, size=target_point_count).astype(np.float32)
        r2 = rng.uniform(0.0, 1.0, size=target_point_count).astype(np.float32)
        sqrt_r1 = np.sqrt(r1)
        u_b = 1.0 - sqrt_r1
        v_b = sqrt_r1 * (1.0 - r2)
        w_b = sqrt_r1 * r2

        p0 = face_v0[chosen_faces]
        p1 = face_v1[chosen_faces]
        p2 = face_v2[chosen_faces]
        sampled_points = (
            u_b[:, None] * p0 +
            v_b[:, None] * p1 +
            w_b[:, None] * p2
        ).astype(np.float32)

        sampled_normals = face_norm[chosen_faces].astype(np.float32)

        # 4. 計算表面局部曲率 (Curvature / Edge Sharpness)
        # 簡單估算：頂點法線與三角面法線之夾角散度
        vert_normals = np.zeros((num_faces, 3), dtype=np.float32)
        for f_idx, f in enumerate(faces):
            vn = (np.array(f.verts[0].normal) + np.array(f.verts[1].normal) + np.array(f.verts[2].normal)) / 3.0
            vert_normals[f_idx] = vn / max(1e-4, np.linalg.norm(vn))

        norm_dot = np.sum(sampled_normals * vert_normals[chosen_faces], axis=1)
        curvature = np.clip(1.0 - norm_dot, 0.0, 1.0).astype(np.float32)

        # 5. 計算邊界盒與簡化凸包
        norm_verts = np.array([v.co for v in bm.verts], dtype=np.float32)
        new_min_b = np.min(norm_verts, axis=0)
        new_max_b = np.max(norm_verts, axis=0)
        bounds = np.stack([new_min_b, new_max_b], axis=0).astype(np.float32)

        # 簡化 8 頂點 Bounding Box 作為遮蔽凸包
        hull_pts = np.array([
            [new_min_b[0], new_min_b[1], new_min_b[2]],
            [new_max_b[0], new_min_b[1], new_min_b[2]],
            [new_max_b[0], new_max_b[1], new_min_b[2]],
            [new_min_b[0], new_max_b[1], new_min_b[2]],
            [new_min_b[0], new_min_b[1], new_max_b[2]],
            [new_max_b[0], new_min_b[1], new_max_b[2]],
            [new_max_b[0], new_max_b[1], new_max_b[2]],
            [new_min_b[0], new_max_b[1], new_max_b[2]],
        ], dtype=np.float32)

        bm.free()
        return sampled_points, sampled_normals, curvature, bounds, hull_pts


# ============================================================================
# 純 Python 解析幾何生成器 (若系統無 Blender 時之零依賴保底引擎)
# ============================================================================

def _generate_pure_analytical_asset(asset_name: str, point_count: int = 65536) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    純 NumPy 實作之解析幾何表面點雲生成器：
    保障在無 Blender 環境下亦能 100% 產出高品質點雲與法線
    """
    rng = np.random.RandomState(42)

    if asset_name in ("SACRED_CATHEDRAL_NAVE", "MINIMALIST_LIGHT_CORRIDOR"):
        # 🏛️ 矩形門扉與圓柱束柱幾何
        n_side = point_count // 3
        # 左右兩面
        y_side = rng.uniform(-0.5, 0.5, n_side * 2)
        z_side = rng.uniform(-0.25, 0.25, n_side * 2)
        x_left = np.full(n_side, -0.38) + rng.normal(0, 0.02, n_side)
        x_right = np.full(n_side, 0.38) + rng.normal(0, 0.02, n_side)
        pts_left = np.column_stack([x_left, y_side[:n_side], z_side[:n_side]])
        pts_right = np.column_stack([x_right, y_side[n_side:], z_side[n_side:]])
        
        # 頂部橫樑
        n_top = point_count - n_side * 2
        x_top = rng.uniform(-0.45, 0.45, n_top)
        y_top = np.full(n_top, 0.42) + rng.normal(0, 0.02, n_top)
        z_top = rng.uniform(-0.25, 0.25, n_top)
        pts_top = np.column_stack([x_top, y_top, z_top])
        
        points = np.vstack([pts_left, pts_right, pts_top]).astype(np.float32)
        normals = np.zeros_like(points)
        normals[:n_side, 0] = -1.0
        normals[n_side:n_side*2, 0] = 1.0
        normals[n_side*2:, 1] = 1.0
        curvature = np.zeros(point_count, dtype=np.float32)

    elif asset_name == "CHRONOS_CLOCKWORK_ASTROLABE":
        # 🕰️ 渾天三環與核心天球
        n_ring = point_count // 4
        # 環 1 (XY 平面)
        th1 = rng.uniform(0, 2 * math.pi, n_ring)
        r1 = 0.45 + rng.normal(0, 0.015, n_ring)
        pts1 = np.column_stack([r1 * np.cos(th1), r1 * np.sin(th1), rng.normal(0, 0.01, n_ring)])
        norm1 = np.column_stack([np.cos(th1), np.sin(th1), np.zeros(n_ring)])

        # 環 2 (YZ 平面)
        th2 = rng.uniform(0, 2 * math.pi, n_ring)
        r2 = 0.38 + rng.normal(0, 0.015, n_ring)
        pts2 = np.column_stack([rng.normal(0, 0.01, n_ring), r2 * np.cos(th2), r2 * np.sin(th2)])
        norm2 = np.column_stack([np.zeros(n_ring), np.cos(th2), np.sin(th2)])

        # 環 3 (XZ 平面)
        th3 = rng.uniform(0, 2 * math.pi, n_ring)
        r3 = 0.32 + rng.normal(0, 0.015, n_ring)
        pts3 = np.column_stack([r3 * np.cos(th3), rng.normal(0, 0.01, n_ring), r3 * np.sin(th3)])
        norm3 = np.column_stack([np.cos(th3), np.zeros(n_ring), np.sin(th3)])

        # 核心天體
        n_core = point_count - n_ring * 3
        u_c = rng.uniform(0, 1, n_core)
        v_c = rng.uniform(0, 1, n_core)
        phi_c = 2 * math.pi * u_c
        theta_c = np.arccos(2 * v_c - 1)
        r_core = 0.12
        cx = r_core * np.sin(theta_c) * np.cos(phi_c)
        cy = r_core * np.sin(theta_c) * np.sin(phi_c)
        cz = r_core * np.cos(theta_c)
        pts_core = np.column_stack([cx, cy, cz])
        norm_core = pts_core / r_core

        points = np.vstack([pts1, pts2, pts3, pts_core]).astype(np.float32)
        normals = np.vstack([norm1, norm2, norm3, norm_core]).astype(np.float32)
        curvature = np.zeros(point_count, dtype=np.float32)

    else:
        # 🗿 通用方尖碑 / 柏拉圖雙錐 (Octahedral Bipyramid)
        u_p = rng.uniform(0, 1, point_count)
        v_p = rng.uniform(0, 1, point_count)
        phi_p = 2 * math.pi * u_p
        h_p = rng.uniform(-0.5, 0.5, point_count)
        r_p = (0.5 - np.abs(h_p)) * 0.45
        points = np.column_stack([
            r_p * np.cos(phi_p),
            h_p,
            r_p * np.sin(phi_p)
        ]).astype(np.float32)
        normals = np.column_stack([
            np.cos(phi_p),
            np.sign(h_p) * 0.3,
            np.sin(phi_p)
        ]).astype(np.float32)
        normals /= np.linalg.norm(normals, axis=1, keepdims=True)
        curvature = np.zeros(point_count, dtype=np.float32)

    bounds = np.array([[-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]], dtype=np.float32)
    hull_pts = np.array([
        [-0.5, -0.5, -0.5], [0.5, -0.5, -0.5], [0.5, 0.5, -0.5], [-0.5, 0.5, -0.5],
        [-0.5, -0.5, 0.5], [0.5, -0.5, 0.5], [0.5, 0.5, 0.5], [-0.5, 0.5, 0.5]
    ], dtype=np.float32)
    return points, normals, curvature, bounds, hull_pts


# ============================================================================
# 主控調度與烘焙流程
# ============================================================================

CORE_MATRIX_ASSETS = [
    "SACRED_CATHEDRAL_NAVE",
    "CHRONOS_CLOCKWORK_ASTROLABE",
    "MINIMALIST_LIGHT_CORRIDOR",
    "CYBER_SKYLINE_GRID",
    "SOLITARY_HERO",
    "UNIVERSAL_SACRED_MONOLITH",
]


def _build_open_asset_mesh_in_blender(
    model_path: str,
    seed: int = 0,
    variation_strength: float = 0.0
) -> "bpy.types.Object":
    """
    🌐 開源/外部 3D 模型載入與參數化種子變種 (Blender 4.5 LTS):
    - 自動重設場景並導入 glTF / OBJ / FBX 網格。
    - 剝離所有外部混亂材質與貼圖，僅保留真實高維拓撲。
    - 根據曲目種子 (Song Seed) 施加受控噪聲微位移 (Displacement) 與晶格微變種，杜絕千篇一律。
    """
    _reset_blender_scene()
    p = Path(model_path)
    if not p.exists():
        print(f"[ALCHEMIST WARNING] 模型路徑不存在 {model_path}，降級使用通用神聖核心")
        return _build_universal_sacred_monolith_mesh()

    ext = p.suffix.lower()
    try:
        if ext in [".gltf", ".glb"]:
            bpy.ops.import_scene.gltf(filepath=str(p.resolve()))
        elif ext == ".obj":
            if hasattr(bpy.ops.wm, "obj_import"):
                bpy.ops.wm.obj_import(filepath=str(p.resolve()))
            else:
                bpy.ops.import_scene.obj(filepath=str(p.resolve()))
        elif ext == ".fbx":
            bpy.ops.import_scene.fbx(filepath=str(p.resolve()))
    except Exception as e:
        print(f"[ALCHEMIST ERROR] 導入外部 3D 模型失敗 {p}: {e}")
        return _build_universal_sacred_monolith_mesh()

    mesh_objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    if not mesh_objs:
        return _build_universal_sacred_monolith_mesh()

    bpy.context.view_layer.objects.active = mesh_objs[0]
    for o in mesh_objs:
        o.select_set(True)
    if len(mesh_objs) > 1:
        bpy.ops.object.join()

    active_obj = bpy.context.view_layer.objects.active

    # 移除所有原生材質 (落實色彩脫水原則，杜絕塑料貼圖色)
    active_obj.data.materials.clear()

    # 參數化種子變種 (Parametric Seed-based Variation)
    if variation_strength > 0.001 and seed != 0:
        try:
            mod = active_obj.modifiers.new(name="ParametricVariation", type='DISPLACE')
            tex = bpy.data.textures.new(name=f"VarTex_{seed}", type='CLOUDS')
            tex.noise_scale = 0.65 + (seed % 9) * 0.12
            mod.texture = tex
            mod.strength = float(variation_strength)
            bpy.ops.object.modifier_apply(modifier="ParametricVariation")
        except Exception as e:
            print(f"[ALCHEMIST WARNING] 變種修改器應用微疵: {e}")

    return active_obj


def _build_image_relief_mesh_in_blender(image_path: str, relief_depth: float = 0.45) -> "bpy.types.Object":
    """
    🖼️ 2D 概念圖轉 3D 深度地貌網格 (Blender 4.5 LTS 核心):
    利用細分網格與圖像灰度/亮度置換，生成具備峽谷微曲面與遠景透視的 3D 地貌流形。
    """
    _reset_blender_scene()
    
    # 建立 128x128 高密度細分網格平面
    bpy.ops.mesh.primitive_grid_add(
        x_subdivisions=128,
        y_subdivisions=128,
        size=2.0,
        location=(0.0, 0.0, 0.0)
    )
    grid_obj = bpy.context.active_object
    
    # 若有可用圖像，加載材質與 Displacement 修改器
    img_p = Path(image_path)
    if img_p.exists():
        try:
            b_img = bpy.data.images.load(str(img_p.resolve()))
            tex = bpy.data.textures.new(name="ConceptDepthTex", type='IMAGE')
            tex.image = b_img
            
            # 加入位移修改器 (Displace Modifier)
            mod = grid_obj.modifiers.new(name="ConceptDisplace", type='DISPLACE')
            mod.texture = tex
            mod.strength = float(relief_depth)
            mod.mid_level = 0.5
            
            # 套用修改器轉化為實體頂點
            bpy.ops.object.modifier_apply(modifier="ConceptDisplace")
        except Exception as e:
            print(f"[ALCHEMIST WARNING] Blender 圖像置換應用異常: {e}，使用自適應幾何凹面")

    # 沿 Y 軸微拱起形成凹面全景劇場 (Amphitheater Panorama)
    bm = bmesh.new()
    bm.from_mesh(grid_obj.data)
    for v in bm.verts:
        r2 = v.co.x * v.co.x + v.co.y * v.co.y
        v.co.z += 0.18 * r2  # 邊緣向上捲起形成景深包覆感
    bm.to_mesh(grid_obj.data)
    bm.free()

    # 旋轉至符合相機主視角 (+Y Up)
    grid_obj.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
    bpy.ops.object.transform_apply(rotation=True)

    return grid_obj


def _generate_image_relief_pure_python(
    image_path: str,
    point_count: int = 65536,
    relief_depth: float = 0.45
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    純 Python 離線圖像 2D 轉 3D 深度地貌生成器 (保底安全引擎):
    利用亮度梯度與索貝爾邊緣，合成 (X, Y, Z)、法向量與曲率 κ。
    """
    img_p = Path(image_path)
    gray = None
    if img_p.exists():
        try:
            import cv2
            img_bgr = cv2.imread(str(img_p.resolve()))
            if img_bgr is not None:
                gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
        except Exception:
            pass
        if gray is None:
            try:
                from PIL import Image
                pil_img = Image.open(str(img_p.resolve())).convert("L")
                gray = np.array(pil_img, dtype=np.float32) / 255.0
            except Exception:
                pass

    res = 256
    if gray is not None:
        # 重採樣至 256x256
        h, w = gray.shape
        gy, gx = np.meshgrid(np.linspace(0, h - 1, res), np.linspace(0, w - 1, res), indexing='ij')
        # 簡易雙線性採樣
        gx0 = np.clip(np.floor(gx).astype(int), 0, w - 1)
        gy0 = np.clip(np.floor(gy).astype(int), 0, h - 1)
        depth_map = gray[gy0, gx0]
    else:
        # 若圖像無法讀取，以高頻噪波地貌保底
        xx, yy = np.meshgrid(np.linspace(-1, 1, res), np.linspace(-1, 1, res))
        depth_map = 0.5 + 0.3 * np.sin(xx * 5.0) * np.cos(yy * 5.0) + 0.2 * np.cos(xx * 11.0)

    # 構造 3D 座標 (X: 橫向, Y: 垂直地貌, Z: 景深層次)
    u_grid = np.linspace(-0.5, 0.5, res)
    v_grid = np.linspace(-0.5, 0.5, res)
    xx, zz = np.meshgrid(u_grid, v_grid)
    yy = (depth_map - 0.5) * float(relief_depth) + 0.15 * (xx * xx + zz * zz)

    # 計算數值法線 (Central Differences)
    dy_dx = np.gradient(yy, axis=1) * (res)
    dy_dz = np.gradient(yy, axis=0) * (res)
    nx = -dy_dx
    ny = np.ones_like(yy)
    nz = -dy_dz
    norm_len = np.maximum(1e-4, np.sqrt(nx * nx + ny * ny + nz * nz))
    nx /= norm_len
    ny /= norm_len
    nz /= norm_len

    # 計算表面曲率 κ (Laplacian Divergence)
    laplacian = np.gradient(dy_dx, axis=1) + np.gradient(dy_dz, axis=0)
    curvature = np.clip(np.abs(laplacian) * 0.15, 0.0, 1.0).flatten().astype(np.float32)

    all_pts = np.column_stack([xx.flatten(), yy.flatten(), zz.flatten()]).astype(np.float32)
    all_norms = np.column_stack([nx.flatten(), ny.flatten(), nz.flatten()]).astype(np.float32)

    # 分層泊松下採樣
    total_samples = len(all_pts)
    if total_samples > point_count:
        step = max(1, total_samples // point_count)
        indices = np.arange(0, total_samples, step)[:point_count]
        points = all_pts[indices]
        normals = all_norms[indices]
        curv = curvature[indices]
    else:
        points = all_pts
        normals = all_norms
        curv = curvature

    bounds = np.array([np.min(points, axis=0), np.max(points, axis=0)], dtype=np.float32)
    hull_pts = bounds.copy()
    return points, normals, curv, bounds, hull_pts


def ingest_2d_concept_to_world_mesh(
    image_path: str,
    target_name: str,
    output_dir: Optional[Path] = None,
    point_count: int = 65536,
    relief_depth: float = 0.45
) -> Path:
    """
    🌌 2D 概念圖直通 3D 泊松流形 (Concept Image to 3D World Model Mesh):
    - 自動判斷環境（Blender Headless / 純 Python）
    - 生成具備凹面景深包覆的 3D 地貌與建築流形
    - 輸出標準化 .npz，與現有 3D 體積光場引擎 100% 契合
    """
    out_dir = output_dir or BAKED_NPZ_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{target_name}_mesh.npz"

    if _is_running_inside_blender():
        obj = _build_image_relief_mesh_in_blender(image_path, relief_depth=relief_depth)
        points, normals, curvature, bounds, hull_pts = _sample_mesh_surface_poisson(obj, point_count)
        engine_type = "Blender_4.5_Image_Displacement"
    else:
        # 外部環境：優先嘗試調用 Blender Headless
        blender_bin = find_blender_binary()
        if blender_bin:
            cmd = [
                blender_bin,
                "-b",
                "--factory-startup",
                "-P", str(Path(__file__).resolve()),
                "--",
                "--image", str(Path(image_path).resolve()),
                "--name", target_name,
                "--points", str(point_count),
                "--outdir", str(out_dir),
            ]
            try:
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
                if res.returncode == 0 and out_path.exists():
                    print(f"[ALCHEMIST SUCCESS] 🚀 Blender Headless 成功將概念圖構建為 3D 世界: {out_path}")
                    return out_path
                else:
                    print(f"[ALCHEMIST WARNING] Blender 背景生圖構網未遂，轉用純 Python 解析引擎: {res.stderr}")
            except subprocess.TimeoutExpired:
                print("[ALCHEMIST WARNING] Blender 背景生圖構網超時 (180s)，轉用純 Python 解析引擎")

        points, normals, curvature, bounds, hull_pts = _generate_image_relief_pure_python(
            image_path, point_count=point_count, relief_depth=relief_depth
        )
        engine_type = "Pure_NumPy_Image_Relief"

    y_min_p, y_max_p = float(np.min(points[:, 1])), float(np.max(points[:, 1]))
    geodesic_u = np.clip((points[:, 1] - y_min_p) / max(1e-5, y_max_p - y_min_p), 0.0, 1.0).astype(np.float32)
    ao = np.clip((1.0 - curvature * 0.55) * (0.55 + 0.45 * np.clip(normals[:, 1] * 0.5 + 0.5, 0.15, 1.0)), 0.25, 1.0).astype(np.float32)

    np.savez_compressed(
        out_path,
        points=points,
        normals=normals,
        curvature=curvature,
        geodesic_u=geodesic_u,
        ao=ao,
        bounds=bounds,
        occlusion_hull=hull_pts,
        asset_name=target_name,
        source_image=str(image_path),
        engine_type=engine_type,
        point_count=len(points)
    )
    print(f"[ALCHEMIST SUCCESS] ✨ 2D 概念圖已完成 3D 幾何升維: {out_path} ({len(points)} pts, engine={engine_type})")
    return out_path


def bake_asset(
    asset_name: str,
    output_dir: Path,
    point_count: int = 65536,
    model_path: Optional[str] = None,
    seed: int = 0,
    variation_strength: float = 0.0
) -> Path:
    """執行單一資產之烘焙與 .npz 導出 (支援程序化核心與開源外部 3D 模型)"""
    output_dir.mkdir(parents=True, exist_ok=True)
    suffix = f"_var{seed}" if seed != 0 else ""
    out_path = output_dir / f"{asset_name}{suffix}_mesh.npz"

    if _is_running_inside_blender():
        # 在 Blender 內部執行
        if model_path and Path(model_path).exists():
            obj = _build_open_asset_mesh_in_blender(model_path, seed=seed, variation_strength=variation_strength)
            engine_type = "Blender_4.5_LTS_OpenAsset"
        elif asset_name == "SACRED_CATHEDRAL_NAVE":
            obj = _build_sacred_cathedral_nave_mesh()
            engine_type = "Blender_4.5_LTS"
        elif asset_name == "CHRONOS_CLOCKWORK_ASTROLABE":
            obj = _build_chronos_clockwork_astrolabe_mesh()
            engine_type = "Blender_4.5_LTS"
        elif asset_name == "MINIMALIST_LIGHT_CORRIDOR":
            obj = _build_minimalist_light_corridor_mesh()
            engine_type = "Blender_4.5_LTS"
        elif asset_name == "CYBER_SKYLINE_GRID":
            obj = _build_cyber_skyline_grid_mesh()
            engine_type = "Blender_4.5_LTS"
        elif asset_name == "SOLITARY_HERO":
            obj = _build_solitary_hero_mesh()
            engine_type = "Blender_4.5_LTS"
        else:
            obj = _build_universal_sacred_monolith_mesh()
            engine_type = "Blender_4.5_LTS"

        points, normals, curvature, bounds, hull_pts = _sample_mesh_surface_poisson(obj, point_count)
    else:
        # 在純 Python 環境執行解析幾何
        points, normals, curvature, bounds, hull_pts = _generate_pure_analytical_asset(asset_name, point_count)
        engine_type = "Pure_NumPy_Analytical"

    y_min_p, y_max_p = float(np.min(points[:, 1])), float(np.max(points[:, 1]))
    geodesic_u = np.clip((points[:, 1] - y_min_p) / max(1e-5, y_max_p - y_min_p), 0.0, 1.0).astype(np.float32)
    ao = np.clip((1.0 - curvature * 0.55) * (0.55 + 0.45 * np.clip(normals[:, 1] * 0.5 + 0.5, 0.15, 1.0)), 0.25, 1.0).astype(np.float32)

    np.savez_compressed(
        out_path,
        points=points,
        normals=normals,
        curvature=curvature,
        geodesic_u=geodesic_u,
        ao=ao,
        bounds=bounds,
        occlusion_hull=hull_pts,
        asset_name=asset_name,
        seed=seed,
        engine_type=engine_type,
        point_count=len(points)
    )
    print(f"[BAKE SUCCESS] ✨ {asset_name}{suffix} -> {out_path} ({len(points)} pts, engine={engine_type})")
    return out_path


def main():
    parser = argparse.ArgumentParser(description="Blender Geometric Alchemist - 3D Asset Pre-Baking Tool")
    parser.add_argument("--asset", type=str, default="ALL", help="資產名稱或 ALL")
    parser.add_argument("--matrix", type=str, default="", help="世界母體名稱 (自動聯動開源資產庫)")
    parser.add_argument("--model", type=str, default="", help="外部 3D 模型路徑 (glTF/OBJ/FBX)")
    parser.add_argument("--seed", type=int, default=0, help="變種隨機種子")
    parser.add_argument("--variation", type=float, default=0.0, help="變種形變強度 (0.0~0.5)")
    parser.add_argument("--image", type=str, default="", help="外部 2D 概念圖路徑 (以生成 3D 地貌世界)")
    parser.add_argument("--name", type=str, default="WORLD_MODEL_CUSTOM", help="2D 概念圖生成的自訂 3D 資產名稱")
    parser.add_argument("--points", type=int, default=65536, help="取樣點數 (預設 65536)")
    parser.add_argument("--outdir", type=str, default=str(BAKED_NPZ_DIR), help="導出目錄")
    parser.add_argument("--force-analytical", action="store_true", help="強制使用純 Python 解析幾何")
    parser.add_argument("--auto-fetch", action="store_true", help="自動從開源 3D 庫檢索下載")
    
    # 處理 Blender 傳遞的參數 (Blender 參數以 '--' 分隔)
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = argv[1:]
    args = parser.parse_args(argv)

    out_dir = Path(args.outdir)

    # 若指定了 2D 概念圖，執行圖像升維為 3D 流形
    if args.image:
        ingest_2d_concept_to_world_mesh(
            image_path=args.image,
            target_name=args.name,
            output_dir=out_dir,
            point_count=args.points
        )
        return

    # 若指定了世界母體或模型
    model_path = args.model
    matrix_name = args.matrix or (args.asset if args.asset != "ALL" else "")

    if (args.auto_fetch or matrix_name) and not model_path:
        # 自動從開源資產庫檢索
        try:
            sys.path.append(str(Path(__file__).resolve().parent))
            from open_3d_asset_ingester import Open3DAssetIngester
            ingester = Open3DAssetIngester()
            fetched_p = ingester.resolve_and_fetch_world_matrix_asset(matrix_name, index=args.seed)
            if fetched_p and fetched_p.exists():
                model_path = str(fetched_p)
                print(f"[ALCHEMIST] 🌐 已成功檢索到開源 3D 模型: {model_path}")
        except Exception as e:
            print(f"[ALCHEMIST WARNING] 開源資產自動檢索微疵: {e}")

    if _is_running_inside_blender():
        # 已在 Blender 內部，直接生成
        if matrix_name:
            bake_asset(
                matrix_name,
                out_dir,
                args.points,
                model_path=model_path,
                seed=args.seed,
                variation_strength=args.variation
            )
        else:
            targets = CORE_MATRIX_ASSETS if args.asset == "ALL" else [args.asset]
            for t in targets:
                bake_asset(t, out_dir, args.points)
    else:
        # 在外部 Python 中
        blender_bin = find_blender_binary()
        if blender_bin and not args.force_analytical:
            print(f"[ALCHEMIST] 🚀 檢測到 Blender 核心: {blender_bin}")
            print(f"[ALCHEMIST] 啟動 Blender Headless 背景烘焙程序...")
            cmd = [
                blender_bin,
                "-b",
                "--factory-startup",
                "-P", str(Path(__file__).resolve()),
                "--",
                "--asset", args.asset,
                "--matrix", matrix_name,
                "--model", model_path if model_path else "",
                "--seed", str(args.seed),
                "--variation", str(args.variation),
                "--points", str(args.points),
                "--outdir", str(out_dir),
            ]
            try:
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
                if res.returncode == 0 and "Traceback" not in res.stdout and "Traceback" not in res.stderr:
                    print(res.stdout)
                    print("[ALCHEMIST] 🎉 Blender Headless 批次烘焙全數圓滿完成！")
                    return
                else:
                    print(f"[ALCHEMIST WARNING] Blender 執行異常或含有 Traceback:\n{res.stdout}\n{res.stderr}")
                    print("[ALCHEMIST] 啟動自動平滑降級：轉為純 Python 解析幾何引擎...")
            except subprocess.TimeoutExpired:
                print("[ALCHEMIST WARNING] Blender Headless 批次烘焙超時 (180s)，轉為純 Python 解析幾何引擎...")

        # 降級至純 Python 解析幾何
        print("[ALCHEMIST] ⚙️ 使用純 Python 解析幾何烘焙引擎...")
        targets = [matrix_name] if matrix_name else (CORE_MATRIX_ASSETS if args.asset == "ALL" else [args.asset])
        for t in targets:
            bake_asset(t, out_dir, args.points, seed=args.seed)
        print("[ALCHEMIST] 🎉 解析幾何烘焙全數完成！")


if __name__ == "__main__":
    main()
