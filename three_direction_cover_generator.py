# -*- coding: utf-8 -*-
"""
SAVAP 4K MV Three-Direction Anti-Slop Cover & Social Card Generator
====================================================================
融合八大開源審美技能 (huashu-design「100% 三方向初稿門」、swiss-editorial-typography、
frontend-design 八大極端錨點、claude-artisan 199 流派 Token 與 hallmark/impeccable 反 AI 味鐵律)：

針對任何 4K MV 曲目、YouTube 16:9 封面 (1920x1080) 或 Shorts 9:16 垂直圖卡 (1080x1920)，
一次生成三種截然不同美學家族的生產級作品：
1. Direction A — [Swiss International Grid] (瑞士國際主義 12 欄非對稱網格 × 0px 直角 × 潘通瑞士紅 #C8102E)
2. Direction B — [Tarkovsky Cinematic Auteur] (塔可夫斯基電影劇照 × 70% 極致呼吸負空間 × Oklab 香檳金微排印)
3. Direction C — [Industrial Terminal Brutalist] (工業粗野主義 × 等寬遙測數據矩陣 × 螢光信號橙 #FF4F00 / 酸檸綠 #C6FF4A)

同時提供：
- 獨立 HTML 母版與六格/三向並排比較方向板 (`direction_board.html`)
- 高精度 OpenCV / PIL 原生光柵化 PNG 輸出 (零瀏覽器依賴亦能秒級批次渲染)
"""

import os
import math
import json
import base64
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
import numpy as np
from PIL import Image, ImageDraw, ImageFont

try:
    import cv2
except ImportError:
    cv2 = None


class ThreeDirectionCoverGenerator:
    """花叔三方向門 × 反 AI 味 4K/FHD 封面與 Shorts 圖卡生成引擎"""

    DIRECTIONS_META = {
        "swiss_grid": {
            "id": "swiss_grid",
            "title": "Direction A // Swiss International Grid",
            "anchor": "Swiss Editorial (Josef Müller-Brockmann 12-Col Asymmetric)",
            "bg_hex": "#050505",
            "fg_hex": "#FFFFFF",
            "accent_hex": "#C8102E",
            "muted_hex": "#8B949E",
            "desc": "零圓角直角幾何、12 欄非對稱分割、瑞士十字準星、極端字級反差"
        },
        "tarkovsky_auteur": {
            "id": "tarkovsky_auteur",
            "title": "Direction B // Tarkovsky Cinematic Auteur",
            "anchor": "Cinematic Dark / Organic Auteur (70% Negative Space & Chiaroscuro)",
            "bg_hex": "#0B0D10",
            "fg_hex": "#F4F1EA",
            "accent_hex": "#D4A359",
            "muted_hex": "#7D8490",
            "desc": "滿版黃金幀暗角雕塑、低地平線留白、古典人文襯線標題與克制元數據"
        },
        "industrial_brutalist": {
            "id": "industrial_brutalist",
            "title": "Direction C // Industrial Terminal Brutalist",
            "anchor": "Industrial / Neon Brutalist (Hard Offset & Tabular Telemetry)",
            "bg_hex": "#000000",
            "fg_hex": "#F2F4F8",
            "accent_hex": "#FF4F00",
            "muted_hex": "#6E7681",
            "desc": "全等寬遙測字體、硬邊撞色色塊、1px 裸露工程網格與聲學頻譜指紋"
        }
    }

    @staticmethod
    def _hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
        h = hex_str.lstrip("#")
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))

    @staticmethod
    def _load_font(size: int, mono: bool = False, serif: bool = False) -> ImageFont.FreeTypeFont:
        """優先載入 macOS 高品質系統字體 (PingFang TC / Helvetica Neue / SF Mono / Georgia)"""
        candidates = []
        if mono:
            candidates = [
                "/System/Library/Fonts/SFNSMono.ttf",
                "/System/Library/Fonts/Menlo.ttc",
                "/System/Library/Fonts/Monaco.ttf",
                "/Library/Fonts/JetBrainsMono-Regular.ttf",
            ]
        elif serif:
            candidates = [
                "/System/Library/Fonts/Supplemental/Georgia.ttf",
                "/System/Library/Fonts/NewYork.ttf",
                "/System/Library/Fonts/Songti.ttc",
            ]
        else:
            candidates = [
                "/System/Library/Fonts/PingFang.ttc",
                "/System/Library/Fonts/HelveticaNeue.ttc",
                "/System/Library/Fonts/SFNS.ttf",
            ]

        for fp in candidates:
            if os.path.exists(fp):
                try:
                    return ImageFont.truetype(fp, size)
                except Exception:
                    continue
        return ImageFont.load_default()

    @classmethod
    def _prepare_background_frame(
        cls,
        bg_image_path: Optional[str],
        width: int,
        height: int,
        tint_rgb: Tuple[int, int, int] = (8, 10, 14),
        darken: float = 0.45
    ) -> Image.Image:
        """載入並裁切黃金幀背景，若無底圖則生成高質感程序化暗場紋理（絕不使用紫青漸層）"""
        if bg_image_path and os.path.exists(bg_image_path):
            try:
                img = Image.open(bg_image_path).convert("RGB")
                src_w, src_h = img.size
                target_ratio = width / height
                src_ratio = src_w / max(1, src_h)
                if src_ratio > target_ratio:
                    new_w = int(src_h * target_ratio)
                    left = (src_w - new_w) // 2
                    img = img.crop((left, 0, left + new_w, src_h))
                else:
                    new_h = int(src_w / target_ratio)
                    top = (src_h - new_h) // 2
                    img = img.crop((0, top, src_w, top + new_h))
                img = img.resize((width, height), Image.Resampling.LANCZOS)
                arr = np.array(img, dtype=np.float32) * (1.0 - darken)
                return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
            except Exception:
                pass

        # 程序化深邃膠片暗場底圖
        y_grid, x_grid = np.mgrid[0:height, 0:width].astype(np.float32)
        cx, cy = width * 0.5, height * 0.45
        dist = np.sqrt(((x_grid - cx) / width) ** 2 + ((y_grid - cy) / height) ** 2)
        vignette = np.clip(1.0 - dist * 0.95, 0.25, 1.0)

        rng = np.random.default_rng(42)
        grain = rng.normal(0.0, 3.2, (height, width)).astype(np.float32)

        canvas = np.zeros((height, width, 3), dtype=np.float32)
        for c in range(3):
            canvas[:, :, c] = np.clip(tint_rgb[c] * vignette * 2.2 + grain, 4, 245)
        return Image.fromarray(canvas.astype(np.uint8))

    @classmethod
    def render_direction_png(
        cls,
        direction_id: str,
        track_title: str,
        subtitle: str = "4K UHD PROCEDURAL AUDIO-VISUAL SUITE",
        bpm: float = 124.0,
        genre: str = "AMBIENT / TECHNO",
        dover_score: float = 91.4,
        aspect: str = "16:9",
        bg_image_path: Optional[str] = None,
        out_path: str = "cover_out.png"
    ) -> str:
        """
        為指定方向渲染高解析度 PNG 封面 (16:9 為 1920x1080，9:16 為 1080x1920)
        """
        width, height = (1920, 1080) if aspect == "16:9" else (1080, 1920)
        meta = cls.DIRECTIONS_META.get(direction_id, cls.DIRECTIONS_META["swiss_grid"])
        bg_rgb = cls._hex_to_rgb(meta["bg_hex"])
        fg_rgb = cls._hex_to_rgb(meta["fg_hex"])
        acc_rgb = cls._hex_to_rgb(meta["accent_hex"])
        mut_rgb = cls._hex_to_rgb(meta["muted_hex"])

        clean_title = (track_title or "UNTITLED MASTER").strip().upper()
        if len(clean_title) > 28:
            clean_title = clean_title[:28].rstrip()

        font_hero = cls._load_font(86 if aspect == "16:9" else 72, mono=(direction_id == "industrial_brutalist"), serif=(direction_id == "tarkovsky_auteur"))
        font_h2 = cls._load_font(34, mono=(direction_id == "industrial_brutalist"))
        font_mono = cls._load_font(22, mono=True)
        font_micro = cls._load_font(18, mono=True)

        if direction_id == "swiss_grid":
            img = cls._prepare_background_frame(bg_image_path, width, height, tint_rgb=(10, 10, 12), darken=0.55)
            draw = ImageDraw.Draw(img)
            pad = 64
            # 頂部瑞士紅粗橫樑 + 1px 白線
            draw.rectangle([pad, pad, width - pad, pad + 8], fill=acc_rgb)
            draw.line([pad, pad + 24, width - pad, pad + 24], fill=fg_rgb, width=2)

            # 瑞士十字對準標記 (+)
            for cx, cy in [(pad, height - pad), (width - pad, height - pad), (width - pad, pad + 48)]:
                draw.line([cx - 10, cy, cx + 10, cy], fill=acc_rgb, width=2)
                draw.line([cx, cy - 10, cx, cy + 10], fill=acc_rgb, width=2)

            # 左側 1~8 欄：黑底實心塊 + 左側瑞士紅線
            box_top = height - 390
            box_right = int(width * 0.64)
            draw.rectangle([pad, box_top, box_right, height - pad - 24], fill=bg_rgb, outline=fg_rgb, width=1)
            draw.rectangle([pad, box_top, pad + 10, height - pad - 24], fill=acc_rgb)

            draw.text((pad + 36, box_top + 28), f"[ + SWISS EDITORIAL // SAVAP 4K MASTER + ]", fill=acc_rgb, font=font_micro)
            draw.text((pad + 36, box_top + 68), clean_title[:18], fill=fg_rgb, font=font_hero)
            if len(clean_title) > 18:
                draw.text((pad + 36, box_top + 168), clean_title[18:36], fill=fg_rgb, font=font_h2)
            draw.text((pad + 36, height - pad - 76), subtitle, fill=mut_rgb, font=font_mono)

            # 右側 9~12 欄：技術規格索引表
            idx_left = box_right + 24
            draw.rectangle([idx_left, box_top, width - pad, height - pad - 24], fill=bg_rgb, outline=fg_rgb, width=1)
            specs = [
                ("01 / GENRE", genre[:18].upper()),
                ("02 / TEMPO", f"{bpm:.1f} BPM"),
                ("03 / FORMAT", "3840x2160 UHD"),
                ("04 / QC GRADE", f"DOVER {dover_score:.1f} / S")
            ]
            row_h = (height - pad - 24 - box_top) // 4
            for i, (k, v) in enumerate(specs):
                ry = box_top + i * row_h
                if i > 0:
                    draw.line([idx_left, ry, width - pad, ry], fill=(60, 64, 72), width=1)
                draw.text((idx_left + 20, ry + 18), k, fill=acc_rgb, font=font_micro)
                draw.text((idx_left + 170, ry + 18), v, fill=fg_rgb, font=font_mono)

        elif direction_id == "tarkovsky_auteur":
            # 塔可夫斯基電影劇照風：保留最大畫面呼吸感，底部低地平線人文襯線排印
            img = cls._prepare_background_frame(bg_image_path, width, height, tint_rgb=(16, 20, 26), darken=0.28)
            draw = ImageDraw.Draw(img)
            pad = 84
            # 上下電影遮幅細框線
            draw.line([pad, pad, width - pad, pad], fill=acc_rgb, width=1)
            draw.line([pad, height - pad, width - pad, height - pad], fill=acc_rgb, width=1)

            draw.text((pad, pad + 20), f"AUTEUR EDITION // {genre.upper()}", fill=acc_rgb, font=font_micro)
            draw.text((width - pad - 280, pad + 20), f"4K UHD // {bpm:.0f} BPM", fill=fg_rgb, font=font_micro)

            # 底部三分之一處：沉穩襯線大標題
            y_title = height - pad - 210
            draw.rectangle([pad, y_title - 24, width - pad, height - pad - 16], fill=(11, 13, 16))
            draw.line([pad, y_title - 24, pad + 180, y_title - 24], fill=acc_rgb, width=3)
            draw.text((pad + 28, y_title + 4), clean_title[:20], fill=fg_rgb, font=font_hero)
            draw.text((pad + 28, y_title + 112), f"{subtitle}   |   STUDIO QC {dover_score:.1f}", fill=acc_rgb, font=font_mono)

        else:
            # Direction C: Industrial Terminal Brutalist
            img = cls._prepare_background_frame(bg_image_path, width, height, tint_rgb=(6, 8, 10), darken=0.50)
            draw = ImageDraw.Draw(img)
            pad = 56
            # 硬邊偏移陰影框 (Brutalist 8px hard offset)
            card_box = [pad, height - 360, width - pad - 12, height - pad - 12]
            shadow_box = [card_box[0] + 10, card_box[1] + 10, card_box[2] + 10, card_box[3] + 10]
            draw.rectangle(shadow_box, fill=acc_rgb)
            draw.rectangle(card_box, fill=(0, 0, 0), outline=fg_rgb, width=2)

            # 頂部工業狀態帶
            draw.rectangle([pad, pad, width - pad, pad + 48], fill=(0, 0, 0), outline=fg_rgb, width=2)
            draw.rectangle([pad, pad, pad + 180, pad + 48], fill=acc_rgb)
            draw.text((pad + 18, pad + 12), "SAVAP // 4K", fill=(0, 0, 0), font=font_mono)
            draw.text((pad + 204, pad + 12), f"TELEMETRY LOCKED   BPM:{bpm:.1f}   DOVER:{dover_score:.1f}   GENRE:{genre[:16].upper()}", fill=fg_rgb, font=font_mono)

            draw.text((card_box[0] + 32, card_box[1] + 28), clean_title[:18], fill=fg_rgb, font=font_hero)
            draw.rectangle([card_box[0] + 32, card_box[1] + 145, card_box[0] + 520, card_box[1] + 190], fill=acc_rgb)
            draw.text((card_box[0] + 44, card_box[1] + 154), subtitle[:34], fill=(0, 0, 0), font=font_mono)
            draw.text((card_box[0] + 32, card_box[1] + 216), f"RESOLUTION: 3840x2160 @ 30FPS   //   COLORSPACE: OKLAB HARMONIC", fill=mut_rgb, font=font_micro)

        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        img.save(out_path, quality=95)
        return out_path

    @classmethod
    def generate_three_directions_suite(
        cls,
        track_title: str,
        output_dir: str,
        bg_image_path: Optional[str] = None,
        subtitle: str = "4K UHD PROCEDURAL AUDIO-VISUAL SUITE",
        bpm: float = 124.0,
        genre: str = "AMBIENT / TECHNO",
        dover_score: float = 91.4,
        aspect: str = "16:9"
    ) -> Dict[str, Any]:
        """
        執行花叔「100% 三方向初稿門」：
        一次產出 Direction A (Swiss Grid)、Direction B (Tarkovsky Auteur)、Direction C (Industrial Brutalist)
        三張高解析度封面圖與一個互動式三向比較看板 (`direction_board.html`)。
        """
        os.makedirs(output_dir, exist_ok=True)
        safe_slug = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in track_title)[:32] or "track"

        generated_files = {}
        for d_id in ("swiss_grid", "tarkovsky_auteur", "industrial_brutalist"):
            png_path = os.path.join(output_dir, f"{safe_slug}_{d_id}.png")
            cls.render_direction_png(
                direction_id=d_id,
                track_title=track_title,
                subtitle=subtitle,
                bpm=bpm,
                genre=genre,
                dover_score=dover_score,
                aspect=aspect,
                bg_image_path=bg_image_path,
                out_path=png_path
            )
            generated_files[d_id] = png_path

        # 生成花叔三方向並排決策看板 HTML (direction_board.html)
        board_path = os.path.join(output_dir, f"{safe_slug}_direction_board.html")
        cards_html = []
        for d_id, png_path in generated_files.items():
            m = cls.DIRECTIONS_META[d_id]
            rel_img = os.path.basename(png_path)
            cards_html.append(f"""
            <article class="dir-card">
                <div class="dir-head">
                    <span class="dir-title">{m['title']}</span>
                    <span class="dir-badge" style="background:{m['accent_hex']};"></span>
                </div>
                <div class="dir-anchor">{m['anchor']}</div>
                <div class="img-frame">
                    <img src="{rel_img}" alt="{m['title']}" />
                </div>
                <div class="dir-desc">{m['desc']}</div>
                <div class="palette-strip">
                    <span class="swatch" style="background:{m['bg_hex']};"></span>
                    <span class="swatch" style="background:{m['fg_hex']};"></span>
                    <span class="swatch" style="background:{m['accent_hex']};"></span>
                    <code class="tabular">{m['bg_hex']} / {m['fg_hex']} / {m['accent_hex']}</code>
                </div>
            </article>""")

        board_html = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>3-DIRECTION DESIGN GATE // {track_title}</title>
    <style>
        :root {{
            --bg: #090a0d;
            --surface: #0f1117;
            --ink: #f2f4f8;
            --muted: #8b949e;
            --rule: rgba(255, 255, 255, 0.14);
            --amber: #ffb800;
            --font-sans: "Geist", -apple-system, BlinkMacSystemFont, "Helvetica Neue", "PingFang TC", sans-serif;
            --font-mono: "Geist Mono", "SF Mono", "Menlo", monospace;
        }}
        *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
        html, body {{
            overflow-x: clip;
            background-color: var(--bg);
            color: var(--ink);
            font-family: var(--font-sans);
            -webkit-font-smoothing: antialiased;
        }}
        .tabular {{
            font-family: var(--font-mono);
            font-variant-numeric: tabular-nums;
            font-feature-settings: "tnum" 1;
        }}
        .wrap {{
            max-width: 1600px;
            margin: 0 auto;
            padding: 32px 28px;
        }}
        header {{
            display: flex;
            justify-content: space-between;
            align-items: flex-end;
            padding-bottom: 18px;
            margin-bottom: 28px;
            border-bottom: 1px solid var(--rule);
        }}
        h1 {{
            font-size: 22px;
            font-weight: 700;
            letter-spacing: -0.02em;
        }}
        .grid {{
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 20px;
        }}
        @media (max-width: 1100px) {{
            .grid {{ grid-template-columns: 1fr; }}
        }}
        .dir-card {{
            background-color: var(--surface);
            border: 1px solid var(--rule);
            padding: 18px;
            display: flex;
            flex-direction: column;
            gap: 12px;
        }}
        .dir-head {{
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .dir-title {{
            font-size: 15px;
            font-weight: 700;
        }}
        .dir-badge {{
            width: 12px;
            height: 12px;
            display: inline-block;
        }}
        .dir-anchor {{
            font-family: var(--font-mono);
            font-size: 11px;
            color: var(--amber);
        }}
        .img-frame {{
            width: 100%;
            border: 1px solid var(--rule);
            background: #000;
            overflow: hidden;
        }}
        .img-frame img {{
            width: 100%;
            height: auto;
            display: block;
        }}
        .dir-desc {{
            font-size: 13px;
            color: var(--muted);
            line-height: 1.6;
        }}
        .palette-strip {{
            display: flex;
            align-items: center;
            gap: 8px;
            padding-top: 10px;
            border-top: 1px solid var(--rule);
            font-size: 12px;
            color: var(--muted);
        }}
        .swatch {{
            width: 14px;
            height: 14px;
            border: 1px solid rgba(255,255,255,0.25);
            display: inline-block;
        }}
    </style>
</head>
<body>
    <main class="wrap">
        <header>
            <div>
                <h1>3-DIRECTION DESIGN GATE // {track_title}</h1>
                <div style="font-size: 13px; color: var(--muted); margin-top: 4px;">Huashu 3-Direction Gate × Swiss Editorial × Anti-Slop Cover Suite</div>
            </div>
            <div class="tabular" style="font-size: 12px; color: var(--amber);">ASPECT: {aspect} // BPM: {bpm:.1f}</div>
        </header>
        <section class="grid">
            {"".join(cards_html)}
        </section>
    </main>
</body>
</html>
"""
        with open(board_path, "w", encoding="utf-8") as f:
            f.write(board_html)

        return {
            "track_title": track_title,
            "files": generated_files,
            "direction_board_html": board_path,
            "default_recommended": generated_files["swiss_grid"]
        }
