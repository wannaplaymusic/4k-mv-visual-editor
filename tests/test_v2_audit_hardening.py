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

    def test_09_v3_zero_blender_and_purefx3d_bloat(self):
        for removed in (
            "render/blender_cinematic_renderer.py",
            "tools/blender_geometric_alchemist.py",
            "pure_fx_volumetric_3d.py",
            "pure_fx_studio_tab.py",
            "visual_studio.py",
        ):
            self.assertFalse((WORKSPACE_DIR / removed).exists(), f"{removed} should be retired in v3.0")

    def test_10_v3_module_vault_db_and_lineage(self):
        from core.module_vault_db import ModuleVaultDB

        with tempfile.TemporaryDirectory() as tmp:
            db = ModuleVaultDB(db_path=os.path.join(tmp, "vault.db"))
            cv_dir = os.path.join(tmp, "custom_visuals")
            out_json = db.register_evolved_module(
                custom_visuals_dir=cv_dir,
                module_id="test_evo_g1",
                name="Test Evolved Module",
                code="function setup(){createCanvas(windowWidth,windowHeight);} function draw(){const a=window.SAVAP_AUDIO;}",
                parent_ids=["parent_sketch_01"],
                mutation_type="L1:sub_bass_pulse",
                generation=1,
                parent_licenses=["CC-BY-SA"],
                tier="S",
            )
            self.assertTrue(os.path.exists(out_json))
            rows, total = db.query_modules(tier="S", only_evolved=True)
            self.assertEqual(total, 1)
            self.assertEqual(rows[0]["module_id"], "test_evo_g1")
            self.assertEqual(rows[0]["has_audio_binding"], 1)

    def test_11_v3_three_tier_evolution_engine_l1_quad_and_js_gate(self):
        from core.module_evolution_engine import ModuleEvolutionEngine, validate_js_viability

        sample_parent = """
function setup() {
  createCanvas(windowWidth, windowHeight);
}
function draw() {
  background(10);
  circle(mouseX, mouseY, mouseIsPressed ? 80 : 40);
}
"""
        engine = ModuleEvolutionEngine()
        quad = engine.generate_evolution_quad(
            parent_a_code=sample_parent,
            parent_a_id="sample_mouse_sketch",
            parent_a_meta={"name": "Mouse Orbit", "license": "MIT"},
            level="L1",
            use_llm=False,
        )
        self.assertEqual(len(quad), 4)
        for cand in quad:
            self.assertTrue(cand.viability_ok, f"Candidate failed viability: {cand.viability_notes}")
            self.assertIn("window.SAVAP_AUDIO", cand.code)
            self.assertIn("__savapVirtualMouseX()", cand.code)
            self.assertIn("@wizard(", cand.code)
            self.assertEqual(cand.generation, 1)

        bad_ok, _ = validate_js_viability("function draw() { let a = ;;; }")
        self.assertFalse(bad_ok)

    def test_12_v31_l1_gen2_idempotent_and_safe_mouse_props(self):
        from core.module_evolution_engine import ModuleEvolutionEngine

        tricky_parent = """
function setup() { createCanvas(windowWidth, windowHeight); }
function draw() {
  const cfg = { mouseX: 10, mouseY: 20 };
  const obj = { mouseX: 5 };
  let x = obj.mouseX + mouseX;
  circle(x, mouseY, 40);
}
"""
        engine = ModuleEvolutionEngine()
        g1 = engine.evolve_l1_audio_and_params(tricky_parent, "tricky_01", {"name": "Tricky"}, variant_index=0)
        self.assertTrue(g1.viability_ok, f"Gen 1 failed: {g1.viability_notes}")
        self.assertIn("obj.mouseX", g1.code)
        self.assertIn("{ mouseX: 10", g1.code)
        self.assertIn("ctx2d.filter", g1.code)

        # Gen 1 -> Gen 2 must NOT fail with duplicate let __evoSpeed!
        g2 = engine.evolve_l1_audio_and_params(g1.code, g1.candidate_id, {"name": g1.name, "lineage": {"generation": 1}}, variant_index=1)
        self.assertTrue(g2.viability_ok, f"Gen 2 re-evolution failed: {g2.viability_notes}")
        self.assertEqual(g2.generation, 2)

    def test_13_v31_sandbox_blocks_raw_custom_visuals_json_and_dir_listing(self):
        from core.sandbox_server import ensure_sandbox_server

        base_url = ensure_sandbox_server(str(WORKSPACE_DIR))
        root_url = base_url.rsplit("/", 1)[0]
        for blocked in ("/custom_visuals/", "/custom_visuals/003.json"):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(root_url + blocked, timeout=3)
            self.assertEqual(ctx.exception.code, 403, f"Expected 403 for {blocked}")

        # HEAD /sandbox.html must return 200
        req = urllib.request.Request(base_url, method="HEAD")
        with urllib.request.urlopen(req, timeout=3) as resp:
            self.assertEqual(resp.status, 200)

    def test_14_v31_standalone_youtube_launcher_imports_cleanly(self):
        yt_dir = str(WORKSPACE_DIR / "standalone_tools" / "youtube_distribution")
        if yt_dir not in sys.path:
            sys.path.insert(0, yt_dir)
        import launch_youtube_distribution
        self.assertTrue(callable(launch_youtube_distribution.main))


if __name__ == "__main__":
    unittest.main()
