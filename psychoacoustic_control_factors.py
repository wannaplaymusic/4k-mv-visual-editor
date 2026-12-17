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
from typing import Any, Deque, Dict, List
import numpy as np


# ==============================================================================
# 1. Harmonic & Spectral Morphology (Tristimulus, Odd/Even, Inharmonicity, Moments)
# ==============================================================================


# ==============================================================================
# 2. Plomp-Levelt Sensory Roughness / Dissonance
# ==============================================================================


# ==============================================================================
# 3. 6D Tonnetz Tonal Centroid, HCDF & HPCP Entropy
# ==============================================================================


# ==============================================================================
# 4. Mid/Side Stereo Geometry & Envelope Micro-Morphology
# ==============================================================================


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


# ==============================================================================
# 6. Bidirectional Latency Polarity Sync Offset Buffer & Director Pivot Dispatcher
# ==============================================================================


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
