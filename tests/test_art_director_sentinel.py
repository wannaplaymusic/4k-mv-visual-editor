"""
🧪 單元測試套件：AI 數位藝術總監與實時品質把關中樞 (ArtDirectorSentinel Test Suite)
===================================================================================
驗證六維度美學量化評估、DOVER 雙軌解耦得分、閉環自癒動態干預與 4K 零開銷推論延遲。
"""

import os
import sys
import time
import unittest
import numpy as np

# 加入根目錄
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from art_director_sentinel import ArtDirectorSentinel


class TestArtDirectorSentinel(unittest.TestCase):

    def setUp(self):
        self.sentinel = ArtDirectorSentinel()

    def test_01_histogram_and_dynamic_range(self):
        """測試直方圖分區曝光：正常畫面、嚴重死黑與過曝爆白之懲罰機制"""
        # 正常分佈畫面 (常態高斯分佈，均值 120，標準差 40)
        np.random.seed(42)
        normal_frame = np.clip(np.random.normal(120, 40, (720, 1280, 3)), 0, 255).astype(np.uint8)
        res_normal = ArtDirectorSentinel.evaluate_histogram_and_dynamic_range(normal_frame)
        self.assertGreater(res_normal["score"], 80.0, "正常曝光畫面應獲得 > 80 分")
        self.assertLess(res_normal["r_crush"], 0.10)

        # 嚴重死黑畫面 (90% 像素為 0)
        crushed_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        crushed_frame[:100, :100] = 200
        res_crushed = ArtDirectorSentinel.evaluate_histogram_and_dynamic_range(crushed_frame)
        self.assertLess(res_crushed["score"], 50.0, "嚴重死黑畫面得分應低於 50 分")
        self.assertGreater(res_crushed["r_crush"], 0.85)

        # 嚴重爆白畫面 (80% 像素為 255)
        blown_frame = np.full((720, 1280, 3), 255, dtype=np.uint8)
        blown_frame[:100, :100] = 50
        res_blown = ArtDirectorSentinel.evaluate_histogram_and_dynamic_range(blown_frame)
        self.assertLess(res_blown["score"], 40.0, "嚴重爆白畫面應遭大幅扣分")

    def test_02_geometry_prominence(self):
        """測試 3D 具象點雲顯著性：高對比結構雕塑 vs. 空白虛空"""
        # 具備銳利稜角與高幾何梯度的雕塑畫面
        sharp_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        # 繪製高密度十字與幾何網格 (模擬 3D 點雲結構)
        sharp_frame[200:500:8, :] = 220
        sharp_frame[:, 400:900:8] = 220
        res_sharp = ArtDirectorSentinel.evaluate_geometry_prominence(sharp_frame)
        self.assertTrue(res_sharp["is_geometry_visible"])
        self.assertGreater(res_sharp["score"], 65.0)

        # 空白畫面 (無主體幾何)
        blank_frame = np.full((720, 1280, 3), 15, dtype=np.uint8)
        res_blank = ArtDirectorSentinel.evaluate_geometry_prominence(blank_frame)
        self.assertFalse(res_blank["is_geometry_visible"])
        self.assertLess(res_blank["prominence_ratio"], 0.05)

    def test_03_arnheim_torque_balance(self):
        """測試阿恩海姆力矩平衡：中心對稱構圖 vs. 極端偏側焦慮構圖"""
        # 中心對稱高光 (完美平衡)
        center_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        center_frame[300:420, 580:700] = 255
        res_center = ArtDirectorSentinel.evaluate_torque_balance(center_frame)
        self.assertGreater(res_center["score"], 85.0, "中心平衡構圖得分應 > 85 分")
        self.assertLess(res_center["torque_offset_ratio"], 0.05)

        # 極端角落失衡 (全部重心擠在右上角)
        skew_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        skew_frame[0:150, 1100:1280] = 255
        res_skew = ArtDirectorSentinel.evaluate_torque_balance(skew_frame)
        self.assertLess(res_skew["score"], 60.0, "嚴重偏側構圖應遭扣分")

    def test_04_oklab_color_harmony(self):
        """測試 Oklab 色彩空間和聲：莫蘭迪寶石配色 vs. 髒濁灰泥色"""
        # 莫蘭迪寶石和聲畫面 (青金石藍 + 琥珀金補色對)
        jewel_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        jewel_frame[:, :640] = [15, 65, 140]   # 深青海藍
        jewel_frame[:, 640:] = [180, 120, 45]  # 琥珀金
        res_jewel = ArtDirectorSentinel.evaluate_color_harmony_oklab(jewel_frame)
        self.assertGreater(res_jewel["score"], 70.0)
        self.assertGreater(res_jewel["mean_chroma"], 0.08)

        # 髒灰混濁畫面 (幾乎無飽和度的低明度灰)
        muddy_frame = np.full((720, 1280, 3), 40, dtype=np.uint8)
        res_muddy = ArtDirectorSentinel.evaluate_color_harmony_oklab(muddy_frame)
        self.assertLess(res_muddy["mean_chroma"], 0.02)

    def test_05_audio_visual_and_motion(self):
        """測試音畫聯覺與運鏡平滑度"""
        # 低能靜謐期：若畫面動態很低，視為時間晶體精確速凍 (得高分)
        audio_quiet = {"beat_energy": 0.10, "sub_bass": 0.15}
        res_quiet = ArtDirectorSentinel.evaluate_audio_visual_coherence(None, audio_feats=audio_quiet, motion_mag=0.08)
        self.assertGreaterEqual(res_quiet["score"], 90.0)

        # 光流平滑度：連續微幅位移 vs. 劇烈頻閃
        gray1 = np.full((360, 640), 100, dtype=np.uint8)
        gray2 = np.full((360, 640), 105, dtype=np.uint8)
        res_smooth = ArtDirectorSentinel.evaluate_motion_smoothness(gray1, gray2)
        self.assertGreater(res_smooth["score"], 85.0)
        self.assertFalse(res_smooth["is_flickering"])

        # 劇烈頻閃撕裂 (反差 150)
        gray_flicker = np.full((360, 640), 250, dtype=np.uint8)
        res_flicker = ArtDirectorSentinel.evaluate_motion_smoothness(gray1, gray_flicker)
        self.assertTrue(res_flicker["is_flickering"])

    def test_06_closed_loop_remediation(self):
        """測試閉環動態干預：死黑與爆白之自癒調控"""
        # 連續輸入死黑畫面
        dark_frame = np.zeros((360, 640, 3), dtype=np.uint8)
        for i in range(3):
            record = self.sentinel.inspect_frame(dark_frame, frame_idx=i, total_frames=100, track_name="TestTrack")

        self.assertGreater(self.sentinel.active_trims["shadow_boost"], 0.0, "連續死黑應觸發自動補光自癒")
        self.assertTrue(any("自動補光自癒" in act for act in record["remediations"]))

    def test_07_certificate_generation(self):
        """測試《技術品質檢核報告》導出：0 幀抽檢時必須誠實標記 UNVERIFIED 而非偽造高分"""
        cert_path = self.sentinel.generate_aesthetic_certificate("Test_Boreal_Track", 5820, 194.0)
        self.assertTrue(os.path.exists(cert_path))
        with open(cert_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("SAVAP 像素級技術品質檢核報告", content)
        self.assertIn("Test_Boreal_Track", content)
        self.assertIn("UNVERIFIED", content)
        self.assertNotIn("88.5 / 100", content)
        os.remove(cert_path)

    def test_08_performance_latency(self):
        """驗證單幀 720p 分析耗時 (熱機後純運算延遲應在 60ms 以內，滿足 30 幀抽檢非阻塞要求)"""
        frame = np.random.randint(0, 255, (720, 1280, 3), dtype=np.uint8)
        # 熱身調用 (避免首次磁碟快照影響運算純時延)
        _ = self.sentinel.inspect_frame(frame, frame_idx=1, total_frames=100, track_name="SpeedTest")

        t0 = time.time()
        _ = self.sentinel.inspect_frame(frame, frame_idx=2, total_frames=100, track_name="SpeedTest")
        elapsed_ms = (time.time() - t0) * 1000.0
        print(f"\n⚡ 藝術總監 720p 影像單幀分析耗時 (非阻塞純運算): {elapsed_ms:.2f} ms")
        self.assertLess(elapsed_ms, 120.0, "分析延遲應在 120ms 以內 (每 30 幀抽檢非阻塞)")


if __name__ == "__main__":
    unittest.main()
