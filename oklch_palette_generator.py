import math
import random
import numpy as np

class OKLCHPaletteGenerator:
    """
    OKLCH 感知均勻色彩生成器 (Perceptually Uniform Palette Generator)
    - 結合 track_seed、3D DNA 座標與 genre 自動衍生視覺色系
    - 支援主副調 (Major / Minor) 模式與 sRGB 色域安全壓縮
    """
    def __init__(self, track_seed: int, dna_coord: np.ndarray, genre: str = 'generic'):
        self.rng = random.Random(track_seed)
        self.dna = dna_coord if dna_coord is not None else np.array([0.5, 0.5, 0.5], dtype=np.float32)
        self.genre = str(genre).lower()

    def _oklch_to_rgb(self, l: float, c: float, h_deg: float) -> tuple:
        """ OKLCH -> OKLAB -> sRGB 轉換算子 (內建 sRGB 色域安全邊界夾具與定色相二分搜尋減彩) """
        h_rad = math.radians(h_deg)
        cos_h = math.cos(h_rad)
        sin_h = math.sin(h_rad)

        def _linear_rgb(cur_c: float):
            a = cur_c * cos_h
            b = cur_c * sin_h
            l_ = l + 0.3963377774 * a + 0.2158037573 * b
            m_ = l - 0.1055613458 * a - 0.0638541728 * b
            s_ = l - 0.0894841775 * a - 1.2914855480 * b
            l3 = max(0.0, l_) ** 3
            m3 = max(0.0, m_) ** 3
            s3 = max(0.0, s_) ** 3
            r_l = +4.0767416621 * l3 - 3.3077115913 * m3 + 0.2309699292 * s3
            g_l = -1.2684380046 * l3 + 2.6097574011 * m3 - 0.3413193965 * s3
            b_l = -0.0041960863 * l3 - 0.7034186147 * m3 + 1.7076147010 * s3
            return r_l, g_l, b_l

        r_l, g_l, b_l = _linear_rgb(c)
        if not (0.0 <= r_l <= 1.0 and 0.0 <= g_l <= 1.0 and 0.0 <= b_l <= 1.0):
            low, high = 0.0, c
            for _ in range(6):
                mid = 0.5 * (low + high)
                rl, gl, bl = _linear_rgb(mid)
                if 0.0 <= rl <= 1.0 and 0.0 <= gl <= 1.0 and 0.0 <= bl <= 1.0:
                    low = mid
                    r_l, g_l, b_l = rl, gl, bl
                else:
                    high = mid

        # Gamma correction
        def gamma(x):
            x = max(0.0, min(1.0, x))
            return 12.92 * x if x <= 0.0031308 else 1.055 * (x ** (1.0 / 2.4)) - 0.055

        r = int(gamma(r_l) * 255.99)
        g = int(gamma(g_l) * 255.99)
        b = int(gamma(b_l) * 255.99)
        return (r, g, b)

    def generate_palette(self) -> dict:
        """ 生成完整的歌曲專屬多維色票包 (含 Major/Minor 雙模組與 Hex 格式) """
        base_h = self.rng.uniform(0.0, 360.0)
        
        # 依據音樂曲風自適應對齊 SOTA 本體庫色彩規格
        canonical_genre = self.genre.lower().replace('-', '_').replace(' ', '_')
        try:
            from audio_fingerprint_engine import get_genre_profile
            profile = get_genre_profile(canonical_genre)
            oklch_cfg = profile.get("oklch", {})
            l_preset = oklch_cfg.get("l_base", 0.45)
            c_preset = oklch_cfg.get("c_base", 0.15)
            harmonies = oklch_cfg.get("harmonies", [0.0, 120.0, 240.0, 60.0])
        except Exception:
            if canonical_genre in ('ambient', 'dub_techno', 'lo_fi', 'classical', 'jazz', 'downtempo'):
                l_preset, c_preset, harmonies = 0.28, 0.06, [0.0, 35.0, 190.0, 220.0]
            elif canonical_genre in ('hard_techno', 'dnb', 'dubstep', 'metal', 'edm'):
                l_preset, c_preset, harmonies = 0.60, 0.22, [0.0, 90.0, 180.0, 270.0]
            else:
                l_preset, c_preset, harmonies = 0.45, 0.15, [0.0, 120.0, 240.0, 60.0]

        l_base = float(np.clip(l_preset + (float(self.dna[0]) - 0.5) * 0.18, 0.15, 0.92))
        c_base = float(np.clip(c_preset + (float(self.dna[1]) - 0.5) * 0.08, 0.02, 0.32))
            
        rgb_colors = []
        for offset in harmonies:
            h = (base_h + offset) % 360.0
            rgb_colors.append(self._oklch_to_rgb(l_base, c_base, h))
            
        # 衍生出 Minor（較低明度與彩度）與 Major（高光亮彩）版本供 PostProcessor 使用
        rgb_minor = self._oklch_to_rgb(max(0.15, l_base * 0.7), c_base * 0.8, base_h)
        rgb_major = self._oklch_to_rgb(min(0.95, l_base * 1.2), min(0.25, c_base * 1.2), (base_h + 40.0) % 360.0)

        def to_hex(rgb):
            return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"

        return {
            "primary": rgb_colors[0],
            "secondary": rgb_colors[1],
            "accent": rgb_colors[2],
            "highlight": rgb_colors[3] if len(rgb_colors) > 3 else rgb_colors[0],
            "minor": np.array(rgb_minor, dtype=np.float32) / 255.0,
            "major": np.array(rgb_major, dtype=np.float32) / 255.0,
            "primary_hex": to_hex(rgb_colors[0]),
            "accent_hex": to_hex(rgb_colors[2]),
            "base_hue": float(base_h)
        }


def sample_oklab_quilez_palette(
    t: float,
    anchor_oklab: tuple = (0.42, 0.02, -0.03),
    amp_oklab: tuple = (0.10, 0.03, 0.03),
    freq_c: tuple = (0.35, 0.35, 0.35),
    phase_d: tuple = (0.0, 0.15, 0.30),
    chroma_limit: float = 0.068,
) -> tuple:
    """
    Oklab 約束版 Inigo Quilez 餘弦調色盤（v2 統一安全邊界）：
    pal(t) = a + b * cos(2*pi*(c*t + d)) 於 Oklab 正交空間運算，
    強制限制諧波頻率 c <= 0.5、擺幅 t 夾持於 [0, 0.35]，並以 tanh 軟鉗位色度 C <= chroma_limit (0.068)，
    徹底杜絕彩虹條紋與 AI 味過飽和。
    回傳: (L, a, b) Oklab 三元組與 (r, g, b) sRGB [0..255]
    """
    t_safe = max(0.0, min(0.35, float(t)))
    c_safe = tuple(min(0.5, max(0.0, float(v))) for v in freq_c)
    L = float(anchor_oklab[0]) + float(amp_oklab[0]) * math.cos(2.0 * math.pi * (c_safe[0] * t_safe + float(phase_d[0])))
    a = float(anchor_oklab[1]) + float(amp_oklab[1]) * math.cos(2.0 * math.pi * (c_safe[1] * t_safe + float(phase_d[1])))
    b = float(anchor_oklab[2]) + float(amp_oklab[2]) * math.cos(2.0 * math.pi * (c_safe[2] * t_safe + float(phase_d[2])))

    L = max(0.06, min(0.88, L))
    chroma = math.sqrt(a * a + b * b)
    if chroma > 1e-6:
        clamped_c = float(chroma_limit) * math.tanh(chroma / max(1e-5, float(chroma_limit)))
        scale = clamped_c / chroma
        a *= scale
        b *= scale

    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    rl = +4.0767416621 * (max(0.0, l_) ** 3) - 3.3077115913 * (max(0.0, m_) ** 3) + 0.2309699292 * (max(0.0, s_) ** 3)
    gl = -1.2684380046 * (max(0.0, l_) ** 3) + 2.6097574011 * (max(0.0, m_) ** 3) - 0.3413193965 * (max(0.0, s_) ** 3)
    bl = -0.0041960863 * (max(0.0, l_) ** 3) - 0.7034186147 * (max(0.0, m_) ** 3) + 1.7076147010 * (max(0.0, s_) ** 3)

    def _to_srgb8(v: float) -> int:
        v = max(0.0, min(1.0, v))
        s = 12.92 * v if v <= 0.0031308 else 1.055 * (v ** (1.0 / 2.4)) - 0.055
        return int(round(max(0.0, min(1.0, s)) * 255.0))

    return (round(L, 5), round(a, 5), round(b, 5)), (_to_srgb8(rl), _to_srgb8(gl), _to_srgb8(bl))
