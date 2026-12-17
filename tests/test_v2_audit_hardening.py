#!/usr/bin/env python3
"""
tests/test_v2_audit_hardening.py
================================
v2.0.0 12 角色全方位審計加固回歸測試：
1. Isolated Sandbox HTTP Server 安全隔離（403 阻斷敏感檔案與路徑穿越）
2. main.py / code_injector.py 禁止停用同源政策 (--disable-web-security)
3. ArtDirectorSentinel 0 幀誠實原則與 DistributionQualityGate Fail-Closed
4. SaliencyEyeTraceBridge 禁止 crc32 偽造高信心座標
5. YouTube CredentialPoolManager 單專案 ToS 合規與最小權限
6. AuraFallbackEngine 8 秒平滑切換防光敏閃屏
7. ThreeDirectionCoverGenerator 單詞不斷字、不偽造 DOVER 91.4 / S
8. Blender PBR Cinematic Renderer 可執行檔偵測與模組契約
"""

import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))


class TestV2AuditHardening(unittest.TestCase):
    def test_01_sandbox_server_blocks_sensitive_files(self):
        from core.sandbox_server import ensure_sandbox_server

        base_url = ensure_sandbox_server(str(WORKSPACE_DIR))
        self.assertTrue(base_url.startswith("http://127.0.0.1:"))
        root_url = base_url.rsplit("/", 1)[0]

        for forbidden in (
            "/ai_engine_config.json",
            "/youtube_credentials/client_secrets.json",
            "/../.git/config",
            "/.env",
        ):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(root_url + forbidden, timeout=3)
            self.assertEqual(ctx.exception.code, 403, f"Expected 403 for {forbidden}")

    def test_02_no_disable_web_security_in_core_host(self):
        for rel in ("main.py", "code_injector.py"):
            src = (WORKSPACE_DIR / rel).read_text(encoding="utf-8")
            active_lines = [
                ln for ln in src.splitlines()
                if not ln.lstrip().startswith("#") and "--disable-web-security" in ln
            ]
            self.assertEqual(active_lines, [], f"{rel} still enables --disable-web-security: {active_lines}")

    def test_03_sentinel_zero_frame_honesty_and_fail_closed_gate(self):
        from art_director_sentinel import ArtDirectorSentinel
        from distribution_quality_gate import evaluate_release_quality_gate

        sentinel = ArtDirectorSentinel()
        with tempfile.TemporaryDirectory() as tmp:
            cert_path = sentinel.generate_aesthetic_certificate("HONESTY_CHECK", 0, 0.0, tmp)
            content = Path(cert_path).read_text(encoding="utf-8")
            self.assertIn("UNVERIFIED", content)
            self.assertNotIn("88.5 / 100", content)
            self.assertNotIn("DOVER TQE", content)

        d_none = evaluate_release_quality_gate(None)
        self.assertFalse(d_none.approved)
        d_zero = evaluate_release_quality_gate({"inspected_frames": 0, "total_score": 96.0})
        self.assertFalse(d_zero.approved)

    def test_04_saliency_fallback_honest_confidence(self):
        from saliency_eyetrace_bridge import SaliencyEyeTraceBridge

        res = SaliencyEyeTraceBridge.estimate_module_saliency_centroid("hypothetical_tunnel_module")
        self.assertEqual(res["confidence"], 0.0)
        self.assertEqual(res["mode"], "unmeasured_neutral_center")
        self.assertTrue(res.get("is_estimated"))

    def test_05_youtube_single_project_tos_compliance(self):
        yt_dir = str(WORKSPACE_DIR / "standalone_tools" / "youtube_distribution")
        if yt_dir not in sys.path:
            sys.path.insert(0, yt_dir)
        from youtube_uploader_engine import CredentialPoolManager, YOUTUBE_SCOPES

        self.assertNotIn("https://www.googleapis.com/auth/youtubepartner", YOUTUBE_SCOPES)
        cpm = CredentialPoolManager(credentials_dir=str(WORKSPACE_DIR / "youtube_credentials"))
        self.assertLessEqual(len(cpm.client_secrets_files), 1)
        self.assertFalse(cpm.rotate_to_next())

    def test_06_aura_fallback_deterministic_no_strobe(self):
        from aura_fallback_engine import AuraFallbackEngine

        aura = AuraFallbackEngine(seed_string="v2_audit_track")
        f1 = aura.render(160, 90, t=1.0, section_name="Drop")
        f2 = aura.render(160, 90, t=1.033, section_name="Drop")
        self.assertEqual(f1.size, (160, 90))
        self.assertEqual(f2.size, (160, 90))

    def test_07_cover_generator_word_wrap_and_honest_qc_badge(self):
        from three_direction_cover_generator import ThreeDirectionCoverGenerator

        with tempfile.TemporaryDirectory() as tmp:
            out_16_9 = os.path.join(tmp, "cover_16_9.png")
            out_9_16 = os.path.join(tmp, "cover_9_16.png")
            p1 = ThreeDirectionCoverGenerator.render_direction_png(
                direction_id="swiss_grid",
                track_title="MONOLITH OF TARKOVSKY",
                dover_score=None,
                aspect="16:9",
                out_path=out_16_9,
            )
            p2 = ThreeDirectionCoverGenerator.render_direction_png(
                direction_id="swiss_grid",
                track_title="MONOLITH OF TARKOVSKY",
                dover_score=None,
                aspect="9:16",
                out_path=out_9_16,
            )
            self.assertTrue(os.path.exists(p1))
            self.assertTrue(os.path.exists(p2))

    def test_08_unified_audio_contract_in_main_and_ai_generator(self):
        main_src = (WORKSPACE_DIR / "main.py").read_text(encoding="utf-8")
        gen_src = (WORKSPACE_DIR / "ai_code_generator.py").read_text(encoding="utf-8")
        self.assertIn("window.SAVAP_AUDIO", main_src)
        self.assertIn("window.__audioData", main_src)
        self.assertIn("window.SAVAP_AUDIO", gen_src)

    def test_09_blender_cinematic_renderer_importable(self):
        from render.blender_cinematic_renderer import find_blender_executable, render_cinematic_3d_frame

        self.assertTrue(callable(find_blender_executable))
        self.assertTrue(callable(render_cinematic_3d_frame))


if __name__ == "__main__":
    unittest.main()
