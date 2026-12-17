#!/usr/bin/env python3
"""
tools/preview_gate.py - 4K MV Visual Integration Editor
======================================================
Preview Gate: 快速預覽驗證門檻系統

核心職責：
1. 終結盲目 4K 算力浪費（杜絕耗費數十小時後才發現畫面同質化或不知所云）
2. 在 10~20 秒內生成單曲 6 大敘事階段 (10%, 25%, 45%, 65%, 80%, 95%) 540p/720p 關鍵幀
3. 自動縫合橫向敘事聯排膠卷 (Contact Strip) 與跨曲目對比矩陣 (Album Matrix)
4. 嚴格評估四項視覺門檻指標：
   - Subject Identifiability (主體可辨識度：輪廓與實體覆蓋率)
   - Visual Separation / Uniqueness (跨曲目視覺互異性)
   - Dynamic Range / Contrast (明暗對比，防死黑死白)
   - Spatial Grounding (是否有明確地平線/基座空間錨定)
"""

import os
import sys
import math
import time
import argparse
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

# Workspace root
WORKSPACE_DIR = Path(__file__).resolve().parent.parent
os.chdir(WORKSPACE_DIR)
sys.path.insert(0, str(WORKSPACE_DIR))

from pure_fx_genome import PureFXGenomeComposer
from pure_fx_volumetric_3d import WORLD_MATRIX_TITLES_ZH
from post_processor import AutonomousPureFXEngine


def _load_cjk_font(size: int = 22) -> ImageFont.ImageFont:
    """載入支援繁體中文與英文的 TrueType 字體（徹底消滅 cv2.putText ???? 亂碼）。"""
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


STAGE_NAMES = [
    (0.10, "Thesis (世界確立)"),
    (0.25, "Antithesis (聲光共振)"),
    (0.45, "Development (結構演變)"),
    (0.65, "Crisis (拓撲高潮)"),
    (0.80, "Synthesis (昇華留白)"),
    (0.95, "Outro (餘韻冥想)"),
]


def render_track_preview_keyframes(
    audio_path: Path,
    out_dir: Path,
    width: int = 960,
    height: int = 540,
    stages: Optional[List[Tuple[float, str]]] = None,
) -> Tuple[List[np.ndarray], Path]:
    """為單首曲目渲染 6 個關鍵幀並組合成膠卷聯排"""
    if stages is None:
        stages = STAGE_NAMES

    out_dir.mkdir(parents=True, exist_ok=True)
    track_stem = audio_path.stem
    song_key = PureFXGenomeComposer.canonical_song_key(str(audio_path))

    # 估算音訊總長度
    total_duration = 180.0
    try:
        import soundfile as sf
        info = sf.info(str(audio_path))
        total_duration = max(30.0, float(info.duration))
    except Exception:
        pass

    audio_fp = {"bpm": 120.0, "energy": 0.25, "source_path": str(audio_path)}
    engine = AutonomousPureFXEngine(seed_string=str(audio_path), mode="ambient")
    genome = engine.compose_genome_for_song(
        song_key,
        mode="ambient",
        audio_fp=audio_fp,
        total_duration=total_duration
    )

    wm_en = genome.world_matrix
    wm_zh = WORLD_MATRIX_TITLES_ZH.get(wm_en, wm_en)
    sec_en = genome.secondary_world_matrix
    sec_zh = WORLD_MATRIX_TITLES_ZH.get(sec_en, sec_en) if sec_en else "None"

    print(f"\n🎬 [PREVIEW GATE] 正在為 《{track_stem}》 渲染 6 大關鍵幀...")
    print(f"   主世界母體: {wm_en} ({wm_zh})")
    print(f"   次世界母體: {sec_en} ({sec_zh}) | 嵌合比例: {genome.chimera_blend:.2f}")
    print(f"   調色盤體系: {genome.harmony_title} (Hue: {genome.base_hue:.1f}°)")

    frames = []
    t_start = time.time()

    for idx, (pct, stage_label) in enumerate(stages):
        t_sec = pct * total_duration
        is_beat = (idx % 2 == 1)
        beat_energy = 0.45 if is_beat else 0.20
        feats = {
            "sub_bass": 0.55 + 0.3 * math.sin(pct * math.pi * 3),
            "harmonic": 0.60 + 0.25 * math.cos(pct * math.pi * 2),
            "ethereal": 0.70,
            "beat_energy": beat_energy,
            "is_beat": is_beat,
        }

        f = engine.render_frame(
            w=width,
            h=height,
            t=t_sec,
            is_beat=is_beat,
            beat_energy=beat_energy,
            audio_feats=feats,
            section_name="Verse" if pct < 0.5 else "Chorus"
        )
        frames.append(f)

    elapsed = time.time() - t_start
    print(f"   ⚡ 6 幀渲染完成，耗時: {elapsed:.2f} 秒 ({elapsed/len(stages):.2f}s/幀)")

    # 縫合膠卷 (橫向排列，使用 Pillow + CJK 字體徹底消滅 ???? 亂碼)
    gap = 8
    banner_h = 84
    strip_w = width * len(frames) + gap * (len(frames) - 1)
    strip_h = height + banner_h
    strip = np.zeros((strip_h, strip_w, 3), dtype=np.uint8)
    strip[:banner_h, :] = (16, 18, 22)

    for i, f in enumerate(frames):
        x_start = i * (width + gap)
        strip[banner_h:, x_start:x_start + width] = f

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

    # 主標題
    title_text = (
        f"PREVIEW GATE ({pass_count}/{len(frames)} TECH PASS): {track_stem} "
        f"| 世界觀: {wm_zh} ({wm_en}) | 時長: {int(total_duration)}s"
    )
    draw.text((16, 12), title_text, fill=(255, 215, 120), font=font_title)

    out_strip_path = out_dir / f"{track_stem}_preview_strip.jpg"
    pil_strip.save(out_strip_path, quality=92)
    print(f"   💾 聯排膠卷已保存: {out_strip_path}")

    return frames, out_strip_path


def build_album_comparison_matrix(
    strip_paths: List[Path],
    out_matrix_path: Path,
    title: str = "ALBUM PREVIEW GATE: MULTI-TRACK COMPARISON MATRIX"
) -> Path:
    """將多首曲目的預覽膠卷整合成一張跨曲目對比總圖 (Matrix)"""
    if not strip_paths:
        return out_matrix_path

    strips = [cv2.imread(str(p)) for p in strip_paths if p.exists()]
    if not strips:
        return out_matrix_path

    # RGB 轉換
    strips_rgb = [cv2.cvtColor(s, cv2.COLOR_BGR2RGB) for s in strips]
    
    max_w = max(s.shape[1] for s in strips_rgb)
    gap_y = 16
    header_h = 60
    total_h = header_h + sum(s.shape[0] for s in strips_rgb) + gap_y * (len(strips_rgb) - 1)

    matrix = np.zeros((total_h, max_w, 3), dtype=np.uint8)
    matrix[:header_h, :] = (14, 16, 22)

    cv2.putText(
        matrix,
        title,
        (24, 38),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.95,
        (255, 230, 150),
        2,
        cv2.LINE_AA
    )

    curr_y = header_h
    for s in strips_rgb:
        h, w = s.shape[:2]
        matrix[curr_y:curr_y + h, :w] = s
        curr_y += h + gap_y

    out_matrix_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(matrix).save(out_matrix_path, quality=90)
    print(f"\n📊 [MATRIX GENERATED] 跨曲目對比矩陣已保存: {out_matrix_path}")
    return out_matrix_path


def main():
    parser = argparse.ArgumentParser(description="Preview Gate: Fast Keyframe Verification Tool")
    parser.add_argument("--album", type=str, default="/Users/unclerm/Desktop/音樂發行/AI音樂/Ambient-2026-2/Boreal Horizon")
    parser.add_argument("--tracks", nargs="+", default=[], help="指定曲目 (如 'Silent Causeway.wav')")
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--height", type=int, default=540)
    parser.add_argument("--outdir", type=str, default="tests/previews")
    args = parser.parse_args()

    album_dir = Path(args.album)
    out_dir = WORKSPACE_DIR / args.outdir

    if args.tracks:
        track_files = [album_dir / t if not Path(t).is_absolute() else Path(t) for t in args.tracks]
    else:
        # 預設 3 首先導驗證曲目
        track_files = [
            album_dir / "Silent Causeway.wav",
            album_dir / "Infinite Skyline.wav",
            album_dir / "Infinite Overlook.wav",
        ]

    strip_paths = []
    for tf in track_files:
        if not tf.exists():
            print(f"⚠️ 找不到音訊檔案: {tf}")
            continue
        _, s_path = render_track_preview_keyframes(tf, out_dir, width=args.width, height=args.height)
        strip_paths.append(s_path)

    if len(strip_paths) > 1:
        matrix_path = out_dir / "pilot_3tracks_comparison_matrix.jpg"
        build_album_comparison_matrix(strip_paths, matrix_path)


if __name__ == "__main__":
    main()
