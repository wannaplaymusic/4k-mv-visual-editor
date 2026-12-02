# -*- coding: utf-8 -*-
"""
SENTINEL: Expressive Physiological & Morphodynamic Modulator
- 彈道生理阻尼濾波調變器 (Ballistic Asymmetric Attack/Release Dynamic Filter)
- 一歐元自適應濾波器 (One Euro Filter, Casiez et al. CHI 2012): 低速抑抖動、高速緊貼瞬態
- 形態動力學聲學分析器 (MorphodynamicAnalyzer): 依據 FluCoMa 精確公式計算頻譜質心、展度、
  濾波包絡對稱性、頻譜收束感與靜音安全底限 (Safety Floor)
- 雙曲正切軟飽和 (Tanh Soft Saturation)，計算標準著色器參數:
  u_tension, u_chaos, u_sublime, u_dissolution + morphodynamic uniforms
"""

import math
from collections import deque
from typing import Dict, Optional, Sequence
import numpy as np


class OneEuroFilter:
    """
    一歐元自適應低通濾波器 (Casiez et al., CHI 2012)
    依據訊號變化速率動態調整截止頻率：
    - 調低 min_cutoff (f_C_min): 徹底消除持續音期間的微幅抖動 (Jitter)
    - 調高 beta: 大幅縮減強節拍或瞬態觸發時的視覺滯後 (Lag)
    """
    def __init__(
        self,
        min_cutoff: float = 1.0,
        beta: float = 0.05,
        d_cutoff: float = 1.0,
        initial_value: Optional[float] = None,
    ):
        self.min_cutoff = float(min_cutoff)
        self.beta = float(beta)
        self.d_cutoff = float(d_cutoff)
        self._x_prev: Optional[float] = initial_value
        self._dx_prev: float = 0.0
        self._t_prev: Optional[float] = None

    @staticmethod
    def _alpha(cutoff: float, dt: float) -> float:
        tau = 1.0 / (2.0 * math.pi * max(1e-6, cutoff))
        return 1.0 / (1.0 + tau / max(1e-6, dt))

    def reset(self, initial_value: Optional[float] = None) -> None:
        self._x_prev = initial_value
        self._dx_prev = 0.0
        self._t_prev = None

    def filter(self, value: float, dt: Optional[float] = None, timestamp: Optional[float] = None) -> float:
        x = float(value)
        if dt is None:
            if timestamp is not None and self._t_prev is not None:
                dt = max(1e-4, float(timestamp) - self._t_prev)
            else:
                dt = 1.0 / 60.0
        else:
            dt = max(1e-4, float(dt))

        if timestamp is not None:
            self._t_prev = float(timestamp)

        if self._x_prev is None:
            self._x_prev = x
            self._dx_prev = 0.0
            return x

        # 1. 估算並平滑一階導數 (速度)
        dx = (x - self._x_prev) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1.0 - a_d) * self._dx_prev

        # 2. 動態調整截止頻率 f_C = f_C_min + beta * |dx_hat|
        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        a = self._alpha(cutoff, dt)
        x_hat = a * x + (1.0 - a) * self._x_prev

        self._x_prev = x_hat
        self._dx_prev = dx_hat
        return x_hat


class MorphodynamicAnalyzer:
    """
    跨模態形態動力學 (Morphodynamics) 音色描述子分析器
    針對頻譜音樂、Drone 與電聲質地，將頻譜能量結構映射為五項高一致性感知準則：
    - Spectral Centroid & Spread (FluCoMa 精確線性縮放定義)
    - Smoothness (平滑度): 抑制突變毛刺與高頻散射
    - Continuity (連續性): 追蹤包絡線連續流暢程度
    - Symmetry (對稱性): 偵測濾波器「低—高—低」循環開合對稱包絡
    - Convergence (頻譜收束感): 偵測低頻多音簇單向收束至高頻單音之「由粗轉細」拉扯形變
    """
    def __init__(
        self,
        history_len: int = 32,
        safety_floor: float = 0.2,
        min_cutoff: float = 0.8,
        beta: float = 0.08,
    ):
        self.safety_floor = float(safety_floor)
        self.centroid_history: deque = deque(maxlen=max(8, history_len))
        self.spread_history: deque = deque(maxlen=max(8, history_len))
        self.energy_history: deque = deque(maxlen=max(8, history_len))
        self._prev_mag: Optional[np.ndarray] = None

        # 為每個輸出維度配置獨立 One Euro Filter
        self._f_smooth = OneEuroFilter(min_cutoff=min_cutoff, beta=beta)
        self._f_cont = OneEuroFilter(min_cutoff=min_cutoff, beta=beta)
        self._f_sym = OneEuroFilter(min_cutoff=min_cutoff * 0.7, beta=beta * 0.5)
        self._f_conv = OneEuroFilter(min_cutoff=min_cutoff, beta=beta)

    @staticmethod
    def apply_safety_floor(val: float, floor: float = 0.2) -> float:
        """墊高靜音安全底限，防止靜音瞬間幾何體歸零消失"""
        v = max(0.0, min(1.0, float(val)))
        f = max(0.0, min(0.95, float(floor)))
        return f + (1.0 - f) * v

    @staticmethod
    def compute_spectral_moments(magnitudes: Sequence[float], freqs_hz: Sequence[float]) -> Dict[str, float]:
        """
        依據 FluCoMa 原始碼定義計算精確頻譜質心 (Hz) 與頻譜展度 (Hz^2 與標準差 Hz)
        C_spec = sum(A_k * f_k) / sum(A_k)
        S_spec = sum(A_k * (f_k - C_spec)^2) / sum(A_k)
        """
        amp = np.asarray(magnitudes, dtype=np.float64)
        freq = np.asarray(freqs_hz, dtype=np.float64)
        amp = np.maximum(amp, 0.0)
        total_amp = float(np.sum(amp))
        if total_amp <= 1e-12 or amp.size == 0 or amp.size != freq.size:
            return {"centroid_hz": 0.0, "spread_var_hz2": 0.0, "spread_std_hz": 0.0}

        centroid = float(np.sum(amp * freq) / total_amp)
        diff = freq - centroid
        spread_var = float(np.sum(amp * (diff * diff)) / total_amp)
        return {
            "centroid_hz": centroid,
            "spread_var_hz2": spread_var,
            "spread_std_hz": math.sqrt(max(0.0, spread_var)),
        }

    def update(
        self,
        magnitudes: Sequence[float],
        freqs_hz: Sequence[float],
        dt: float = 1.0 / 60.0,
        nyquist_hz: float = 22050.0,
    ) -> Dict[str, float]:
        amp = np.maximum(np.asarray(magnitudes, dtype=np.float64), 0.0)
        moments = self.compute_spectral_moments(amp, freqs_hz)
        centroid_hz = moments["centroid_hz"]
        spread_std_hz = moments["spread_std_hz"]

        # 歸一化質心與展度
        nyq = max(1.0, float(nyquist_hz))
        centroid_norm = min(1.0, centroid_hz / (nyq * 0.5))
        spread_norm = min(1.0, spread_std_hz / (nyq * 0.35))

        # 頻譜通量 (Spectral Flux, 半波整流)
        if self._prev_mag is not None and self._prev_mag.shape == amp.shape:
            norm_a = amp / (np.linalg.norm(amp) + 1e-9)
            norm_p = self._prev_mag / (np.linalg.norm(self._prev_mag) + 1e-9)
            flux = float(np.sum(np.maximum(0.0, norm_a - norm_p)))
        else:
            flux = 0.0
        self._prev_mag = amp.copy()

        rms_energy = float(math.sqrt(float(np.mean(amp * amp)))) if amp.size > 0 else 0.0
        self.centroid_history.append(centroid_norm)
        self.spread_history.append(spread_norm)
        self.energy_history.append(min(1.0, rms_energy))

        # 1. Smoothness: 低通量且低突變 => 高平滑度
        raw_smoothness = max(0.0, min(1.0, 1.0 - math.tanh(flux * 1.4)))

        # 2. Continuity: 能量與質心相鄰差分越小越連續
        if len(self.centroid_history) >= 4:
            c_arr = np.asarray(self.centroid_history, dtype=np.float64)
            jitter = float(np.mean(np.abs(np.diff(c_arr[-6:]))))
            raw_continuity = max(0.0, min(1.0, 1.0 - math.tanh(jitter * 8.0)))
        else:
            raw_continuity = raw_smoothness

        # 3. Symmetry: 檢測滑動視窗內包絡線前後鏡像相關度 (低-高-低 循環開合)
        if len(self.centroid_history) >= 8:
            c_arr = np.asarray(self.centroid_history, dtype=np.float64)
            rev = c_arr[::-1]
            diff_sym = float(np.mean(np.abs(c_arr - rev)))
            raw_symmetry = max(0.0, min(1.0, 1.0 - diff_sym * 3.0))
        else:
            raw_symmetry = 0.5

        # 4. Convergence: 頻譜質心上升且展度收窄 (由粗轉細、單向收束拉扯)
        if len(self.centroid_history) >= 6:
            c_trend = self.centroid_history[-1] - self.centroid_history[0]
            s_trend = self.spread_history[0] - self.spread_history[-1]
            raw_convergence = max(0.0, min(1.0, 0.5 + 0.5 * math.tanh((c_trend + s_trend) * 3.0)))
        else:
            raw_convergence = 0.5

        u_smoothness = self._f_smooth.filter(raw_smoothness, dt=dt)
        u_continuity = self._f_cont.filter(raw_continuity, dt=dt)
        u_symmetry = self._f_sym.filter(raw_symmetry, dt=dt)
        u_convergence = self._f_conv.filter(raw_convergence, dt=dt)

        return {
            "spectral_centroid_hz": round(centroid_hz, 3),
            "spectral_spread_hz": round(spread_std_hz, 3),
            "spectral_flux": round(flux, 5),
            "u_smoothness": round(self.apply_safety_floor(u_smoothness, self.safety_floor), 4),
            "u_continuity": round(self.apply_safety_floor(u_continuity, self.safety_floor), 4),
            "u_symmetry": round(self.apply_safety_floor(u_symmetry, self.safety_floor), 4),
            "u_convergence": round(self.apply_safety_floor(u_convergence, self.safety_floor), 4),
        }


class ExpressiveModulator:
    def __init__(
        self,
        attack_time_sec: float = 0.025,   # 衝擊響應 25ms
        release_time_sec: float = 0.350,  # 有機釋放 350ms
        sample_rate: float = 60.0,        # 預設 60 FPS
        use_one_euro: bool = True,        # 啟用一歐元自適應抗抖動濾波
        safety_floor: float = 0.0,        # 可選靜音安全底限 (預設 0.0 保持向後相容)
    ):
        self.sample_rate = max(1.0, float(sample_rate))
        self.attack_alpha = 1.0 - math.exp(-1.0 / (attack_time_sec * self.sample_rate))
        self.release_alpha = 1.0 - math.exp(-1.0 / (release_time_sec * self.sample_rate))
        self.use_one_euro = bool(use_one_euro)
        self.safety_floor = float(safety_floor)

        # 濾波內部狀態暫存
        self._filtered_bass = 0.0
        self._filtered_energy = 0.0
        self._filtered_tension = 0.0

        # 一歐元濾波器組 (低速抑抖動、高速零滯後)
        self._euro_bass = OneEuroFilter(min_cutoff=1.2, beta=0.12)
        self._euro_energy = OneEuroFilter(min_cutoff=1.0, beta=0.08)
        self._euro_tension = OneEuroFilter(min_cutoff=0.8, beta=0.05)

    def filter_signal(self, current_val: float, prev_filtered: float) -> float:
        """ 非對稱彈道濾波單步推進 """
        if current_val > prev_filtered:
            # 快充 (Attack)
            return prev_filtered + self.attack_alpha * (current_val - prev_filtered)
        else:
            # 慢放 (Release)
            return prev_filtered + self.release_alpha * (current_val - prev_filtered)

    def update_expressive_uniforms(
        self,
        raw_bass: float,
        raw_energy: float,
        section_tension_base: float = 0.5,
        section_progress: float = 0.0,
        is_climax_or_drop: bool = False,
        dt: Optional[float] = None,
    ) -> Dict[str, float]:
        """
        計算單一時間步的電影級心靈參數
        回傳可在著色器/p5.js 中直接消費的 Uniforms 字典 (0.0 ~ 1.0)
        """
        step_dt = float(dt) if dt is not None else (1.0 / self.sample_rate)
        clamped_bass = max(0.0, min(1.0, float(raw_bass)))
        clamped_energy = max(0.0, min(1.0, float(raw_energy)))

        if self.use_one_euro:
            clamped_bass = self._euro_bass.filter(clamped_bass, dt=step_dt)
            clamped_energy = self._euro_energy.filter(clamped_energy, dt=step_dt)

        # 1. 彈道非對稱平滑
        self._filtered_bass = self.filter_signal(clamped_bass, self._filtered_bass)
        self._filtered_energy = self.filter_signal(clamped_energy, self._filtered_energy)

        # 2. 複合張力指數 (結合樂段基礎張力與當前低音動態)
        raw_tension = section_tension_base * 0.6 + self._filtered_bass * 0.4
        if self.use_one_euro:
            raw_tension = self._euro_tension.filter(raw_tension, dt=step_dt)
        self._filtered_tension = self.filter_signal(raw_tension, self._filtered_tension)

        # 3. 雙曲正切軟飽和 (Tanh Soft Saturation)
        u_tension = math.tanh(self._filtered_tension * 1.5)

        # 4. 混亂熵值 (u_chaos: 在高張力與衝擊下被激發，低能量時維持有機微噪)
        chaos_drive = abs(self._filtered_bass - self._filtered_energy) * 1.2
        if is_climax_or_drop:
            chaos_drive += 0.35
        u_chaos = max(0.02, min(1.0, math.tanh(chaos_drive * 1.4)))

        # 5. 崇高昇華感 (u_sublime: 在樂段後段高能量時達到頂峰，控制 Bloom 輝光與邊緣散射)
        sublime_curve = math.sin(section_progress * math.pi) * self._filtered_energy
        u_sublime = max(0.0, min(1.0, math.tanh(sublime_curve * 1.6)))

        # 6. 餘韻消解度 (u_dissolution: 分鏡結束前最後 15% 時間線性增長，用於模組褪色消融)
        if section_progress > 0.85:
            dissolution_t = (section_progress - 0.85) / 0.15
            u_dissolution = max(0.0, min(1.0, dissolution_t ** 1.5))
        else:
            u_dissolution = 0.0

        if self.safety_floor > 0.0:
            u_tension = MorphodynamicAnalyzer.apply_safety_floor(u_tension, self.safety_floor)
            u_sublime = MorphodynamicAnalyzer.apply_safety_floor(u_sublime, self.safety_floor)

        return {
            "u_tension": round(float(u_tension), 4),
            "u_chaos": round(float(u_chaos), 4),
            "u_sublime": round(float(u_sublime), 4),
            "u_dissolution": round(float(u_dissolution), 4),
        }
