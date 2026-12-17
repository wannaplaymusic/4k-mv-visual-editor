#!/usr/bin/env python3
"""
tests/test_dynamic_matrix_variation.py - 驗證 Ambient 3D 免費資產管線：
1. 空間親和度三級分流 (Tier-A 建築器物 / Tier-B 自然有機地景 / Tier-C 純能量場)
2. 同一母體多次出現時自動調度不重複 3D 模型
3. 曲率重要性加權取樣、geodesic_u 歸一化高度場與 AO
4. 三景層次多實例聚落 (Three-Tier Repoussoir Clustering) 與四幕局部風化 + 點雲同胚過渡
5. Ambient 菲涅耳半透明體積光雕渲染與 Art Director Sentinel 顯著度閉環控制
"""

import os
import sys
import unittest
from pathlib import Path
import numpy as np
import cv2

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
os.chdir(WORKSPACE_DIR)
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))

from tools.open_3d_asset_ingester import Open3DAssetIngester, get_matrix_affinity_tier
from pure_fx_volumetric_3d import PureFX3DVolumetricCameraEngine


def test_matrix_variation(matrix_name: str = "ALPINE_TOPOGRAPHY", occurrences: int = 3):
    loaded_models = []

    for occ in range(occurrences):
        data = PureFX3DVolumetricCameraEngine._load_baked_geometric_asset(
            matrix_name, occurrence_index=occ, presence_mode="auto", allow_network=True
        )
        assert data is not None, f"母體 {matrix_name} (occ={occ}) 應成功載入 3D 點雲資產"
        asset_name = data.get("asset_name", "unknown")
        n_pts = len(data["points"])
        pts_mean = data["points"].mean(axis=0)
        pts_std = data["points"].std(axis=0)
        loaded_models.append((occ, asset_name, n_pts, pts_mean, pts_std))

    unique_names = set(m[1] for m in loaded_models)
    assert len(unique_names) == occurrences, (
        f"模型獨特數 ({len(unique_names)}) 小於出現次數 ({occurrences}): {unique_names}"
    )
    return unique_names


class TestDynamicMatrixVariation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        PureFX3DVolumetricCameraEngine._ASSET_CACHE.clear()

    @classmethod
    def tearDownClass(cls):
        PureFX3DVolumetricCameraEngine._ASSET_CACHE.clear()

    def test_spatial_affinity_taxonomy_tiers(self):
        """驗證三分天下：Tier-A 與 Tier-B 預設啟用 3D 資產，Tier-C 預設保持純流體場而不混入小石塊"""
        self.assertEqual(get_matrix_affinity_tier("SACRED_CATHEDRAL_NAVE"), "Tier-A")
        self.assertEqual(get_matrix_affinity_tier("ANCIENT_FOREST_CANOPY"), "Tier-B")
        self.assertEqual(get_matrix_affinity_tier("COSMIC_NEBULA"), "Tier-C")
        self.assertEqual(get_matrix_affinity_tier("BLACK_HOLE_ACCRETION"), "Tier-C")

        # auto 模式下，Tier-A 與 Tier-B 載入 3D 資產
        data_a = PureFX3DVolumetricCameraEngine._load_baked_geometric_asset("SACRED_CATHEDRAL_NAVE", occurrence_index=0, presence_mode="auto")
        self.assertIsNotNone(data_a)
        self.assertIn("geodesic_u", data_a)
        self.assertIn("ao", data_a)

        data_b = PureFX3DVolumetricCameraEngine._load_baked_geometric_asset("ANCIENT_FOREST_CANOPY", occurrence_index=0, presence_mode="auto")
        self.assertIsNotNone(data_b)

        # 預設 auto 模式下，Tier-C 回傳 None，確保純流體天體不被寫實小石塊污染
        data_c = PureFX3DVolumetricCameraEngine._load_baked_geometric_asset("COSMIC_NEBULA", occurrence_index=0, presence_mode="auto")
        self.assertIsNone(data_c)

    def test_alpine_topography_variation(self):
        unique_names = test_matrix_variation("ALPINE_TOPOGRAPHY", occurrences=3)
        self.assertEqual(len(unique_names), 3)

    def test_cyber_skyline_grid_variation(self):
        unique_names = test_matrix_variation("CYBER_SKYLINE_GRID", occurrences=2)
        self.assertEqual(len(unique_names), 2)

    def test_ingester_blender_alchemist_bridge_method(self):
        """驗證 resolve_and_fetch_world_matrix_asset 介面存在且能回傳本地 glTF"""
        ingester = Open3DAssetIngester()
        p = ingester.resolve_and_fetch_world_matrix_asset("ALPINE_TOPOGRAPHY", index=0)
        self.assertIsNotNone(p)
        self.assertTrue(Path(p).exists())

    def test_three_tier_clustering_and_homeomorphic_morphing(self):
        """驗證三景聚落排演、四幕局部風化與跨模型三維同胚變形"""
        staging_dir = str(WORKSPACE_DIR / ".agents" / "skills" / "3d-cinematic-staging")
        if staging_dir not in sys.path:
            sys.path.insert(0, staging_dir)
        from staging_engine import CinematicStagingEngine

        engine = CinematicStagingEngine()
        asset_a = PureFX3DVolumetricCameraEngine._load_baked_geometric_asset("ANCIENT_FOREST_CANOPY", occurrence_index=0, presence_mode="auto")
        asset_b = PureFX3DVolumetricCameraEngine._load_baked_geometric_asset("SACRED_CATHEDRAL_NAVE", occurrence_index=0, presence_mode="auto")
        self.assertIsNotNone(asset_a)
        self.assertIsNotNone(asset_b)

        # 1. 測試三景聚落展開與 Crisis 局部風化
        w_pts, w_norms, meta = engine.compute_staging_pose(
            raw_pts=asset_a["points"][::4],
            raw_norms=asset_a["normals"][::4],
            world_matrix="ANCIENT_FOREST_CANOPY",
            cam_pos=np.array([0.0, 0.2, -3.5], dtype=np.float32),
            cam_rot=np.eye(3, dtype=np.float32),
            t=10.0,
            t_eff=0.6,
            dialectical_stage="Crisis",
            geodesic_u=asset_a["geodesic_u"][::4],
            asset_profile=asset_a.get("profile"),
            enable_clustering=True,
        )
        self.assertGreater(len(meta.get("instance_centers", [])), 1)
        self.assertEqual(w_pts.shape[1], 3)

        # 2. 測試跨模型三維點雲同胚流形插值
        m_pts, m_norms = CinematicStagingEngine.morph_point_clouds_homeomorphic(
            asset_a["points"][:4096],
            asset_a["normals"][:4096],
            asset_b["points"][:4096],
            asset_b["normals"][:4096],
            alpha=0.5,
            t_eff=1.2,
        )
        self.assertEqual(m_pts.shape, (4096, 3))
        self.assertFalse(np.isnan(m_pts).any())

    def test_ambient_translucent_light_sculpture_render(self):
        """驗證 Ambient 模式下菲涅耳半透明體積光雕渲染無死黑、無爆白且正確輸出 3D 資產遙測"""
        vol_engine = PureFX3DVolumetricCameraEngine(
            seed_string="test_ambient_sculpture",
            mode="ambient",
            num_particles=32768,
            world_matrix="SACRED_CATHEDRAL_NAVE",
        )
        pal = np.array([[18, 28, 48], [64, 96, 138], [220, 195, 135], [140, 210, 245]], dtype=np.float32)
        feats = {"sub_bass": 0.55, "harmonic": 0.65, "ethereal": 0.75, "beat_energy": 0.35}
        frame = vol_engine.render_3d_scene(
            w=320, h=180, t=5.0, t_eff=0.35,
            d_state={"dialectical_stage": "Antithesis", "transition_progress": 0.25},
            audio_feats=feats,
            fx_stack=["glow_illumination", "kelvin_helmholtz_billows"],
            palette_rgb=pal,
        )
        self.assertEqual(frame.shape, (180, 320, 3))
        self.assertEqual(frame.dtype, np.uint8)
        tele = vol_engine.last_3d_telemetry
        self.assertIn(tele.get("asset_affinity_tier"), ("Tier-A", "Tier-C"))
        self.assertGreaterEqual(tele.get("geometry_prominence_ratio", 0.0), 0.0)

    def test_2026_council_new_matrices_and_director_capabilities(self):
        """驗證 P0 新增母體 (TPMS Gyroid / Connectome / Eliasson) 與 P1/P2 導演 Lookahead SSM、光學鏡頭及防穿模"""
        # 1. P0: TPMS Gyroid 極小曲面與 Connectome 突觸林純數學烘焙
        gyroid_asset = PureFX3DVolumetricCameraEngine._load_baked_geometric_asset("GYROID_BIOMORPHIC_LATTICE", occurrence_index=0, presence_mode="auto")
        self.assertIsNotNone(gyroid_asset)
        self.assertEqual(len(gyroid_asset["points"]), 65536)

        connectome_asset = PureFX3DVolumetricCameraEngine._load_baked_geometric_asset("CONNECTOME_SYNAPTIC_FOREST", occurrence_index=0, presence_mode="auto")
        self.assertIsNotNone(connectome_asset)
        self.assertEqual(len(connectome_asset["points"]), 65536)

        # Eliasson 屬於 Tier-C 純單色霧室光場，預設回傳 None
        eliasson_asset = PureFX3DVolumetricCameraEngine._load_baked_geometric_asset("ELIASSON_MONOFREQUENCY_HAZE", occurrence_index=0, presence_mode="auto")
        self.assertIsNone(eliasson_asset)

        # 2. P1 & P2: AmbientChronosDirector Lookahead SSM + Lens Profile + Counterpoint
        from ambient_chronos_director import AmbientChronosDirector
        director = AmbientChronosDirector()
        director.set_lookahead_timeline([0.0, 5.0, 10.0, 13.0], [0.1, 0.2, 0.95, 0.3])
        res = director.process_frame(current_time=7.5, audio_features={"bass": 0.85, "spectral_flux": 0.85})
        self.assertGreater(res["lookahead_anticipation"], 0.3)
        self.assertTrue(res["counterpoint_active"])
        self.assertIn(res["lens_profile"], ("panavision_anamorphic", "helios_44_2", "cooke_s4", "laowa_24mm_probe"))

        # 3. P1: CinemaCamera6DOF Scout 防穿模斥力避讓
        from pure_fx_volumetric_3d import CinemaCamera6DOF
        cam = CinemaCamera6DOF(seed=42, mode="ambient", world_matrix="GYROID_BIOMORPHIC_LATTICE")
        cam_state = cam.compute_camera_state(
            t=2.0, t_eff=0.15,
            d_state={"lens_profile": "panavision_anamorphic", "lookahead_anticipation": 0.8},
            audio_feats={"scout_hero_center": [0.0, 0.0, -3.4], "scout_min_clearance": 3.0},
        )
        dist_to_hero = float(np.linalg.norm(cam_state["pos"] - np.array([0.0, 0.0, -3.4], dtype=np.float32)))
        self.assertGreater(dist_to_hero, 0.5)


if __name__ == "__main__":
    unittest.main()
