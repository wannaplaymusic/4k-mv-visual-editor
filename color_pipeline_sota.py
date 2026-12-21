# -*- coding: utf-8 -*-
"""
SOTA Linear Color, Tone Mapping & Spatiotemporal Blue Noise (STBN) Dithering Pipeline
對齊《即時音畫互動的審美表達、物理模擬與世界設計全維度技術研究》第 1.2 節規範：
1. Exact IEC 61966-2-1 sRGB <-> Linear RGB OETF/EOTF
2. Björn Ottosson 精確 Oklab / OKLCH 正向與逆向向量化矩陣運算
3. HDR 色調映射運算子：
   - AgX (Blender 4.0 標準，支援 default / punchy)
   - Khronos PBR Neutral (TouchDesigner Soleil 0.3.0 預設標準)
   - ACES Hill (Stephen Hill RRT+ODT 擬合，寫實高光去飽和)
   - ACES Narkowicz (2015 有理多項式擬合，高對比電影感)
4. STBN 時空藍雜訊抖動 (Spatiotemporal Blue Noise + Martin Roberts R2 低差異序列逐幀偏移)
   消除 16-bit HDR 轉 8-bit 輸出時因 sRGB OETF 縮減約 14% 階數造成的暗場色階斷層 (Banding)
"""

from typing import Literal, Optional
import numpy as np


# ==============================================================================
# 1. Exact sRGB <-> Linear RGB (IEC 61966-2-1)
# ==============================================================================

def srgb_to_linear(srgb: np.ndarray) -> np.ndarray:
    """將 [0, 1] 非線性 sRGB 轉換至線性光空間 (Linear RGB float32)"""
    x = np.clip(np.asarray(srgb, dtype=np.float32), 0.0, 1.0)
    return np.where(
        x <= 0.04045,
        x / 12.92,
        np.power((x + 0.055) / 1.055, 2.4),
    ).astype(np.float32)


def linear_to_srgb(linear: np.ndarray) -> np.ndarray:
    """將 [0, 1] 線性光空間轉換至 sRGB OETF 編碼空間"""
    x = np.clip(np.asarray(linear, dtype=np.float32), 0.0, 1.0)
    return np.where(
        x <= 0.0031308,
        x * 12.92,
        1.055 * np.power(np.maximum(x, 1e-7), 1.0 / 2.4) - 0.055,
    ).astype(np.float32)


# ==============================================================================
# 2. Björn Ottosson Exact Oklab Vectorized Transforms
# ==============================================================================

_M_LINRGB_TO_LMS = np.array([
    [0.4122214708, 0.5363325363, 0.0514459929],
    [0.2119034982, 0.6806995451, 0.1073969566],
    [0.0883024619, 0.2817188376, 0.6299787005],
], dtype=np.float32)

_M_LMS_TO_OKLAB = np.array([
    [0.2104542553, 0.7936177850, -0.0040720468],
    [1.9779984951, -2.4285922050, 0.4505937099],
    [0.0259040371, 0.7827717662, -0.8086757660],
], dtype=np.float32)

_M_OKLAB_TO_LMS = np.array([
    [1.0, 0.3963377774, 0.2158037573],
    [1.0, -0.1055613458, -0.0638541728],
    [1.0, -0.0894841775, -1.2914855480],
], dtype=np.float32)

_M_LMS_TO_LINRGB = np.array([
    [+4.0767416621, -3.3077115913, +0.2309699292],
    [-1.2684380046, +2.6097574011, -0.3413193965],
    [-0.0041960863, -0.7034186147, +1.7076147010],
], dtype=np.float32)


def linear_srgb_to_oklab(linear_rgb: np.ndarray) -> np.ndarray:
    """向量化轉換：Linear sRGB (..., 3) -> Oklab (..., 3)"""
    rgb = np.asarray(linear_rgb, dtype=np.float32)
    lms = np.tensordot(rgb, _M_LINRGB_TO_LMS.T, axes=([-1], [0]))
    lms_cbrt = np.cbrt(lms)
    return np.tensordot(lms_cbrt, _M_LMS_TO_OKLAB.T, axes=([-1], [0])).astype(np.float32)


def oklab_to_linear_srgb(oklab: np.ndarray) -> np.ndarray:
    """向量化逆轉換：Oklab (..., 3) -> Linear sRGB (..., 3)"""
    lab = np.asarray(oklab, dtype=np.float32)
    lms_cbrt = np.tensordot(lab, _M_OKLAB_TO_LMS.T, axes=([-1], [0]))
    lms = lms_cbrt * lms_cbrt * lms_cbrt
    return np.tensordot(lms, _M_LMS_TO_LINRGB.T, axes=([-1], [0])).astype(np.float32)


# ==============================================================================
# 3. HDR Tone Mapping Operators (Linear HDR -> Linear [0, 1])
# ==============================================================================

# AgX Inset / Outset matrices (Troy Sobotka / Blender 4.0)
_AGX_INSET_MATRIX = np.array([
    [0.842479062253094, 0.0784335999999992, 0.0792237451477643],
    [0.0423282422610123, 0.878468636469772, 0.0791661274605434],
    [0.0423756549057051, 0.0784336, 0.879142973793104],
], dtype=np.float32)

_AGX_OUTSET_MATRIX = np.array([
    [+1.19687900512017, -0.0980208811401368, -0.0990297440797205],
    [-0.0528968517574562, +1.15190312990417, -0.0989611768448433],
    [-0.0529716355144438, -0.0980434501171241, +1.15107367264116],
], dtype=np.float32)


def _agx_default_contrast_approx(x: np.ndarray) -> np.ndarray:
    """AgX 6 階多項式 S 曲線對比近似"""
    x2 = x * x
    x4 = x2 * x2
    return (
        +15.5 * x4 * x2
        - 40.14 * x4 * x
        + 31.96 * x4
        - 6.868 * x2 * x
        + 0.4298 * x2
        + 0.1191 * x
        - 0.00232
    )


def tonemap_agx(hdr_linear: np.ndarray, look: Literal["default", "punchy"] = "default") -> np.ndarray:
    """
    Blender 4.0 AgX 色調映射 (Linear HDR -> Linear [0, 1])
    在高光動態壓縮同時忠實保留材質基礎色相，避免過飽和色偏。
    """
    val = np.maximum(np.asarray(hdr_linear, dtype=np.float32), 0.0)
    val = np.tensordot(val, _AGX_INSET_MATRIX.T, axes=([-1], [0]))

    min_ev = -12.47393
    max_ev = 4.026069
    val = np.maximum(val, 1e-10)
    val = np.log2(val)
    val = np.clip((val - min_ev) / (max_ev - min_ev), 0.0, 1.0)
    val = _agx_default_contrast_approx(val)

    if look == "punchy":
        # AgX Punchy Look (微幅增強對比與飽和度)
        luma = (
            val[..., 0:1] * 0.2126
            + val[..., 1:2] * 0.7152
            + val[..., 2:3] * 0.0722
        )
        val = np.power(np.maximum(val, 0.0), 1.35)
        val = luma + 1.4 * (val - luma)

    val = np.tensordot(val, _AGX_OUTSET_MATRIX.T, axes=([-1], [0]))
    val = np.clip(val, 0.0, 1.0)
    # AgX approximation outputs display-encoded values; convert back to linear so downstream OETF is unified
    return np.power(val, 2.2).astype(np.float32)


def tonemap_khronos_pbr_neutral(hdr_linear: np.ndarray) -> np.ndarray:
    """
    Khronos PBR Neutral 官方色調映射 (TouchDesigner Soleil 0.3.0 預設標準)
    在低至中亮度區間維持 1:1 色相忠實度，僅在高光區平滑壓縮與自然去飽和。
    """
    color = np.maximum(np.asarray(hdr_linear, dtype=np.float32), 0.0)
    start_compression = 0.8 - 0.04
    desaturation = 0.15

    x = np.min(color, axis=-1, keepdims=True)
    offset = np.where(x < 0.08, x - 6.25 * x * x, 0.04)
    color = color - offset

    peak = np.max(color, axis=-1, keepdims=True)
    d = 1.0 - start_compression
    new_peak = 1.0 - (d * d) / np.maximum(peak + d - start_compression, 1e-6)
    compressed = color * (new_peak / np.maximum(peak, 1e-6))

    g = 1.0 - 1.0 / (desaturation * np.maximum(peak - new_peak, 0.0) + 1.0)
    compressed = compressed * (1.0 - g) + new_peak * g

    out = np.where(peak < start_compression, color, compressed)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def tonemap_aces_narkowicz(hdr_linear: np.ndarray) -> np.ndarray:
    """Krzysztof Narkowicz (2015) ACES Filmic 有理多項式擬合 (高對比戲劇感)"""
    x = np.maximum(np.asarray(hdr_linear, dtype=np.float32), 0.0) * 0.6
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    return np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0).astype(np.float32)


_ACES_INPUT_MAT = np.array([
    [0.59719, 0.35458, 0.04823],
    [0.07600, 0.90834, 0.01566],
    [0.02840, 0.13383, 0.83777],
], dtype=np.float32)

_ACES_OUTPUT_MAT = np.array([
    [+1.60475, -0.53108, -0.07367],
    [-0.10208, +1.10813, -0.00605],
    [-0.00327, -0.07276, +1.07602],
], dtype=np.float32)


def tonemap_aces_hill(hdr_linear: np.ndarray) -> np.ndarray:
    """Stephen Hill ACES RRT+ODT 擬合 (高光寫實且略帶去飽和)"""
    v = np.maximum(np.asarray(hdr_linear, dtype=np.float32), 0.0)
    v = np.tensordot(v, _ACES_INPUT_MAT.T, axes=([-1], [0]))
    a = v * (v + 0.0245786) - 0.000090537
    b = v * (0.983729 * v + 0.4329510) + 0.238081
    v = a / np.maximum(b, 1e-6)
    v = np.tensordot(v, _ACES_OUTPUT_MAT.T, axes=([-1], [0]))
    return np.clip(v, 0.0, 1.0).astype(np.float32)


# ==============================================================================
# 4. STBN (Spatiotemporal Blue Noise) Dithering with R2 Sequence Offset
# ==============================================================================

class SpatiotemporalBlueNoiseDitherer:
    """
    時空藍雜訊抖動器 (STBN + Martin Roberts R2 低差異序列逐幀偏移)
    - 產生 64x64 週期性高頻藍雜訊查表 (XY 平面能量集中於高頻，模糊後不結塊)
    - 每幀透過 R2 低差異序列 (phi_2 ≈ 1.324718) 偏移採樣相位，兼顧空間平滑與時間穩定
    - 採用三角分佈 (TPDF) 抖動幅度 [-1/255, +1/255] 於寫入 8-bit 前最後階段施加
    """
    _PHI2 = 1.32471795724474602596
    _A1 = 1.0 / _PHI2
    _A2 = 1.0 / (_PHI2 * _PHI2)

    def __init__(self, tile_size: int = 64, seed: int = 2026):
        self.tile_size = int(tile_size)
        self.blue_noise_tile = self._generate_blue_noise_tile(self.tile_size, seed)

    @staticmethod
    def _generate_blue_noise_tile(size: int, seed: int) -> np.ndarray:
        """以頻域高通塑形 + 秩次均勻化 (Rank Equalization) 建構可無縫平鋪之 2D 藍雜訊表"""
        rng = np.random.default_rng(seed)
        white = rng.random((size, size), dtype=np.float32)
        fy = np.fft.fftfreq(size)[:, None]
        fx = np.fft.fftfreq(size)[None, :]
        radius = np.sqrt(fx * fx + fy * fy)
        # 抑制低頻成分，保留高頻藍雜訊能量
        hp_filter = 1.0 - np.exp(-(radius * radius) / (2.0 * (0.14 ** 2)))
        hp_filter[0, 0] = 0.0

        shaped = np.fft.ifft2(np.fft.fft2(white) * hp_filter).real
        # 秩次均勻化確保分佈精確服從 Uniform[0, 1)
        order = np.argsort(shaped.ravel())
        ranks = np.empty_like(order, dtype=np.float32)
        ranks[order] = (np.arange(order.size, dtype=np.float32) + 0.5) / float(order.size)
        return ranks.reshape((size, size))

    def get_frame_noise(self, height: int, width: int, frame_idx: int = 0) -> np.ndarray:
        """取得該幀 R2 時空偏移之三角分佈藍雜訊 (H, W, 1)，數值範圍 [-1.0, 1.0]"""
        n = int(frame_idx)
        shift_x = int((n * self._A1 % 1.0) * self.tile_size)
        shift_y = int((n * self._A2 % 1.0) * self.tile_size)
        # 雙藍雜訊相減形成零均值 Triangular PDF，徹底消除量化誤差相關性
        b1 = np.roll(self.blue_noise_tile, shift=(shift_y, shift_x), axis=(0, 1))
        shift_x2 = int(((n + 17) * self._A1 % 1.0) * self.tile_size)
        shift_y2 = int(((n + 17) * self._A2 % 1.0) * self.tile_size)
        b2 = np.roll(self.blue_noise_tile, shift=(shift_y2, shift_x2), axis=(0, 1))
        tpdf_tile = (b1 - b2).astype(np.float32)  # [-1.0, 1.0]

        reps_y = (height + self.tile_size - 1) // self.tile_size
        reps_x = (width + self.tile_size - 1) // self.tile_size
        tiled = np.tile(tpdf_tile, (reps_y, reps_x))[:height, :width]
        return tiled[..., None]

    def quantize_srgb_to_uint8(
        self,
        srgb_float: np.ndarray,
        frame_idx: int = 0,
        dither_strength: float = 1.0,
    ) -> np.ndarray:
        """於 sRGB [0, 1] 寫入 8-bit 前施加 STBN 抖動"""
        img = np.clip(np.asarray(srgb_float, dtype=np.float32), 0.0, 1.0)
        h, w = img.shape[:2]
        noise = self.get_frame_noise(h, w, frame_idx=frame_idx) * (float(dither_strength) / 255.0)
        dithered = np.clip(img + noise, 0.0, 1.0)
        return np.round(dithered * 255.0).astype(np.uint8)


_DEFAULT_STBN = SpatiotemporalBlueNoiseDitherer(tile_size=64, seed=2026)


def apply_hdr_to_srgb8_pipeline(
    hdr_linear: np.ndarray,
    frame_idx: int = 0,
    tonemap: Literal["agx", "agx_punchy", "khronos_pbr_neutral", "aces_hill", "aces_narkowicz", "none"] = "agx",
    exposure: float = 1.0,
    enable_stbn: bool = True,
    dither_strength: float = 1.0,
    ditherer: Optional[SpatiotemporalBlueNoiseDitherer] = None,
) -> np.ndarray:
    """
    完整 HDR 線性渲染 -> 色調映射 -> sRGB OETF -> STBN 防斷層抖動 -> uint8 輸出管線
    """
    hdr = np.maximum(np.asarray(hdr_linear, dtype=np.float32) * float(exposure), 0.0)

    if tonemap == "agx":
        mapped = tonemap_agx(hdr, look="default")
    elif tonemap == "agx_punchy":
        mapped = tonemap_agx(hdr, look="punchy")
    elif tonemap == "khronos_pbr_neutral":
        mapped = tonemap_khronos_pbr_neutral(hdr)
    elif tonemap == "aces_hill":
        mapped = tonemap_aces_hill(hdr)
    elif tonemap == "aces_narkowicz":
        mapped = tonemap_aces_narkowicz(hdr)
    else:
        mapped = np.clip(hdr, 0.0, 1.0)

    srgb_f = linear_to_srgb(mapped)
    if enable_stbn:
        d = ditherer if ditherer is not None else _DEFAULT_STBN
        return d.quantize_srgb_to_uint8(srgb_f, frame_idx=frame_idx, dither_strength=dither_strength)
    return np.round(np.clip(srgb_f, 0.0, 1.0) * 255.0).astype(np.uint8)


# ==============================================================================
# 5. Edition B++ Swiss Darkroom Grade (Obsidian Void + Leica Low-Sat + STBN)
# ==============================================================================

EDITION_BPP_OBSIDIAN_RGB = (5, 5, 7)          # #050507 Obsidian Void
EDITION_BPP_PHOSPHOR_CEIL = (228, 230, 232)   # Anti-halation cold phosphor ceiling


def apply_edition_bpp_darkroom_grade(
    img_rgb: np.ndarray,
    frame_idx: int = 0,
    saturation: float = 0.32,
    contrast: float = 1.16,
    chroma_limit: float = 0.042,
    shadow_crush: float = 0.08,
    tonemap: Literal["agx", "agx_punchy", "khronos_pbr_neutral", "aces_hill", "aces_narkowicz", "none"] = "none",
    enable_stbn: bool = True,
    dither_strength: float = 0.65,
    ditherer: Optional[SpatiotemporalBlueNoiseDitherer] = None,
    is_linear: bool = False,
) -> np.ndarray:
    """
    非破壞性 Edition B++ 瑞士暗房調色管線 (Zero-Mutation Darkroom Grade):
    1. sRGB -> Linear RGB (或直接接收 Linear HDR) -> 可選色調映射
    2. Björn Ottosson Oklab 向量化降飽和 (saturation=0.32) 與雙曲正切色度硬頂 (chroma_limit=0.042)
    3. Leica 暗房微反差曲線：暗部平滑壓實至 Obsidian Void #050507，高光於 L>0.84 軟膝壓縮防純白溢光
    4. 輸出前套用 STBN 時空藍雜訊抖動 (消除 #050507 ~ #1E1E22 暗階色帶斷層)
    5. 最終通道硬夾持於 [Obsidian (5,5,7), Phosphor Ceil (228,230,232)]，100% 禁用純黑與純白
    """
    arr = np.asarray(img_rgb)
    if arr.ndim != 3 or arr.shape[2] < 3:
        return arr

    has_alpha = arr.shape[2] == 4
    alpha_ch = arr[:, :, 3:4] if has_alpha else None
    rgb_in = arr[:, :, :3]

    if is_linear:
        lin = np.maximum(rgb_in.astype(np.float32), 0.0)
    else:
        if rgb_in.dtype == np.uint8:
            srgb_f = rgb_in.astype(np.float32) / 255.0
        else:
            srgb_f = np.clip(rgb_in.astype(np.float32), 0.0, 1.0)
        lin = srgb_to_linear(srgb_f)

    if tonemap == "agx":
        lin = tonemap_agx(lin, look="default")
    elif tonemap == "agx_punchy":
        lin = tonemap_agx(lin, look="punchy")
    elif tonemap == "khronos_pbr_neutral":
        lin = tonemap_khronos_pbr_neutral(lin)
    elif tonemap == "aces_hill":
        lin = tonemap_aces_hill(lin)
    elif tonemap == "aces_narkowicz":
        lin = tonemap_aces_narkowicz(lin)
    else:
        lin = np.clip(lin, 0.0, 1.0)

    # Oklab 感知等距暗房重塑
    lab = linear_srgb_to_oklab(lin)
    L = lab[:, :, 0]
    a = lab[:, :, 1] * float(saturation)
    b = lab[:, :, 2] * float(saturation)

    # 色度軟膝壓制，杜絕高飽和螢光色溢入暗房
    c_lim = max(0.01, float(chroma_limit))
    C = np.sqrt(a * a + b * b)
    c_scale = np.where(C > c_lim, (c_lim * np.tanh(C / c_lim)) / np.maximum(C, 1e-6), 1.0)
    a = a * c_scale
    b = b * c_scale

    # Leica 暗房明度曲線：暗場壓實 + 中階微反差 + 高光軟膝防爆白
    sc = max(0.0, min(0.35, float(shadow_crush)))
    if sc > 1e-4:
        L = np.where(L < sc, L * (L / sc) * 0.45, (L - sc * 0.55) / (1.0 - sc * 0.55))
    L = 0.46 + (L - 0.46) * float(contrast)
    L = np.clip(L, 0.0, 1.0)
    knee = 0.84
    L = np.where(L > knee, knee + (0.91 - knee) * np.tanh((L - knee) * 4.0), L)

    # 暗房冷磷光極微色溫平衡（維持中性冷調，不偏暖黃）
    lab_out = np.stack((L, a, b), axis=-1).astype(np.float32)
    lin_out = np.clip(oklab_to_linear_srgb(lab_out), 0.0, 1.0)
    srgb_out = linear_to_srgb(lin_out)

    if enable_stbn:
        d = ditherer if ditherer is not None else _DEFAULT_STBN
        u8 = d.quantize_srgb_to_uint8(srgb_out, frame_idx=frame_idx, dither_strength=dither_strength)
    else:
        u8 = np.round(np.clip(srgb_out, 0.0, 1.0) * 255.0).astype(np.uint8)

    # 嚴格強制 Edition B++ 黑/白邊界：禁用 #000000 與 #FFFFFF
    u8[:, :, 0] = np.clip(u8[:, :, 0], EDITION_BPP_OBSIDIAN_RGB[0], EDITION_BPP_PHOSPHOR_CEIL[0])
    u8[:, :, 1] = np.clip(u8[:, :, 1], EDITION_BPP_OBSIDIAN_RGB[1], EDITION_BPP_PHOSPHOR_CEIL[1])
    u8[:, :, 2] = np.clip(u8[:, :, 2], EDITION_BPP_OBSIDIAN_RGB[2], EDITION_BPP_PHOSPHOR_CEIL[2])

    if has_alpha:
        if alpha_ch.dtype != np.uint8:
            alpha_u8 = np.round(np.clip(alpha_ch, 0.0, 1.0) * 255.0).astype(np.uint8)
        else:
            alpha_u8 = alpha_ch
        return np.concatenate((u8, alpha_u8), axis=-1)
    return u8
