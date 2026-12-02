import math
import sys
import unittest
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class TestV2FiveLayerAesthetics(unittest.TestCase):
    def test_01_one_euro_filter_and_speed_integrator(self):
        from savap_ambient_modulation_matrix import OneEuroFilter, SpeedIntegrator, SAVAPAmbientModulationBus

        flt = OneEuroFilter(min_cutoff=0.05, beta=0.4, d_cutoff=1.0)
        # 靜態微抖動應被強力平滑
        outs = [flt.step(0.5 + (0.05 if i % 2 == 0 else -0.05), dt=0.016) for i in range(40)]
        self.assertLess(float(np.std(outs[-10:])), 0.015)

        # 速率積分器在靜音 (energy=0.0) 時仍依 energy_floor 穩定推進不歸零
        si = SpeedIntegrator(base_speed=0.05, gain=0.35, energy_floor=0.22)
        p1 = si.step(0.0, 0.1)
        p2 = si.step(0.0, 0.1)
        self.assertGreater(p2, p1)

        bus = SAVAPAmbientModulationBus()
        params = bus.update_from_telemetry({"sub_bass": 0.9, "spectral_centroid": 1200.0}, dt=0.016)
        self.assertLessEqual(params.u_domainWarpAmp, 0.22)
        self.assertLessEqual(params.u_oklchChromaClamp, 0.068)

    def test_02_oklab_constrained_quilez_cosine_palette_no_rainbow_slop(self):
        from oklch_palette_generator import sample_oklab_quilez_palette

        for t in np.linspace(0.0, 1.0, 20):
            (L, a, b), rgb = sample_oklab_quilez_palette(
                float(t),
                anchor_oklab=(0.45, 0.05, -0.06),
                amp_oklab=(0.12, 0.08, 0.08),
                freq_c=(2.0, 2.0, 2.0),  # 刻意輸入高頻彩虹參數，驗證強制鉗位 <= 0.5
                chroma_limit=0.068,
            )
            chroma = math.sqrt(a * a + b * b)
            self.assertLessEqual(chroma, 0.068 + 1e-5)
            self.assertTrue(all(0 <= c <= 255 for c in rgb))

    def test_03_agx_pbr_neutral_tonemap_and_r2_stbn_determinism(self):
        from savap_deterministic_4k_pipe import (
            SAVAPDeterministic4KPipe,
            apply_agx_tonemap,
            apply_khronos_pbr_neutral,
            apply_tonemap,
        )

        # 高強度純藍輸入：AgX 應自然去飽和往白色收斂（G 與 R 均溫和抬升，不發生嚴重紫偏 R >> G）
        blue_hdr = np.array([[[0.0, 0.0, 8.0]]], dtype=np.float32)
        agx_out = apply_agx_tonemap(blue_hdr)[0, 0]
        self.assertGreater(float(agx_out[2]), 0.7)
        self.assertLess(abs(float(agx_out[0]) - float(agx_out[1])), 0.12)

        # Khronos PBR Neutral 低於 0.76 保持高忠實度
        mid_lin = np.array([[[0.25, 0.40, 0.55]]], dtype=np.float32)
        pbr_out = apply_khronos_pbr_neutral(mid_lin)[0, 0]
        self.assertTrue(0.0 < float(pbr_out[0]) < float(pbr_out[1]) < float(pbr_out[2]) < 1.0)

        # R2 STBN 隨 frame_idx 平移（不同幀不同），同一 frame_idx 位元級確定性一致
        pipe = SAVAPDeterministic4KPipe("dummy.mp4", width=64, height=36, fps=30, enable_true_10bit_input=True)
        hdr = np.full((36, 64, 3), 0.15, dtype=np.float16)
        f0_a = pipe.convert_linear_fp16_to_rgb48le(hdr, frame_idx=0, tonemap_mode="agx")
        f0_b = pipe.convert_linear_fp16_to_rgb48le(hdr, frame_idx=0, tonemap_mode="agx")
        f1 = pipe.convert_linear_fp16_to_rgb48le(hdr, frame_idx=1, tonemap_mode="agx")
        self.assertTrue(np.array_equal(f0_a, f0_b))
        self.assertFalse(np.array_equal(f0_a, f1))

    def test_04_lowres_warp_refraction_and_energy_conserving_feedback_shader(self):
        from pure_fx_volumetric_3d import PureFX3DVolumetricCameraEngine

        bg = np.zeros((90, 160, 3), dtype=np.float32)
        bg[20:70, 50:110] = [40.0, 90.0, 140.0]
        warped = PureFX3DVolumetricCameraEngine.apply_lowres_warp_refraction(bg, warp_budget=0.12, max_disp_px=12.0)
        self.assertEqual(warped.shape, bg.shape)
        self.assertFalse(np.array_equal(warped, bg))

        frag_src = (ROOT / "shaders" / "dub_delay_feedback.frag").read_text(encoding="utf-8")
        self.assertIn("mix(current, feedback", frag_src)
        self.assertIn("0.95", frag_src)

        pp_src = (ROOT / "shaders" / "postprocess.frag").read_text(encoding="utf-8")
        self.assertIn("agxTonemap", pp_src)
        self.assertIn("pbrNeutralTonemap", pp_src)
        self.assertIn("0.7548777", pp_src)

    def test_05_sentinel_dark_banding_and_highlight_hue_drift(self):
        from art_director_sentinel import ArtDirectorSentinel

        # 構造明顯 8-bit 暗部階梯斷層影像 (Zone I-II: 10, 12, 14, 16, ...)
        banded = np.zeros((120, 240, 3), dtype=np.uint8)
        for i in range(12):
            banded[:, i * 20 : (i + 1) * 20, :] = 10 + i * 2
        res_band = ArtDirectorSentinel.evaluate_histogram_and_dynamic_range(banded)
        self.assertIn("dark_banding_index", res_band)
        self.assertGreater(res_band["dark_banding_index"], 0.05)

        # 驗證 highlight_hue_drift_deg 欄位存在且可計算
        grad_img = np.zeros((120, 160, 3), dtype=np.uint8)
        grad_img[:60, :, :] = [40, 90, 180]
        grad_img[60:, :, :] = [210, 225, 250]
        res_col = ArtDirectorSentinel.evaluate_color_harmony_oklab(grad_img)
        self.assertIn("highlight_hue_drift_deg", res_col)
        self.assertGreaterEqual(res_col["highlight_hue_drift_deg"], 0.0)


if __name__ == "__main__":
    unittest.main()
