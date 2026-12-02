#!/usr/bin/env python3
"""
tools/test_dynamic_matrix_variation.py - 驗證同一母體多次出現時，自動下載並導入不同 3D 模型的機制
"""

import os
import sys
from pathlib import Path
import numpy as np
import cv2

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
os.chdir(WORKSPACE_DIR)
sys.path.insert(0, str(WORKSPACE_DIR))

from tools.open_3d_asset_ingester import Open3DAssetIngester
from pure_fx_volumetric_3d import PureFX3DVolumetricCameraEngine


def test_matrix_variation(matrix_name: str, occurrences: int = 3):
    print("=" * 65)
    print(f"🔬 測試世界母體 [{matrix_name}] 連續 {occurrences} 次出現之 3D 模型差異化調度")
    print("=" * 65)

    ingester = Open3DAssetIngester()
    loaded_models = []

    for occ in range(occurrences):
        data = PureFX3DVolumetricCameraEngine._load_baked_geometric_asset(matrix_name, occurrence_index=occ)
        asset_name = data.get("asset_name", "unknown")
        n_pts = len(data["points"])
        pts_mean = data["points"].mean(axis=0)
        pts_std = data["points"].std(axis=0)
        loaded_models.append((occ, asset_name, n_pts, pts_mean, pts_std))
        print(f"👉 第 {occ + 1} 次出現: 模型 [{asset_name}] | 點數: {n_pts} | 質心: {pts_mean} | 離散度: {pts_std}")

    print("\n📊 驗證結果分析:")
    unique_names = set(m[1] for m in loaded_models)
    print(f"   總出現次數: {occurrences} | 獨特模型數: {len(unique_names)} ({unique_names})")
    if len(unique_names) == occurrences:
        print("   ✅ [SUCCESS] 完美達成：同一母體每次出現皆調度並下載了完全不同的 3D 模型！")
    else:
        print(f"   ⚠️ 模型獨特數 ({len(unique_names)}) 小於出現次數 ({occurrences})")


if __name__ == "__main__":
    # 測試兩大高頻母體
    test_matrix_variation("ALPINE_TOPOGRAPHY", occurrences=3)
    test_matrix_variation("CYBER_SKYLINE_GRID", occurrences=2)
