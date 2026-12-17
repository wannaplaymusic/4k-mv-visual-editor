# -*- coding: utf-8 -*-
import os
import sys
import unittest
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from post_processor import (
    AcousticExcitationSource,
    CyberneticFeedbackGovernor,
    AutonomousPureFXEngine,
    srgb_to_oklab,
)


class TestPureFXAmbientStudio(unittest.TestCase):
    """
    驗證「純特效無模組自激生成引擎 (AutonomousPureFXEngine)」與
    「🌊 純特效自激生成工作台 (PureFXStudioTab)」之核心功能與 Ambient 適配性
    """

    def test_01_acoustic_excitation_source_all_6_modes(self):
        """驗證 AcousticExcitationSource 全部 6 種初值激勵光場在零外部模組下均能自激產生非黑畫面與空間梯度"""
        for mode in AcousticExcitationSource.SEED_MODES:
            src = AcousticExcitationSource(seed_mode=mode)
            frame = src.generate(
                w=640, h=360, t=2.5,
                audio_feats={'sub_bass': 0.7, 'harmonic': 0.65, 'ethereal': 0.8, 'centroid': 0.5},
                excitation_gain=0.8
            )
            self.assertEqual(frame.shape, (360, 640, 3))
            self.assertEqual(frame.dtype, np.uint8)
            mean_val = float(np.mean(frame))
            std_val = float(np.std(frame))
            self.assertGreater(mean_val, 15.0, f"Seed mode {mode} is too dark: {mean_val}")
            self.assertLess(mean_val, 220.0, f"Seed mode {mode} is overexposed: {mean_val}")
            self.assertGreater(std_val, 2.0, f"Seed mode {mode} lacks spatial gradient: {std_val}")

    def test_02_cybernetic_feedback_governor_anti_extinction_and_anti_whiteout(self):
        """驗證 CyberneticFeedbackGovernor 在極暗與極亮極端輸入下均能穩定維持於混沌邊緣（不黑屏、不爆白）"""
        gov = CyberneticFeedbackGovernor(target_luma=0.34, min_luma=0.14, max_luma=0.60)
        src = AcousticExcitationSource('turrell_ganzfeld')
        seed = src.generate(320, 180, t=1.0)

        # 1. 測試防熱寂黑屏 (Anti-Extinction)：連續餵入全黑畫面 20 幀
        black = np.zeros((180, 320, 3), dtype=np.uint8)
        out_dark = black
        for i in range(20):
            out_dark = gov.step(black, seed, persistence=0.7)
        luma_dark = float(np.mean(out_dark)) / 255.0
        self.assertGreater(luma_dark, 0.08, f"Governor failed to prevent blackout: luma={luma_dark:.4f}")

        # 2. 測試防白熱崩潰 (Anti-Whiteout)：連續餵入高曝全白畫面 20 幀
        gov.reset()
        white = np.full((180, 320, 3), 250, dtype=np.uint8)
        out_bright = white
        for i in range(20):
            out_bright = gov.step(white, seed, persistence=0.7)
        luma_bright = float(np.mean(out_bright)) / 255.0
        self.assertLess(luma_bright, 0.65, f"Governor failed to prevent whiteout saturation: luma={luma_bright:.4f}")

    def test_03_autonomous_pure_fx_engine_all_presets_and_beatless_ambient_evolution(self):
        """驗證 AutonomousPureFXEngine 全部 6 大母題配方，以及 Ambient 無鼓點 (is_beat=False) 下的連續潮汐演化與 OKLab 色度保護"""
        engine = AutonomousPureFXEngine(seed_string="test_ambient_autopoiesis", preset_id="turrell_ganzfeld", mode="ambient")

        for preset_id in AutonomousPureFXEngine.AUTOPOIETIC_PRESETS:
            engine.set_preset(preset_id)
            frame = engine.render_frame(w=480, h=270, t=1.5, is_beat=False, beat_energy=0.3)
            self.assertEqual(frame.shape, (270, 480, 3))
            self.assertEqual(frame.dtype, np.uint8)
            self.assertGreater(float(np.mean(frame)), 10.0, f"Preset {preset_id} output is black")
            self.assertEqual(engine.last_telemetry.get('safety_status'), 'SAFE')

        # 驗證 Ambient 無拍點 (is_beat=False) 下隨時間潮汐持續演化且不會凍結
        engine.set_preset('eno_glacial_garden')
        f_t0 = engine.render_frame(w=480, h=270, t=0.0, is_beat=False, beat_energy=0.25)
        f_t1 = engine.render_frame(w=480, h=270, t=12.0, is_beat=False, beat_energy=0.25)
        diff = float(np.mean(np.abs(f_t1.astype(np.float32) - f_t0.astype(np.float32))))
        self.assertGreater(diff, 0.8, f"Ambient beatless tide froze without beat triggers (diff={diff:.4f})")

        # 驗證 OKLab 感知色度被抑制於莫蘭迪冥想範圍內
        ok = srgb_to_oklab(f_t1)
        chroma = np.hypot(ok[:, :, 1], ok[:, :, 2])
        mean_chroma = float(np.mean(chroma))
        self.assertLess(mean_chroma, 0.095, f"Ambient chroma exceeded meditative bound: {mean_chroma:.4f}")

    def test_04_pure_fx_studio_tab_ui_and_signals(self):
        """驗證獨立頂層 UI 頁籤 PureFXStudioTab 結構、母題切換、主視窗掛載與匯出配方"""
        import ast

        tab_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pure_fx_studio_tab.py")
        main_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
        self.assertTrue(os.path.exists(tab_path))

        with open(tab_path, "r", encoding="utf-8") as f:
            tab_src = f.read()
        tree = ast.parse(tab_src)
        class_names = [node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]
        self.assertIn("PureFXStudioTab", class_names)
        self.assertIn("set_engine_mode", tab_src)
        self.assertIn("get_export_config", tab_src)
        self.assertIn("_tick_native_preview", tab_src)

        with open(main_path, "r", encoding="utf-8") as f:
            main_src = f.read()
        self.assertIn("from pure_fx_studio_tab import PureFXStudioTab", main_src)
        self.assertIn("🧊 3D 程序化世界引擎 (Pure FX)", main_src)
        self.assertIn("_on_pure_fx_preset_synced", main_src)
        self.assertIn("_on_pure_fx_start_render", main_src)


if __name__ == '__main__':
    unittest.main()
