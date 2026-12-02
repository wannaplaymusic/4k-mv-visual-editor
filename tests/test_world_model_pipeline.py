# -*- coding: utf-8 -*-
"""
=============================================================================
測試套件：世界模型管線與 Windows 4K 批次打包驗證
=============================================================================
驗證目標：
1. 語意詞庫 World Model 結構化 Prompt 生成與多樣性約束
2. 2D 概念圖升維 3D 泊松流形 (ingest_2d_concept_to_world_mesh) 與 .npz 結構完整性
3. 全自動指揮器 (AmbientWorldModelOrchestrator) 12 步管線流轉
4. 480p 代理快速審查影片生成
5. Windows 4K 批次算繪包 (ZIP) 與 render_4k.bat 語法自洽性
=============================================================================
"""

import os
import sys
import json
import zipfile
import tempfile
import shutil
import unittest
from pathlib import Path
import numpy as np

# 專案路徑設定
WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKSPACE_ROOT))

from pure_fx_semantic_lexicon import (
    generate_world_model_prompt,
    generate_album_world_prompts,
)
from tools.blender_geometric_alchemist import (
    ingest_2d_concept_to_world_mesh,
    BAKED_NPZ_DIR,
)
from ambient_world_model_orchestrator import AmbientWorldModelOrchestrator


class TestWorldModelPipeline(unittest.TestCase):

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp(prefix="test_world_model_"))
        self.test_album_dir = self.temp_dir / "Test_Ambient_Album"
        self.test_album_dir.mkdir(parents=True, exist_ok=True)

        # 建立 3 檔模擬音訊檔案
        for title in ["01_Solar_Drift", "02_Abyssal_Trench", "03_Void_Cathedral"]:
            dummy_wav = self.test_album_dir / f"{title}.wav"
            dummy_wav.write_bytes(b"RIFF" + b"\x00" * 40 + b"WAVEfmt " + b"\x00" * 20 + b"data" + b"\x00" * 100)

        # 建立測試用 2D 概念圖 (使用 numpy/PIL 產生假圖)
        self.test_img_path = self.temp_dir / "concept_nebula.png"
        try:
            import cv2
            img = np.zeros((256, 256, 3), dtype=np.uint8)
            cv2.circle(img, (128, 128), 80, (200, 240, 255), -1)
            cv2.imwrite(str(self.test_img_path), img)
        except Exception:
            # 純二進制寫入簡易 PNG 或假圖
            self.test_img_path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_01_world_model_prompt_synthesis(self):
        """驗證世界模型 2D 概念生圖結構化 Prompt 包含完整深度分層與負向約束"""
        p = generate_world_model_prompt("The Shadow of Saturn")
        self.assertIn("prompt", p)
        self.assertIn("negative_prompt", p)
        self.assertIn("world_matrix", p)
        self.assertIn("depth_stratification", p)
        self.assertIn("Hasselblad", p["prompt"])
        self.assertIn("Double Henyey-Greenstein", p["prompt"])

        # 驗證整張專輯多曲目生成不撞母體
        album_titles = ["Infinite Mist", "Deep Trench", "Cathedral Void", "Celestial Ring"]
        album_prompts = generate_album_world_prompts(album_titles)
        self.assertEqual(len(album_prompts), 4)
        matrices = [pr["world_matrix"] for pr in album_prompts]
        self.assertEqual(len(set(matrices)), 4, "專輯內世界母體出現重複分配！")

    def test_02_2d_concept_to_3d_npz_ingestion(self):
        """驗證 2D 概念圖升維 3D 泊松流形 (ingest_2d_concept_to_world_mesh)"""
        out_target = "TEST_NEBULA_WORLD"
        npz_path = ingest_2d_concept_to_world_mesh(
            image_path=str(self.test_img_path),
            target_name=out_target,
            output_dir=self.temp_dir,
            point_count=16384
        )
        self.assertTrue(npz_path.exists())

        # 檢驗導出之 .npz 結構
        data = np.load(npz_path)
        self.assertIn("points", data)
        self.assertIn("normals", data)
        self.assertIn("curvature", data)
        self.assertIn("bounds", data)
        self.assertEqual(len(data["points"].shape), 2)
        self.assertEqual(data["points"].shape[1], 3)
        self.assertEqual(data["normals"].shape[1], 3)
        self.assertGreater(len(data["points"]), 1000)

    def test_03_ambient_world_model_orchestrator_flow(self):
        """驗證全自動指揮中心 12 步流程 (語意分鏡 -> 3D世界構建 -> 480p代理 -> Windows 4K打包)"""
        orch = AmbientWorldModelOrchestrator(str(self.test_album_dir))
        self.assertEqual(len(orch.audio_files), 3)

        # 1. 執行語意與分鏡提示詞產出
        meta = orch.run_semantic_and_storyboard_synthesis()
        self.assertEqual(len(meta), 3)
        self.assertEqual(meta[0]["status"], "PROMPTED")

        # 2. 將概念圖升維為 3D 世界
        first_title = meta[0]["title"]
        mesh_path = orch.build_world_from_concept_image(first_title, str(self.test_img_path))
        self.assertTrue(mesh_path.exists())
        self.assertEqual(meta[0]["status"], "WORLD_BUILT")

        # 3. 輸出 480p 審查代理影片 (測試跑 1.0 秒以求快速驗證)
        proxy_path = orch.render_480p_fast_proxy(first_title, duration_sec=1.0, fps=15)
        self.assertTrue(proxy_path.exists())
        self.assertGreater(proxy_path.stat().st_size, 1000)

        # 4. 打包為 Windows 4K 批次渲染包 (ZIP)
        out_zip = self.temp_dir / "Final_Windows_4K_Test.zip"
        zip_res = orch.package_for_windows_4k_rig(str(out_zip))
        self.assertTrue(zip_res.exists())
        self.assertGreater(zip_res.stat().st_size, 2000)

        # 5. 檢驗 ZIP 包內部完整結構
        with zipfile.ZipFile(zip_res, 'r') as zf:
            namelist = zf.namelist()
            self.assertIn("render_4k.bat", namelist)
            self.assertIn("render_worker.py", namelist)
            self.assertIn("README_WINDOWS_4K.txt", namelist)
            self.assertIn("project_manifest.json", namelist)

            # 檢驗批次檔內容
            bat_text = zf.read("render_4k.bat").decode("utf-8")
            self.assertIn("3840 x 2160", bat_text)
            self.assertIn("render_worker.py", bat_text)


if __name__ == "__main__":
    unittest.main()
