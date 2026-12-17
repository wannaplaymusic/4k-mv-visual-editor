import unittest
import time
import numpy as np
from PIL import Image
from post_processor import PostProcessor, FXPolymorphicMutationEngine


ROW9_FX_KEYS = [
    'anisotropic_kuwahara_flow',
    'photochemical_halation_weave',
    'thin_film_iridescence',
    'anamorphic_streak_flare',
    'birefringence_stress_glass',
    'schlieren_thermal_refraction',
    'quadtree_adaptive_subdivision',
    'jfa_geodesic_contour',
    'bayer_brutalist_dither',
    'ntsc_yiq_chroma_crawl',
    'optical_flow_codec_mosh',
    'cyclic_cellular_automata',
]


class TestRow9AdversarialFXMatrix(unittest.TestCase):
    def setUp(self):
        self.processor = PostProcessor(seed_string="row9_adversarial_2026", genre="hard_techno")
        # 建立富含幾何邊緣、高光與色彩梯度的測試圖 (360x640x3)
        h, w = 360, 640
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        r = np.clip(127.0 + 110.0 * np.sin(x * 0.04) * np.cos(y * 0.04), 0, 255)
        g = np.clip(110.0 + 100.0 * np.cos((x + y) * 0.03), 0, 255)
        b = np.clip(90.0 + 130.0 * np.sin(np.sqrt((x - w / 2)**2 + (y - h / 2)**2) * 0.06), 0, 255)
        img = np.dstack([r, g, b]).astype(np.uint8)
        # 注入高光種子區以測試 Halation 與 Anamorphic Streak
        img[140:220, 280:360] = 250
        self.test_img = img
        self.processor.time_displacement_buffer.push(np.roll(img, 12, axis=1))
        self.processor.time_displacement_buffer.push(img)
        # 預熱 OpenCV / 座標網格快取以排除首次載入開銷
        self.processor.get_coordinate_grid(h, w)
        _ = cv2_warmup = self.processor.apply_anisotropic_kuwahara_flow_custom(img, 0.5, 0.5, 0.5, 0.5)

    def test_01_all_row9_registered_in_active_states_and_pools(self):
        """驗證 12 大 Row 9 特效均已註冊於 fx_active_states 與至少一個主題池，且總特效數達 80 種"""
        self.assertGreaterEqual(len(self.processor.fx_active_states), 80)
        all_pool_fx = set(fx for pool in self.processor.theme_pools.values() for fx in pool)
        for fx in ROW9_FX_KEYS:
            self.assertIn(fx, self.processor.fx_active_states, f"{fx} missing from fx_active_states")
            self.assertIn(fx, all_pool_fx, f"{fx} missing from theme_pools")

    def test_02_individual_row9_operators_and_dna_modes(self):
        """驗證 12 大 Row 9 算子在多種幾何 DNA 模式下均輸出有效且有顯著視覺變化的影像"""
        method_calls = [
            ('anisotropic_kuwahara_flow', lambda dna: self.processor.apply_anisotropic_kuwahara_flow_custom(self.test_img, 1.5, 0.85, 0.7, 0.6, dna)),
            ('photochemical_halation_weave', lambda dna: self.processor.apply_photochemical_halation_weave_custom(self.test_img, 1.5, 0.85, 0.7, 0.8, dna)),
            ('thin_film_iridescence', lambda dna: self.processor.apply_thin_film_iridescence_custom(self.test_img, 1.5, 0.85, 0.7, 0.6, dna)),
            ('anamorphic_streak_flare', lambda dna: self.processor.apply_anamorphic_streak_flare_custom(self.test_img, 1.5, 0.85, 0.8, 0.7, dna)),
            ('birefringence_stress_glass', lambda dna: self.processor.apply_birefringence_stress_glass_custom(self.test_img, 1.5, 0.85, 0.8, 0.6, dna)),
            ('schlieren_thermal_refraction', lambda dna: self.processor.apply_schlieren_thermal_refraction_custom(self.test_img, 1.5, 0.85, 0.8, 0.7, dna)),
            ('quadtree_adaptive_subdivision', lambda dna: self.processor.apply_quadtree_adaptive_subdivision_custom(self.test_img, 1.5, 0.85, 0.8, 0.7, dna)),
            ('jfa_geodesic_contour', lambda dna: self.processor.apply_jfa_geodesic_contour_custom(self.test_img, 1.5, 0.85, 0.8, 0.8, dna)),
            ('bayer_brutalist_dither', lambda dna: self.processor.apply_bayer_brutalist_dither_custom(self.test_img, 1.5, 0.85, 0.8, 0.8, dna)),
            ('ntsc_yiq_chroma_crawl', lambda dna: self.processor.apply_ntsc_yiq_chroma_crawl_custom(self.test_img, 1.5, 0.85, 0.7, 0.8, dna)),
            ('optical_flow_codec_mosh', lambda dna: self.processor.apply_optical_flow_codec_mosh_custom(self.test_img, 1.5, 0.85, 0.8, 0.8, dna)),
            ('cyclic_cellular_automata', lambda dna: self.processor.apply_cyclic_cellular_automata_custom(self.test_img, 1.5, 0.85, 0.7, 0.8, dna)),
        ]

        for fx_name, fn in method_calls:
            for geom_mode in (0, 1, 2):
                dna = FXPolymorphicMutationEngine.generate_invocation_dna(
                    fx_name, 1.5 + geom_mode, 0.85, {'sub_bass': 0.8, 'percussive': 0.8}, song_seed=geom_mode * 101
                )
                dna['geometry_mode'] = geom_mode
                t0 = time.perf_counter()
                out = fn(dna)
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                self.assertEqual(out.shape, self.test_img.shape, f"{fx_name} shape mismatch")
                self.assertEqual(out.dtype, np.uint8, f"{fx_name} dtype mismatch")
                diff = float(np.mean(np.abs(out.astype(np.float32) - self.test_img.astype(np.float32))))
                self.assertGreater(diff, 0.5, f"{fx_name} (mode={geom_mode}) produced negligible visual change: {diff}")
                self.assertLess(elapsed_ms, 250.0, f"{fx_name} took too long: {elapsed_ms:.1f}ms")

    def test_03_full_pipeline_integration_and_ambient_safety(self):
        """驗證完整 PostProcessor.process() 管線整合與 Ambient 曲風安全隔離"""
        pil_in = Image.fromarray(self.test_img)
        fx_flags = {k: False for k in self.processor.fx_active_states}
        for k in ROW9_FX_KEYS:
            fx_flags[k] = True
            self.processor.fx_active_states[k] = 0.9
        fx_flags['photosensitive_safe'] = True

        audio_feats = {
            'sub_bass': 0.8, 'percussive': 0.75, 'roughness': 0.65,
            'ethereal': 0.7, 'harmonic': 0.65, 'chord_brightness': 0.7,
            'stereo_width': 0.75, 'centroid': 0.6, 'bpm': 140.0
        }
        pil_out = self.processor.process(
            pil_in, t=2.4, is_beat=True, beat_energy=0.85,
            audio_feats=audio_feats, fx_flags=fx_flags,
            fx_prob=0.8, fx_intensity=0.85, section_name='Drop', genre='hard_techno'
        )
        self.assertEqual(pil_out.size, pil_in.size)

        # 驗證 Ambient 曲風自動排除硬核數碼解構特效
        amb_pp = PostProcessor(seed_string="ambient_row9_check", genre="ambient_drone")
        forbidden_in_ambient = {
            'bayer_brutalist_dither', 'ntsc_yiq_chroma_crawl',
            'optical_flow_codec_mosh', 'quadtree_adaptive_subdivision'
        }
        self.assertTrue(amb_pp.signature_effects.isdisjoint(forbidden_in_ambient))
        self.assertTrue(amb_pp.accent_effects.isdisjoint(forbidden_in_ambient))


if __name__ == '__main__':
    unittest.main()
