import os
import sys
import time
import unittest
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from post_processor import (
    PostProcessor,
    FXPolymorphicMutationEngine,
    AudioParticleFluidEngine,
    FluidSimulator,
    SongProceduralFluidEngine,
)


class TestRow10ParticleFluidExpansion(unittest.TestCase):
    """對抗式會議決議：Row 10 (12大粒子與流體全域後製特效) 與三大核心粒子/流體引擎擴充單元測試"""

    ROW10_KEYS = [
        'physarum_slime_network',
        'kelvin_helmholtz_billows',
        'rayleigh_taylor_plumes',
        'karman_vortex_street',
        'particle_lenia_life',
        'boids_flocking_murmuration',
        'aizawa_attractor_stream',
        'leapfrog_vortex_rings',
        'acoustic_cavitation_bubbles',
        'ballistic_laser_shrapnel',
        'marangoni_tears_flow',
        'chladni_sand_aggregation',
    ]

    def setUp(self):
        self.pp = PostProcessor(seed_string="row10_particle_fluid_test", genre="techno")
        h, w = 720, 1280
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        r = np.clip(120 + 95 * np.sin(x * 0.025) * np.cos(y * 0.02), 0, 255)
        g = np.clip(110 + 90 * np.cos((x + y) * 0.015), 0, 255)
        b = np.clip(130 + 100 * np.sin(y * 0.03), 0, 255)
        cx, cy = w // 2, h // 2
        spot = np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2.0 * 90.0 ** 2)) * 135.0
        self.test_img = np.stack([
            np.clip(r + spot, 0, 255),
            np.clip(g + spot, 0, 255),
            np.clip(b + spot, 0, 255),
        ], axis=-1).astype(np.uint8)
        self.pp.get_coordinate_grid(h, w)
        _ = self.pp.apply_physarum_slime_network_custom(self.test_img, 0.5, 0.5, 0.5, 0.5)

    def test_01_row10_registered_and_total_92_effects(self):
        """驗證 Row 10 全 12 種特效已註冊於 fx_active_states (總數達 92 種) 並納入主題池"""
        self.assertGreaterEqual(len(self.pp.fx_active_states), 92)
        for key in self.ROW10_KEYS:
            self.assertIn(key, self.pp.fx_active_states, f"Missing {key} in fx_active_states")
            self.assertIn(key, self.pp._all_pool_effects, f"Missing {key} in theme_pools")

    def test_02_all_12_row10_custom_operators_visual_and_perf(self):
        """驗證 Row 10 全 12 種 apply_*_custom 算子之輸出維度、視覺變化量與執行效能 (<85ms @ 720p)"""
        img = self.test_img
        t = 2.4
        calls = [
            ('physarum_slime_network', lambda dna: self.pp.apply_physarum_slime_network_custom(img, t, 0.85, 0.75, 0.7, dna)),
            ('kelvin_helmholtz_billows', lambda dna: self.pp.apply_kelvin_helmholtz_billows_custom(img, t, 0.85, 0.8, 0.7, dna)),
            ('rayleigh_taylor_plumes', lambda dna: self.pp.apply_rayleigh_taylor_plumes_custom(img, t, 0.85, 0.8, 0.75, dna)),
            ('karman_vortex_street', lambda dna: self.pp.apply_karman_vortex_street_custom(img, t, 0.85, 0.8, 0.65, dna)),
            ('particle_lenia_life', lambda dna: self.pp.apply_particle_lenia_life_custom(img, t, 0.85, 0.75, 0.7, dna)),
            ('boids_flocking_murmuration', lambda dna: self.pp.apply_boids_flocking_murmuration_custom(img, t, 0.85, 0.8, 0.75, dna)),
            ('aizawa_attractor_stream', lambda dna: self.pp.apply_aizawa_attractor_stream_custom(img, t, 0.85, 0.8, 0.7, dna)),
            ('leapfrog_vortex_rings', lambda dna: self.pp.apply_leapfrog_vortex_rings_custom(img, t, 0.85, 0.8, 0.75, dna)),
            ('acoustic_cavitation_bubbles', lambda dna: self.pp.apply_acoustic_cavitation_bubbles_custom(img, t, 0.85, 0.8, 0.75, dna)),
            ('ballistic_laser_shrapnel', lambda dna: self.pp.apply_ballistic_laser_shrapnel_custom(img, t, 0.85, 0.85, 0.8, dna)),
            ('marangoni_tears_flow', lambda dna: self.pp.apply_marangoni_tears_flow_custom(img, t, 0.85, 0.75, 0.7, dna)),
            ('chladni_sand_aggregation', lambda dna: self.pp.apply_chladni_sand_aggregation_custom(img, t, 0.85, 0.8, 0.75, dna)),
        ]

        for fx_name, fn in calls:
            for geom_mode in (0, 1, 2):
                dna = FXPolymorphicMutationEngine.generate_invocation_dna(
                    fx_name, t, 0.8, {'sub_bass': 0.8, 'percussive': 0.75, 'roughness': 0.6}, geom_mode, 'techno'
                )
                dna['geometry_mode'] = geom_mode
                t0 = time.perf_counter()
                out = fn(dna)
                elapsed_ms = (time.perf_counter() - t0) * 1000.0

                self.assertEqual(out.shape, img.shape, f"{fx_name} (geom={geom_mode}) shape mismatch")
                self.assertEqual(out.dtype, np.uint8, f"{fx_name} (geom={geom_mode}) dtype mismatch")
                diff = float(np.mean(np.abs(out.astype(np.float32) - img.astype(np.float32))))
                self.assertGreater(diff, 0.5, f"{fx_name} (geom={geom_mode}) produced no visible change (diff={diff:.4f})")
                self.assertLess(elapsed_ms, 85.0, f"{fx_name} (geom={geom_mode}) too slow: {elapsed_ms:.1f}ms")

    def test_03_audio_particle_fluid_engine_12x10x8_matrix(self):
        """驗證 AudioParticleFluidEngine 全部 12 形態族群、10 物理力場、8 發射拓撲與 Hard Techno 專屬模式"""
        self.assertEqual(len(AudioParticleFluidEngine.MORPH_FAMILIES), 12)
        self.assertEqual(len(AudioParticleFluidEngine.PHYSICS_MODES), 10)
        self.assertEqual(len(AudioParticleFluidEngine.EMISSION_PATTERNS), 8)

        small_img = self.test_img[:360, :640].copy()
        audio_feats = {'sub_bass': 0.8, 'mid': 0.65, 'high': 0.75, 'chord_hue': 210.0}

        # 測試 Hard Techno 專屬無黏滯彈道/雷射粒子模式
        ht_engine = AudioParticleFluidEngine(seed_string="ht_test", is_hard_techno=True)
        self.assertIn(ht_engine.dna['morph_family'], ['BallisticShrapnel', 'LaserVectorNode', 'FerroMagneticNeedle', 'CrystallinePrism'])
        out_ht = ht_engine.update_and_render(small_img, 1.0, True, 0.9, audio_feats, intensity=0.8, section_name='Drop')
        self.assertEqual(out_ht.shape, small_img.shape)

        # 遍歷全部 12 種 MORPH_FAMILIES、10 種 PHYSICS_MODES、8 種 EMISSION_PATTERNS
        for idx in range(12):
            eng = AudioParticleFluidEngine(max_particles=60, seed_string=f"morph_{idx}")
            eng.dna['morph_family'] = AudioParticleFluidEngine.MORPH_FAMILIES[idx]
            eng.dna['physics_mode'] = AudioParticleFluidEngine.PHYSICS_MODES[idx % 10]
            eng.dna['emission_pattern'] = AudioParticleFluidEngine.EMISSION_PATTERNS[idx % 8]
            out = eng.update_and_render(small_img, 1.5 + idx * 0.2, True, 0.85, audio_feats, intensity=0.85, section_name='Chorus')
            self.assertEqual(out.shape, small_img.shape)
            self.assertEqual(out.dtype, np.uint8)

    def test_04_fluid_simulator_4_vortex_modes(self):
        """驗證 FluidSimulator 支援 4 種渦流平流模態 (GaussianSwirl, LeapfrogDipole, RadialShockRing, ShearKelvinWave)"""
        sim = FluidSimulator()
        for mode_idx in range(4):
            out = sim.update_and_apply(self.test_img, 1.0 + mode_idx * 0.5, True, 0.85, fluid_scale=1.1, spectral_centroid=0.5, vortex_mode=mode_idx)
            self.assertEqual(out.shape, self.test_img.shape)
            self.assertEqual(out.dtype, np.uint8)

    def test_05_song_procedural_fluid_engine_16_viscosities_and_4_orbits(self):
        """驗證 SongProceduralFluidEngine 支援 16 大波場與 4 大 SIMD 粒子軌道"""
        spfe = SongProceduralFluidEngine(song_key="row10_aether_dna_test")
        self.assertEqual(len(spfe.all_viscosities), 16)
        self.assertEqual(len(spfe.PARTICLE_ORBITS), 4)

        for idx, visc in enumerate(spfe.all_viscosities):
            spfe.section_visc_map['Drop'] = visc
            spfe.gene_particle_orbit = spfe.PARTICLE_ORBITS[idx % 4]
            pil_frame = spfe.render_emergency_frame(
                w=640, h=360, t=2.0 + idx * 0.3, beat_energy=0.8, sub_bass=0.75,
                chord_hex="#22d3ee", audio_feats={'stereo_width': 0.9, 'roughness': 0.5, 'percussive': 0.7, 'hihat_trigger': True},
                section_name='Drop'
            )
            self.assertEqual(pil_frame.size, (640, 360))

    def test_06_full_pipeline_process_with_row10(self):
        """驗證 PostProcessor.process() 完整管線在強制啟動 Row 10 特效下正常輸出"""
        pil_in = Image.fromarray(self.test_img)
        for k in self.pp.fx_active_states:
            self.pp.fx_active_states[k] = 0.0
        self.pp.fx_active_states['physarum_slime_network'] = 0.85
        self.pp.fx_active_states['kelvin_helmholtz_billows'] = 0.80
        self.pp.fx_active_states['leapfrog_vortex_rings'] = 0.75

        fx_flags = {k: True for k in self.pp.fx_active_states}
        audio_feats = {
            'sub_bass': 0.8, 'percussive': 0.75, 'roughness': 0.5, 'ethereal': 0.65,
            'harmonic': 0.7, 'chord_brightness': 0.6, 'chord_hue': 195.0,
            'stereo_width': 0.8, 'centroid': 0.5, 'bpm': 132.0
        }
        out_pil = self.pp.process(
            pil_in, t=3.2, is_beat=False, beat_energy=0.75,
            audio_feats=audio_feats, fx_intensity=0.85, fx_prob=0.5,
            fx_flags=fx_flags, genre='techno', section_name='Drop'
        )
        self.assertIsInstance(out_pil, Image.Image)
        self.assertEqual(out_pil.size, pil_in.size)


if __name__ == '__main__':
    unittest.main()
