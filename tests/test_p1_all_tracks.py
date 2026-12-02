import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class TestP1AllTracks(unittest.TestCase):
    # ===== P1-C: True OKLCH + Real Pixel Saliency + Vendi Score =====
    def test_01_ambient_color_guard_js_true_oklch(self):
        js_path = ROOT / "ambient_color_guard.js"
        src = js_path.read_text(encoding="utf-8")
        self.assertIn("rgbToOklch", src)
        self.assertIn("oklchToRgb", src)

        node_bin = shutil.which("node")
        if node_bin:
            # 在 Node 中實際載入並驗證 OKLCH 往返精度與高飽和色度夾持
            script = f"""
            const fs = require('fs');
            const code = fs.readFileSync({repr(str(js_path))}, 'utf8');
            const win = {{}};
            const fn = new Function('window', code);
            fn(win);
            const g = win.__AMBIENT_COLOR_GUARD;
            const lch = g.rgbToOklch(255, 0, 0);
            const back = g.oklchToRgb(lch.L, lch.C, lch.h);
            if (Math.abs(back.r - 255) > 2 || back.g > 3 || back.b > 3) {{
                throw new Error('OKLCH roundtrip failed: ' + JSON.stringify(back));
            }}
            const clamped = g.oklchToRgb(lch.L, 0.06, lch.h);
            const lchClamped = g.rgbToOklch(clamped.r, clamped.g, clamped.b);
            if (lchClamped.C > 0.065) {{
                throw new Error('OKLCH chroma clamp failed: ' + lchClamped.C);
            }}
            console.log('OKLCH_JS_OK');
            """
            res = subprocess.run([node_bin, "-e", script], capture_output=True, text=True, timeout=5)
            self.assertEqual(res.returncode, 0, f"Node OKLCH test failed: {res.stderr}")
            self.assertIn("OKLCH_JS_OK", res.stdout)

    def test_02_real_pixel_saliency_and_bbox(self):
        from saliency_eyetrace_bridge import SaliencyEyeTraceBridge

        img = np.full((180, 320, 3), 12, dtype=np.uint8)
        # 在右下角放置高對比主體（中心約 x=0.78, y=0.72）
        img[105:155, 220:280] = [240, 210, 120]
        res = SaliencyEyeTraceBridge.estimate_module_saliency_centroid(
            module_id="test_mod", preview_frame_rgb=img
        )
        self.assertEqual(res["mode"], "pixel_saliency_laplacian")
        self.assertGreater(res["cx"], 0.65)
        self.assertGreater(res["cy"], 0.60)
        self.assertEqual(len(res["saliency_bbox"]), 4)
        self.assertGreater(res["saliency_bbox"][2], res["saliency_bbox"][0])

    def test_03_vendi_diversity_score_detects_homogenization(self):
        from art_director_sentinel import ArtDirectorSentinel

        base = np.full((120, 160, 3), 40, dtype=np.uint8)
        base[30:90, 50:110] = [140, 160, 190]
        d_same = [ArtDirectorSentinel.extract_perceptual_descriptor(base) for _ in range(6)]
        res_same = ArtDirectorSentinel.compute_vendi_diversity_score(d_same)
        self.assertTrue(res_same["is_homogenized"])
        self.assertLess(res_same["vendi_score"], 1.05)

        # 構造 6 張差異明顯的影像
        diverse_descs = []
        rng = np.random.RandomState(42)
        for i in range(6):
            frame = np.zeros((120, 160, 3), dtype=np.uint8)
            frame[:, :, i % 3] = (i * 40 + 30) % 255
            frame[i * 15 : i * 15 + 30, i * 20 : i * 20 + 40] = rng.randint(150, 255, size=(30, 40, 3))
            diverse_descs.append(ArtDirectorSentinel.extract_perceptual_descriptor(frame))
        res_div = ArtDirectorSentinel.compute_vendi_diversity_score(diverse_descs)
        self.assertFalse(res_div["is_homogenized"])
        self.assertGreater(res_div["vendi_score"], 1.15)

    # ===== P1-A: True Blue Noise + Linear FP16 ACES + rgb48le 10-bit Pipe =====
    def test_04_true_blue_noise_spectral_high_pass_and_fp16_rgb48le(self):
        from savap_deterministic_4k_pipe import (
            SAVAPDeterministic4KPipe,
            _generate_blue_noise_tile,
            apply_linear_aces_filmic,
        )

        tile = _generate_blue_noise_tile(128, seed=2026)[:, :, 0]
        # 驗證真藍噪聲高頻能量遠高於低頻中心（區別於白噪聲）
        fft_mag = np.abs(np.fft.fftshift(np.fft.fft2(tile)))
        c = 64
        low_freq_energy = float(np.mean(fft_mag[c - 10 : c + 10, c - 10 : c + 10]))
        high_freq_energy = float(np.mean(fft_mag[:20, :20]))
        self.assertGreater(high_freq_energy, low_freq_energy * 2.0)

        # 驗證 Linear FP16 -> ACES Filmic -> rgb48le (uint16, 6 bytes/pixel)
        pipe = SAVAPDeterministic4KPipe(
            output_path="dummy.mp4", width=64, height=36, fps=30, enable_10bit=True, enable_true_10bit_input=True
        )
        self.assertEqual(pipe.input_pix_fmt, "rgb48le")
        lin_hdr = np.linspace(0.0, 4.0, 36 * 64 * 3, dtype=np.float16).reshape(36, 64, 3)
        mapped = apply_linear_aces_filmic(lin_hdr, exposure=1.0)
        self.assertGreaterEqual(float(mapped.min()), 0.0)
        self.assertLessEqual(float(mapped.max()), 1.0)

        rgb16 = pipe.convert_linear_fp16_to_rgb48le(lin_hdr)
        self.assertEqual(rgb16.dtype, np.dtype("<u2"))
        self.assertEqual(rgb16.nbytes, 64 * 36 * 6)

    # ===== P1-B: EventBus + SQLite StateStore + Headless 4K Worker =====
    def test_05_event_bus_and_sqlite_director_state_store(self):
        from core.event_bus import SAVAPEventBus, DirectorStateStore

        bus = SAVAPEventBus()
        received = []
        bus.subscribe("render.progress", lambda ev: received.append(ev["payload"]["frame_idx"]))
        bus.publish("render.progress", {"frame_idx": 7})
        self.assertEqual(received, [7])

        store = DirectorStateStore(":memory:")
        store.save_shot_plan("run_01", {"shot_id": "s1", "section_name": "Intro", "start_time": 0.0, "duration": 8.0})
        store.save_shot_plan("run_01", {"shot_id": "s2", "section_name": "Drop", "start_time": 8.0, "duration": 16.0})
        plans = store.load_shot_plans("run_01")
        self.assertEqual([p["shot_id"] for p in plans], ["s1", "s2"])
        store.record_qc_frame("run_01", 30, 91.5, 1.42, {"shadow_boost": 0.0})
        store.close()

    def test_06_headless_4k_worker_deterministic_manifest_and_qc_loop(self):
        from core.event_bus import SAVAPEventBus
        from render.headless_4k_worker import DeterministicProjectManifest, Headless4KRenderWorker
        from art_director_sentinel import ArtDirectorSentinel

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_p = Path(tmpdir)
            dummy_audio = tmp_p / "track.wav"
            dummy_audio.write_bytes(b"SAVAP_TEST_AUDIO_BYTES")

            manifest = DeterministicProjectManifest.create(
                project_name="Boreal_P1_Test",
                audio_path=str(dummy_audio),
                prng_seed=998877,
                width=64,
                height=36,
                fps=10,
                duration_sec=0.5,
                enable_true_10bit_input=True,
                shot_plans=[{
                    "shot_id": "s0",
                    "section_name": "Breakdown",
                    "start_time": 0.0,
                    "duration": 1.0,
                    "rupture_token": {"active": True, "allow_dark_hold": True, "reason": "ma_test"},
                }],
            )
            m_path = manifest.save(str(tmp_p / "project_manifest.json"))
            loaded = DeterministicProjectManifest.load(str(m_path))
            self.assertEqual(loaded.audio_sha256, manifest.audio_sha256)
            self.assertEqual(loaded.prng_seed, 998877)

            bus = SAVAPEventBus()
            events = []
            bus.subscribe("render.complete", lambda ev: events.append(ev["payload"]))

            def _render(frame_idx, t_sec, rng, trims):
                return rng.randint(20, 200, size=(36, 64, 3), dtype=np.uint8)

            sink_frames_a, sink_frames_b = [], []
            sentinel = ArtDirectorSentinel(workspace_dir=tmpdir)
            w1 = Headless4KRenderWorker(loaded, event_bus=bus, qc_stride=2)
            summary1 = w1.run(_render, frame_sink=lambda f: (sink_frames_a.append(f.copy()) or True), sentinel=sentinel)

            w2 = Headless4KRenderWorker(loaded, event_bus=bus, qc_stride=2)
            w2.run(_render, frame_sink=lambda f: (sink_frames_b.append(f.copy()) or True))

            self.assertEqual(summary1["frames_completed"], 5)
            self.assertEqual(len(events), 2)
            # 驗證相同 manifest + prng_seed 兩次無頭渲染逐幀像素 100% 一致
            for fa, fb in zip(sink_frames_a, sink_frames_b):
                self.assertTrue(np.array_equal(fa, fb))


if __name__ == "__main__":
    unittest.main()
