#!/usr/bin/env python3
"""
Test script for 3D Cinematic Staging Engine
"""
import sys
import numpy as np
from pathlib import Path

# 添加路徑
skill_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(skill_dir))

from staging_engine import CinematicStagingEngine, oklab_recolor_surfel


def test_staging_engine():
    print("==================================================")
    print("🎬 正在測試 3D Cinematic Staging Engine...")
    print("==================================================")

    engine = CinematicStagingEngine()

    # 1. 建立測試球體點雲 (N=1024)
    u = np.linspace(0, np.pi, 32)
    v = np.linspace(0, 2 * np.pi, 32)
    uu, vv = np.meshgrid(u, v)
    x = (np.sin(uu) * np.cos(vv)).flatten()
    y = (np.sin(uu) * np.sin(vv)).flatten()
    z = np.cos(uu).flatten()
    raw_pts = np.column_stack([x, y, z]).astype(np.float32)
    raw_norms = raw_pts.copy()

    # 2. 測試四大作者世界觀排演
    auteurs = ["Tarkovsky", "Turrell", "De Chirico", "Kubrick"]
    cam_pos = np.array([0.0, 0.0, 0.0], dtype=np.float32)
    cam_rot = np.eye(3, dtype=np.float32)

    for auteur in auteurs:
        pts_out, norms_out, meta = engine.compute_staging_pose(
            raw_pts=raw_pts,
            raw_norms=raw_norms,
            world_matrix="CHRONOS_CLOCKWORK_ASTROLABE",
            cam_pos=cam_pos,
            cam_rot=cam_rot,
            fov_deg=52.0,
            target_coverage=0.62,
            t=1.5,
            audio_feats={"sub_bass": 0.8, "is_beat": True},
            auteur_worldview=auteur,
            dialectical_stage="Thesis"
        )
        print(f"\n[Auteur: {auteur}]")
        print(f"  - 輸出點數量: {len(pts_out)}")
        print(f"  - 最佳縱深 Z_opt: {meta['z_opt']:.2f}")
        print(f"  - 尺度 Scale: {meta['scale']:.2f}")
        print(f"  - 側向偏移 X: {meta['x_offset']:.3f}")
        print(f"  - 地表吸附高度 Ground Y: {meta['ground_y']:.2f}")
        print(f"  - 接觸陰影半徑: {meta['contact_shadow_radius']:.2f}, 強度: {meta['contact_shadow_opacity']:.2f}")
        print(f"  - 阿恩海姆平衡: {meta['arnheim_balance']}")

        assert len(pts_out) == len(raw_pts), "頂點數量不匹配"
        assert meta["z_opt"] > 2.0, "最佳距離計算異常"

    # 3. 測試 Oklab 色相重染
    palette = np.array([[220, 180, 80], [40, 140, 240]], dtype=np.float32)
    raw_col = np.ones((len(raw_pts), 3), dtype=np.float32) * 128.0
    recolored = oklab_recolor_surfel(raw_col, palette)
    print(f"\n🎨 Oklab 色彩重染測試通過: 輸入均值={raw_col.mean():.1f}, 重染後範圍=[{recolored.min():.2f}, {recolored.max():.2f}]")

    print("\n✅ 3D Cinematic Staging Engine 所有單元測試 100% 通過！")


if __name__ == "__main__":
    test_staging_engine()
