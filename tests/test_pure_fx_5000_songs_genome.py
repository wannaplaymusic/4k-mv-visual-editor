# -*- coding: utf-8 -*-
"""
5,000+ 曲目零撞臉自激生成基因組單元測試 (Pure-FX Infinite Song-Genome Test Suite)
===================================================================================
驗證項目：
1. 32 維 R_d (廣義黃金比例 Kronecker) 低差異序列與雙層新穎性閘門：
   連續生成 5,000 首 Ambient 與 5,000 首 Kinetic 曲目，驗證離散簽名碰撞率 = 0% (5000/5000 唯一)，
   且相鄰曲目主基底不重複、色相差 >= 25°、算子重疊 <= 1。
2. 持久化帳本 (PureFXGenomeLedger) 讀寫與同一首歌重渲染 100% 決定性重現。
3. 16 種空間激勵基底場 (BASIS_FIELDS)、8 種 OKLCH 和聲結構與 6 種曲式段落演化方案完整覆蓋。
4. AutonomousPureFXEngine 整合無限基因組端到端渲染：跨曲目視覺顯著差異、AGC 穩定與光敏安全。
"""

import os
import sys
import tempfile
import shutil
import unittest
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pure_fx_genome import (
    GENOME_DIM,
    BASIS_FIELDS,
    HARMONIES,
    SECTION_SCHEMES,
    PureFXSongGenome,
    PureFXGenomeLedger,
    PureFXGenomeComposer,
    GenomeExcitationSynthesizer,
    all_operators,
    estimate_combinatorial_space,
    rd_point,
)
from post_processor import AutonomousPureFXEngine


class TestPureFX5000SongsGenome(unittest.TestCase):

    def test_01_5000_songs_zero_collision_and_novelty_gate(self):
        """連續合成 5,000 首 Ambient 與 5,000 首 Kinetic 基因組，驗證 100% 零撞臉與相鄰去重約束"""
        for mode, expected_ops in (("ambient", 37), ("kinetic", 49)):
            ledger = PureFXGenomeLedger(path=None, persist=False)
            composer = PureFXGenomeComposer(ledger)

            genomes = []
            for i in range(5000):
                g = composer.compose(f"track_{i:05d}.flac", mode=mode, save=False)
                genomes.append(g)

            # 1. 5,000 首離散簽名 100% 唯一 (0 碰撞)
            signatures = {g.signature for g in genomes}
            self.assertEqual(
                len(signatures), 5000,
                f"[{mode}] 5,000 首曲目出現簽名碰撞: 唯一數={len(signatures)}"
            )

            # 2. 算子庫 100% 動用覆蓋率
            used_ops = {op for g in genomes for op in g.fx_stack}
            self.assertEqual(len(used_ops), expected_ops)

            # 3. 驗證相鄰曲目嚴格滿足區域新穎性閘門
            for idx in range(1, len(genomes)):
                prev_g = genomes[idx - 1]
                curr_g = genomes[idx]
                self.assertNotEqual(
                    curr_g.basis_primary, prev_g.basis_primary,
                    f"第 {idx} 首與第 {idx-1} 首主基底重複"
                )
                hue_diff = abs(curr_g.base_hue - prev_g.base_hue) % 360.0
                hue_dist = min(hue_diff, 360.0 - hue_diff)
                self.assertGreaterEqual(
                    hue_dist, 24.99,
                    f"第 {idx} 首與第 {idx-1} 首主色相差過小: {hue_dist:.2f}°"
                )
                overlap = len(set(curr_g.fx_stack) & set(prev_g.fx_stack))
                self.assertLessEqual(
                    overlap, 1,
                    f"第 {idx} 首與第 {idx-1} 首共享算子過多: {overlap}"
                )

            # 4. 驗證離散組合空間超過千億級
            space_info = estimate_combinatorial_space(mode)
            self.assertGreater(space_info["discrete_worlds"], 1e12)

    def test_02_ledger_persistence_and_deterministic_rerender(self):
        """驗證帳本持久化儲存與同一首歌曲重複請求時 100% 決定性重現"""
        tmp_dir = tempfile.mkdtemp()
        try:
            ledger_path = os.path.join(tmp_dir, "pure_fx_genome_ledger.json")
            ledger1 = PureFXGenomeLedger(path=ledger_path, persist=True)
            comp1 = PureFXGenomeComposer(ledger1)

            g_a1 = comp1.compose("Brian_Eno_Thursday_Afternoon.flac::48200120", mode="ambient")
            g_b1 = comp1.compose("Ryuichi_Sakamoto_Async_01.wav::31948200", mode="ambient")
            self.assertNotEqual(g_a1.signature, g_b1.signature)
            self.assertTrue(os.path.exists(ledger_path))

            # 重新載入帳本，驗證同一 song_key 100% 決定性重現
            ledger2 = PureFXGenomeLedger(path=ledger_path, persist=True)
            comp2 = PureFXGenomeComposer(ledger2)
            g_a2 = comp2.compose("Brian_Eno_Thursday_Afternoon.flac::48200120", mode="ambient")
            self.assertEqual(comp2.last_attempts, 0)
            self.assertEqual(g_a1.genome_id, g_a2.genome_id)
            self.assertEqual(g_a1.fx_stack, g_a2.fx_stack)
            self.assertEqual(g_a1.u, g_a2.u)
            np.testing.assert_allclose(g_a1.palette_rgb(), g_a2.palette_rgb())
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_03_all_16_excitation_bases_and_section_evolution(self):
        """驗證全部 16 種超流形空間基底場合成與 6 種曲式段落演化方案"""
        self.assertEqual(len(BASIS_FIELDS), 16)
        self.assertEqual(len(HARMONIES), 8)
        self.assertEqual(len(SECTION_SCHEMES), 6)

        for b_idx in range(16):
            u = list(rd_point(b_idx + 1, GENOME_DIM))
            u[5] = (b_idx + 0.5) / 16.0
            u[6] = ((b_idx + 5) % 16 + 0.5) / 16.0
            u[31] = ((b_idx % 6) + 0.5) / 6.0
            g = PureFXSongGenome(f"basis_test_{b_idx}", b_idx + 1, "ambient", u)
            self.assertEqual(g.basis_primary, b_idx)

            synth = GenomeExcitationSynthesizer(g)
            frame = synth.generate(320, 180, t=1.5, audio_feats={"sub_bass": 0.6, "ethereal": 0.7})
            self.assertEqual(frame.shape, (180, 320, 3))
            self.assertEqual(frame.dtype, np.uint8)
            self.assertFalse(np.isnan(frame).any())
            self.assertGreater(float(frame.mean()), 8.0)
            self.assertLess(float(frame.mean()), 235.0)

            # 驗證非 steady 方案下 Intro / Verse / Chorus 算子堆疊會動態演化
            if g.section_scheme != "steady":
                sections = ["Intro", "Verse", "Build-up", "Chorus", "Bridge", "Outro"]
                stacks = {tuple(g.stack_for_section(s)) for s in sections}
                self.assertGreaterEqual(len(stacks), 2)

    def test_04_engine_renders_distinct_visual_worlds_with_genome(self):
        """驗證 AutonomousPureFXEngine 載入不同歌曲基因組時產出顯著不同的視覺世界且 AGC 穩定"""
        ledger = PureFXGenomeLedger(path=None, persist=False)
        eng1 = AutonomousPureFXEngine(seed_string="track_alpha", mode="ambient")
        g1 = eng1.compose_genome_for_song("track_alpha.wav", mode="ambient", ledger=ledger)

        eng2 = AutonomousPureFXEngine(seed_string="track_beta", mode="ambient")
        g2 = eng2.compose_genome_for_song("track_beta.wav", mode="ambient", ledger=ledger)

        self.assertNotEqual(g1.genome_id, g2.genome_id)
        f1 = eng1.render_frame(w=320, h=180, t=2.5, section_name="Verse")
        f2 = eng2.render_frame(w=320, h=180, t=2.5, section_name="Verse")

        self.assertEqual(f1.shape, (180, 320, 3))
        self.assertEqual(f2.shape, (180, 320, 3))
        mad = float(np.mean(np.abs(f1.astype(np.float32) - f2.astype(np.float32))))
        self.assertGreater(mad, 5.0, f"兩首不同基因組曲目的畫面差異過小 (MAD={mad:.2f})")
        self.assertEqual(eng1.last_telemetry.get("genome_id"), g1.genome_id)
        self.assertEqual(eng1.last_telemetry.get("safety_status"), "SAFE")

    def test_05_unified_three_directors_bridge_and_homeomorphic_morphing(self):
        """
        驗證「純特效無限基因組」與「三大導演系統」全面合流：
        1. L1 宏觀作者腦 (AuteurWorldviewOntologyEngine): 24 大美學世界觀 + 四幕辯證敘事弧
        2. L2 微觀動態編舞家 (DirectorChoreographer): Walter Murch 六法則 + J/L-Cut + ExpressiveModulator + CinedanceShotCompiler
        3. L3 慢電影時間雕刻師 (AmbientChronosDirector): 144 沉思母題 + 12 音 OKLCH 色盤 + 6~12s 同胚算子跨鏡連續漸變 + Anti-Troxler 微動波
        """
        from pure_fx_genome import PureFXUnifiedDirectorBridge
        ledger = PureFXGenomeLedger(path=None, persist=False)
        eng = AutonomousPureFXEngine(seed_string="tarkovsky_solaris_ocean", mode="ambient")
        g = eng.compose_genome_for_song("tarkovsky_solaris_ocean.flac", mode="ambient", ledger=ledger)

        # 1. 驗證 AutonomousPureFXEngine 自動掛載 PureFXUnifiedDirectorBridge
        self.assertIsNotNone(eng.director_bridge)
        self.assertIsInstance(eng.director_bridge, PureFXUnifiedDirectorBridge)

        script = eng.director_bridge.director_script
        self.assertTrue(script.get("pure_fx_unified_convergence"))
        self.assertEqual(script.get("genome_id"), g.genome_id)
        self.assertIn("theme_archetype", script)
        self.assertIn("chronos_motif_id", script)
        self.assertGreaterEqual(len(script.get("shot_list", [])), 4)

        # 2. 檢查每個鏡頭皆具備 L1 辯證階段、L2 Murch 分數与光學鏡位、L3 同胚漸變時間與 Anti-Troxler 頻率
        shots = script["shot_list"]
        for s in shots:
            self.assertIn("dialectical_stage", s)
            self.assertIn("murch_score", s)
            self.assertIn("cut_style", s)
            self.assertIn("cinedance_optical_meta", s)
            self.assertGreaterEqual(float(s.get("morph_duration", 0.0)), 3.0)
            self.assertGreaterEqual(float(s.get("anti_troxler_hz", 0.0)), 0.20)

        # 3. 驗證跨鏡頭邊界處的「同胚算子連續跨鏡漸變 (Homeomorphic Operator Cross-Morphing)」
        boundary_t = float(shots[0]["end_sec"]) - 1.5  # 位於第 0 鏡結尾的同胚過渡窗口內
        state_morph = eng.director_bridge.evaluate_frame(boundary_t, {"sub_bass": 0.6, "ethereal": 0.75})
        self.assertTrue(state_morph["in_homeomorphic_transition"])
        self.assertGreater(state_morph["transition_progress"], 0.0)
        self.assertLess(state_morph["transition_progress"], 1.0)
        self.assertGreaterEqual(len(state_morph["active_operators"]), 4)

        # 4. 實際渲染該同胚過渡幀，確認三大導演遙測指標完整寫入 last_telemetry
        frame = eng.render_frame(w=320, h=180, t=boundary_t)
        self.assertEqual(frame.shape, (180, 320, 3))
        tele = eng.last_telemetry
        self.assertIsNotNone(tele.get("auteur_theme"))
        self.assertIsNotNone(tele.get("chronos_motif"))
        self.assertIsNotNone(tele.get("dialectical_stage"))
        self.assertIsNotNone(tele.get("murch_score"))
        self.assertTrue(tele.get("in_homeomorphic_transition"))
        self.assertEqual(tele.get("safety_status"), "SAFE")

    def test_06_zero_visual_module_batch_folder_and_single_routing(self):
        """
        驗證選擇整個資料夾時：
        1. PureFXStudioTab.get_export_config() 正確輸出 album_folder 與全部 album_tracks 清單
        2. main.py 的 _on_pure_fx_start_render 與 start_pure_fx_batch_rendering 會遍歷資料夾內所有歌曲逐首渲染（而非僅渲染第 1 首）
        3. 全程 100% 零外部視覺模組（絕不呼叫 perform_smart_clip_matching，且由 render_pure_fx_mv_frame_by_frame 獨立執行）
        """
        import ast
        import json

        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        main_path = os.path.join(root_dir, "main.py")
        tab_path = os.path.join(root_dir, "pure_fx_studio_tab.py")

        with open(tab_path, "r", encoding="utf-8") as f:
            tab_src = f.read()
        self.assertIn("albumFolderLoaded = pyqtSignal(str, list)", tab_src)
        self.assertIn("'album_folder': self.current_album_folder", tab_src)
        self.assertIn("'album_tracks': list(self.album_tracks)", tab_src)

        with open(main_path, "r", encoding="utf-8") as f:
            main_src = f.read()
        tree = ast.parse(main_src)

        methods = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in (
                "_on_pure_fx_start_render",
                "start_pure_fx_batch_rendering",
                "start_pure_fx_single_rendering",
                "render_pure_fx_mv_frame_by_frame",
            ):
                methods[node.name] = ast.get_source_segment(main_src, node)

        self.assertEqual(
            set(methods.keys()),
            {
                "_on_pure_fx_start_render",
                "start_pure_fx_batch_rendering",
                "start_pure_fx_single_rendering",
                "render_pure_fx_mv_frame_by_frame",
            },
        )

        # 驗證 render_pure_fx_mv_frame_by_frame 源碼中 100% 不讀取 custom_visuals、不建立 QWebEngineView、不呼叫 perform_smart_clip_matching
        pure_render_src = methods["render_pure_fx_mv_frame_by_frame"]
        self.assertNotIn('os.path.join(workspace_dir, "custom_visuals")', pure_render_src)
        self.assertNotIn("QWebEngineView(", pure_render_src)
        self.assertNotIn("perform_smart_clip_matching", pure_render_src)
        self.assertIn("pure_engine.render_frame(", pure_render_src)
        self.assertIn('"pure_fx_zero_module": True', pure_render_src)
        self.assertIn('"visual_modules": []', pure_render_src)

        # 獨立編譯 start_pure_fx_batch_rendering 與 _on_pure_fx_start_render 並以 4 首曲目資料夾實測執行
        import textwrap
        from typing import Optional
        ns = {
            "os": os,
            "json": json,
            "Optional": Optional,
            "logger": type("Lg", (), {"exception": lambda *a, **kw: None})(),
            "QApplication": type("QA", (), {"processEvents": staticmethod(lambda: None)}),
            "QMessageBox": type(
                "QM",
                (),
                {
                    "warning": staticmethod(lambda *a, **kw: None),
                    "information": staticmethod(lambda *a, **kw: None),
                },
            ),
            "safe_get_existing_directory": lambda *a, **kw: "",
        }
        exec(textwrap.dedent(methods["start_pure_fx_batch_rendering"]), ns)
        exec(textwrap.dedent(methods["_on_pure_fx_start_render"]), ns)

        tmp_dir = tempfile.mkdtemp()
        out_dir = tempfile.mkdtemp()
        try:
            fake_tracks = []
            for idx in range(1, 5):
                p = os.path.join(tmp_dir, f"0{idx}_ambient_track.wav")
                with open(p, "wb") as f:
                    f.write(b"RIFF0000WAVEfmt ")
                fake_tracks.append(p)

            rendered_songs = []

            class DummyHarness:
                def __init__(self):
                    self._pure_fx_active_config = {
                        "pure_fx_mode": True,
                        "preset_id": "infinite_genome",
                        "mode": "ambient",
                        "album_folder": tmp_dir,
                        "album_tracks": list(fake_tracks),
                    }
                    self.render_aborted = False
                    self.is_batch_rendering = False
                    self.res_select = type("C", (), {"currentText": lambda _s: "1080p"})()
                    self.fps_select = type("C", (), {"currentText": lambda _s: "30"})()
                    self.status_lbl = type("L", (), {"setText": lambda _s, _t: None})()
                    self.btn_cancel_render = type("B", (), {"setEnabled": lambda _s, _v: None})()

                def set_render_buttons_enabled(self, _v):
                    pass

                def log_to_console(self, _msg, is_err=False):
                    pass

                def render_pure_fx_mv_frame_by_frame(
                    self, audio_path, output_file, w, h, fps, pure_fx_cfg=None, show_popups=True, is_batch=False
                ):
                    rendered_songs.append((audio_path, output_file, is_batch))
                    return True

            harness = DummyHarness()
            ok = ns["start_pure_fx_batch_rendering"](
                harness,
                audio_files=fake_tracks,
                pure_fx_cfg=harness._pure_fx_active_config,
                out_dir=out_dir,
            )
            self.assertTrue(ok)
            self.assertEqual(len(rendered_songs), 4)
            self.assertEqual([r[0] for r in rendered_songs], fake_tracks)
            self.assertTrue(all(r[2] is True for r in rendered_songs))
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            shutil.rmtree(out_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
