import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class TestP0ContractsAndClosedLoop(unittest.TestCase):
    def test_01_audio_analyzer_get_features_at_time_reads_filter_dynamics(self):
        from audio_analyzer import AudioAnalyzer

        analyzer = AudioAnalyzer(file_path="dummy.wav")
        analyzer.bpm = 124.0
        analyzer.result = {
            "bpm": 124.0,
            "beat_timestamps": [0.5, 1.0, 1.5],
            "filter_dynamics": {
                "times": [0.0, 0.5, 1.0, 1.5],
                "sub_bass": [0.1, 0.9, 0.2, 0.8],
                "bass": [0.2, 0.85, 0.3, 0.75],
                "low_mid": [0.15, 0.65, 0.25, 0.55],
                "mid": [0.3, 0.7, 0.4, 0.6],
                "high": [0.05, 0.95, 0.1, 0.85],
                "total_energy": [0.2, 0.92, 0.35, 0.8],
                "drums": [0.1, 0.95, 0.1, 0.9],
                "vocals": [0.0, 0.4, 0.6, 0.2],
                "stem_bass": [0.2, 0.8, 0.3, 0.7],
                "other": [0.25, 0.5, 0.45, 0.4],
                "chord_name": ["Am", "F", "C", "G"],
            },
        }
        feat = analyzer.get_features_at_time(0.51)
        self.assertTrue(feat["is_beat"])
        self.assertGreater(feat["sub_bass"], 0.85)
        self.assertGreater(feat["low_mid"], 0.60)
        self.assertGreater(feat["energy"], 0.85)
        self.assertEqual(feat["chord"], "F")

    def test_02_shot_plan_ir_and_rupture_token_roundtrip(self):
        from shot_plan_ir import ShotPlanIR, infer_rupture_token

        rt = infer_rupture_token("Breakdown", composite_tension=0.22)
        self.assertTrue(rt.active)
        self.assertTrue(rt.allow_dark_hold)

        ir = ShotPlanIR(
            shot_id="shot_001",
            section_name="Breakdown",
            start_time=12.0,
            duration=8.0,
            composite_tension=0.22,
            murch_score=0.91,
            camera_comfort_budget={"mode": "still_hold"},
            time_pressure_tau=3.45,
            rupture_token=rt,
        )
        legacy = ir.to_legacy_dict()
        self.assertEqual(legacy["section"], "Breakdown")
        self.assertEqual(legacy["section_name"], "Breakdown")
        self.assertAlmostEqual(legacy["murch_score"], 0.91, places=3)

        restored = ShotPlanIR.from_legacy_dict(legacy)
        self.assertEqual(restored.section_name, "Breakdown")
        self.assertTrue(restored.rupture_token.active)
        self.assertTrue(restored.rupture_token.allow_dark_hold)

    def test_03_chronos_palette_smoothstep_no_exponential_collapse(self):
        from ambient_chronos_director import AmbientChronosDirector

        director = AmbientChronosDirector()
        src = [[0.0, 0.0, 0.0] for _ in range(4)]
        tgt = [[1.0, 1.0, 1.0] for _ in range(4)]
        director.in_transition = True
        director.transition_start_time = 10.0
        director.transition_duration = 10.0
        director.source_palette_rgb = [list(c) for c in src]
        director.active_palette_rgb = [list(c) for c in src]
        director.target_palette_rgb = [list(c) for c in tgt]

        # 呼叫多次前半段幀，確認中點 t=15.0 嚴格等於 Smoothstep(0.5) = 0.5，而非指數塌縮至 ~0.99
        for t in [11.0, 12.0, 13.0, 14.0, 15.0]:
            director.process_frame(t, {"sub_bass": 0.2, "high": 0.1, "mid": 0.2})

        mid_val = director.active_palette_rgb[0][0]
        self.assertAlmostEqual(mid_val, 0.5, places=3)

    def test_04_bridge_double_buffer_dissolve_no_frame0_hard_jump(self):
        from ambient_ai_director_bridge import AmbientCognitiveDirectorBridge

        bridge = AmbientCognitiveDirectorBridge()
        initial_motif = bridge.current_trio.motif_id
        bridge.shot_start_time = 0.0
        bridge.current_shot_duration = 20.0

        # 觸發融鏡 (elapsed >= 20 * 1.5 = 30s)
        res_start = bridge.tick_director_loop(
            current_time=31.0, dt=0.033, audio_features={"sub_bass": 0.3, "centroid_norm": 0.4}
        )
        self.assertTrue(res_start["shot_state"]["in_cross_dissolve"])
        # 第 0 幀仍應保持 initial_motif，不得硬跳變
        self.assertEqual(res_start["polyphony_trio"]["motif_id"], initial_motif)
        self.assertIsNotNone(res_start["shot_state"]["next_motif_id"])
        staged_next = res_start["shot_state"]["next_motif_id"]

        # 融鏡結束 (31 + 8.5 = 39.5s) 才提交至 current_trio
        res_end = bridge.tick_director_loop(
            current_time=39.5, dt=0.033, audio_features={"sub_bass": 0.3, "centroid_norm": 0.4}
        )
        self.assertFalse(res_end["shot_state"]["in_cross_dissolve"])
        self.assertEqual(res_end["polyphony_trio"]["motif_id"], staged_next)

    def test_05_cinedance_critique_clamp_enforces_still_hold(self):
        from cinedance_compiler import CinedanceShotCompiler

        res = CinedanceShotCompiler.compile_cinematic_shot(
            section_name="Drop",
            duration=6.0,
            composite_tension=0.95,
            framing_mode="cover",
            camera_lookat_offset=[0.0, 0.0],
            energy_hint=0.95,
            is_shock_counterpoint=False,
            camera_comfort_budget={"mode": "still_hold"},
        )
        self.assertTrue(res["clamped_by_auditor"])
        self.assertFalse(res["dolly_zoom_active"])
        self.assertEqual(res["dolly_zoom_velocity"], 0.0)

    def test_06_sentinel_rupture_token_and_post_processor_closed_loop(self):
        from art_director_sentinel import ArtDirectorSentinel
        from post_processor import AutonomousPureFXEngine

        with tempfile.TemporaryDirectory() as tmpdir:
            sentinel = ArtDirectorSentinel(workspace_dir=tmpdir)
            dark_frame = np.full((180, 320, 3), 2, dtype=np.uint8)
            dark_frame[80:100, 140:180] = 90  # 微光留白，非純死黑崩潰

            # 1) 有 RuptureToken 豁免時，不應觸發 shadow_boost 提亮
            rt = {"active": True, "allow_dark_hold": True, "reason": "ma_negative_space"}
            for i in range(3):
                sentinel.inspect_frame(dark_frame, frame_idx=i * 30, rupture_token=rt)
            self.assertEqual(sentinel.active_trims["shadow_boost"], 0.0)

            # 2) 無 RuptureToken 豁免時，應觸發阻尼補光
            for i in range(3, 6):
                sentinel.inspect_frame(dark_frame, frame_idx=i * 30, rupture_token=None)
            self.assertGreater(sentinel.active_trims["shadow_boost"], 0.0)

            # 3) 反古德哈特：黃金三分非對稱構圖 (offset ~0.14) 應獲得 >= 95 高分
            thirds_img = np.full((180, 320, 3), 15, dtype=np.uint8)
            # 在約 (w*0.64, h*0.5) 放置主體，使重心偏移約 0.14
            thirds_img[60:120, 185:245] = 220
            torque_res = ArtDirectorSentinel.evaluate_torque_balance(thirds_img)
            self.assertGreaterEqual(torque_res["score"], 95.0)

            # 4) AutonomousPureFXEngine.update_params 必須接收並鉗位 active_trims
            engine = AutonomousPureFXEngine(seed_string="p0_test", mode="ambient")
            engine.update_params({
                "shadow_boost": 0.99,       # 應鉗位至 0.35
                "soft_knee_factor": 1.35,
                "geom_boost": 1.25,
                "circuit_breaker": True,
            })
            self.assertAlmostEqual(engine.params["shadow_boost"], 0.35, places=4)
            self.assertAlmostEqual(engine.params["soft_knee_factor"], 1.35, places=4)
            self.assertAlmostEqual(engine.params["geom_boost"], 1.25, places=4)
            self.assertTrue(engine.params["circuit_breaker"])

    def test_07_windows_daemon_blocks_zip_slip_and_path_traversal(self):
        from tools.windows_render_daemon import _safe_extract_zip, _safe_resolve_within

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            bad_zip = tmp_path / "evil.zip"
            with zipfile.ZipFile(bad_zip, "w") as zf:
                zf.writestr("../pwned.txt", "evil")

            dest = tmp_path / "job"
            dest.mkdir()
            with self.assertRaises(ValueError):
                _safe_extract_zip(bad_zip, dest)

            with self.assertRaises(ValueError):
                _safe_resolve_within(dest, "../../etc/passwd")


if __name__ == "__main__":
    unittest.main()
