import os
import sys
import tempfile
import unittest
import numpy as np
import soundfile as sf
import librosa

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

from audio_analyzer import AudioBeatDetector
from audio_fingerprint_engine import AudioFingerprintEngine, GENRE_REGISTRY


def create_synthetic_track(genre_type: str, duration: float = 12.0, sr: int = 22050) -> str:
    """ 根據風格特性合成特徵鮮明之音訊測試樣本 """
    n_samples = int(duration * sr)
    t = np.linspace(0, duration, n_samples, endpoint=False)
    y = np.zeros(n_samples, dtype=np.float32)

    if genre_type == "ambient":
        # 空靈長音 Pad，無打擊樂，豐富低頻泛音
        for freq in [110.0, 165.0, 220.0, 330.0]:
            y += 0.2 * np.sin(2 * np.pi * freq * t + 0.5 * np.sin(2 * np.pi * 0.2 * t))
        envelope = np.sin(np.pi * t / duration)
        y *= envelope

    elif genre_type == "techno":
        # 132 BPM 四四拍重低音 Kick + 反拍 Hi-Hat (每 0.4545 秒一次衝擊)
        bpm = 132.0
        beat_interval = 60.0 / bpm
        for beat_t in np.arange(0, duration, beat_interval):
            start_idx = int(beat_t * sr)
            kick_len = int(0.18 * sr)
            if start_idx + kick_len < n_samples:
                kt = np.linspace(0, 0.18, kick_len, endpoint=False)
                k_freq = np.linspace(125, 45, kick_len)
                kick = np.sin(2 * np.pi * k_freq * kt) * np.exp(-kt * 18.0)
                y[start_idx:start_idx+kick_len] += kick * 0.85
            # 反拍 Open Hi-Hat (半拍處)
            hat_idx = int((beat_t + beat_interval * 0.5) * sr)
            hat_len = int(0.08 * sr)
            if hat_idx + hat_len < n_samples:
                ht = np.linspace(0, 0.08, hat_len, endpoint=False)
                hat = np.random.randn(hat_len) * np.exp(-ht * 35.0)
                y[hat_idx:hat_idx+hat_len] += hat * 0.25
        y += 0.12 * np.sin(2 * np.pi * 65.0 * t)

    elif genre_type == "dnb":
        # 174 BPM 高速 2-Step 碎拍 + 穿透性 Snare + 密集滾奏 Hi-Hats + 門限 Reese Sub
        bpm = 174.0
        beat_interval = 60.0 / bpm
        step_interval = beat_interval / 2.0  # 八分音符 8.7 Hz 擊發率
        measure_len = beat_interval * 4.0

        # 八分音符高頻金屬 Hi-Hat 鋪底
        for ht_t in np.arange(0, duration, step_interval):
            s_idx = int(ht_t * sr)
            h_len = int(0.035 * sr)
            if s_idx + h_len < n_samples:
                ht = np.linspace(0, 0.035, h_len, endpoint=False)
                hat = np.random.randn(h_len) * np.exp(-ht * 90.0)
                y[s_idx:s_idx+h_len] += hat * 0.30

        # 2-Step DnB 鼓組循環 (Kick on 0, 2.5; Snare on 1, 3)
        for m_start in np.arange(0, duration, measure_len):
            for kt in [m_start, m_start + 2.5 * beat_interval]:
                s_idx = int(kt * sr)
                k_len = int(0.14 * sr)
                if s_idx + k_len < n_samples:
                    tt = np.linspace(0, 0.14, k_len, endpoint=False)
                    pitch = np.linspace(170, 48, k_len)
                    kick = np.sin(2 * np.pi * pitch * tt) * np.exp(-tt * 24.0)
                    y[s_idx:s_idx+k_len] += kick * 0.90

            for st in [m_start + 1.0 * beat_interval, m_start + 3.0 * beat_interval]:
                s_idx = int(st * sr)
                s_len = int(0.11 * sr)
                if s_idx + s_len < n_samples:
                    tt = np.linspace(0, 0.11, s_len, endpoint=False)
                    snare_body = np.sin(2 * np.pi * 220.0 * tt) * np.exp(-tt * 35.0)
                    snare_noise = np.random.randn(s_len) * np.exp(-tt * 28.0)
                    y[s_idx:s_idx+s_len] += (snare_body * 0.45 + snare_noise * 0.75) * 0.85

        # 門限 Reese Sub-Bass (與 Kick 律動呼應，非持續直流單音)
        for bt in np.arange(0, duration, beat_interval):
            s_idx = int(bt * sr)
            b_len = int(beat_interval * 0.85 * sr)
            if s_idx + b_len < n_samples:
                tt = np.linspace(0, beat_interval * 0.85, b_len, endpoint=False)
                sub = (np.sin(2 * np.pi * 55.0 * tt) + 0.3 * np.sin(2 * np.pi * 110.0 * tt)) * np.exp(-tt * 5.0)
                y[s_idx:s_idx+b_len] += sub * 0.45

    elif genre_type == "lo-fi":
        # 78 BPM 溫暖爵士七和弦 + 慵懶慢速 Rimshot + 黑膠底噪
        bpm = 78.0
        beat_interval = 60.0 / bpm
        for chord_freqs in [[130.81, 164.81, 196.00, 246.94], [116.54, 146.83, 174.61, 220.00]]:
            for f in chord_freqs:
                y += 0.08 * np.sin(2 * np.pi * f * t)
        for beat_t in np.arange(0, duration, beat_interval):
            start_idx = int(beat_t * sr)
            hit_len = int(0.15 * sr)
            if start_idx + hit_len < n_samples:
                ht = np.linspace(0, 0.15, hit_len, endpoint=False)
                hit = np.sin(2 * np.pi * 85 * ht) * np.exp(-ht * 12)
                y[start_idx:start_idx+hit_len] += hit * 0.45
        # 稀疏黑膠噪點 (非淹沒頻譜的連續白噪音)
        crackle_indices = np.random.choice(n_samples, size=int(duration * 12), replace=False)
        y[crackle_indices] += np.random.uniform(-0.04, 0.04, size=len(crackle_indices))

    max_val = np.max(np.abs(y)) + 1e-8
    y = (y / max_val) * 0.9

    temp_file = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    sf.write(temp_file.name, y, sr)
    temp_file.close()
    return temp_file.name


def run_tests():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestGenreEnhancement)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if not result.wasSuccessful():
        raise AssertionError("TestGenreEnhancement failed")


class TestGenreEnhancement(unittest.TestCase):
    def test_genre_registry_integrity(self):
        """1. 驗證 18 大風格本體字典完整性"""
        self.assertGreaterEqual(len(GENRE_REGISTRY), 18)
        for key, info in GENRE_REGISTRY.items():
            self.assertIn("display_name", info)
            self.assertIn("prompts", info)
            self.assertIn("sub_genre", info)
            self.assertIn("ballistic", info)
            self.assertIn("attack_ms", info["ballistic"])
            self.assertIn("release_ms", info["ballistic"])
            self.assertIn("oklch", info)
            self.assertIn("l_base", info["oklch"])
            self.assertIn("c_base", info["oklch"])
            self.assertIn("lexicon", info)
            self.assertIn("intro", info["lexicon"])

    def test_fingerprint_classifier_inference(self):
        """2. 驗證指紋分類器推論能力"""
        engine = AudioFingerprintEngine()
        test_vec = np.random.randn(512).astype(np.float32)
        meta = {'percussive': 0.65, 'bass_ratio': 0.45, 'total_energy': 0.8, 'harmonic': 0.3}
        res = engine.classify_genre("non_existent.wav", vector=test_vec, bpm=132.0, acoustic_meta=meta)
        self.assertTrue(-1.0 <= res['valence'] <= 1.0)
        self.assertTrue(0.0 <= res['arousal'] <= 1.0)

    def test_synthetic_multi_genre_pipeline_and_override(self):
        """3-5. 合成多風格音訊端到端管線、手動覆寫快取隔離與向下相容測試"""
        detector = AudioBeatDetector()
        for case in ["ambient", "techno", "dnb", "lo-fi"]:
            wav_path = create_synthetic_track(case, duration=10.0)
            try:
                analysis = detector.analyze(wav_path, genre='Auto (自動偵測)')
                genre_name = analysis.get('genre')
                genre_key = analysis.get('genre_key')
                telemetry = analysis.get('genre_telemetry', {})
                arousal = analysis.get('arousal')
                storyboard = analysis.get('storyboard', [])

                self.assertIsNotNone(genre_name)
                self.assertIn('primary_genre', telemetry)
                self.assertGreater(len(storyboard), 0)
                first_sec = storyboard[0]
                self.assertIn('arousal', first_sec)
                self.assertIn('style_hint', first_sec)

                if case == "ambient":
                    self.assertTrue(all(s['section'] != 'Drop' for s in storyboard))
                    self.assertLess(arousal, 0.50)
                elif case == "techno":
                    self.assertGreater(arousal, 0.45)
                elif case == "dnb":
                    self.assertNotEqual(genre_key, "lo-fi")
            finally:
                if os.path.exists(wav_path):
                    os.remove(wav_path)

        # 驗證導演手動指定風格覆寫與快取隔離
        wav_path = create_synthetic_track("techno", duration=6.0)
        try:
            res_auto = detector.analyze(wav_path, genre="Auto (自動偵測)")
            res_ambient = detector.analyze(wav_path, genre="Ambient")
            res_dub = detector.analyze(wav_path, genre="Dub Techno")

            self.assertEqual(res_ambient['genre_key'], "ambient")
            self.assertTrue(res_ambient['genre_telemetry']['is_manual_override'])
            self.assertEqual(res_dub['genre_key'], "dub_techno")
            self.assertTrue(res_dub['genre_telemetry']['is_manual_override'])
            self.assertTrue(all(s['section'] != 'Drop' for s in res_ambient['storyboard']))
        finally:
            if os.path.exists(wav_path):
                os.remove(wav_path)

        # 驗證向下相容之 detect_genre(bpm, filter_dynamics)
        compat_genre = detector.detect_genre(128.0, {'percussive': [0.5]*10, 'bass_ratio': [0.4]*10})
        self.assertIsInstance(compat_genre, str)


if __name__ == "__main__":
    unittest.main()
