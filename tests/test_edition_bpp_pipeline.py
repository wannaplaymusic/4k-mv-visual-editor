import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from color_pipeline_sota import (
    EDITION_BPP_OBSIDIAN_RGB,
    EDITION_BPP_PHOSPHOR_CEIL,
    apply_edition_bpp_darkroom_grade,
)
from edition_bpp_cover_bridge import (
    render_edition_bpp_cover,
    resolve_cover_cli_path,
    split_cover_title,
)
from swiss_edition_bpp_hud import (
    SwissEditionBPPHUD,
    compute_presence_alpha,
    knuth_plass_wrap,
    lint_box_layout,
    lint_rendered_frame,
    normalize_typography,
    snap8,
)


def _make_synthetic_visual_frame(width: int = 1920, height: int = 1080) -> np.ndarray:
    """建構高飽和螢光幾何視覺測試幀（模擬未調色的 p5.js 模組輸出）"""
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    nx = (x - width * 0.5) / (height * 0.5)
    ny = (y - height * 0.5) / (height * 0.5)
    r = np.sqrt(nx * nx + ny * ny)
    theta = np.arctan2(ny, nx)

    ring = np.exp(-((r - 0.52) ** 2) / 0.008) + 0.7 * np.exp(-((r - 0.28) ** 2) / 0.004)
    wave = 0.5 + 0.5 * np.sin(theta * 6.0 + r * 14.0)
    # 刻意塞入純黑背景與高飽和霓虹紫青高光，測試暗房管線壓制力
    img = np.zeros((height, width, 3), dtype=np.float32)
    img[:, :, 0] = np.clip(ring * (180.0 + 110.0 * wave), 0, 255)
    img[:, :, 1] = np.clip(ring * (40.0 + 170.0 * (1.0 - wave)), 0, 255)
    img[:, :, 2] = np.clip(ring * 255.0, 0, 255)
    return img.astype(np.uint8)


class TestEditionBPPPipeline(unittest.TestCase):
    def test_01_ambient_color_guard_js_darkroom_and_monochrome(self):
        js_path = ROOT / "ambient_color_guard.js"
        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("node not installed")

        script = f"""
        const fs = require('fs');
        const code = fs.readFileSync({repr(str(js_path))}, 'utf8');
        const win = {{}};
        new Function('window', code)(win);
        const g = win.__AMBIENT_COLOR_GUARD;

        // 1. Edition B++ darkroom_bpp 模式
        win.setAmbientColorOverride({{ enabled: true, mode: 'darkroom_bpp' }});
        const bg = g.transformColorForAmbient(0, 0, 0, 255, true);
        if (bg.r !== 5 || bg.g !== 5 || bg.b !== 7) {{
            throw new Error('Expected Obsidian Void (5,5,7), got ' + JSON.stringify(bg));
        }}
        const white = g.transformColorForAmbient(255, 255, 255, 255, false);
        if (white.r > 228 || white.g > 230 || white.b > 232) {{
            throw new Error('White exceeded phosphor ceiling: ' + JSON.stringify(white));
        }}
        const neon = g.transformColorForAmbient(255, 0, 220, 255, false);
        const neonLch = g.rgbToOklch(neon.r, neon.g, neon.b);
        if (neonLch.C > 0.042) {{
            throw new Error('Darkroom chroma limit exceeded: ' + neonLch.C);
        }}

        // 2. Monochrome 模式
        win.setAmbientColorOverride({{ enabled: true, mode: 'monochrome' }});
        const mono = g.transformColorForAmbient(255, 40, 20, 255, false);
        if (Math.abs(mono.r - mono.g) > 2 || Math.abs(mono.g - mono.b) > 2) {{
            throw new Error('Monochrome output not neutral: ' + JSON.stringify(mono));
        }}
        console.log('DARKROOM_GUARD_OK');
        """
        res = subprocess.run([node_bin, "-e", script], capture_output=True, text=True, timeout=5)
        self.assertEqual(res.returncode, 0, f"Node darkroom test failed: {res.stderr}")
        self.assertIn("DARKROOM_GUARD_OK", res.stdout)

    def test_02_color_pipeline_sota_darkroom_grade(self):
        raw = _make_synthetic_visual_frame(640, 360)
        graded = apply_edition_bpp_darkroom_grade(raw, frame_idx=12, saturation=0.32, contrast=1.16, enable_stbn=True)
        self.assertEqual(graded.shape, raw.shape)
        self.assertEqual(graded.dtype, np.uint8)
        # 嚴格驗證禁用純黑 #000000 與純白 #FFFFFF
        self.assertGreaterEqual(int(graded[:, :, 0].min()), EDITION_BPP_OBSIDIAN_RGB[0])
        self.assertGreaterEqual(int(graded[:, :, 1].min()), EDITION_BPP_OBSIDIAN_RGB[1])
        self.assertGreaterEqual(int(graded[:, :, 2].min()), EDITION_BPP_OBSIDIAN_RGB[2])
        self.assertLessEqual(int(graded[:, :, 0].max()), EDITION_BPP_PHOSPHOR_CEIL[0])
        self.assertLessEqual(int(graded[:, :, 1].max()), EDITION_BPP_PHOSPHOR_CEIL[1])
        self.assertLessEqual(int(graded[:, :, 2].max()), EDITION_BPP_PHOSPHOR_CEIL[2])

        # RGBA 通道保留測試
        rgba = np.concatenate([raw, np.full((360, 640, 1), 200, dtype=np.uint8)], axis=-1)
        graded_rgba = apply_edition_bpp_darkroom_grade(rgba, frame_idx=3)
        self.assertEqual(graded_rgba.shape, (360, 640, 4))
        self.assertTrue(np.all(graded_rgba[:, :, 3] == 200))

    def test_03_typography_and_presence_curve(self):
        self.assertEqual(snap8(13), 16)
        self.assertEqual(snap8(1216), 1216)
        self.assertEqual(normalize_typography("暗房4K視界--測試...A→B"), "暗房 4K 視界—測試…A TO B")
        lines = knuth_plass_wrap("BERLIN MINIMAL SUB BASS TAPE DELAY", max_chars=18)
        self.assertGreaterEqual(len(lines), 2)
        self.assertTrue(all(len(ln) <= 18 for ln in lines))

        # 四段式存在感：Intro(1.0) -> Transition -> Ambient(0.26) -> Outro(0.90)
        self.assertAlmostEqual(compute_presence_alpha(3.0, 180.0), 1.0, places=3)
        self.assertAlmostEqual(compute_presence_alpha(60.0, 180.0, ambient_alpha=0.26), 0.26, places=3)
        self.assertAlmostEqual(compute_presence_alpha(175.0, 180.0, ambient_alpha=0.26), 0.90, places=3)

    def test_04_hud_layout_linter_and_4k_compose(self):
        raw_hd = _make_synthetic_visual_frame(1920, 1080)
        graded_hd = apply_edition_bpp_darkroom_grade(raw_hd, frame_idx=1)

        # Mode A: fullbleed_timeline
        hud_fb = SwissEditionBPPHUD(layout_mode="fullbleed_timeline", accent_hex="#FF3B00")
        fb_lint = lint_box_layout(hud_fb.get_layout_boxes(3840, 2160))
        self.assertTrue(fb_lint["passed"], f"fullbleed_timeline 8px lint failed: {fb_lint}")

        out_fb = hud_fb.compose(
            graded_hd,
            t=4.0,
            duration=240.0,
            track_title="5AM CODING // 暗房聲景",
            subtitle="Berlin Minimal Sub-Bass & Tape Delay",
            bpm=120.0,
            genre="dub_techno",
            module_name="Attractor_Field_4K",
            section_name="Intro",
            is_beat=True,
        )
        qa_fb = lint_rendered_frame(np.asarray(out_fb), mode="fullbleed", accent_hex="#FF3B00")
        self.assertTrue(qa_fb["passed"], f"fullbleed pixel QA failed: {qa_fb}")
        self.assertLessEqual(qa_fb["accent_area_pct"], 0.80)

        # Mode B: cockpit_split
        hud_cp = SwissEditionBPPHUD(layout_mode="cockpit_split", accent_hex="#FF3B00")
        cp_lint = lint_box_layout(hud_cp.get_layout_boxes(3840, 2160))
        self.assertTrue(cp_lint["passed"], f"cockpit_split 8px lint failed: {cp_lint}")

        out_cp = hud_cp.compose(
            graded_hd,
            t=42.0,
            duration=240.0,
            track_title="DRIFT ARCHIVE 04",
            subtitle="Modular Pulse Telemetry",
            bpm=128.0,
            genre="techno",
            module_name="Voronoi_Crystalline",
            section_name="Drop",
        )
        qa_cp = lint_rendered_frame(np.asarray(out_cp), mode="cockpit", accent_hex="#FF3B00")
        self.assertTrue(qa_cp["passed"], f"cockpit pixel QA failed: {qa_cp}")
        self.assertGreaterEqual(qa_cp["obsidian_void_pct"], 44.0)
        self.assertLessEqual(qa_cp["accent_area_pct"], 0.80)

    def test_05_cover_bridge_end_to_end(self):
        if not resolve_cover_cli_path().exists():
            self.skipTest("Global render_edition_bpp_cover.py not installed")

        t1, t2 = split_cover_title("5AM CODING DUB TECHNO SESSION")
        self.assertTrue(len(t1) <= 11 and len(t2) <= 15)

        with tempfile.TemporaryDirectory() as td:
            src_png = os.path.join(td, "plate.png")
            out_jpg = os.path.join(td, "cover_bpp.jpg")
            graded = apply_edition_bpp_darkroom_grade(_make_synthetic_visual_frame(1280, 720), frame_idx=5)
            Image.fromarray(graded).save(src_png)

            res = render_edition_bpp_cover(
                source_path=src_png,
                out_path=out_jpg,
                track_title="5AM CODING DUB TECHNO",
                subtitle="Berlin Minimal Sub-Bass & Tape Delay",
                cat_id="UM-01",
                brand="UNCLER M ARCHIVE",
                duration_sec=3300,
                bpm=120.0,
                genre="dub_techno",
                accent="#FF3B00",
            )
            self.assertTrue(res["ok"], f"Cover CLI failed: {res}")
            self.assertEqual(res["resolution"], "1280x720")
            self.assertTrue(res["youtube_under_2mb"])
            self.assertTrue(res["qa"]["passed"], f"Cover pixel QA failed: {res['qa']}")

    def test_06_step2_post_processor_and_qc_exemption(self):
        from post_processor import PostProcessor
        from realtime_qc_auditor import RealtimeRenderQCAuditor
        from visual_studio_core.shader_rack_bridge import ShaderRackBridge

        # 1. PostProcessor edition_bpp_mode 暗房輸出驗證
        pp = PostProcessor(seed_string="edition_bpp_test", genre="dub_techno", edition_bpp_mode=True)
        raw = Image.fromarray(_make_synthetic_visual_frame(640, 360), mode="RGB")
        out_pil = pp.process(
            raw,
            t=2.0,
            is_beat=False,
            beat_energy=0.3,
            audio_feats={"edition_bpp_mode": True, "bpm": 120.0},
            fx_flags={"edition_bpp_darkroom": True, "photosensitive_safe": True},
            fx_prob=0.0,
            fx_intensity=0.2,
            section_name="Verse",
            genre="dub_techno",
        )
        out_np = np.asarray(out_pil)
        self.assertGreaterEqual(int(out_np[:, :, 0].min()), EDITION_BPP_OBSIDIAN_RGB[0])
        self.assertLessEqual(int(out_np[:, :, 0].max()), EDITION_BPP_PHOSPHOR_CEIL[0])

        # 2. RealtimeRenderQCAuditor 暗房豁免驗證（不得誤觸發強拉對比或曝光）
        auditor = RealtimeRenderQCAuditor(sample_interval=1)
        darkroom_frame = np.full((180, 320, 3), EDITION_BPP_OBSIDIAN_RGB, dtype=np.uint8)
        darkroom_frame[70:110, 110:210] = (198, 200, 202)
        _, boost = auditor.audit_frame(
            frame_i=0,
            pil_img=Image.fromarray(darkroom_frame),
            t=10.0,
            is_beat=True,
            beat_energy=0.8,
            audio_feats={"edition_bpp_mode": True},
            sec_name="Drop",
            music_energy=0.85,
        )
        self.assertNotIn("contrast_boost", boost)
        self.assertNotIn("exposure_boost", boost)
        self.assertFalse(boost.get("ambient_glow_overlay", False))

        # 3. ShaderRackBridge 內含 edition_bpp_darkroom
        bridge = ShaderRackBridge()
        ids = [s["id"] for s in bridge.get_rack_presets()]
        self.assertIn("edition_bpp_darkroom", ids)

    def test_07_three_direction_cover_generator_edition_bpp(self):
        if not resolve_cover_cli_path().exists():
            self.skipTest("Global render_edition_bpp_cover.py not installed")
        from three_direction_cover_generator import ThreeDirectionCoverGenerator

        self.assertIn("edition_bpp_darkroom", ThreeDirectionCoverGenerator.DIRECTIONS_META)
        with tempfile.TemporaryDirectory() as td:
            out_png = os.path.join(td, "dir_d_bpp.png")
            res_path = ThreeDirectionCoverGenerator.render_direction_png(
                direction_id="edition_bpp_darkroom",
                track_title="5AM CODING DUB TECHNO",
                bpm=120.0,
                genre="DUB TECHNO",
                aspect="16:9",
                out_path=out_png,
            )
            self.assertTrue(os.path.exists(res_path))
            im = Image.open(res_path)
            self.assertEqual(im.size, (1920, 1080))


if __name__ == "__main__":
    unittest.main()
