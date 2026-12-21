# -*- coding: utf-8 -*-
"""
Edition B++ Cover & Avatar Bridge (Layer 3)
===========================================
非破壞性薄封裝層：直接複用全域 Skill 內建的 0% AI 生圖程式化渲染器
`~/.gemini/config/skills/uncler-m-swiss-edition-bpp/scripts/render_edition_bpp_cover.py`，
並整合 `swiss_edition_bpp_hud.lint_rendered_frame()` 提供結構化 QA 回報，供：
1. `main.py` 4K MV 渲染完成後自動輸出 `{stem}_cover_bpp.jpg`
2. `youtube_uploader_engine.py` 優先採用已通過 QA 的 Edition B++ 封面
3. `visual_studio.py` 單模組樣張輸出與 `three_direction_cover_generator.py` 並排比較
"""

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import numpy as np
from PIL import Image

from swiss_edition_bpp_hud import lint_rendered_frame, normalize_typography

DEFAULT_CLI_PATH = os.path.expanduser(
    "~/.gemini/config/skills/uncler-m-swiss-edition-bpp/scripts/render_edition_bpp_cover.py"
)


def resolve_cover_cli_path(cli_path: Optional[str] = None) -> Path:
    """解析全域 Edition B++ 封面 CLI 腳本路徑"""
    candidate = cli_path or os.environ.get("EDITION_BPP_COVER_CLI") or DEFAULT_CLI_PATH
    return Path(candidate).expanduser().resolve()


def split_cover_title(raw_title: str, max_line1: int = 11, max_line2: int = 15) -> Tuple[str, str]:
    """
    將曲名均衡拆分為符合 Edition B++ 1280x720 左欄寬度 (600px) 的兩行大標 (96px + 64px)。
    - 避免長單詞衝撞右側 688px 暗房底圖邊界
    - 自動清除不支援的西文字形箭頭
    """
    clean = normalize_typography(raw_title or "UNTITLED SESSION").upper()
    clean = re.sub(r"[|_]+", " ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    words = clean.split()
    if not words:
        return ("UNTITLED", "SESSION")
    if len(words) == 1:
        w = words[0]
        if len(w) <= max_line1:
            return (w, "4K EDITION")
        return (w[:max_line1], w[max_line1:max_line1 + max_line2] or "EDITION")

    line1_words = []
    idx = 0
    while idx < len(words):
        cand = " ".join(line1_words + [words[idx]])
        if line1_words and len(cand) > max_line1:
            break
        line1_words.append(words[idx])
        idx += 1
        if len(cand) >= max_line1 - 2 and idx < len(words):
            break

    line1 = " ".join(line1_words)[:max_line1].strip()
    rest = " ".join(words[idx:]).strip()
    if not rest:
        rest = "AUDIO-VISUAL"
    line2 = rest[:max_line2].strip()
    return (line1, line2)


def format_duration_min(duration_sec: float) -> str:
    s = max(0, int(round(float(duration_sec))))
    return f"{s // 60:02d}:{s % 60:02d} MIN"


def render_edition_bpp_cover(
    source_path: str,
    out_path: str,
    track_title: str = "UNTITLED SESSION",
    title1: Optional[str] = None,
    title2: Optional[str] = None,
    subtitle: str = "4K Audio-Reactive Generative Visual",
    cat_id: str = "UM-01",
    brand: str = "UNCLER M ARCHIVE",
    duration_sec: Optional[float] = None,
    duration_label: Optional[str] = None,
    eyebrow: str = "SESSION 01  ·  AUDIO-VISUAL MASTER",
    bpm: float = 120.0,
    genre: str = "DUB TECHNO",
    visual_engine: str = "P5.JS AUDIO-REACTIVE",
    mastering: str = "4K UHD · EBU R128",
    curation: str = "UNCLER M // B++",
    fig: str = "01",
    plate_caption: str = "REAL-TIME GENERATIVE FRAME",
    accent: str = "#FF3B00",
    saturation: float = 0.32,
    cli_path: Optional[str] = None,
    python_executable: Optional[str] = None,
    timeout_sec: int = 90,
) -> Dict[str, Any]:
    """
    呼叫全域 `render_edition_bpp_cover.py cover` 產出 1280x720 YouTube Edition B++ 封面，
    並以 `lint_rendered_frame(mode="thumbnail")` 執行像素 QA 檢核。
    """
    script = resolve_cover_cli_path(cli_path)
    if not script.exists():
        return {
            "ok": False,
            "error": f"Global Edition B++ cover CLI not found: {script}",
            "out_path": out_path,
        }

    src = Path(source_path).expanduser().resolve()
    if not src.exists():
        return {
            "ok": False,
            "error": f"Source video/image not found: {src}",
            "out_path": out_path,
        }

    auto_t1, auto_t2 = split_cover_title(track_title)
    final_t1 = (title1 or auto_t1).strip()
    final_t2 = (title2 or auto_t2).strip()
    dur_str = duration_label or (format_duration_min(duration_sec) if duration_sec is not None else "04:00 MIN")
    genre_clean = str(genre or "ELECTRONIC").replace("_", " ").strip().upper()
    tl_str = f"{bpm:.0f} BPM · {genre_clean}"

    out_resolved = str(Path(out_path).expanduser().resolve())
    os.makedirs(os.path.dirname(out_resolved), exist_ok=True)

    py_bin = python_executable or sys.executable
    cmd = [
        py_bin,
        str(script),
        "cover",
        "--source", str(src),
        "--out", out_resolved,
        "--cat-id", str(cat_id),
        "--brand", str(brand),
        "--duration", dur_str,
        "--eyebrow", str(eyebrow),
        "--title1", final_t1,
        "--title2", final_t2,
        "--subtitle", normalize_typography(subtitle),
        "--tl", tl_str,
        "--tr", str(visual_engine),
        "--bl", str(mastering),
        "--br", str(curation),
        "--fig", str(fig),
        "--plate-caption", str(plate_caption),
        "--accent", str(accent),
        "--saturation", f"{float(saturation):.3f}",
    ]

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_sec)
    if proc.returncode != 0 or not os.path.exists(out_resolved):
        return {
            "ok": False,
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "command": cmd,
            "out_path": out_resolved,
        }

    img = Image.open(out_resolved).convert("RGB")
    qa = lint_rendered_frame(np.asarray(img), mode="thumbnail", accent_hex=accent, is_bgr=False)
    size_bytes = os.path.getsize(out_resolved)

    return {
        "ok": True,
        "out_path": out_resolved,
        "resolution": f"{img.width}x{img.height}",
        "size_bytes": size_bytes,
        "youtube_under_2mb": size_bytes < (2 * 1024 * 1024),
        "qa": qa,
        "stdout": proc.stdout.strip(),
        "stderr": proc.stderr.strip(),
        "command": cmd,
    }


def render_edition_bpp_avatar(
    monogram: str,
    label: str,
    out_path: str,
    accent: str = "#FF3B00",
    cli_path: Optional[str] = None,
    python_executable: Optional[str] = None,
    timeout_sec: int = 30,
) -> Dict[str, Any]:
    """呼叫全域 `render_edition_bpp_cover.py avatar` 產出 1080x1080 瑞士暗房頭像"""
    script = resolve_cover_cli_path(cli_path)
    if not script.exists():
        return {"ok": False, "error": f"Global Edition B++ cover CLI not found: {script}", "out_path": out_path}

    out_resolved = str(Path(out_path).expanduser().resolve())
    os.makedirs(os.path.dirname(out_resolved), exist_ok=True)
    py_bin = python_executable or sys.executable
    cmd = [
        py_bin,
        str(script),
        "avatar",
        "--monogram", str(monogram),
        "--label", str(label),
        "--out", out_resolved,
        "--accent", str(accent),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_sec)
    if proc.returncode != 0 or not os.path.exists(out_resolved):
        return {
            "ok": False,
            "returncode": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "out_path": out_resolved,
        }
    img = Image.open(out_resolved).convert("RGB")
    qa = lint_rendered_frame(np.asarray(img), mode="thumbnail", accent_hex=accent, is_bgr=False)
    return {
        "ok": True,
        "out_path": out_resolved,
        "resolution": f"{img.width}x{img.height}",
        "qa": qa,
        "stdout": proc.stdout.strip(),
    }
