import sys
import unittest
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class TestP2AcousticDPPAndDistribution(unittest.TestCase):
    def test_01_joint_loudness_norm_prevents_fake_vocals_on_pure_sub_bass(self):
        from audio_stem_separator import AudioStemSeparator

        sr = 22050
        t = np.linspace(0, 2.0, sr * 2, endpoint=False)
        # 純 80Hz 次低音（無任何人聲頻段能量）
        pure_sub = (0.8 * np.sin(2.0 * np.pi * 80.0 * t)).astype(np.float32)

        sep = AudioStemSeparator()
        res = sep.separate(pure_sub, sr=sr, hop_length=512)
        bass_peak = float(np.max(res["bass"]["envelope"]))
        vocals_peak = float(np.max(res["vocals"]["envelope"]))

        self.assertGreater(bass_peak, 0.8)
        # 聯合響度歸一化後，純 80Hz 低音曲的人聲包絡峰值不得被偽造成 1.0，應遠低於 bass
        self.assertLess(vocals_peak, 0.15)

    def test_02_bandit_dpp_diversity_and_creator_pin_ban_sovereignty(self):
        from bandit_inventory_selector import BanditInventorySelector

        sel = BanditInventorySelector()
        candidates = [
            {"_filename_key": "FluidWave_1.json", "name": "FluidWave_1", "tags": ["fluid", "blue"]},
            {"_filename_key": "FluidWave_2.json", "name": "FluidWave_2", "tags": ["fluid", "blue"]},
            {"_filename_key": "SacredMonolith.json", "name": "SacredMonolith", "tags": ["architecture", "stone"]},
            {"_filename_key": "BannedGlitch.json", "name": "BannedGlitch", "tags": ["glitch"]},
            {"_filename_key": "PinnedZenInk.json", "name": "PinnedZenInk", "tags": ["ink", "minimal"]},
        ]
        qualities = [0.95, 0.94, 0.88, 0.99, 0.50]

        sel.pin_module("PinnedZenInk")
        sel.ban_module("BannedGlitch")

        chosen = sel.select_diverse_subset_dpp(candidates, qualities, k=3)
        chosen_names = [m["name"] for m in chosen]

        # 1) 創作者 Pin 必選，Ban 必排除
        self.assertIn("PinnedZenInk", chosen_names)
        self.assertNotIn("BannedGlitch", chosen_names)
        # 2) DPP 排斥同家族 FluidWave_1/FluidWave_2 雙選，應優先挑選異質 SacredMonolith
        self.assertIn("SacredMonolith", chosen_names)
        self.assertFalse("FluidWave_1" in chosen_names and "FluidWave_2" in chosen_names)

    def test_03_climax_window_and_smart_9_16_saliency_crop(self):
        from distribution_quality_gate import (
            select_climax_window_from_shot_plans,
            compute_smart_9_16_crop_window,
        )

        shots = [
            {"section_name": "Intro", "start_time": 0.0, "duration": 20.0, "composite_tension": 0.25, "murch_score": 0.8},
            {"section_name": "Drop", "start_time": 48.0, "duration": 32.0, "composite_tension": 0.94, "murch_score": 0.92},
            {"section_name": "Outro", "start_time": 120.0, "duration": 25.0, "composite_tension": 0.20, "murch_score": 0.85},
        ]
        win = select_climax_window_from_shot_plans(shots, clip_duration_sec=30.0)
        self.assertEqual(win["section_name"], "Drop")
        self.assertEqual(win["start_time"], 48.0)

        # 構造 16:9 (180x320) 畫面，主體位於最右側 (x ~ 275 / 320 = 0.86)
        frame = np.full((180, 320, 3), 10, dtype=np.uint8)
        frame[40:140, 245:305] = [250, 220, 140]
        crop = compute_smart_9_16_crop_window(frame)
        # 9:16 寬度約 100px，智慧裁切框應緊貼右側包住主體（而非盲目居中 x=110 把主體切掉）
        self.assertGreater(crop["crop_x"], 180)
        self.assertIn("crop=", crop["ffmpeg_crop_filter"])

    def test_04_release_quality_gate_blocks_low_score_and_slop_and_respects_override(self):
        from distribution_quality_gate import evaluate_release_quality_gate

        bad_score = evaluate_release_quality_gate({"total_score": 61.0})
        self.assertFalse(bad_score.approved)

        homogenized = evaluate_release_quality_gate({
            "total_score": 92.0,
            "vendi_diversity": {"vendi_score": 1.02, "is_homogenized": True, "sample_count": 10},
        })
        self.assertFalse(homogenized.approved)

        tripped = evaluate_release_quality_gate({
            "total_score": 85.0,
            "active_trims": {"circuit_breaker": True},
        })
        self.assertFalse(tripped.approved)

        overridden = evaluate_release_quality_gate({"total_score": 50.0}, manual_override=True)
        self.assertTrue(overridden.approved)

        healthy = evaluate_release_quality_gate({
            "total_score": 89.5,
            "vendi_diversity": {"vendi_score": 1.65, "is_homogenized": False, "sample_count": 10},
        })
        self.assertTrue(healthy.approved)


if __name__ == "__main__":
    unittest.main()
