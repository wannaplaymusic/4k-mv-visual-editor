# -*- coding: utf-8 -*-
"""
Psychoacoustic, Harmonic Topology, Nonlinear RQA & Director Pivot Engine (2025-2026 Frontier)
對齊《2025–2026 即時音訊分解、非常規心理聲學控制因子與導演系統支點研究》：
1. Harmonic & Spectral Morphology:
   - Pollard & Jansson Tristimulus (T1, T2, T3, T1+T2+T3=1)
   - Odd-to-Even Harmonic Energy Ratio & Inharmonicity
   - Spectral Kurtosis, Skewness, Crest, Flatness (dB), StrongPeak
2. Psychoacoustic Sensory Roughness:
   - Plomp-Levelt (1965) / Sethares Dissonance D = sum a * (5*exp(-3.51*S*df) - 5*exp(-5.75*S*df))
   - Neurodynamical stability-switching instability index
3. Tonal Topology & Microtonal Entropy:
   - 6D Tonnetz Tonal Centroid Vector (fifths, minor thirds, major thirds)
   - Harmonic Change Detection Function (HCDF) for drumless/ambient chord pivots
   - HPCP Shannon Entropy & Non-Tempered Energy Ratio
4. Mid/Side Stereo Geometry & Envelope Micro-Morphology:
   - Mid/Side (Y=(L+R)/sqrt(2), X=(R-L)/sqrt(2)), Stereo Width, Phase Coherence
   - LogAttackTime, Temporal Centroid (TCToTotal), StrongDecay, DerivativeSFX
5. Nonlinear Phase Space & Structural Self-Similarity:
   - Takens Time-Delay Embedding & Recurrence Quantification Analysis (RQA Rate & Entropy)
   - Beat-Synchronous Self-Similarity Matrix (SSM) + Foote Checkerboard Novelty (<0.5s for 120s)
6. Bidirectional Latency Polarity Sync Offset Ring Buffer & Director Pivot Dispatcher
"""

import math
from collections import deque
from typing import Any, Deque, Dict, List, Optional, Sequence, Tuple
import numpy as np


# ==============================================================================
# 1. Harmonic & Spectral Morphology (Tristimulus, Odd/Even, Inharmonicity, Moments)
# ==============================================================================

def compute_harmonic_morphology(
    freqs_hz: Sequence[float],
    magnitudes: Sequence[float],
    f0_hz: float,
    max_harmonics: int = 16,
    tolerance_ratio: float = 0.045,
) -> Dict[str, float]:
    """
    計算泛音結構控制因子：
    - Tristimulus (T1: 基頻 n=1, T2: 中階泛音 n=2..4, T3: 高階泛音 n>=5, 總和為 1)
    - Odd-to-Even Harmonic Energy Ratio
    - Inharmonicity (偏離理想整數倍基頻之能量加權偏差)
    """
    f = np.asarray(freqs_hz, dtype=np.float64)
    m = np.maximum(np.asarray(magnitudes, dtype=np.float64), 0.0)
    if f0_hz <= 20.0 or f.size == 0 or f.size != m.size:
        return {
            "tristimulus_1": 1.0,
            "tristimulus_2": 0.0,
            "tristimulus_3": 0.0,
            "odd_to_even_ratio": 1.0,
            "inharmonicity": 0.0,
        }

    harmonic_energies = np.zeros(max_harmonics, dtype=np.float64)
    inharmonic_num = 0.0
    total_e = 0.0

    for n in range(1, max_harmonics + 1):
        ideal_f = n * f0_hz
        tol = max(12.0, ideal_f * tolerance_ratio)
        mask = np.abs(f - ideal_f) <= tol
        if not np.any(mask):
            continue
        sub_indices = np.where(mask)[0]
        local_peak = int(np.argmax(m[sub_indices]))
        g_idx = int(sub_indices[local_peak])
        peak_amp = float(m[g_idx])
        peak_freq = float(f[g_idx])
        # 三點拋物線次像素頻率插值，消除離散 FFT bin 量化偏差
        if 0 < g_idx < (m.size - 1):
            y0, y1, y2 = float(m[g_idx - 1]), float(m[g_idx]), float(m[g_idx + 1])
            denom = y0 - 2.0 * y1 + y2
            if abs(denom) > 1e-12:
                delta = max(-0.5, min(0.5, 0.5 * (y0 - y2) / denom))
                bin_hz = float(f[g_idx + 1] - f[g_idx - 1]) * 0.5
                peak_freq = float(f[g_idx]) + delta * bin_hz
        e = peak_amp * peak_amp
        harmonic_energies[n - 1] = e
        total_e += e
        # 非諧波偏差：|f_n - n * f0| / (n * f0)
        inharmonic_num += e * (abs(peak_freq - ideal_f) / max(1e-6, ideal_f))

    if total_e <= 1e-12:
        return {
            "tristimulus_1": 1.0,
            "tristimulus_2": 0.0,
            "tristimulus_3": 0.0,
            "odd_to_even_ratio": 1.0,
            "inharmonicity": 0.0,
        }

    t1 = float(harmonic_energies[0] / total_e)
    t2 = float(np.sum(harmonic_energies[1:4]) / total_e)
    t3 = float(np.sum(harmonic_energies[4:]) / total_e)

    # 奇數次泛音 (n=3,5,7...) 與偶數次泛音 (n=2,4,6...) 能量比
    odd_e = float(np.sum(harmonic_energies[2::2]))
    even_e = float(np.sum(harmonic_energies[1::2]))
    odd_to_even = float(odd_e / (even_e + 1e-9)) if (odd_e + even_e) > 1e-12 else 1.0
    inharmonicity = float(min(1.0, (2.0 * inharmonic_num / total_e) / max(1e-6, tolerance_ratio)))

    return {
        "tristimulus_1": round(t1, 5),
        "tristimulus_2": round(t2, 5),
        "tristimulus_3": round(t3, 5),
        "odd_to_even_ratio": round(min(10.0, odd_to_even), 5),
        "inharmonicity": round(inharmonicity, 5),
    }


def compute_spectral_shape_descriptors(
    freqs_hz: Sequence[float],
    magnitudes: Sequence[float],
) -> Dict[str, float]:
    """
    高階光譜形狀描述符 (Essentia 風格)：
    Spectral Kurtosis, Skewness, Crest, Flatness (dB), StrongPeak
    """
    f = np.asarray(freqs_hz, dtype=np.float64)
    m = np.maximum(np.asarray(magnitudes, dtype=np.float64), 0.0)
    total = float(np.sum(m))
    if total <= 1e-12 or m.size < 4:
        return {
            "spectral_skewness": 0.0,
            "spectral_kurtosis": 0.0,
            "spectral_crest": 1.0,
            "spectral_flatness_db": -60.0,
            "strong_peak": 0.0,
        }

    p = m / total
    mu = float(np.sum(p * f))
    diff = f - mu
    var = float(np.sum(p * diff * diff))
    std = math.sqrt(max(var, 1e-12))
    skewness = float(np.sum(p * (diff ** 3)) / (std ** 3))
    kurtosis = float(np.sum(p * (diff ** 4)) / (std ** 4))

    mean_m = float(np.mean(m))
    max_m = float(np.max(m))
    crest = float(max_m / (mean_m + 1e-12))

    # Spectral Flatness (geometric mean / arithmetic mean in dB)
    power = np.maximum(m * m, 1e-12)
    geo_mean = float(np.exp(np.mean(np.log(power))))
    arith_mean = float(np.mean(power))
    flatness = max(1e-12, geo_mean / (arith_mean + 1e-12))
    flatness_db = 10.0 * math.log10(flatness)

    # StrongPeak: 最大峰高度除以半高寬 (近似共振濾波峰銳利度)
    peak_idx = int(np.argmax(m))
    half_val = max_m * 0.5
    left = peak_idx
    while left > 0 and m[left] > half_val:
        left -= 1
    right = peak_idx
    while right < m.size - 1 and m[right] > half_val:
        right += 1
    bw_bins = max(1, right - left)
    strong_peak = float(max_m / (bw_bins * (mean_m + 1e-9)))

    return {
        "spectral_skewness": round(skewness, 5),
        "spectral_kurtosis": round(kurtosis, 5),
        "spectral_crest": round(crest, 5),
        "spectral_flatness_db": round(flatness_db, 4),
        "strong_peak": round(strong_peak, 5),
    }


# ==============================================================================
# 2. Plomp-Levelt Sensory Roughness / Dissonance
# ==============================================================================

def compute_plomp_levelt_roughness(
    freqs_hz: Sequence[float],
    magnitudes: Sequence[float],
    top_k_peaks: int = 24,
) -> Dict[str, float]:
    """
    Plomp-Levelt (1965) / Sethares 感官粗糙度與不協和度公式：
    D = sum_{i<j} min(a_i, a_j) * (5 * exp(-3.51 * S * df) - 5 * exp(-5.75 * S * df))
    其中 S = 0.24 / (0.021 * f_min + 19.0) 對應人耳臨界頻寬縮放因子。
    """
    f = np.asarray(freqs_hz, dtype=np.float64)
    m = np.maximum(np.asarray(magnitudes, dtype=np.float64), 0.0)
    if f.size < 3:
        return {"roughness": 0.0, "roughness_norm": 0.0}

    # 偵測局部頻譜峰並取能量前 top_k_peaks
    is_peak = (m[1:-1] > m[:-2]) & (m[1:-1] >= m[2:]) & (m[1:-1] > 1e-6)
    peak_indices = np.where(is_peak)[0] + 1
    if peak_indices.size < 2:
        return {"roughness": 0.0, "roughness_norm": 0.0}

    if peak_indices.size > top_k_peaks:
        order = np.argsort(m[peak_indices])[-top_k_peaks:]
        peak_indices = peak_indices[order]

    pf = f[peak_indices]
    pm = m[peak_indices]
    # 歸一化峰振幅
    norm_factor = float(np.sum(pm * pm)) + 1e-12
    pm_norm = pm / math.sqrt(norm_factor)

    # 向量化計算所有 (i < j) 峰對
    idx_i, idx_j = np.triu_indices(pf.size, k=1)
    f_min = np.minimum(pf[idx_i], pf[idx_j])
    df = np.abs(pf[idx_i] - pf[idx_j])
    a_pair = np.minimum(pm_norm[idx_i], pm_norm[idx_j])
    S = 0.24 / (0.021 * f_min + 19.0)
    s_df = S * df
    d_pairs = a_pair * (5.0 * np.exp(-3.51 * s_df) - 5.0 * np.exp(-5.75 * s_df))
    d_total = float(np.sum(np.maximum(d_pairs, 0.0)))

    return {
        "roughness": round(d_total, 5),
        "roughness_norm": round(float(math.tanh(d_total * 0.65)), 5),
    }


# ==============================================================================
# 3. 6D Tonnetz Tonal Centroid, HCDF & HPCP Entropy
# ==============================================================================

class TonnetzHCDFTracker:
    """
    6D 調性網格 (Tonnetz) 質心投影與和聲變化偵測函數 (HCDF, Harte et al.)
    - 將 12 半音 HPCP/Chroma 投影至五度圈 (r1=1.0)、小三度圈 (r2=1.0)、大三度圈 (r3=0.5)
    - HCDF 計算相鄰音框 6D 向量歐氏距離，在無鼓點、零振幅變化下仍能精準偵測和弦轉位
    """
    def __init__(self):
        k = np.arange(12, dtype=np.float64)
        # 6 x 12 投影矩陣 Phi
        self.phi = np.vstack([
            1.0 * np.sin(k * (7.0 * math.pi / 6.0)),
            1.0 * np.cos(k * (7.0 * math.pi / 6.0)),
            1.0 * np.sin(k * (3.0 * math.pi / 2.0)),
            1.0 * np.cos(k * (3.0 * math.pi / 2.0)),
            0.5 * np.sin(k * (2.0 * math.pi / 3.0)),
            0.5 * np.cos(k * (2.0 * math.pi / 3.0)),
        ])
        self._prev_zeta: Optional[np.ndarray] = None

    def update(self, chroma_12: Sequence[float]) -> Dict[str, Any]:
        c = np.maximum(np.asarray(chroma_12, dtype=np.float64).ravel()[:12], 0.0)
        if c.size < 12:
            c = np.pad(c, (0, 12 - c.size))
        l1 = float(np.sum(c))
        if l1 <= 1e-12:
            zeta = np.zeros(6, dtype=np.float64)
            hpcp_entropy = 0.0
        else:
            p = c / l1
            zeta = self.phi @ p
            # 歸一化香農熵 [0, 1]
            nz = p[p > 1e-12]
            hpcp_entropy = float(-np.sum(nz * np.log2(nz)) / math.log2(12.0))

        if self._prev_zeta is None:
            hcdf = 0.0
        else:
            hcdf = float(np.linalg.norm(zeta - self._prev_zeta))
        self._prev_zeta = zeta.copy()

        return {
            "tonnetz_6d": [round(float(v), 5) for v in zeta],
            "hcdf": round(hcdf, 5),
            "hpcp_entropy": round(hpcp_entropy, 5),
        }


# ==============================================================================
# 4. Mid/Side Stereo Geometry & Envelope Micro-Morphology
# ==============================================================================

def compute_mid_side_geometry(left: Sequence[float], right: Sequence[float]) -> Dict[str, float]:
    """
    Mid/Side 立體聲場拆解：
    Y (Mid) = (L + R) / sqrt(2), X (Side) = (R - L) / sqrt(2)
    回傳 Mid/Side RMS、立體聲寬度與相位相干性 (-1 ~ +1)
    """
    L = np.asarray(left, dtype=np.float64)
    R = np.asarray(right, dtype=np.float64)
    if L.size == 0 or L.size != R.size:
        return {"mid_rms": 0.0, "side_rms": 0.0, "stereo_width": 0.0, "phase_coherence": 1.0}

    inv_sqrt2 = 1.0 / math.sqrt(2.0)
    Y = (L + R) * inv_sqrt2
    X = (R - L) * inv_sqrt2
    mid_rms = float(math.sqrt(float(np.mean(Y * Y))))
    side_rms = float(math.sqrt(float(np.mean(X * X))))
    width = float(side_rms / (mid_rms + side_rms + 1e-9))

    denom = math.sqrt(float(np.sum(L * L) * np.sum(R * R))) + 1e-12
    coherence = float(np.sum(L * R) / denom)
    return {
        "mid_rms": round(mid_rms, 5),
        "side_rms": round(side_rms, 5),
        "stereo_width": round(max(0.0, min(1.0, width)), 5),
        "phase_coherence": round(max(-1.0, min(1.0, coherence)), 5),
    }


def compute_envelope_morphology(envelope: Sequence[float], sample_rate_hz: float = 60.0) -> Dict[str, float]:
    """
    包絡微形態描述符 (Essentia 風格)：
    - log_attack_time: log10(起音秒數)，分辨急促打擊 vs 緩慢膨脹
    - temporal_centroid: 包絡時間重心比例 [0, 1]
    - strong_decay: 能量相對於時間重心的衰減陡峭度
    - derivative_sfx: 峰值後平均斜率 / 峰值前最大斜率
    """
    env = np.maximum(np.asarray(envelope, dtype=np.float64), 0.0)
    n = env.size
    if n < 3 or float(np.max(env)) <= 1e-9:
        return {
            "log_attack_time": -1.0,
            "temporal_centroid": 0.5,
            "strong_decay": 0.0,
            "derivative_sfx": 0.0,
        }

    dt = 1.0 / max(1.0, float(sample_rate_hz))
    peak_idx = int(np.argmax(env))
    peak_val = float(env[peak_idx])

    # 起音起始點 (20% 峰值) 到峰值時間
    start_candidates = np.where(env[: peak_idx + 1] >= 0.2 * peak_val)[0]
    start_idx = int(start_candidates[0]) if start_candidates.size > 0 else 0
    attack_sec = max(dt, (peak_idx - start_idx) * dt)
    log_attack_time = math.log10(attack_sec)

    t_norm = np.linspace(0.0, 1.0, n)
    tc = float(np.sum(env * t_norm) / (np.sum(env) + 1e-12))
    strong_decay = float(math.sqrt(float(np.sum(env * env)) / max(1e-4, tc * n)))

    diffs = np.diff(env)
    before_max = float(np.max(diffs[:peak_idx])) if peak_idx > 0 else 1e-6
    after_avg = float(np.mean(np.abs(diffs[peak_idx:]))) if peak_idx < n - 1 else 0.0
    der_sfx = after_avg / max(1e-6, abs(before_max))

    return {
        "log_attack_time": round(log_attack_time, 5),
        "temporal_centroid": round(tc, 5),
        "strong_decay": round(strong_decay, 5),
        "derivative_sfx": round(min(10.0, der_sfx), 5),
    }


# ==============================================================================
# 5. Takens Phase Space Embedding, RQA & Beat-Synchronous Foote SSM
# ==============================================================================

class TakensRQAAnalyzer:
    """
    Takens 時間延遲相空間重構與遞迴量化分析 (RQA)
    偵測音樂處於「高重複 Loop 迴圈」或「混沌新奇演進」，驅動視覺 Feedback 遺忘率與變異率。
    """
    def __init__(self, window_len: int = 64, embed_dim: int = 3, delay_tau: int = 2, eps: float = 0.18):
        self.window_len = int(window_len)
        self.embed_dim = int(embed_dim)
        self.delay_tau = int(delay_tau)
        self.eps = float(eps)
        self.buffer: Deque[float] = deque(maxlen=self.window_len)

    def update(self, value: float) -> Dict[str, float]:
        self.buffer.append(float(value))
        min_needed = (self.embed_dim - 1) * self.delay_tau + 8
        if len(self.buffer) < min_needed:
            return {"recurrence_rate": 0.5, "rqa_entropy": 0.5, "loop_stability": 0.5}

        x = np.asarray(self.buffer, dtype=np.float64)
        std = float(np.std(x))
        if std > 1e-6:
            x = (x - float(np.mean(x))) / std

        m_pts = x.size - (self.embed_dim - 1) * self.delay_tau
        embedded = np.column_stack([
            x[i * self.delay_tau : i * self.delay_tau + m_pts]
            for i in range(self.embed_dim)
        ])  # (M, embed_dim)

        diff = embedded[:, None, :] - embedded[None, :, :]
        dist = np.sqrt(np.sum(diff * diff, axis=-1))
        rec_mat = (dist <= self.eps).astype(np.float64)
        np.fill_diagonal(rec_mat, 0.0)

        denom = max(1, m_pts * (m_pts - 1))
        rr = float(np.sum(rec_mat) / denom)

        # 沿對角線統計連續遞迴線段長度分佈以計算 RQA 香農熵
        lengths: List[int] = []
        for offset in range(1, m_pts):
            diag = np.diagonal(rec_mat, offset=offset)
            run = 0
            for v in diag:
                if v > 0.5:
                    run += 1
                elif run >= 2:
                    lengths.append(run)
                    run = 0
                else:
                    run = 0
            if run >= 2:
                lengths.append(run)

        if lengths:
            _, counts = np.unique(lengths, return_counts=True)
            probs = counts / float(np.sum(counts))
            ent = float(-np.sum(probs * np.log2(probs)) / max(1.0, math.log2(len(counts) + 1)))
        else:
            ent = 0.0

        loop_stability = max(0.0, min(1.0, rr * 2.5 * (1.0 - 0.5 * ent)))
        return {
            "recurrence_rate": round(rr, 5),
            "rqa_entropy": round(ent, 5),
            "loop_stability": round(loop_stability, 5),
        }


def compute_beat_sync_foote_novelty(
    beat_features: np.ndarray,
    kernel_half_size: int = 8,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    節拍同步自相似矩陣 (SSM) + Foote (2000) 棋盤核新奇度曲線
    beat_features: (N_beats, D) 特徵矩陣，對 120 秒音訊 (約 224 拍) 運算耗時遠低於 0.5 秒。
    """
    feat = np.asarray(beat_features, dtype=np.float64)
    if feat.ndim == 1:
        feat = feat[:, None]
    n = feat.shape[0]
    if n == 0:
        return np.zeros((0, 0), dtype=np.float64), np.zeros(0, dtype=np.float64)

    norms = np.linalg.norm(feat, axis=1, keepdims=True) + 1e-9
    normed = feat / norms
    ssm = normed @ normed.T

    L = min(int(kernel_half_size), max(1, n // 4))
    k_size = 2 * L
    checker = np.ones((k_size, k_size), dtype=np.float64)
    checker[:L, L:] = -1.0
    checker[L:, :L] = -1.0
    # 高斯加權棋盤核
    grid = np.linspace(-1.0, 1.0, k_size)
    gx, gy = np.meshgrid(grid, grid)
    gauss = np.exp(-2.0 * (gx * gx + gy * gy))
    kernel = checker * gauss

    novelty = np.zeros(n, dtype=np.float64)
    for i in range(L, n - L):
        patch = ssm[i - L : i + L, i - L : i + L]
        novelty[i] = max(0.0, float(np.sum(patch * kernel)))

    max_nov = float(np.max(novelty))
    if max_nov > 1e-9:
        novelty /= max_nov
    return ssm, novelty


# ==============================================================================
# 6. Bidirectional Latency Polarity Sync Offset Buffer & Director Pivot Dispatcher
# ==============================================================================

class LatencySyncOffsetBuffer:
    """
    雙向毫秒級延遲極性補償環形緩衝 (Latency Polarity Sync Offset)
    - 當無線/藍牙監聽導致「畫面搶跑在聲音前面 (Inverted Latency Polarity)」時，
      設定正毫秒 sync_offset_ms > 0，讓視覺控制匯流排延遲指定毫秒輸出以精準咬合聽覺瞬間。
    - 當 sync_offset_ms <= 0 時直通輸出（此時應縮小 FFT 視窗或使用 One Euro Filter 降低落後）。
    """
    def __init__(self, sync_offset_ms: float = 0.0, max_history: int = 256):
        self.sync_offset_ms = float(sync_offset_ms)
        self._queue: Deque[Tuple[float, Dict[str, Any]]] = deque(maxlen=max(16, int(max_history)))

    def push_and_read(self, timestamp_ms: float, payload: Dict[str, Any]) -> Dict[str, Any]:
        ts = float(timestamp_ms)
        self._queue.append((ts, payload))
        if self.sync_offset_ms <= 0.0:
            return payload

        target_ts = ts - self.sync_offset_ms
        # 尋找最接近且 <= target_ts 的歷史遙測幀
        selected = self._queue[0][1]
        for q_ts, q_payload in self._queue:
            if q_ts <= target_ts:
                selected = q_payload
            else:
                break
        return selected


class DirectorPivotDispatcher:
    """
    雙尺度導演系統支點分派器 (對標 UE5 StateTree 中斷驅動轉場)
    將高階心理聲學與結構因子轉化為宏觀狀態轉場事件，避免畫面陷入同質化抽搐。
    """
    def __init__(
        self,
        hcdf_threshold: float = 0.32,
        roughness_threshold: float = 0.62,
        inharmonicity_threshold: float = 0.45,
        cooldown_sec: float = 1.5,
    ):
        self.hcdf_threshold = float(hcdf_threshold)
        self.roughness_threshold = float(roughness_threshold)
        self.inharmonicity_threshold = float(inharmonicity_threshold)
        self.cooldown_sec = float(cooldown_sec)
        self.current_state: str = "CALM_FLOW"
        self._last_transition_t: float = -999.0

    def evaluate(self, t_sec: float, telemetry: Dict[str, float]) -> Dict[str, Any]:
        hcdf = float(telemetry.get("hcdf", 0.0))
        roughness = float(telemetry.get("roughness_norm", 0.0))
        inharm = float(telemetry.get("inharmonicity", 0.0))
        stereo_width = float(telemetry.get("stereo_width", 0.0))
        novelty = float(telemetry.get("foote_novelty", 0.0))

        events: List[str] = []
        next_state = self.current_state

        if (t_sec - self._last_transition_t) >= self.cooldown_sec:
            if novelty >= 0.72:
                events.append("NOVELTY_BOUNDARY_RESET")
                next_state = "STRUCTURAL_DROP"
            elif roughness >= self.roughness_threshold:
                events.append("ROUGHNESS_INSTABILITY")
                next_state = "TURBULENT_SPIKE"
            elif inharm >= self.inharmonicity_threshold:
                events.append("INHARMONIC_FRACTURE")
                next_state = "CRYSTALLINE_SHATTER"
            elif hcdf >= self.hcdf_threshold:
                events.append("HCDF_CHORD_PIVOT")
                next_state = "HARMONIC_DRIFT"
            elif stereo_width >= 0.65:
                events.append("WIDE_STEREO_DOME")
                next_state = "WIDE_IMMERSION"
            elif roughness < 0.25 and novelty < 0.25:
                next_state = "CALM_FLOW"

            if next_state != self.current_state:
                self.current_state = next_state
                self._last_transition_t = float(t_sec)

        return {
            "director_state": self.current_state,
            "pivot_events": events,
            "recommended_feedback_decay": round(0.08 + 0.22 * float(telemetry.get("rqa_entropy", 0.3)), 4),
        }
