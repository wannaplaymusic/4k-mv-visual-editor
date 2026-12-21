# -*- coding: utf-8 -*-
"""
Swiss Edition B++ 8px Grid HUD & Automated Layout Linter (Layer 2)
==================================================================
對齊全域 Skill `~/.gemini/config/skills/uncler-m-swiss-edition-bpp/SKILL.md`：
1. Non-Negotiable Tokens：
   - Obsidian Void #050507 (5, 5, 7) | Carbon Hairline #1E1E22 (30, 30, 34)
   - Cold Phosphor (235, 238, 240) 三階透明度 85% / 55% / 30%（禁用純黑與純白）
   - Single Accent 預設瑞士訊號朱紅 #FF3B00（可覆寫如 #FFB800，4K 面積 <= 0.80%）
   - 嚴禁 Bold (700) / 圓角 / 陰影；強制 8px 基線網格 snap8() 與 sqrt(2) 字級音階
2. 雙軌字體分離：
   - 西文/數字：HelveticaNeue.ttc (index=0 Regular / index=7 Light) + SFNSMono.ttf
   - 中文：自動偵測 CJK 切換專案 font/Chinese/ 無襯線字體，徹底杜絕豆腐字
3. 兩種非破壞性 4K HUD 疊層模式：
   - `fullbleed_timeline`（4,594 視覺模組預設）：100% 滿版視覺 + 160px 安全區四段式存在感 HUD
   - `cockpit_split`：左 1216px 暗房視覺 + 中 96px 靜默脊線 + 右 2472px 遙測座艙 + 56px 右留白
4. 自動化雙層 QA：
   - `lint_box_layout(boxes)`：e_align == 0 且 e_overlap == 0
   - `lint_rendered_frame(rgb)`：obsidian_void_pct 與 accent_area_pct 像素檢核
"""

from dataclasses import dataclass
import math
import os
import re
from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ==============================================================================
# 1. Non-Negotiable Edition B++ Tokens
# ==============================================================================

BASE_UNIT = 8
OBSIDIAN_VOID: Tuple[int, int, int] = (5, 5, 7)        # #050507
CARBON_HAIRLINE: Tuple[int, int, int] = (30, 30, 34)   # #1E1E22
PHOSPHOR_BASE: Tuple[int, int, int] = (235, 238, 240)  # Cold phosphor white
ACCENT_VERMILION: Tuple[int, int, int] = (255, 59, 0)  # #FF3B00
ACCENT_AMBER: Tuple[int, int, int] = (255, 184, 0)     # #FFB800

TYPE_SCALE: Dict[str, int] = {
    "xs": 12,
    "sm": 17,
    "md": 24,
    "lg": 34,
    "xl": 48,
    "2xl": 68,
    "3xl": 96,
    "4xl": 136,
    "5xl": 192,
}

FONT_HELV = "/System/Library/Fonts/HelveticaNeue.ttc"
FONT_MONO = "/System/Library/Fonts/SFNSMono.ttf"

_WORKSPACE_ROOT = os.path.dirname(os.path.abspath(__file__))
_CJK_FONT_CANDIDATES = [
    os.path.join(_WORKSPACE_ROOT, "font", "Chinese", "NotoSansTC-VariableFont_wght.ttf"),
    os.path.join(_WORKSPACE_ROOT, "font", "Chinese", "STHeiti Light.ttc"),
    os.path.join(_WORKSPACE_ROOT, "font", "Chinese", "STHeiti Medium.ttc"),
    os.path.join(_WORKSPACE_ROOT, "font", "Chinese", "Arial Unicode.ttf"),
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
]

_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
_PANGU_CJK_LATIN = re.compile(r"([\u3400-\u4dbf\u4e00-\u9fff])([A-Za-z0-9])")
_PANGU_LATIN_CJK = re.compile(r"([A-Za-z0-9])([\u3400-\u4dbf\u4e00-\u9fff])")


def hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
    h = str(hex_str or "#FF3B00").strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return ACCENT_VERMILION
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def phosphor_rgb(alpha_pct: float) -> Tuple[int, int, int]:
    """將冷磷光白依透明度混合至 Obsidian Void 底色（供不透明 RGB 繪製）"""
    a = max(0.0, min(1.0, float(alpha_pct) / 100.0))
    return (
        int(round(PHOSPHOR_BASE[0] * a + OBSIDIAN_VOID[0] * (1.0 - a))),
        int(round(PHOSPHOR_BASE[1] * a + OBSIDIAN_VOID[1] * (1.0 - a))),
        int(round(PHOSPHOR_BASE[2] * a + OBSIDIAN_VOID[2] * (1.0 - a))),
    )


def phosphor_rgba(alpha_pct: float, presence_alpha: float = 1.0) -> Tuple[int, int, int, int]:
    """回傳帶時間軸存在感加權的冷磷光 RGBA（供透明疊層合成）"""
    a = max(0.0, min(1.0, (float(alpha_pct) / 100.0) * float(presence_alpha)))
    return (PHOSPHOR_BASE[0], PHOSPHOR_BASE[1], PHOSPHOR_BASE[2], int(round(a * 255.0)))


PHOSPHOR_85 = phosphor_rgb(85.0)
PHOSPHOR_55 = phosphor_rgb(55.0)
PHOSPHOR_30 = phosphor_rgb(30.0)
# 相容 SKILL.md 範例別名
PHOSPHOR_100 = PHOSPHOR_85
PHOSPHOR_65 = PHOSPHOR_55
PHOSPHOR_42 = PHOSPHOR_30


def snap8(v: float) -> int:
    """強制鎖定至 8px 基線網格整數倍"""
    return int(round(float(v) / float(BASE_UNIT))) * BASE_UNIT


# ==============================================================================
# 2. Micro-Typography & Knuth-Plass Balanced Wrapping
# ==============================================================================

def has_cjk(text: str) -> bool:
    return bool(_CJK_RE.search(text or ""))


def normalize_typography(text: str, ascii_safe_arrows: bool = True) -> str:
    """
    微排印正規化：
    - `...` -> `…`、`--` -> `—`
    - 中英盤谷間距（CJK <-> Latin/Digit 單一空白）
    - 西文字體禁用箭頭 `→`（轉為 ` TO ` 防止豆腐字）
    """
    if not text:
        return ""
    s = str(text)
    s = s.replace("...", "…").replace("--", "—")
    if ascii_safe_arrows:
        s = s.replace("→", " TO ").replace("->", " TO ")
    s = _PANGU_CJK_LATIN.sub(r"\1 \2", s)
    s = _PANGU_LATIN_CJK.sub(r"\1 \2", s)
    s = re.sub(r"[ \t]{2,}", " ", s).strip()
    return s


def knuth_plass_wrap(text: str, max_chars: int = 18) -> List[str]:
    """
    Knuth-Plass 動態規劃均衡斷行：
    最小化各行鬆弛度平方和，並對孤行/寡行施加懲罰，支援純西文單詞與中英混排。
    """
    clean = normalize_typography(text)
    if not clean:
        return []
    limit = max(4, int(max_chars))

    # 切分為原子 token（西文單詞保持完整，CJK 以字元為單位）
    if has_cjk(clean):
        tokens = re.findall(r"[A-Za-z0-9_./:-]+|[^\s]", clean)
        joiner = ""
    else:
        tokens = clean.split()
        joiner = " "

    n = len(tokens)
    if n == 0:
        return []

    def _line_len(i: int, j: int) -> int:
        if joiner == " ":
            return sum(len(tokens[k]) for k in range(i, j)) + max(0, j - i - 1)
        # CJK 混排時估算視覺字元寬（西文計 0.55 字寬）
        s = ""
        for k in range(i, j):
            tok = tokens[k]
            if s and not has_cjk(s[-1]) and not has_cjk(tok[0]):
                s += " "
            s += tok
        return len(s)

    inf = 1e18
    dp = [inf] * (n + 1)
    nxt = [n] * (n + 1)
    dp[n] = 0.0

    for i in range(n - 1, -1, -1):
        for j in range(i + 1, n + 1):
            length = _line_len(i, j)
            if length > limit and j > i + 1:
                break
            slack = max(0, limit - length)
            if j == n:
                # 末行較寬鬆，但對極短孤行/寡行施加輕微懲罰
                badness = 0.25 * (slack ** 2) + (40.0 if (j - i == 1 and n > 2 and length <= 3) else 0.0)
            else:
                badness = float(slack ** 2)
            cost = badness + dp[j]
            if cost < dp[i]:
                dp[i] = cost
                nxt[i] = j

    lines: List[str] = []
    idx = 0
    while idx < n:
        j = nxt[idx]
        if joiner == " ":
            lines.append(" ".join(tokens[idx:j]))
        else:
            buf = ""
            for k in range(idx, j):
                tok = tokens[k]
                if buf and not has_cjk(buf[-1]) and not has_cjk(tok[0]):
                    buf += " "
                buf += tok
            lines.append(buf)
        idx = j
    return lines


# ==============================================================================
# 3. Swiss Layout Linter & Post-Render Pixel QA
# ==============================================================================

@dataclass(frozen=True)
class LayoutBox:
    name: str
    x: int
    y: int
    w: int
    h: int


def lint_box_layout(boxes: Sequence[LayoutBox]) -> Dict[str, Any]:
    """
    幾何網格自動 Linter：
    - e_align == 0：所有 LayoutBox(x, y, w, h) 必須 100% 為 8px 倍數
    - e_overlap == 0：所有模組區塊零重疊
    """
    misaligned: List[str] = []
    for b in boxes:
        if (b.x % BASE_UNIT != 0) or (b.y % BASE_UNIT != 0) or (b.w % BASE_UNIT != 0) or (b.h % BASE_UNIT != 0):
            misaligned.append(f"{b.name}({b.x},{b.y},{b.w},{b.h})")

    overlaps: List[str] = []
    n = len(boxes)
    for i in range(n):
        a = boxes[i]
        ax2, ay2 = a.x + a.w, a.y + a.h
        for j in range(i + 1, n):
            b = boxes[j]
            bx2, by2 = b.x + b.w, b.y + b.h
            if a.x < bx2 and ax2 > b.x and a.y < by2 and ay2 > b.y:
                overlaps.append(f"{a.name}<->{b.name}")

    return {
        "passed": (len(misaligned) == 0 and len(overlaps) == 0),
        "e_align": len(misaligned),
        "e_overlap": len(overlaps),
        "misaligned": misaligned,
        "overlaps": overlaps,
    }


def lint_rendered_frame(
    frame: np.ndarray,
    mode: Literal["cockpit", "thumbnail", "fullbleed"] = "cockpit",
    accent_hex: str = "#FF3B00",
    is_bgr: bool = False,
) -> Dict[str, Any]:
    """
    像素級 Post-Render QA 檢核：
    - 4K 廣播座艙 (cockpit)：obsidian_void_pct >= 44.0% 且 accent_area_pct <= 0.80%
    - 4K/HD 縮圖 (thumbnail)：obsidian_void_pct >= 35.0% 且 accent_area_pct <= 3.50%
    - 全幅視覺循環 (fullbleed)：accent_area_pct <= 0.80%（並回報 obsidian_void_pct）
    """
    arr = np.asarray(frame)
    if arr.ndim != 3 or arr.shape[2] < 3:
        raise ValueError("Expected HxWx3 or HxWx4 image array")

    rgb = arr[:, :, :3][:, :, ::-1] if is_bgr else arr[:, :, :3]
    rgb_i16 = rgb.astype(np.int16)

    obsidian_void_pct = float(np.mean(np.max(rgb_i16, axis=2) <= 22) * 100.0)
    pure_black_pct = float(np.mean(np.max(rgb_i16, axis=2) == 0) * 100.0)
    pure_white_pct = float(np.mean(np.min(rgb_i16, axis=2) == 255) * 100.0)

    acc_r, acc_g, acc_b = hex_to_rgb(accent_hex)
    if accent_hex.strip().upper() == "#FF3B00":
        acc_mask = (rgb_i16[:, :, 0] > 200) & (rgb_i16[:, :, 1] < 100) & (rgb_i16[:, :, 2] < 40)
    else:
        dist_sq = (
            (rgb_i16[:, :, 0] - acc_r) ** 2
            + (rgb_i16[:, :, 1] - acc_g) ** 2
            + (rgb_i16[:, :, 2] - acc_b) ** 2
        )
        acc_mask = dist_sq <= (48 ** 2)
    accent_area_pct = float(np.mean(acc_mask) * 100.0)

    if mode == "thumbnail":
        min_obs, max_acc = 35.0, 3.50
        passed = (obsidian_void_pct >= min_obs) and (accent_area_pct <= max_acc)
    elif mode == "fullbleed":
        min_obs, max_acc = 0.0, 0.80
        passed = accent_area_pct <= max_acc
    else:
        min_obs, max_acc = 44.0, 0.80
        passed = (obsidian_void_pct >= min_obs) and (accent_area_pct <= max_acc)

    return {
        "passed": bool(passed),
        "mode": mode,
        "obsidian_void_pct": round(obsidian_void_pct, 2),
        "accent_area_pct": round(accent_area_pct, 4),
        "pure_black_pct": round(pure_black_pct, 4),
        "pure_white_pct": round(pure_white_pct, 4),
        "thresholds": {"min_obsidian_pct": min_obs, "max_accent_pct": max_acc},
    }


# ==============================================================================
# 4. Timeline Presence Curve & Genre DNA
# ==============================================================================

def compute_presence_alpha(
    t: float,
    duration: float,
    intro_sec: float = 8.0,
    fade_sec: float = 1.2,
    outro_sec: float = 15.0,
    ambient_alpha: float = 0.26,
) -> float:
    """
    四段式時間軸存在感曲線（Intro -> Transition -> Ambient Minimal State -> Outro）：
    - Intro (0..8s)：機械線性展開至 1.0
    - Transition (8.0..9.2s)：1.2s 平滑淡出至 ambient_alpha (0.22~0.30)
    - Ambient Minimal State：維持 ambient_alpha，將 90% 舞台還給音樂與視覺
    - Outro (duration-15s..duration)：平滑喚醒至 0.90 銜接 End Screen
    """
    t_val = max(0.0, float(t))
    dur = max(1.0, float(duration))
    amb = max(0.22, min(0.30, float(ambient_alpha)))

    # 短片保護：若片長不足以容納完整四段，按比例收斂
    eff_intro = min(intro_sec, dur * 0.28)
    eff_outro = min(outro_sec, dur * 0.30) if dur > (eff_intro + fade_sec + 4.0) else 0.0

    if t_val < 0.6:
        return max(0.0, min(1.0, t_val / 0.6))
    if t_val <= eff_intro:
        return 1.0
    if t_val < eff_intro + fade_sec:
        ratio = (t_val - eff_intro) / max(1e-4, fade_sec)
        return 1.0 - (1.0 - amb) * ratio
    if eff_outro > 0.0 and t_val >= (dur - eff_outro):
        elapsed_outro = t_val - (dur - eff_outro)
        if elapsed_outro < fade_sec:
            ratio = elapsed_outro / max(1e-4, fade_sec)
            return amb + (0.90 - amb) * ratio
        return 0.90
    return amb


def resolve_genre_dna(genre: str) -> Dict[str, Any]:
    """依曲風對應四大電音廠牌排版 DNA（SKILL.md 4.1）"""
    g = str(genre or "").lower().replace("-", "_").strip()
    if "dub" in g and "techno" in g:
        return {
            "id": "dub_techno",
            "archetype": "BASIC CHANNEL // TAPE DECAY",
            "motion": "delay_decay",
            "tick_count": 8,
            "ambient_alpha": 0.26,
        }
    if any(k in g for k in ("idm", "dnb", "drum_and_bass", "break", "jungle", "breakbeat")):
        return {
            "id": "idm_dnb",
            "archetype": "WARP // MICRO-TRANSIENT",
            "motion": "break_tick",
            "tick_count": 16,
            "ambient_alpha": 0.28,
        }
    if any(k in g for k in ("ambient", "drone", "meditative", "chill", "sleep", "downtempo")):
        return {
            "id": "ambient_drone",
            "archetype": "12K / ECM // NEGATIVE SPACE",
            "motion": "beatless_drift",
            "tick_count": 4,
            "ambient_alpha": 0.22,
        }
    return {
        "id": "techno_modular",
        "archetype": "RASTER-NOTON // PULSE LOCK",
        "motion": "pulse_lock",
        "tick_count": 16,
        "ambient_alpha": 0.28,
    }


# ==============================================================================
# 5. Font Loader (Strict Upright Regular / Light + Separate CJK Path)
# ==============================================================================

class _EditionBPPFontBook:
    def __init__(self) -> None:
        self._cache: Dict[Tuple[str, int, int], ImageFont.FreeTypeFont] = {}
        self._cjk_path: Optional[str] = next((p for p in _CJK_FONT_CANDIDATES if os.path.exists(p)), None)

    def _load(self, path: str, size: int, index: int = 0, weight_axis: Optional[int] = None) -> ImageFont.FreeTypeFont:
        key = (path, int(size), int(index), int(weight_axis or 0))
        if key not in self._cache:
            try:
                f = ImageFont.truetype(path, size=int(size), index=int(index))
                if weight_axis is not None and hasattr(f, "set_variation_by_axes"):
                    try:
                        f.set_variation_by_axes([int(weight_axis)])
                    except Exception:
                        pass
                self._cache[key] = f
            except Exception:
                self._cache[key] = ImageFont.load_default()
        return self._cache[key]

    def sans(self, size: int, light: bool = False, text: str = "") -> ImageFont.FreeTypeFont:
        if has_cjk(text) and self._cjk_path:
            # 鎖定可變字體軸重為 300 (Light) 或 400 (Regular)，嚴禁 700 Bold
            return self._load(self._cjk_path, size, index=0, weight_axis=(300 if light else 400))
        if os.path.exists(FONT_HELV):
            # 0=Regular(400), 7=Light(300) — NEVER Bold(1) or Italic(2)
            return self._load(FONT_HELV, size, index=(7 if light else 0))
        return ImageFont.load_default()

    def mono(self, size: int) -> ImageFont.FreeTypeFont:
        if os.path.exists(FONT_MONO):
            return self._load(FONT_MONO, size, index=0)
        return self.sans(size, light=False)


# ==============================================================================
# 6. SwissEditionBPPHUD Non-Destructive Frame Compositor
# ==============================================================================

class SwissEditionBPPHUD:
    """
    非破壞性 8px 網格 HUD 疊層合成器：
    - 支援 `fullbleed_timeline`（預設，保護 4,594 視覺模組全幅畫面）與 `cockpit_split`（4K 雙欄座艙）
    - 嚴格遵守 8px 網格對齊、零圓角、零陰影、單一強調色（預設 #FF3B00）與四段式存在感
    """

    def __init__(
        self,
        layout_mode: Literal["fullbleed_timeline", "cockpit_split"] = "fullbleed_timeline",
        accent_hex: str = "#FF3B00",
        brand: str = "UNCLER M // SAVAP 4K",
        cat_id: str = "UM-01",
    ) -> None:
        self.layout_mode = layout_mode
        self.accent_hex = accent_hex
        self.accent_rgb = hex_to_rgb(accent_hex)
        self.brand = normalize_typography(brand)
        self.cat_id = normalize_typography(cat_id)
        self.fonts = _EditionBPPFontBook()

    @staticmethod
    def _fmt_timecode(sec: float) -> str:
        s = max(0, int(sec))
        return f"{s // 60:02d}:{s % 60:02d}"

    def get_layout_boxes(self, width: int, height: int) -> List[LayoutBox]:
        """回傳當前解析度與模式下的所有 8px 對齊區塊，供 lint_box_layout() 驗證"""
        sx = width / 3840.0
        sy = height / 2160.0

        if self.layout_mode == "cockpit_split":
            left_w = snap8(1216 * sx)
            spine_w = snap8(96 * sx)
            right_margin = snap8(56 * sx)
            right_x = left_w + spine_w
            right_w = max(BASE_UNIT, snap8(width - right_x - right_margin))
            pad_y = snap8(120 * sy)
            header_h = snap8(144 * sy)
            title_y = pad_y + header_h + snap8(48 * sy)
            title_h = snap8(424 * sy)
            meta_y = title_y + title_h + snap8(64 * sy)
            meta_h = snap8(480 * sy)
            prog_h = snap8(120 * sy)
            prog_y = snap8(height - pad_y - prog_h)
            return [
                LayoutBox("left_visual_plate", 0, 0, left_w, snap8(height)),
                LayoutBox("silent_spine", left_w, 0, spine_w, snap8(height)),
                LayoutBox("cockpit_header", right_x, pad_y, right_w, header_h),
                LayoutBox("cockpit_title", right_x, title_y, right_w, title_h),
                LayoutBox("cockpit_telemetry", right_x, meta_y, right_w, meta_h),
                LayoutBox("cockpit_timeline", right_x, prog_y, right_w, prog_h),
            ]

        # fullbleed_timeline: 外邊距 160px @ 4K
        margin = max(16, snap8(160 * sx))
        top_h = max(32, snap8(88 * sy))
        tl_w = max(64, snap8(1280 * sx))
        tr_w = max(64, snap8(960 * sx))
        tr_x = snap8(width - margin - tr_w)
        bot_h = max(40, snap8(168 * sy))
        prog_h = max(16, snap8(32 * sy))
        prog_y = snap8(height - margin - prog_h)
        bot_y = prog_y - snap8(24 * sy) - bot_h
        bot_w = max(64, snap8(width - margin * 2))
        return [
            LayoutBox("hud_top_left", margin, margin, tl_w, top_h),
            LayoutBox("hud_top_right", tr_x, margin, tr_w, top_h),
            LayoutBox("hud_bottom_meta", margin, bot_y, bot_w, bot_h),
            LayoutBox("hud_progress_bar", margin, prog_y, bot_w, prog_h),
        ]

    def compose(
        self,
        frame: Any,
        t: float,
        duration: float,
        track_title: str = "UNTITLED SESSION",
        subtitle: str = "AUDIO-REACTIVE GENERATIVE VISUAL",
        bpm: float = 120.0,
        genre: str = "dub_techno",
        module_name: str = "",
        section_name: str = "",
        beat_energy: float = 0.0,
        is_beat: bool = False,
        performer_plate: Optional[Image.Image] = None,
    ) -> Image.Image:
        """
        將 Edition B++ 8px HUD 非破壞性疊加於輸入幀（接收 PIL.Image 或 numpy RGB ndarray，回傳 RGB PIL.Image）
        """
        if isinstance(frame, np.ndarray):
            base_img = Image.fromarray(frame[:, :, :3].astype(np.uint8), mode="RGB")
        elif isinstance(frame, Image.Image):
            base_img = frame.convert("RGB")
        else:
            raise TypeError("frame must be PIL.Image or numpy.ndarray")

        if self.layout_mode == "cockpit_split":
            return self._compose_cockpit_split(
                base_img=base_img,
                t=t,
                duration=duration,
                track_title=track_title,
                subtitle=subtitle,
                bpm=bpm,
                genre=genre,
                module_name=module_name,
                section_name=section_name,
                beat_energy=beat_energy,
                is_beat=is_beat,
                performer_plate=performer_plate,
            )

        return self._compose_fullbleed_timeline(
            base_img=base_img,
            t=t,
            duration=duration,
            track_title=track_title,
            subtitle=subtitle,
            bpm=bpm,
            genre=genre,
            module_name=module_name,
            section_name=section_name,
            beat_energy=beat_energy,
            is_beat=is_beat,
        )

    def _compose_fullbleed_timeline(
        self,
        base_img: Image.Image,
        t: float,
        duration: float,
        track_title: str,
        subtitle: str,
        bpm: float,
        genre: str,
        module_name: str,
        section_name: str,
        beat_energy: float,
        is_beat: bool,
    ) -> Image.Image:
        w, h = base_img.size
        scale = w / 3840.0
        dna = resolve_genre_dna(genre)
        presence = compute_presence_alpha(t, duration, ambient_alpha=dna["ambient_alpha"])
        progress = max(0.0, min(1.0, float(t) / max(1.0, float(duration))))

        boxes = {b.name: b for b in self.get_layout_boxes(w, h)}
        base_np = np.asarray(base_img, dtype=np.float32)
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        def _maybe_draw_scrim(box: LayoutBox, alpha_scale: float) -> None:
            """當局部視覺背景偏亮 (mean luma > 55) 時，於 8px 網格內鋪設 Obsidian Void 暗房襯底確保可讀性"""
            x0, y0 = max(0, box.x), max(0, box.y)
            x1, y1 = min(w, box.x + box.w), min(h, box.y + box.h)
            if x1 <= x0 or y1 <= y0 or alpha_scale <= 0.04:
                return
            region = base_np[y0:y1, x0:x1]
            luma = float(np.mean(0.299 * region[:, :, 0] + 0.587 * region[:, :, 1] + 0.114 * region[:, :, 2]))
            if luma > 55.0:
                scrim_a = int(round(min(215.0, 145.0 + (luma - 55.0) * 0.45) * alpha_scale))
                pad = max(8, snap8(16 * scale))
                sx0, sy0 = max(0, snap8(x0 - pad)), max(0, snap8(y0 - pad // 2))
                sx1, sy1 = min(w - 1, snap8(x1 + pad)), min(h - 1, snap8(y1 + pad // 2))
                draw.rectangle(
                    [sx0, sy0, sx1, sy1],
                    fill=(OBSIDIAN_VOID[0], OBSIDIAN_VOID[1], OBSIDIAN_VOID[2], scrim_a),
                    outline=(CARBON_HAIRLINE[0], CARBON_HAIRLINE[1], CARBON_HAIRLINE[2], min(255, scrim_a)),
                    width=1,
                )

        # 字級依 sqrt(2) 音階等比縮放
        sz_meta = max(12, int(round(TYPE_SCALE["md"] * scale)))
        sz_micro = max(11, int(round(TYPE_SCALE["sm"] * scale)))
        sz_title = max(24, int(round(TYPE_SCALE["xl"] * scale)))

        f_mono = self.fonts.mono(sz_meta)
        f_micro = self.fonts.mono(sz_micro)
        title_clean = normalize_typography(track_title).upper()
        sub_clean = normalize_typography(subtitle)
        f_title = self.fonts.sans(sz_title, light=False, text=title_clean)
        f_sub = self.fonts.sans(sz_meta, light=True, text=sub_clean)

        # ── Top-Left: 系列編號 + 單一朱紅小方標（面積遠小於 0.1%） ──
        tl = boxes["hud_top_left"]
        _maybe_draw_scrim(tl, presence)
        bar_w = max(4, snap8(8 * scale))
        bar_h = max(16, snap8(32 * scale))
        acc_alpha = int(round(255 * max(0.35, presence)))
        draw.rectangle(
            [tl.x, tl.y, tl.x + bar_w, tl.y + bar_h],
            fill=(self.accent_rgb[0], self.accent_rgb[1], self.accent_rgb[2], acc_alpha),
        )
        draw.text(
            (tl.x + bar_w + snap8(16 * scale), tl.y),
            f"{self.cat_id}  //  {self.brand}",
            font=f_mono,
            fill=phosphor_rgba(85.0, presence),
        )
        draw.text(
            (tl.x + bar_w + snap8(16 * scale), tl.y + snap8(40 * scale)),
            dna["archetype"],
            font=f_micro,
            fill=phosphor_rgba(30.0, presence),
        )

        # ── Top-Right: 等寬時間碼 + BPM + 曲風微刻度 ──
        tr = boxes["hud_top_right"]
        _maybe_draw_scrim(tr, presence)
        tc_str = f"{self._fmt_timecode(t)} / {self._fmt_timecode(duration)}   {bpm:.0f} BPM"
        tc_bb = draw.textbbox((0, 0), tc_str, font=f_mono)
        tc_x = tr.x + tr.w - (tc_bb[2] - tc_bb[0])
        draw.text((tc_x, tr.y), tc_str, font=f_mono, fill=phosphor_rgba(55.0, presence))

        # 曲風節拍微刻度（1px 精密點陣，絕不浮誇）
        tick_n = dna["tick_count"]
        beat_dur = 60.0 / max(40.0, float(bpm))
        active_step = int((t / (beat_dur / 4.0)) % tick_n) if dna["motion"] != "beatless_drift" else -1
        tick_step_px = max(8, snap8(24 * scale))
        ticks_total_w = tick_n * tick_step_px
        tx0 = tr.x + tr.w - ticks_total_w
        ty0 = tr.y + snap8(48 * scale)
        tick_h = max(6, int(round(12 * scale)))
        for idx in range(tick_n):
            tx = tx0 + idx * tick_step_px
            is_active = (idx == active_step)
            t_col = (
                (self.accent_rgb[0], self.accent_rgb[1], self.accent_rgb[2], acc_alpha)
                if (is_active and (is_beat or beat_energy > 0.65))
                else phosphor_rgba(55.0 if is_active else 30.0, presence)
            )
            draw.line([(tx, ty0), (tx, ty0 + tick_h)], fill=t_col, width=1)

        # ── Bottom-Left: 曲目主標與模組來源（於 Ambient State 平滑退場） ──
        detail_presence = max(0.0, (presence - dna["ambient_alpha"]) / max(1e-4, 1.0 - dna["ambient_alpha"]))
        if detail_presence > 0.04:
            bm = boxes["hud_bottom_meta"]
            _maybe_draw_scrim(bm, detail_presence)
            draw.text((bm.x, bm.y), title_clean, font=f_title, fill=phosphor_rgba(85.0, detail_presence))
            meta_line = sub_clean
            if module_name:
                meta_line = f"{sub_clean}  //  MOD: {normalize_typography(module_name)[:36]}"
            if section_name:
                meta_line = f"{meta_line}  [{section_name.upper()}]"
            draw.text(
                (bm.x, bm.y + snap8(72 * scale)),
                meta_line,
                font=f_sub,
                fill=phosphor_rgba(55.0, detail_presence),
            )

        # ── Bottom 1px 水平進度髮絲線（沉浸態常駐微光） ──
        pb = boxes["hud_progress_bar"]
        line_y = pb.y + pb.h // 2
        hair_alpha = int(round(255 * max(0.35, presence)))
        draw.line(
            [(pb.x, line_y), (pb.x + pb.w, line_y)],
            fill=(CARBON_HAIRLINE[0], CARBON_HAIRLINE[1], CARBON_HAIRLINE[2], hair_alpha),
            width=1,
        )
        fill_x = pb.x + int(round(pb.w * progress))
        draw.line(
            [(pb.x, line_y), (fill_x, line_y)],
            fill=phosphor_rgba(55.0, max(0.45, presence)),
            width=1,
        )
        # 進度頭單一朱紅微游標
        head_w = max(4, int(round(8 * scale)))
        draw.rectangle(
            [max(pb.x, fill_x - head_w // 2), line_y - 1, min(pb.x + pb.w, fill_x + head_w // 2), line_y + 1],
            fill=(self.accent_rgb[0], self.accent_rgb[1], self.accent_rgb[2], acc_alpha),
        )

        composed = Image.alpha_composite(base_img.convert("RGBA"), overlay)
        return composed.convert("RGB")

    def _compose_cockpit_split(
        self,
        base_img: Image.Image,
        t: float,
        duration: float,
        track_title: str,
        subtitle: str,
        bpm: float,
        genre: str,
        module_name: str,
        section_name: str,
        beat_energy: float,
        is_beat: bool,
        performer_plate: Optional[Image.Image] = None,
    ) -> Image.Image:
        """
        4K 16:9 瑞士國際主義廣播遙測雙欄座艙：
        左 1216px 暗房視覺 + 中 96px 靜默脊線 + 右 2472px 遙測座艙 + 56px 右留白 = 3840px
        """
        w, h = base_img.size
        sx = w / 3840.0
        sy = h / 2160.0
        dna = resolve_genre_dna(genre)
        progress = max(0.0, min(1.0, float(t) / max(1.0, float(duration))))

        canvas = Image.new("RGB", (w, h), OBSIDIAN_VOID)
        draw = ImageDraw.Draw(canvas)
        boxes = {b.name: b for b in self.get_layout_boxes(w, h)}

        # 1. 左側暗房視覺區 (center-crop 至 left_visual_plate)
        lp = boxes["left_visual_plate"]
        src_w, src_h = base_img.size
        tar = lp.w / max(1, lp.h)
        car = src_w / max(1, src_h)
        if car > tar:
            nw = int(round(src_h * tar))
            crop = base_img.crop(((src_w - nw) // 2, 0, (src_w - nw) // 2 + nw, src_h))
        else:
            nh = int(round(src_w / tar))
            crop = base_img.crop((0, (src_h - nh) // 2, src_w, (src_h - nh) // 2 + nh))
        plate = crop.resize((lp.w, lp.h), Image.Resampling.LANCZOS)
        canvas.paste(plate, (lp.x, lp.y))

        # 可選左上角 FIG. I — PERFORMER (272x328 @ x=56, y=280)
        if performer_plate is not None:
            fx, fy = snap8(56 * sx), snap8(280 * sy)
            fw, fh = max(16, snap8(272 * sx)), max(16, snap8(328 * sy))
            p_im = performer_plate.convert("RGB").resize((fw, fh), Image.Resampling.LANCZOS)
            canvas.paste(p_im, (fx, fy))
            draw.rectangle([fx, fy, fx + fw - 1, fy + fh - 1], outline=CARBON_HAIRLINE, width=1)
            f_cap = self.fonts.mono(max(10, int(round(TYPE_SCALE["xs"] * sx))))
            draw.text((fx, fy + fh + snap8(12 * sy)), "FIG. I — PERFORMER", font=f_cap, fill=PHOSPHOR_30)

        # 2. 中央靜默脊線 (1px Carbon Hairline)
        sp = boxes["silent_spine"]
        spine_cx = sp.x + sp.w // 2
        draw.line([(spine_cx, 0), (spine_cx, h)], fill=CARBON_HAIRLINE, width=1)

        # 3. 右側遙測座艙
        hdr = boxes["cockpit_header"]
        ttl = boxes["cockpit_title"]
        tel = boxes["cockpit_telemetry"]
        tml = boxes["cockpit_timeline"]

        f_micro = self.fonts.mono(max(12, int(round(TYPE_SCALE["sm"] * sx))))
        f_meta = self.fonts.mono(max(14, int(round(TYPE_SCALE["md"] * sx))))
        f_lg = self.fonts.sans(max(20, int(round(TYPE_SCALE["lg"] * sx))), light=True, text=subtitle)
        title_clean = normalize_typography(track_title).upper()
        f_hero = self.fonts.sans(max(36, int(round(TYPE_SCALE["3xl"] * sx))), light=False, text=title_clean)

        # Header Block (01)
        bar_w = max(4, snap8(8 * sx))
        bar_h = max(16, snap8(40 * sy))
        draw.rectangle([hdr.x, hdr.y, hdr.x + bar_w, hdr.y + bar_h], fill=self.accent_rgb)
        draw.text((hdr.x + bar_w + snap8(24 * sx), hdr.y), f"{self.cat_id}  //  {self.brand}", font=f_meta, fill=PHOSPHOR_85)
        tc_str = f"{self._fmt_timecode(t)} / {self._fmt_timecode(duration)}"
        tc_w = draw.textbbox((0, 0), tc_str, font=f_meta)[2]
        draw.text((hdr.x + hdr.w - tc_w, hdr.y), tc_str, font=f_meta, fill=PHOSPHOR_55)
        draw.line([(hdr.x, hdr.y + hdr.h - 1), (hdr.x + hdr.w, hdr.y + hdr.h - 1)], fill=CARBON_HAIRLINE, width=1)

        # Title Block (02)
        draw.text((ttl.x, ttl.y), "01 // SESSION ARCHIVE", font=f_micro, fill=PHOSPHOR_30)
        wrapped = knuth_plass_wrap(title_clean, max_chars=(14 if has_cjk(title_clean) else 22))[:2]
        ty = ttl.y + snap8(48 * sy)
        for line in wrapped:
            draw.text((ttl.x, ty), line, font=f_hero, fill=PHOSPHOR_85)
            ty += snap8(112 * sy)
        draw.text((ttl.x, ty + snap8(16 * sy)), normalize_typography(subtitle), font=f_lg, fill=PHOSPHOR_55)
        draw.line([(ttl.x, ttl.y + ttl.h - 1), (ttl.x + ttl.w, ttl.y + ttl.h - 1)], fill=CARBON_HAIRLINE, width=1)

        # Telemetry Grid (03)
        col2_x = tel.x + snap8(tel.w // 2)
        rows = [
            ("02 // TEMPO / GENRE", f"{bpm:.1f} BPM  ·  {genre.upper().replace('_', ' ')}", "03 // DNA ARCHETYPE", dna["archetype"]),
            ("04 // VISUAL MODULE", normalize_typography(module_name or "PROCEDURAL MATRIX")[:28], "05 // SECTION", (section_name or "LIVE").upper()),
        ]
        ry = tel.y + snap8(24 * sy)
        for l_k, l_v, r_k, r_v in rows:
            draw.text((tel.x, ry), l_k, font=f_micro, fill=PHOSPHOR_30)
            draw.text((tel.x, ry + snap8(36 * sy)), l_v, font=f_meta, fill=PHOSPHOR_85)
            draw.text((col2_x, ry), r_k, font=f_micro, fill=PHOSPHOR_30)
            draw.text((col2_x, ry + snap8(36 * sy)), r_v, font=f_meta, fill=PHOSPHOR_55)
            ry += snap8(144 * sy)
        draw.line([(tel.x, tel.y + tel.h - 1), (tel.x + tel.w, tel.y + tel.h - 1)], fill=CARBON_HAIRLINE, width=1)

        # Timeline Progress (04)
        draw.text((tml.x, tml.y), "06 // TIMELINE", font=f_micro, fill=PHOSPHOR_30)
        line_y = tml.y + snap8(56 * sy)
        draw.line([(tml.x, line_y), (tml.x + tml.w, line_y)], fill=CARBON_HAIRLINE, width=1)
        fill_x = tml.x + int(round(tml.w * progress))
        draw.line([(tml.x, line_y), (fill_x, line_y)], fill=PHOSPHOR_55, width=1)
        head_w = max(6, int(round(12 * sx)))
        draw.rectangle(
            [max(tml.x, fill_x - head_w // 2), line_y - 2, min(tml.x + tml.w, fill_x + head_w // 2), line_y + 2],
            fill=self.accent_rgb if (is_beat or beat_energy > 0.3) else PHOSPHOR_85,
        )
        draw.text((tml.x, tml.y + snap8(80 * sy)), "EDITION B++  //  8PX GRID LOCKED", font=f_micro, fill=PHOSPHOR_30)

        return canvas
