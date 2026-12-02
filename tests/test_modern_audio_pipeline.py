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

from audio_analyzer import (
    oklab_to_srgb,
    AdvancedProceduralPalette,
    BallisticFilter,
    HarmonicChordAnalyzer,
    AudioBeatDetector,
    LiveAudioBeatDetector,
    AudioAnalyzer
)
from audio_stem_separator import AudioStemSeparator


def test_oklab_color():
    r, g, b = oklab_to_srgb(0.7, 0.1, 0.1)
    assert 0 <= r <= 255 and 0 <= g <= 255 and 0 <= b <= 255
    palette = AdvancedProceduralPalette("cyber_test_seed")
    hue, sat, hex_c = palette.get_color(0, 'major')
    assert hex_c.startswith("#") and len(hex_c) == 7


def test_ballistic_filter():
    filt = BallisticFilter(attack_ms=10.0, release_ms=200.0, fps=60.0)
    attack_val = filt.process(1.0)
    release_filt = BallisticFilter(attack_ms=10.0, release_ms=200.0, fps=60.0)
    release_filt.state = 1.0
    decay_val = release_filt.process(0.0)
    attack_delta = attack_val - 0.0
    decay_delta = 1.0 - decay_val
    assert attack_delta > decay_delta, "起音響應速度必須快於釋音釋放速度"


def test_chord_analyzer():
    analyzer = HarmonicChordAnalyzer()
    sr = 22050
    duration = 1.0
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    y_c_maj = (np.sin(2 * np.pi * 261.63 * t) +
               np.sin(2 * np.pi * 329.63 * t) +
               np.sin(2 * np.pi * 392.00 * t)).astype(np.float32)
    chords, qualities = analyzer.analyze(y_c_maj, sr=sr, hop_length=1024)
    assert "C" in chords[0] or "C" in chords[1], f"和弦辨識預期含 C，得到: {chords[:3]}"


def test_audio_beat_detector_pipeline():
    sr = 44100
    duration = 12.0
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    y = np.zeros(len(t), dtype=np.float32)
    y[:int(6.0 * sr)] = 0.2 * np.sin(2 * np.pi * 440.0 * t[:int(6.0 * sr)])
    for beat_t in np.arange(6.0, duration, 60.0 / 130.0):
        idx = int(beat_t * sr)
        k_len = int(0.15 * sr)
        if idx + k_len < len(y):
            kt = np.linspace(0, 0.15, k_len, endpoint=False)
            kick = np.sin(2 * np.pi * np.linspace(150, 40, k_len) * kt) * np.exp(-kt * 20.0)
            y[idx:idx+k_len] += kick * 0.9

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        temp_wav = f.name
    try:
        sf.write(temp_wav, y, sr)
        detector = AudioBeatDetector()
        res = detector.analyze(temp_wav, genre='Auto (自動偵測)')
        for key in ['duration', 'bpm', 'beat_timestamps', 'filter_dynamics', 'spectrum', 'storyboard', 'genre']:
            assert key in res, f"缺少頂層鍵: {key}"
        fd = res['filter_dynamics']
        expected_fd_keys = [
            'times', 'sub_bass_ratio', 'bass_ratio', 'mid_ratio', 'high_ratio',
            'bass_energy', 'mid_energy', 'high_energy', 'total_energy',
            'percussive', 'harmonic', 'silence_fade', 'roughness', 'ethereal_index',
            'centroid_norm', 'stereo_width', 'chord_name', 'chord_hue', 'chord_saturation',
            'chord_brightness', 'chord_color_hex', 'palette_style', 'palette_base_hue', 'acoustic_meta'
        ]
        for fd_k in expected_fd_keys:
            assert fd_k in fd, f"filter_dynamics 缺少相容鍵: {fd_k}"
        for sec in res['storyboard']:
            assert sec['section'] in ['Intro', 'Build-up', 'Drop', 'Verse', 'Bridge', 'Outro']
    finally:
        if os.path.exists(temp_wav):
            os.remove(temp_wav)


def test_stem_separator():
    separator = AudioStemSeparator()
    sr = 22050
    duration = 2.0
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    y_test = (0.5 * np.sin(2 * np.pi * 60.0 * t) + 0.3 * np.sin(2 * np.pi * 1000.0 * t)).astype(np.float32)
    stems = separator.separate(y_test, sr=sr)
    for stem_name in ['drums', 'bass', 'vocals', 'other']:
        assert stem_name in stems
        assert 'waveform' in stems[stem_name]
        assert 'envelope' in stems[stem_name]


def test_live_detector():
    live = LiveAudioBeatDetector(sample_rate=44100, block_size=1024)
    status = live.get_filter_status()
    for k in ['sub_bass', 'bass', 'mid', 'high', 'is_silent', 'chord_name', 'chord_hue', 'chord_color_hex']:
        assert k in status, f"即時監聽缺少狀態鍵: {k}"


def test_audio_analyzer_wrapper():
    sr = 22050
    duration = 2.0
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    y = (0.3 * np.sin(2 * np.pi * 440.0 * t)).astype(np.float32)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        tmp_path = f.name
    try:
        sf.write(tmp_path, y, sr)
        deck_analyzer = AudioAnalyzer(tmp_path)
        deck_analyzer.analyze_full()
        assert deck_analyzer.duration > 0
        assert len(deck_analyzer.y) > 0
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


class TestModernAudioPipeline(unittest.TestCase):
    def test_oklab_color(self):
        test_oklab_color()

    def test_ballistic_filter(self):
        test_ballistic_filter()

    def test_chord_analyzer(self):
        test_chord_analyzer()

    def test_audio_beat_detector_pipeline(self):
        test_audio_beat_detector_pipeline()

    def test_stem_separator(self):
        test_stem_separator()

    def test_live_detector(self):
        test_live_detector()

    def test_audio_analyzer_wrapper(self):
        test_audio_analyzer_wrapper()


if __name__ == "__main__":
    unittest.main()
