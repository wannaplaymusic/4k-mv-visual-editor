#!/usr/bin/env python3
"""
=============================================================================
4K MV Visual Integration Editor - 3D Cinematic Staging Engine
=============================================================================
職責：
1. 阿恩海姆視覺力矩平衡 (Arnheim Visual Weight Dynamics) 與三分法黃金構圖
2. 視錐體自適應尺度校準 (Frustum-Aware Scale & Metric Hierarchy)
3. 地表物理吸附 (Ground Snapping) 與微米級接觸陰影 (Contact Shadow)
4. 二階聲學彈道質量-彈簧-阻尼器 (Ballistic Mass-Spring-Damper) × Ambient 時間膨脹降頻 κ
5. 四大作者電影導演世界觀空間排演偏置 (L1 Auteur Staging Biases)
6. 三景層次多實例聚落排演 (Three-Tier Repoussoir & Multi-Instance Clustering)
7. 基於 geodesic_u 的四幕局部拓撲風化剝離 (Partial Topological Shedding) 與跨模型同胚過渡 (3D Point-Cloud Morphing)
=============================================================================
"""

import math
import numpy as np
from typing import Dict, Any, Tuple, Optional, List


class CinematicStagingEngine:
    """
    電影級 3D 場景空間排演與物理動力學調度引擎
    """

    def __init__(self):
        # 二階彈簧-阻尼器狀態 (Mass-Spring-Damper State)
        self.spring_x: float = 0.0
        self.spring_v: float = 0.0
        self.last_t: float = 0.0

        # 物理系統常數 (數十噸巨石慣性)
        self.mass: float = 2.4
        self.stiffness: float = 48.0   # 彈性係數 k
        self.damping: float = 9.8      # 黏滯阻尼係數 c

    def reset_physics(self):
        """重置物理狀態"""
        self.spring_x = 0.0
        self.spring_v = 0.0
        self.last_t = 0.0

    def compute_staging_pose(
        self,
        raw_pts: np.ndarray,
        raw_norms: np.ndarray,
        world_matrix: str,
        cam_pos: np.ndarray,
        cam_rot: np.ndarray,
        fov_deg: float = 52.0,
        aspect: float = 16.0 / 9.0,
        target_coverage: float = 0.62,
        t: float = 0.0,
        t_eff: Optional[float] = None,
        audio_feats: Optional[Dict[str, Any]] = None,
        auteur_worldview: str = "Tarkovsky",
        dialectical_stage: str = "Thesis",
        occurrence_index: int = 0,
        geodesic_u: Optional[np.ndarray] = None,
        asset_profile: Optional[Dict[str, Any]] = None,
        enable_clustering: bool = False,
    ) -> Tuple[np.ndarray, np.ndarray, Dict[str, Any]]:
        """
        計算 3D 資產在世界坐標系中的最終排演姿態、法線、四幕風化與地表物理接觸數據。

        Returns:
            staged_pts: (N, 3) 世界坐標系頂點
            staged_norms: (N, 3) 世界坐標系法線
            staging_meta: 包含接觸陰影、尺度、力矩偏移量、SDF 包圍球與聚落資訊的中繼資料
        """
        if raw_pts is None or len(raw_pts) == 0:
            return raw_pts, raw_norms, {}

        # -------------------------------------------------------------
        # 1. 聲學特徵與二階彈道慣性解算 (整合 Ambient 時間膨脹 κ)
        # -------------------------------------------------------------
        feats = audio_feats or {}
        sub_bass = float(feats.get("sub_bass", 0.45))
        harmonic = float(feats.get("harmonic", 0.50))
        tension = float(feats.get("tension", 0.35))
        is_beat = bool(feats.get("is_beat", False))
        time_dilation = float(feats.get("time_dilation", 0.08))

        # 使用導演時間膨脹後 Effective Time t_eff，確保 Ambient 極慢速冰川呼吸感
        t_clock = float(t_eff) if t_eff is not None else (t * max(0.02, min(1.0, time_dilation * 4.0)))

        dt = max(1e-4, min(0.066, t - self.last_t)) if self.last_t > 0 else 0.033
        self.last_t = t

        # 衝量注入 (Kick Impulse)
        impulse = (sub_bass ** 1.8) * 1.6 if is_beat else (sub_bass * 0.28)
        force = impulse - self.stiffness * self.spring_x - self.damping * self.spring_v
        accel = force / self.mass
        self.spring_v += accel * dt
        self.spring_x += self.spring_v * dt
        self.spring_x = float(np.clip(self.spring_x, -0.45, 0.45))

        # -------------------------------------------------------------
        # 2. 幾何包圍盒與尺度歸一化 (Metric Normalization)
        # -------------------------------------------------------------
        p_min = np.min(raw_pts, axis=0)
        p_max = np.max(raw_pts, axis=0)
        p_center = (p_min + p_max) * 0.5
        bound_diag = float(np.linalg.norm(p_max - p_min))
        bound_radius = max(1e-3, bound_diag * 0.5)

        centered_pts = (raw_pts - p_center[None, :]).astype(np.float32) / bound_radius
        norms_in = raw_norms.copy().astype(np.float32)

        # 計算或補齊歸一化高度場 geodesic_u ∈ [0, 1]
        if geodesic_u is None or len(geodesic_u) != len(centered_pts):
            y_lo, y_hi = float(np.min(centered_pts[:, 1])), float(np.max(centered_pts[:, 1]))
            geodesic_u = np.clip((centered_pts[:, 1] - y_lo) / max(1e-5, y_hi - y_lo), 0.0, 1.0).astype(np.float32)

        # -------------------------------------------------------------
        # 3. 四幕辯證 × geodesic_u 局部拓撲風化與克拉尼共振 (Morphogenesis)
        # -------------------------------------------------------------
        stage_lower = str(dialectical_stage).lower()
        if "crisis" in stage_lower or "轉" in stage_lower or "高潮" in stage_lower:
            # 🌪️ 局部拓撲風化剝離 (Partial Topological Shedding)：
            # 僅頂部 (geodesic_u > threshold) 的頂點脫離剛體，被低音與旋渦向上撕裂化為星塵光帶，底部根基依然穩固
            shed_thresh = max(0.35, 0.78 - 0.35 * sub_bass)
            shed_mask = np.clip((geodesic_u - shed_thresh) / max(1e-3, 1.0 - shed_thresh), 0.0, 1.0)
            shed_curve = (shed_mask ** 1.6)[:, None]
            swirl_ang = geodesic_u * 8.0 + t_clock * 1.8
            swirl_vec = np.column_stack([
                np.cos(swirl_ang) * 0.22,
                np.ones_like(geodesic_u) * (0.18 + 0.25 * sub_bass),
                np.sin(swirl_ang) * 0.22
            ]).astype(np.float32)
            centered_pts = centered_pts + (norms_in * (0.16 * sub_bass) + swirl_vec) * shed_curve
        elif "antithesis" in stage_lower or "承" in stage_lower or "反題" in stage_lower:
            # 🌊 克拉尼聲波微共振 (Chladni Surface Ripple)
            ripple = np.sin(geodesic_u * 16.0 - t_clock * 2.2) * (0.022 * harmonic)
            centered_pts = centered_pts + norms_in * ripple[:, None]

        # -------------------------------------------------------------
        # 4. 視錐體自適應景深與最佳距離 (Frustum-Aware Distance Z_opt)
        # -------------------------------------------------------------
        fov_rad = math.radians(fov_deg)
        z_opt = (1.0 / (math.tan(fov_rad * 0.5) * max(0.2, target_coverage))) * 1.15
        z_opt = float(np.clip(z_opt, 2.6, 5.8))

        # -------------------------------------------------------------
        # 5. 阿恩海姆視覺力矩與作者世界觀偏置 (Arnheim Dynamic Staging)
        # -------------------------------------------------------------
        base_scale = 3.6
        if world_matrix in ("ALPINE_TOPOGRAPHY", "PETRIFIED_SEA", "STRATOSPHERIC_CLOUD_DAWN"):
            base_scale = 4.8
        elif world_matrix in ("CYBER_SKYLINE_GRID", "BRUTALIST_LABYRINTH"):
            base_scale = 4.2
        elif world_matrix in ("CHRONOS_CLOCKWORK_ASTROLABE", "SACRED_MANDALA_CATHEDRAL", "SACRED_CATHEDRAL_NAVE"):
            base_scale = 3.9

        prof = asset_profile or {}
        profile_scale_mult = float(prof.get("base_scale_mult", 1.0))
        auteur_lower = str(auteur_worldview).lower()

        if "kubrick" in auteur_lower:
            # 史丹利·庫柏力克：極致垂直單點對稱、巨碑聳立、中央正軸透視
            x_offset = 0.0
            y_base = 0.05
            rot_y = t_clock * 0.05
            rot_x = 0.0
            rot_z = 0.0
            scale_mult = 1.15
        elif "de chirico" in auteur_lower or "chirico" in auteur_lower:
            # 喬治·德·基里科：形而上孤獨、極端非對稱黃金分割點 (1/3 或 2/3 側位)
            dir_sign = -1.0 if (occurrence_index % 2 == 0) else 1.0
            x_offset = dir_sign * (1.25 + 0.12 * math.sin(t_clock * 0.10))
            y_base = -0.22
            rot_y = 0.52 + math.sin(t_clock * 0.06) * 0.08
            rot_x = 0.08
            rot_z = 0.0
            scale_mult = 1.0
        elif "turrell" in auteur_lower:
            # 詹姆斯·特瑞爾：懸浮於純粹光場側翼微仰、感知消融
            dir_sign = -1.0 if (occurrence_index % 3 == 0) else (1.0 if occurrence_index % 3 == 1 else 0.0)
            x_offset = dir_sign * 0.95 + math.sin(t_clock * 0.08) * 0.08
            y_base = 0.18 + math.sin(t_clock * 0.12) * 0.08
            rot_y = t_clock * 0.08
            rot_x = math.sin(t_clock * 0.07) * 0.05
            rot_z = 0.0
            scale_mult = 0.95 + 0.05 * math.sin(t_clock * 0.25)
        else:
            # 塔可夫斯基 (Tarkovsky) 預設：16:9 黃金三分位、低地平線、舒緩推軌
            dir_sign = 1.0 if (occurrence_index % 2 == 1) else -1.0
            x_offset = dir_sign * 1.12 * (1.0 - 0.25 * tension) + 0.10 * math.sin(t_clock * 0.08)
            y_base = -0.15
            rot_y = t_clock * 0.09 + occurrence_index * 0.785
            rot_x = math.sin(t_clock * 0.06) * 0.08
            rot_z = math.cos(t_clock * 0.05) * 0.04
            scale_mult = 1.0

        if "antithesis" in stage_lower or "反題" in stage_lower or "承" in stage_lower:
            z_opt *= 0.90
            scale_mult *= 1.10
        elif "synthesis" in stage_lower or "合題" in stage_lower or "合" in stage_lower:
            z_opt *= 1.16
            scale_mult *= 0.92

        final_scale = base_scale * scale_mult * min(1.35, max(0.85, profile_scale_mult * 0.85))

        # -------------------------------------------------------------
        # 6. 3D 空間姿態旋轉矩陣 (Euler Rotation)
        # -------------------------------------------------------------
        cy, sy = math.cos(rot_y), math.sin(rot_y)
        cx, sx = math.cos(rot_x), math.sin(rot_x)
        cz, sz = math.cos(rot_z), math.sin(rot_z)

        R_model = np.array([
            [cz * cy + sz * sx * sy, -sz * cx, cz * -sy + sz * sx * cy],
            [sz * cy - cz * sx * sy,  cz * cx, sz * -sy - cz * sx * cy],
            [cx * sy,                 sx,      cx * cy]
        ], dtype=np.float32)

        rotated_pts = np.dot(centered_pts, R_model.T) * final_scale
        rotated_norms = np.dot(norms_in, R_model.T)

        # -------------------------------------------------------------
        # 7. 地表物理吸附 (Ground Snapping)
        # -------------------------------------------------------------
        ground_levels = {
            "CHRONOS_CLOCKWORK_ASTROLABE": -1.35,
            "CYBER_SKYLINE_GRID": -1.60,
            "ALPINE_TOPOGRAPHY": -0.85,
            "PETRIFIED_SEA": -1.10,
            "BRUTALIST_LABYRINTH": -1.45,
            "SACRED_MANDALA_CATHEDRAL": -1.30,
            "SACRED_CATHEDRAL_NAVE": -1.35,
            "MINIMALIST_LIGHT_CORRIDOR": -1.35,
            "ANCIENT_FOREST_CANOPY": -1.40,
            "BIOLUMINESCENT_FUNGAL_GROVE": -1.25,
            "STRATOSPHERIC_CLOUD_DAWN": -0.90,
            "COSMIC_NEBULA": -1.20,
        }
        ground_y = ground_levels.get(world_matrix, -1.25)
        y_min_mesh = float(np.min(rotated_pts[:, 1]))

        is_grounded_matrix = prof.get("ground_snap", world_matrix in (
            "CHRONOS_CLOCKWORK_ASTROLABE", "CYBER_SKYLINE_GRID", "ALPINE_TOPOGRAPHY",
            "PETRIFIED_SEA", "BRUTALIST_LABYRINTH", "SACRED_MANDALA_CATHEDRAL",
            "SACRED_CATHEDRAL_NAVE", "MINIMALIST_LIGHT_CORRIDOR", "ANCIENT_FOREST_CANOPY",
            "BIOLUMINESCENT_FUNGAL_GROVE", "ZEN_INK_KARE_SANSUI", "SOLITARY_HERO"
        ))

        if is_grounded_matrix and "turrell" not in auteur_lower:
            snagged_y = ground_y - y_min_mesh + (self.spring_x * 0.08)
        else:
            snagged_y = y_base + (self.spring_x * 0.16)

        staged_center = np.array([x_offset, snagged_y, z_opt], dtype=np.float32)
        world_pts = rotated_pts + staged_center[None, :]

        # -------------------------------------------------------------
        # 8. 三景層次多實例聚落排演 (Three-Tier Repoussoir & Echo Clustering)
        # -------------------------------------------------------------
        cluster_cfg = prof.get("instance_cluster", {})
        cluster_count = int(cluster_cfg.get("count", 1))
        cluster_layout = str(cluster_cfg.get("layout", "hero_single"))
        instance_centers = [staged_center]
        instance_radii = [float(final_scale * 0.65)]

        if enable_clustering and cluster_count > 1 and len(world_pts) >= 512:
            pts_list, norms_list, c_centers, c_radii = self._expand_three_tier_repoussoir_cluster(
                rotated_pts=rotated_pts,
                rotated_norms=rotated_norms,
                hero_center=staged_center,
                ground_y=ground_y,
                y_min_mesh=y_min_mesh,
                final_scale=final_scale,
                cluster_count=cluster_count,
                layout=cluster_layout,
                is_grounded=bool(is_grounded_matrix and "turrell" not in auteur_lower),
                t_clock=t_clock,
            )
            world_pts = np.vstack(pts_list)
            rotated_norms = np.vstack(norms_list)
            instance_centers = c_centers
            instance_radii = c_radii

        # -------------------------------------------------------------
        # 9. 接觸陰影、流固耦合 SDF 包圍球與光學中繼資料
        # -------------------------------------------------------------
        shadow_radius = float(bound_radius * final_scale * 0.42)
        shadow_opacity = float(np.clip(0.65 + 0.35 * sub_bass - 0.2 * abs(self.spring_x), 0.3, 0.95))

        metadata = {
            "ground_y": ground_y,
            "hero_center": staged_center,
            "instance_centers": instance_centers,
            "instance_radii": instance_radii,
            "contact_shadow_pos": np.array([x_offset, ground_y, z_opt], dtype=np.float32),
            "contact_shadow_radius": shadow_radius,
            "contact_shadow_opacity": shadow_opacity,
            "spring_displacement": self.spring_x,
            "z_opt": z_opt,
            "scale": final_scale,
            "x_offset": x_offset,
            "arnheim_balance": {
                "lever_arm": x_offset / max(1e-3, z_opt),
                "is_symmetric": abs(x_offset) < 0.05,
                "power_point_x": 0.333 if x_offset < 0 else 0.666
            }
        }

        return world_pts, rotated_norms, metadata

    @staticmethod
    def _expand_three_tier_repoussoir_cluster(
        rotated_pts: np.ndarray,
        rotated_norms: np.ndarray,
        hero_center: np.ndarray,
        ground_y: float,
        y_min_mesh: float,
        final_scale: float,
        cluster_count: int,
        layout: str,
        is_grounded: bool,
        t_clock: float,
    ) -> Tuple[List[np.ndarray], List[np.ndarray], List[np.ndarray], List[float]]:
        """
        將單一 3D 資產衍生為前、中、遠三景空間層次聚落 (Three-Tier Depth Hierarchy)：
        - 中景 Hero (60% 點數)：對焦最清晰的核心主體
        - 前景 Repoussoir (15% 點數)：近鏡頭側翼框景，觸發大光圈散景
        - 遠景 Echoes (25% 點數)：深處瑞利霧霾中的迴響剪影群
        """
        n_total = len(rotated_pts)
        n_hero = int(n_total * 0.58)
        step_hero = max(1, n_total // max(1, n_hero))
        hero_pts = rotated_pts[::step_hero] + hero_center[None, :]
        hero_norms = rotated_norms[::step_hero]

        pts_list = [hero_pts]
        norms_list = [hero_norms]
        centers = [hero_center]
        radii = [float(final_scale * 0.65)]

        n_echo_instances = min(4, max(1, cluster_count - 1))
        step_sub = max(2, n_total // max(1, (n_total - len(hero_pts)) // n_echo_instances))
        sub_base_pts = rotated_pts[::step_sub]
        sub_base_norms = rotated_norms[::step_sub]

        hx, hy, hz = float(hero_center[0]), float(hero_center[1]), float(hero_center[2])
        opp_sign = -1.0 if hx >= 0.0 else 1.0

        for i in range(n_echo_instances):
            ang = (i + 1) * 1.15 + t_clock * 0.03
            ca, sa = math.cos(ang), math.sin(ang)
            R_y = np.array([[ca, 0.0, sa], [0.0, 1.0, 0.0], [-sa, 0.0, ca]], dtype=np.float32)

            if layout == "axial_colonnade":
                # 🏛️ 建築/星門對稱纵深柱列排演
                side = -1.0 if (i % 2 == 0) else 1.0
                tier_idx = (i // 2) + 1
                inst_scale = 0.85 ** tier_idx
                ix = side * (1.85 + 0.35 * tier_idx)
                iz = hz + tier_idx * 1.45
            else:
                # 🌲 黃金螺旋三景聚落 (i=0 為前景側翼框景 Repoussoir，i>=1 為遠景大氣迴響 Echoes)
                if i == 0:
                    inst_scale = 0.72
                    ix = opp_sign * 1.95
                    iz = max(1.65, hz - 1.25)
                else:
                    inst_scale = max(0.45, 0.82 - 0.14 * i)
                    ix = opp_sign * (1.35 - 0.85 * (i % 2)) + math.sin(i * 2.4) * 1.1
                    iz = hz + 1.35 * i

            if is_grounded:
                iy = ground_y - (y_min_mesh * inst_scale)
            else:
                iy = hy + math.sin(i * 1.7 + t_clock * 0.1) * 0.35

            c_pos = np.array([ix, iy, iz], dtype=np.float32)
            inst_pts = np.dot(sub_base_pts * inst_scale, R_y.T) + c_pos[None, :]
            inst_norms = np.dot(sub_base_norms, R_y.T)

            pts_list.append(inst_pts)
            norms_list.append(inst_norms)
            centers.append(c_pos)
            radii.append(float(final_scale * inst_scale * 0.60))

        return pts_list, norms_list, centers, radii

    @staticmethod
    def morph_point_clouds_homeomorphic(
        pts_a: np.ndarray,
        norms_a: np.ndarray,
        pts_b: np.ndarray,
        norms_b: np.ndarray,
        alpha: float,
        t_eff: float = 0.0,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        跨母體/跨模型 6~12 秒三維拓撲同胚流形變形 (3D Optimal Transport Point-Cloud Morphing)：
        當兩個烘焙點雲皆已按 geodesic_u (高度+方位角) 排序時，透過旋度流體中間態平滑過渡，
        實現前一個 3D 資產化為星塵渦流並凝聚為下一個 3D 資產的慢電影長鏡頭。
        """
        a = float(np.clip(alpha, 0.0, 1.0))
        if a <= 0.001 or pts_b is None or len(pts_b) == 0:
            return pts_a, norms_a
        if a >= 0.999 or pts_a is None or len(pts_a) == 0:
            return pts_b, norms_b

        n = min(len(pts_a), len(pts_b))
        pa, na = pts_a[:n], norms_a[:n]
        pb, nb = pts_b[:n], norms_b[:n]

        # Smoothstep S-Curve 插值權重
        s = a * a * (3.0 - 2.0 * a)
        # 中間態旋度膨脹 (在 alpha=0.5 時達到最大星雲旋渦展開)
        curl_amp = math.sin(a * math.pi) * 0.32
        phase = pa[:, 1] * 6.0 + t_eff * 1.2
        curl_offset = np.column_stack([
            np.sin(phase) * curl_amp,
            np.cos(phase * 0.7) * (curl_amp * 0.5),
            np.cos(phase) * curl_amp
        ]).astype(np.float32)

        pts_blend = pa * (1.0 - s) + pb * s + curl_offset
        norms_blend = na * (1.0 - s) + nb * s
        n_len = np.maximum(1e-5, np.linalg.norm(norms_blend, axis=1, keepdims=True))
        norms_blend = (norms_blend / n_len).astype(np.float32)
        return pts_blend, norms_blend


# -----------------------------------------------------------------------------
# Oklab 感知色彩空間重染演算法 (Color Dehydration & Director Re-Lighting)
# -----------------------------------------------------------------------------
def oklab_recolor_surfel(
    albedo_rgb: np.ndarray,
    director_palette_rgb: np.ndarray,
    dehydration_factor: float = 0.20
) -> np.ndarray:
    """
    將 3D 模型原始色彩脫水為灰度微結構，並由當前導演三元調色盤重染。
    """
    if albedo_rgb is None or len(albedo_rgb) == 0:
        return albedo_rgb

    raw_f = np.clip(albedo_rgb / 255.0 if albedo_rgb.max() > 1.0 else albedo_rgb, 0.0, 1.0)
    luma = 0.2126 * raw_f[:, 0] + 0.7152 * raw_f[:, 1] + 0.0722 * raw_f[:, 2]

    c_dom = (director_palette_rgb[0] / 255.0 if director_palette_rgb[0].max() > 1.0 else director_palette_rgb[0]).astype(np.float32)
    c_acc = (director_palette_rgb[1] / 255.0 if director_palette_rgb[1].max() > 1.0 else director_palette_rgb[1]).astype(np.float32)

    re_dyed = c_dom[None, :] * (luma[:, None] * 0.85 + 0.15) + c_acc[None, :] * ((luma[:, None] ** 2.0) * 0.35)
    final_rgb = re_dyed * (1.0 - dehydration_factor) + raw_f * dehydration_factor
    return np.clip(final_rgb, 0.0, 1.0)
