#!/usr/bin/env python3
"""
tools/preview_gate.py - 4K MV Visual Integration Editor (v3.0)
==============================================================
Preview Gate: 視覺模組與母帶出片前 6 格預覽把關帶生成器
- 採用 Pillow + CJK TrueType 字體徹底消滅 OpenCV `????` 亂碼
- 針對真實 WebGL/p5.js/影片抽樣影格計算客觀像素遙測（亮度、對比、邊緣密度、黑屏警告）
- 支援單曲 6 格聯排膠卷 (Contact Strip) 與跨曲目對比矩陣 (Album Matrix)
"""

import os
import sys
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))

STAGE_NAMES = [
    (0.10, "Thesis (世界確立)"),
    (0.25, "Antithesis (聲光共振)"),
    (0.45, "Development (結構演變)"),
    (0.65, "Crisis (拓撲高潮)"),
    (0.80, "Synthesis (昇華留白)"),
    (0.95, "Outro (餘韻冥想)"),
]


def _load_cjk_font(size: int = 22) -> ImageFont.ImageFont:
    """載入支援繁體中文與英文的 TrueType 字體。"""
    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
    ]
    zh_font_dir = WORKSPACE_DIR / "font" / "Chinese"
    if zh_font_dir.exists():
        for ext in ("*.ttf", "*.otf", "*.ttc"):
            for p in sorted(zh_font_dir.glob(ext))[:5]:
                candidates.insert(0, str(p))
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _compute_frame_gate_metrics(frame_rgb: np.ndarray) -> dict:
    """計算單幀客觀像素技術指標（亮度均值、動態對比、邊緣密度、黑屏警告）。"""
    gray = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2GRAY)
    mean_luma = float(np.mean(gray))
    std_luma = float(np.std(gray))
    edges = cv2.Canny(gray, 50, 150)
    edge_ratio = float(np.mean(edges > 0))
    is_black = mean_luma < 8.0 and std_luma < 6.0
    return {
        "mean_luma": round(mean_luma, 1),
        "std_luma": round(std_luma, 1),
        "edge_pct": round(edge_ratio * 100.0, 1),
        "pass": (not is_black) and std_luma >= 12.0,
    }


def build_contact_strip_from_frames(
    frames: List[np.ndarray],
    track_stem: str,
    out_dir: Path,
    world_label: str = "WebGL / p5.js Module Pipeline",
    total_duration: float = 180.0,
    stages: Optional[List[Tuple[float, str]]] = None,
) -> Path:
    """將一組 RGB 關鍵幀組合成附有 CJK 標題與客觀像素遙測的聯排預覽帶。"""
    if not frames:
        raise ValueError("frames 不可為空")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if stages is None:
        stages = STAGE_NAMES[: len(frames)]

    height, width = frames[0].shape[:2]
    gap = 8
    banner_h = 84
    strip_w = width * len(frames) + gap * (len(frames) - 1)
    strip_h = height + banner_h
    strip = np.zeros((strip_h, strip_w, 3), dtype=np.uint8)
    strip[:banner_h, :] = (16, 18, 22)

    for i, f in enumerate(frames):
        x_start = i * (width + gap)
        if f.shape[:2] != (height, width):
            f = cv2.resize(f, (width, height), interpolation=cv2.INTER_AREA)
        strip[banner_h:, x_start : x_start + width] = f

    pil_strip = Image.fromarray(strip)
    draw = ImageDraw.Draw(pil_strip)
    font_title = _load_cjk_font(22)
    font_label = _load_cjk_font(17)

    pass_count = 0
    for i, (f, (pct, stage_label)) in enumerate(zip(frames, stages)):
        x_start = i * (width + gap)
        metrics = _compute_frame_gate_metrics(f)
        if metrics["pass"]:
            pass_count += 1
        t_sec = int(pct * total_duration)
        min_sec = f"{t_sec // 60}:{t_sec % 60:02d}"
        gate_tag = "PASS" if metrics["pass"] else "WARN"
        tag_color = (110, 231, 183) if metrics["pass"] else (248, 113, 113)
        label_text = (
            f"[{pct*100:.0f}% | {min_sec}] {stage_label}  "
            f"| Y={metrics['mean_luma']} σ={metrics['std_luma']} Edge={metrics['edge_pct']}% [{gate_tag}]"
        )
        draw.text((x_start + 14, 48), label_text, fill=tag_color, font=font_label)

    title_text = (
        f"PREVIEW GATE ({pass_count}/{len(frames)} TECH PASS): {track_stem} "
        f"| 視覺管線: {world_label} | 時長: {int(total_duration)}s"
    )
    draw.text((16, 12), title_text, fill=(255, 215, 120), font=font_title)

    out_strip_path = out_dir / f"{track_stem}_preview_strip.jpg"
    pil_strip.save(out_strip_path, quality=92)
    return out_strip_path


def build_album_comparison_matrix(
    strip_paths: List[Path],
    out_matrix_path: Path,
    title: str = "ALBUM PREVIEW GATE: MULTI-TRACK COMPARISON MATRIX",
) -> Path:
    """將多首曲目的預覽膠卷整合成一張跨曲目對比總圖 (Matrix)。"""
    strips = [cv2.imread(str(p)) for p in strip_paths if Path(p).exists()]
    if not strips:
        return out_matrix_path

    strips_rgb = [cv2.cvtColor(s, cv2.COLOR_BGR2RGB) for s in strips]
    max_w = max(s.shape[1] for s in strips_rgb)
    gap_y = 16
    header_h = 60
    total_h = header_h + sum(s.shape[0] for s in strips_rgb) + gap_y * (len(strips_rgb) - 1)

    matrix = np.zeros((total_h, max_w, 3), dtype=np.uint8)
    matrix[:header_h, :] = (12, 14, 18)

    y_cur = header_h
    for s in strips_rgb:
        h, w = s.shape[:2]
        matrix[y_cur : y_cur + h, :w] = s
        y_cur += h + gap_y

    pil_mat = Image.fromarray(matrix)
    draw = ImageDraw.Draw(pil_mat)
    draw.text((18, 16), title, fill=(255, 215, 120), font=_load_cjk_font(24))
    Path(out_matrix_path).parent.mkdir(parents=True, exist_ok=True)
    pil_mat.save(out_matrix_path, quality=92)
    return out_matrix_path
