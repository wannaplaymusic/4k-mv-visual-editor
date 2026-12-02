---
name: audio-feature-extraction
description: 提取多頻段音訊特徵（如 Bass、Mid、High 能量）、BPM、節奏點（Beats）以及使用 CQT/Chroma 與 Oklab 進行和弦辨識與色彩映射、Ballistic 非對稱動態濾波與 SSM 結構分鏡切分
---

# Audio Feature Extraction Skill (Modern Audio-Visual Pipeline)

本 Skill 專門用於音訊特徵分析與前沿音畫互動（Audio-Reactive Visuals）開發，整理自本專案的 `audio_analyzer.py` 與 `audio_stem_separator.py`。

## 1. 物理聲學精確頻帶分割 (Decoupled Dynamic Hz Masking)

徹底解耦取樣率 `sr` 與 FFT 尺寸 `n_fft`，根據精確赫茲（Hz）計算頻率遮罩，劃分人耳敏感的臨界頻帶：

```python
import librosa
import numpy as np

def get_freq_mask(n_fft: int, sr: int, low_hz: float, high_hz: float) -> np.ndarray:
    freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    return (freqs >= low_hz) & (freqs < high_hz)

# 精確 Hz 物理頻帶劃分
sub_mask = get_freq_mask(n_fft=2048, sr=44100, low_hz=20.0, high_hz=60.0)
bass_mask = get_freq_mask(n_fft=2048, sr=44100, low_hz=60.0, high_hz=250.0)
mid_mask = get_freq_mask(n_fft=2048, sr=44100, low_hz=250.0, high_hz=3000.0)
high_mask = get_freq_mask(n_fft=2048, sr=44100, low_hz=3000.0, high_hz=16000.0)
```

## 2. 知覺均勻色彩引擎 (Oklab Color Space)

為了解決傳統 HSL 空間在色相切換時造成人眼感知亮度劇烈跳動（Luminance Strobing），音畫生成管線推薦使用 **Oklab** 感知均勻色彩空間：

```python
def oklab_to_srgb(L: float, a: float, b: float) -> tuple[int, int, int]:
    """將感知均勻的 Oklab 空間轉換至標準 sRGB (防止視覺閃爍與感知亮度跳躍)"""
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b

    l = l_ ** 3; m = m_ ** 3; s = s_ ** 3
    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b_out = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s

    def gamma_correct(c: float) -> int:
        c = max(0.0, min(1.0, c))
        c = 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055
        return int(round(c * 255.0))

    return gamma_correct(r), gamma_correct(g), gamma_correct(b_out)
```

## 3. 常數 Q 變換 (CQT) 諧波和弦識別與時序平滑

使用 HPSS 諧波分量結合常數 Q 變換（Logarithmic Pitch Resolution）以及滑動中值平滑（Median Filter），徹底消除和弦微跳動與打擊樂噪聲污染：

```python
import librosa
from scipy.ndimage import median_filter

# 1. 諧波分離
y_harm, y_perc = librosa.effects.hpss(y, margin=(1.2, 2.0))

# 2. CQT Chroma 提取
chroma = librosa.feature.chroma_cqt(y=y_harm, sr=sr, hop_length=hop_length, n_chroma=12)

# 3. 時間軸滑動中值濾波
chroma_smooth = median_filter(chroma, size=(1, 5))
```

## 4. 彈簧式非對稱動態濾波器 (BallisticFilter)

視覺互動需要「起音極速（Attack）、釋音平滑（Release）」，模擬真實物理世界的彈簧阻尼慣性：

```python
import math

class BallisticFilter:
    """音畫互動非對稱動態濾波器 (瞬態疾速爆發，平滑釋放)"""
    def __init__(self, attack_ms: float = 10.0, release_ms: float = 180.0, fps: float = 60.0):
        dt = 1.0 / max(fps, 1.0)
        self.alpha_attack = math.exp(-dt / (attack_ms * 1e-3))
        self.alpha_release = math.exp(-dt / (release_ms * 1e-3))
        self.state = 0.0

    def process(self, target: float) -> float:
        if target > self.state:
            self.state = target + self.alpha_attack * (self.state - target)
        else:
            self.state = target + self.alpha_release * (self.state - target)
        return self.state
```

## 5. 自我相似矩陣 (SSM) 結構分鏡分割

取代傳統寫死能量閥值（$t_e > 0.58$），透過 MFCC 降採樣計算 Cosine 距離 SSM，並以 Foote 棋盤核捲積計算 Novelty 曲線尋找段落轉折點（Intro, Drop, Breakdown, Outro）：

```python
# 下採樣 MFCC 特徵計算 SSM
hop = max(1, S_mag.shape[1] // 200)
mfcc = librosa.feature.mfcc(S=librosa.power_to_db(S_mag[:, ::hop]), n_mfcc=13)
mfcc_norm = librosa.util.normalize(mfcc, axis=1)
ssm = np.dot(mfcc_norm.T, mfcc_norm)

# Foote Novelty Curve 峰值提取
kernel_size = 10
novelty = np.zeros(ssm.shape[0])
for i in range(kernel_size, ssm.shape[0] - kernel_size):
    novelty[i] = np.sum(ssm[i-kernel_size:i, i:i+kernel_size]) - np.sum(ssm[i-kernel_size:i, i-kernel_size:i])
```

## 6. 一歐元自適應濾波器 (One Euro Filter) 與靜音安全底限

傳統固定截止頻率低通濾波器面臨「抑抖動則滯後、抗滯後則閃爍」的兩難。本專案已在 `expressive_modulator.py`（Python）與 `visual_studio_web/audio_bridge.js`（JS）實作 **One Euro Filter (Casiez et al., CHI 2012)**：
- 調低 $f_{C_{\min}}$（如 `0.8–1.2 Hz`）：消除持續音（Drone）期間的微幅閃爍。
- 調高 $\beta$（如 `0.05–0.14`）：大幅縮減強節拍或瞬態觸發時的視覺延遲。
- **靜音安全底限 (Safety Floor)**：所有驅動幾何縮放或可見度的連續音訊通道應墊高最小值（建議 `0.2–0.3`，可透過 `MorphodynamicAnalyzer.apply_safety_floor()` 或 `window.getSafeAudioFloor()`），防止靜音瞬間畫面歸零消失。

## 7. 形態動力學 (Morphodynamics) 與 FluCoMa 頻譜描述子

針對頻譜音樂、Drone 與電聲質地，優先映射五項跨模態高一致性感知準則（**平滑度 Smoothness、連續性 Continuity、對稱性 Symmetry、數量感 Numericity、頻譜收束感 Convergence**），而非僅將振幅映射為縮放倍率：
- **FluCoMa 精確頻譜質心與展度**：`MorphodynamicAnalyzer.compute_spectral_moments(magnitudes, freqs_hz)`，與播放倍速／取樣率呈嚴格線性比例關係。
- **跨軟體即時遙測架構**：在外部高密度特徵場景下，可對接 Rust **Fosfora** 無頭音訊伺服器（`fosfora --signal`，86 Hz 更新率、85 項特徵，經 OSC `/fosfora/v1/` 廣播段落與 Build-up/Drop 預測）。


## 8. 非常規心理聲學控制因子與非線性相空間分析 (`psychoacoustic_control_factors.py`)

超越傳統 RMS 與三頻段，本專案提供五大類高表現力控制因子：
1. **泛音結構與光譜形狀**：Pollard & Jansson **Tristimulus**（$T_1, T_2, T_3$，總和為 1）、Odd-to-Even 奇偶泛音能量比、Inharmonicity（非諧波性，驅動粒子鍵結斷裂）與 Spectral Kurtosis / Skewness / Crest / Flatness (dB) / StrongPeak。
2. **Plomp-Levelt 感官粗糙度 (`compute_plomp_levelt_roughness`)**：以臨界頻寬拍頻模型 $D = \sum a \cdot (5e^{-3.51 S \Delta f} - 5e^{-5.75 S \Delta f})$ 量化聽覺張力，驅動流體湍流與 Swarmalators 相位失穩。
3. **6D Tonnetz 與 HCDF (`TonnetzHCDFTracker`)**：將 12 半音 Chroma 投影至五度圈／小三度／大三度 6D 調性網格，計算相鄰歐氏通量 HCDF（無鼓點 Ambient 音樂中的隱形拍點與轉調支點）與 HPCP 香農熵。
4. **Mid/Side 立體聲幾何與包絡微形態**：$Y=(L+R)/\sqrt{2}$、$X=(R-L)/\sqrt{2}$ 與相位相干性（Mid 控向心力、Side 控橫向剪應力）；`LogAttackTime` / `StrongDecay` 動態切換流體黏彈性。
5. **Takens 相空間 RQA 與節拍同步 Foote SSM**：`TakensRQAAnalyzer` 偵測 Loop 重複度與混沌新奇度以調控 Feedback 衰減率；`compute_beat_sync_foote_novelty()` 以節拍同步矩陣在 `< 0.5 s` 內完成 120 秒樂曲結構邊界偵測。

## 9. 前沿即時音源分解與延遲極性校準 (Latency Polarity)

- **即時分軌與形態拆解**：語意分軌參考 HS-TasNet（23 ms / GPU Audio 6.95× RTR）、串流 HT-Demucs（~44 ms，低於 93 ms 品質陡降）或因果複數 FIR（arXiv:2609.12201，須避免區塊填充卷積在逐幀串流 ~2 s 後崩潰為靜音）；非語意拆解採用 FluCoMa `Sines + Transients + Residual` 與 RAVE / DAC RVQ 潛在層級。
- **延遲極性補償 (`LatencySyncOffsetBuffer` / `window.setAudioSyncOffsetMs`)**：
  - 畫面落後於有線音響（OS 混音 20–50 ms + 重度 FFT 20–85 ms）：縮減 FFT 視窗並以 One Euro Filter 取代長尾平滑。
  - 畫面搶跑於無線／藍牙監聽（Inverted Latency Polarity）：對視覺控制匯流排施加正毫秒環形延遲緩衝。
