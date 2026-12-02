import os
import logging
import math
from typing import Dict, Tuple, Optional, Union

import numpy as np
from scipy import signal
import librosa

logger = logging.getLogger(__name__)

class AudioStemSeparator:
    """
    現代 4-Stem (Drums, Bass, Vocals, Other) 音訊音軌分離器：
    - 支援 ONNXRuntime 加載輕量化神經源分離模型 (如 HTDemucs / MDX-Net ONNX)
    - 內建零依賴高保真物理聲學分軌回退 (Acoustic Decomposition Fallback Pipeline)
    - 輸出各音軌波形與動態包絡，直通 4K 幾何與 Shader 特效
    """
    def __init__(self, onnx_model_path: Optional[str] = None):
        self.onnx_model_path = onnx_model_path
        self.session = None
        self._init_engine()

    def _init_engine(self):
        if self.onnx_model_path and os.path.exists(self.onnx_model_path):
            try:
                import onnxruntime as ort
                opts = ort.SessionOptions()
                opts.intra_op_num_threads = 4
                self.session = ort.InferenceSession(self.onnx_model_path, sess_options=opts)
                logger.info(f"✨ 成功載入神經音軌分離 ONNX 模型: {self.onnx_model_path}")
            except Exception as e:
                logger.warning(f"ONNX 模型載入失敗，將啟用高保真聲學物理回退分離: {e}")
                self.session = None
        else:
            logger.info("ℹ️ 未指定神經 ONNX 模型，使用內建高保真物理聲學分軌引擎 (HPSS + Filterbank)")

    def separate(
        self,
        audio_input: Union[str, np.ndarray],
        sr: int = 44100,
        hop_length: int = 1024,
        y_harm: Optional[np.ndarray] = None,
        y_perc: Optional[np.ndarray] = None
    ) -> Dict[str, dict]:
        """
        將音訊拆解為 Drums, Bass, Vocals, Other 四個獨立音軌。
        返回格式:
        {
            'drums': {'waveform': np.ndarray, 'envelope': np.ndarray},
            'bass':  {'waveform': np.ndarray, 'envelope': np.ndarray},
            'vocals':{'waveform': np.ndarray, 'envelope': np.ndarray},
            'other': {'waveform': np.ndarray, 'envelope': np.ndarray},
            'times': np.ndarray,
            'sr': int
        }
        """
        if isinstance(audio_input, str):
            y, sr = librosa.load(audio_input, sr=sr, mono=True)
        else:
            y = audio_input.astype(np.float32)

        # 優先嘗試神經網絡分離 (若 session 可用)
        if self.session is not None:
            try:
                return self._separate_onnx(y, sr, hop_length)
            except Exception as e:
                logger.warning(f"ONNX 神經分離推論異常，自動平滑回退: {e}")

        # 執行高品質物理聲學分軌 (Acoustic Filterbank + HPSS)
        return self._separate_acoustic_physics(y, sr, hop_length, y_harm=y_harm, y_perc=y_perc)

    def _separate_acoustic_physics(
        self,
        y: np.ndarray,
        sr: int,
        hop_length: int,
        y_harm: Optional[np.ndarray] = None,
        y_perc: Optional[np.ndarray] = None
    ) -> Dict[str, dict]:
        """基於 HPSS 與精確 Hz 臨界頻帶的物理聲學四軌分離演算法"""
        # 1. HPSS 諧波與打擊樂分離 (若外部已計算則直接復用，避免重複 STFT/HPSS)
        if y_harm is None or y_perc is None:
            y_harm, y_perc = librosa.effects.hpss(y, margin=(1.2, 2.0))

        # 2. Drums 軌道: HPSS 打擊分量 + 低頻衝擊
        drums_wave = y_perc

        # 3. Bass 軌道: 諧波分量之 20Hz ~ 250Hz 低通濾波
        nyquist = max(float(sr) * 0.5, 1.0)
        low_bass_cut = min(max(250.0 / nyquist, 0.01), 0.99)
        b_low, a_low = signal.butter(4, low_bass_cut, btype='low')
        bass_wave = signal.filtfilt(b_low, a_low, y_harm)

        # 4. Vocals 軌道: 諧波分量之人聲共振帶 (300Hz ~ 3400Hz 帶通濾波)
        low_cut = min(max(300.0 / nyquist, 0.01), 0.45)
        high_cut = min(max(3400.0 / nyquist, low_cut + 0.05), 0.99)
        b_voc, a_voc = signal.butter(4, [low_cut, high_cut], btype='band')
        vocals_wave = signal.filtfilt(b_voc, a_voc, y_harm)

        # 5. Other 軌道: 殘餘諧波與高頻氛圍 (Pad, Synth, Strings, FX)
        other_wave = y_harm - (bass_wave * 0.8 + vocals_wave * 0.8)

        # 6. 計算各軌動態能量包絡（全曲聯合響度歸一化 Joint Loudness Normalization）
        # 杜絕單軌獨立歸一化將純器樂曲的微弱中頻殘留偽造成 1.0 人聲能量
        def raw_log_rms(w):
            rms = librosa.feature.rms(y=w, frame_length=2048, hop_length=hop_length)[0]
            return np.log1p(rms * 10.0).astype(np.float32)

        raw_drums = raw_log_rms(drums_wave)
        raw_bass = raw_log_rms(bass_wave)
        raw_vocals = raw_log_rms(vocals_wave)
        raw_other = raw_log_rms(other_wave)

        joint_ref = max(
            float(np.max(raw_drums)) if len(raw_drums) > 0 else 0.0,
            float(np.max(raw_bass)) if len(raw_bass) > 0 else 0.0,
            float(np.max(raw_vocals)) if len(raw_vocals) > 0 else 0.0,
            float(np.max(raw_other)) if len(raw_other) > 0 else 0.0,
        )
        if joint_ref <= 1e-5:
            zero_env = np.zeros_like(raw_drums, dtype=np.float32)
            env_drums = env_bass = env_vocals = env_other = zero_env
        else:
            env_drums = np.clip(raw_drums / joint_ref, 0.0, 1.0)
            env_bass = np.clip(raw_bass / joint_ref, 0.0, 1.0)
            env_vocals = np.clip(raw_vocals / joint_ref, 0.0, 1.0)
            env_other = np.clip(raw_other / joint_ref, 0.0, 1.0)

        times = librosa.frames_to_time(np.arange(len(env_drums)), sr=sr, hop_length=hop_length)

        return {
            'drums': {
                'waveform': drums_wave,
                'envelope': env_drums,
                'description': '打擊樂與節奏點 (驅動攝影機震動、粒子爆炸)'
            },
            'bass': {
                'waveform': bass_wave,
                'envelope': env_bass,
                'description': '低音與次低音 (驅動空間流體、幾何縮放)'
            },
            'vocals': {
                'waveform': vocals_wave,
                'envelope': env_vocals,
                'description': '人聲主旋律 (驅動主光暈 Bloom、色彩冷暖呼吸)'
            },
            'other': {
                'waveform': other_wave,
                'envelope': env_other,
                'description': '和弦與背景氛圍 (驅動背景噪聲、微光斑)'
            },
            'times': times,
            'sr': sr
        }

    def _separate_onnx(self, y: np.ndarray, sr: int, hop_length: int) -> Dict[str, dict]:
        """ONNX 神經網絡推論實作 (針對通用 4-stem ONNX 輸出格式)"""
        # 輸入格式標準化為 (1, channels, samples)
        input_tensor = y[np.newaxis, np.newaxis, :].astype(np.float32)
        input_name = self.session.get_inputs()[0].name
        outputs = self.session.run(None, {input_name: input_tensor})
        
        # 假設模型輸出 (1, 4, samples): 0: Drums, 1: Bass, 2: Other, 3: Vocals
        stems_data = outputs[0][0]
        drums_wave = stems_data[0]
        bass_wave = stems_data[1]
        other_wave = stems_data[2]
        vocals_wave = stems_data[3]

        def raw_log_rms(w):
            rms = librosa.feature.rms(y=w, frame_length=2048, hop_length=hop_length)[0]
            return np.log1p(rms * 10.0).astype(np.float32)

        raw_drums = raw_log_rms(drums_wave)
        raw_bass = raw_log_rms(bass_wave)
        raw_vocals = raw_log_rms(vocals_wave)
        raw_other = raw_log_rms(other_wave)
        joint_ref = max(
            float(np.max(raw_drums)) if len(raw_drums) > 0 else 0.0,
            float(np.max(raw_bass)) if len(raw_bass) > 0 else 0.0,
            float(np.max(raw_vocals)) if len(raw_vocals) > 0 else 0.0,
            float(np.max(raw_other)) if len(raw_other) > 0 else 0.0,
            1e-8,
        )
        env_drums = np.clip(raw_drums / joint_ref, 0.0, 1.0)
        env_bass = np.clip(raw_bass / joint_ref, 0.0, 1.0)
        env_vocals = np.clip(raw_vocals / joint_ref, 0.0, 1.0)
        env_other = np.clip(raw_other / joint_ref, 0.0, 1.0)
        times = librosa.frames_to_time(np.arange(len(env_drums)), sr=sr, hop_length=hop_length)

        return {
            'drums': {'waveform': drums_wave, 'envelope': env_drums},
            'bass':  {'waveform': bass_wave, 'envelope': env_bass},
            'vocals':{'waveform': vocals_wave, 'envelope': env_vocals},
            'other': {'waveform': other_wave, 'envelope': env_other},
            'times': times,
            'sr': sr
        }
