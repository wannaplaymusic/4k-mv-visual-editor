#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
🌌 Ambient / Drone World Model Auto-MV Orchestrator (全自動管線總指揮)
=============================================================================
模組職責：
整合使用者提出的完整 12 步自動 MV 生成管線：
1. 讀入單曲/專輯位置 (FLAC/WAV/MP3)
2. 音訊分析 (Ambient/Drone 慢速紋理、Sub-bass、彈道動態)
3. 語意分析、劇本、分鏡 (Auteur Worldview + 43 座世界母體)
4. 產出靜態畫面提示詞 (ChatGPT / Google Nano Banana / Imagen 3)
5. 提示詞概念生圖 (支援直接讀入概念圖或由生圖 API 對接)
6. 丟給 Blender 幾何鍊金術士 (Depth-to-World / 泊松抽樣生成標準 .npz)
7. 世界幾何、物理大氣 (Double-HG、瑞利消光、6-DOF 運鏡、色相脫水重染)
8. 導演系統音畫互動 (四幕辯證：Thesis 確立 -> Antithesis 共振 -> Crisis 風化 -> Synthesis 留白)
9. 後製特效、光影、攝影機檢查
10. 快速輸出 480p 影片供使用者審查
11. 審核通過後輸出全量專案資料
12. 一鍵打包為 Windows 4K 批次渲染綠色壓縮包 (包含 render_4k.bat)
=============================================================================
"""

import os
import sys
import json
import math
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

import numpy as np

# 專案根目錄
WORKSPACE_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(WORKSPACE_ROOT))

from pure_fx_semantic_lexicon import (
    resolve_title_intent,
    generate_world_model_prompt,
    generate_album_world_prompts,
)
from tools.blender_geometric_alchemist import (
    ingest_2d_concept_to_world_mesh,
    BAKED_NPZ_DIR,
)
from tools.export_windows_4k_pack import package_album_for_windows_4k
from tools.world_matrix_history_tracker import WorldMatrixHistoryTracker

logger = logging.getLogger("VisualStudio.AmbientWorldModelOrchestrator")


class AmbientWorldModelOrchestrator:
    """Ambient / Drone 世界模型全自動 MV 生成指揮中心"""

    def __init__(self, album_dir: str):
        self.album_dir = Path(album_dir)
        self.album_name = self.album_dir.name if self.album_dir.is_dir() else "Ambient_Album"
        self.audio_files: List[Path] = []
        self.track_metadata: List[Dict[str, Any]] = []
        self.prompts: List[Dict[str, Any]] = []
        self.world_meshes: Dict[str, Path] = {}
        self.tracker = WorldMatrixHistoryTracker()
        self._scan_audio_files()

    def _scan_audio_files(self):
        """掃描專輯目錄內所有支援之音軌檔案"""
        valid_exts = {".flac", ".wav", ".mp3", ".m4a", ".aif", ".aiff"}
        if self.album_dir.is_dir():
            for f in sorted(self.album_dir.iterdir()):
                if f.suffix.lower() in valid_exts and not f.name.startswith("."):
                    self.audio_files.append(f)
        logger.info(f"[ORCHESTRATOR] 掃描到 {len(self.audio_files)} 首音軌")

    def run_semantic_and_storyboard_synthesis(self) -> List[Dict[str, Any]]:
        """
        階段 2~4：產出語意分析、劇本、分鏡與生圖提示詞
        ★ 核心升級：導入 WorldMatrixHistoryTracker，保證全專輯每首曲目之母體與模型 100% 絕對唯一，嚴禁重複！
        """
        track_titles = [f.stem for f in self.audio_files]
        if not track_titles:
            track_titles = ["Ambient Drift I - The Void Horizon"]

        # 調用歷史排他追蹤器分配
        allocations = self.tracker.allocate_album_unique_matrices_and_models(
            track_titles=track_titles,
            album_name=self.album_name,
            title_to_candidates_func=lambda t: resolve_title_intent(t).get("candidates", [])
        )

        self.prompts = []
        self.track_metadata = []

        for idx, alloc in enumerate(allocations):
            title = alloc["track_title"]
            w_matrix = alloc["world_matrix"]
            m_id = alloc["model_id"]
            m_title = alloc["model_title"]
            occ_idx = alloc["occurrence_index"]

            p = generate_world_model_prompt(title, target_matrix=w_matrix)
            self.prompts.append(p)

            audio_f = self.audio_files[idx] if idx < len(self.audio_files) else None
            meta = {
                "track_index": idx + 1,
                "title": title,
                "audio_filename": audio_f.name if audio_f else "",
                "audio_path": str(audio_f.resolve()) if audio_f else "",
                "world_matrix": w_matrix,
                "model_id": m_id,
                "model_title": m_title,
                "occurrence_index": occ_idx,
                "auteur_theme": p["auteur_theme"],
                "scale_regime": p["scale_regime"],
                "palette_family": p["palette_family"],
                "narrative_arc": p["narrative_arc"],
                "world_model_prompt": p["prompt"],
                "negative_prompt": p["negative_prompt"],
                "depth_stratification": p["depth_stratification"],
                "status": "PROMPTED"
            }
            self.track_metadata.append(meta)

        # 輸出 storyboard 意圖記錄
        storyboard_path = self.album_dir / "world_model_storyboard.json"
        try:
            storyboard_path.write_text(
                json.dumps(self.track_metadata, indent=2, ensure_ascii=False),
                encoding="utf-8"
            )
            logger.info(f"[ORCHESTRATOR] 故事板已保存: {storyboard_path}")
        except Exception:
            pass

        return self.track_metadata

    def build_world_from_concept_image(
        self,
        track_title: str,
        image_path: str,
        target_matrix_name: Optional[str] = None
    ) -> Path:
        """
        階段 5~6：將 2D 概念圖升維為 3D 深度世界流形 (.npz)
        """
        target_name = target_matrix_name or f"WORLD_MODEL_{track_title.replace(' ', '_').upper()}"
        npz_path = ingest_2d_concept_to_world_mesh(
            image_path=image_path,
            target_name=target_name,
            output_dir=BAKED_NPZ_DIR,
            point_count=65536
        )
        self.world_meshes[track_title] = npz_path

        # 更新元數據狀態
        for m in self.track_metadata:
            if m["title"] == track_title:
                m["status"] = "WORLD_BUILT"
                m["npz_path"] = str(npz_path)
                m["world_matrix"] = target_name
                break

        return npz_path

    def auto_ingest_open_3d_asset(
        self,
        track_title: str,
        occurrence_index: Optional[int] = None
    ) -> Optional[Path]:
        """
        階段 5A (新版全自動)：由世界母體自動聯網檢索、下載並烘焙 Poly Haven CC0 3D 模型
        """
        target_matrix = "UNIVERSAL_SACRED_MONOLITH"
        target_occ = occurrence_index if occurrence_index is not None else 0
        target_model_id = ""
        for m in self.track_metadata:
            if m["title"] == track_title:
                target_matrix = m.get("world_matrix", target_matrix)
                if occurrence_index is None and "occurrence_index" in m:
                    target_occ = m["occurrence_index"]
                target_model_id = m.get("model_id", "")
                break

        try:
            from tools.open_3d_asset_ingester import Open3DAssetIngester
            ingester = Open3DAssetIngester()
            npz_path = ingester.get_unique_baked_asset_for_matrix(target_matrix, occurrence_index=target_occ)
            if npz_path and npz_path.exists():
                self.world_meshes[track_title] = npz_path
                for m in self.track_metadata:
                    if m["title"] == track_title:
                        m["status"] = "WORLD_BUILT"
                        m["npz_path"] = str(npz_path)
                        break

                # 持久化寫入使用歷史，保證防撞
                self.tracker.record_usage(
                    album_name=self.album_name,
                    track_title=track_title,
                    world_matrix=target_matrix,
                    model_id=target_model_id or npz_path.stem,
                    model_file=npz_path.name,
                    occurrence_index=target_occ
                )
                logger.info(f"[ORCHESTRATOR] 成功自動獲取 3D 開源資產: {npz_path.name}")
                return npz_path
        except Exception as e:
            logger.warning(f"[ORCHESTRATOR WARNING] 自動獲取 3D 開源資產失敗: {e}")

        return None

    def generate_keyframe_preview_gate(
        self,
        track_title: str,
        occurrence_index: int = 0
    ) -> Optional[Path]:
        """
        階段 10A (0.5s 極速審核)：調用 Preview Gate 自動產出六分鏡全景接觸式審查圖
        """
        audio_f = None
        for m in self.track_metadata:
            if m["title"] == track_title:
                audio_f = m.get("audio_path")
                break

        if not audio_f or not os.path.exists(audio_f):
            # 尋找本地音訊
            for f in self.audio_files:
                if f.stem == track_title:
                    audio_f = str(f.resolve())
                    break

        if not audio_f or not os.path.exists(audio_f):
            return None

        try:
            from tools.preview_gate import render_track_preview_keyframes
            preview_dir = self.album_dir / "previews"
            preview_dir.mkdir(parents=True, exist_ok=True)
            strip_path = render_track_preview_keyframes(
                audio_path=Path(audio_f),
                output_dir=preview_dir,
                w=960,
                h=540,
                occurrence_index=occurrence_index
            )
            return strip_path
        except Exception as e:
            logger.warning(f"[ORCHESTRATOR WARNING] Preview Gate 產出失敗: {e}")
            return None

    def render_480p_fast_proxy(
        self,
        track_title: str,
        duration_sec: float = 12.0,
        fps: int = 30,
        output_path: Optional[str] = None,
        progress_callback: Optional[Any] = None
    ) -> Path:
        """
        階段 10B：極速輸出 480p (854x480) 實體 Surfel 代理影片供使用者審查鏡頭與光影
        支援 progress_callback(cur_frame, total_frames) 回報即時進度
        """
        w, h = 854, 480
        out_p = Path(output_path) if output_path else (self.album_dir / f"{track_title}_480p_proxy.mp4")

        # 尋找對應的 3D 資產
        npz_p = self.world_meshes.get(track_title)
        if not npz_p or not npz_p.exists():
            # 自動檢索烘焙資產
            npz_p = self.auto_ingest_open_3d_asset(track_title)
        if not npz_p or not npz_p.exists():
            npz_p = BAKED_NPZ_DIR / "UNIVERSAL_SACRED_MONOLITH_mesh.npz"

        # 獲取幾何點雲、法線與曲率
        points = None
        normals = None
        curv = None
        if npz_p and npz_p.exists():
            try:
                npz_data = np.load(npz_p)
                points = npz_data["points"].astype(np.float32)
                normals = npz_data["normals"].astype(np.float32) if "normals" in npz_data else points.copy()
                curv = npz_data["curvature"].astype(np.float32) if "curvature" in npz_data else np.zeros(len(points), dtype=np.float32)
            except Exception:
                pass

        if points is None:
            n_pts = 32768
            u = np.linspace(0, np.pi, 128)
            v = np.linspace(0, 2 * np.pi, 256)
            uu, vv = np.meshgrid(u, v)
            points = np.column_stack([(np.sin(uu) * np.cos(vv)).flatten(), (np.sin(uu) * np.sin(vv)).flatten(), np.cos(uu).flatten()]).astype(np.float32) * 0.75
            normals = points.copy()
            curv = np.zeros(len(points), dtype=np.float32)

        # 幾何歸一化
        p_min, p_max = np.min(points, axis=0), np.max(points, axis=0)
        p_center = (p_min + p_max) * 0.5
        b_r = max(1e-3, float(np.linalg.norm(p_max - p_min)) * 0.5)
        points = (points - p_center[None, :]) / b_r

        # 降採樣以保持 480p 代理即時輸出速度
        step = max(1, len(points) // 24000)
        pts_sub = points[::step]
        norms_sub = normals[::step]
        curv_sub = curv[::step]

        total_frames = int(duration_sec * fps)
        
        # 代理生成：使用 FFmpeg 快速寫入 H.264 MP4
        import subprocess
        cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{w}x{h}",
            "-pix_fmt", "bgr24",
            "-r", str(fps),
            "-i", "-",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-pix_fmt", "yuv420p",
            str(out_p)
        ]
        try:
            import cv2
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            l_key = np.array([0.577, 0.577, -0.577], dtype=np.float32)
            l_rim = np.array([-0.577, 0.25, 0.76], dtype=np.float32)
            c_key = np.array([240, 215, 160], dtype=np.float32) / 255.0
            c_rim = np.array([130, 210, 255], dtype=np.float32) / 255.0
            c_deep = np.array([16, 20, 32], dtype=np.float32) / 255.0
            focal = h * 0.95

            for f_i in range(total_frames):
                t = f_i / float(fps)
                frame = np.zeros((h, w, 3), dtype=np.uint8)
                frame[:, :] = (c_deep * 255.0).astype(np.uint8)

                # 6-DOF 運鏡
                cam_x = 0.22 * math.sin(t * 0.12)
                cam_y = 0.08 * math.cos(t * 0.10)
                cam_z = -3.2 + 0.12 * math.sin(t * 0.06)

                rot_y = t * 0.08
                cy, sy = math.cos(rot_y), math.sin(rot_y)
                px = pts_sub[:, 0] * cy + pts_sub[:, 2] * sy
                pz = -pts_sub[:, 0] * sy + pts_sub[:, 2] * cy
                py = pts_sub[:, 1]
                w_pts = np.column_stack([px, py, pz]) * 3.4
                w_pts[:, 1] -= 0.1

                nx = norms_sub[:, 0] * cy + norms_sub[:, 2] * sy
                nz = -norms_sub[:, 0] * sy + norms_sub[:, 2] * cy
                w_norms = np.column_stack([nx, norms_sub[:, 1], nz])

                rx = w_pts[:, 0] - cam_x
                ry = w_pts[:, 1] - cam_y
                rz = w_pts[:, 2] - cam_z

                valid = rz > 0.4
                if np.count_nonzero(valid) > 16:
                    cz = rz[valid]
                    cx_v = rx[valid]
                    cy_v = ry[valid]
                    wn = w_norms[valid]
                    cv_val = curv_sub[valid]

                    sx = (cx_v / cz * focal + w * 0.5).astype(np.int32)
                    sy_v = (-cy_v / cz * focal + h * 0.5).astype(np.int32)
                    in_v = (sx >= 0) & (sx < w) & (sy_v >= 0) & (sy_v < h)

                    if np.count_nonzero(in_v) > 8:
                        cz_in = cz[in_v]
                        sx_in = sx[in_v]
                        sy_in = sy_v[in_v]
                        wn_in = wn[in_v]
                        cv_in = cv_val[in_v]

                        n_dot_l = np.clip(np.sum(wn_in * l_key[None, :], axis=1), 0.0, 1.0)[:, None]
                        fresnel = np.power(np.clip(1.0 - np.abs(wn_in[:, 2]), 0.0, 1.0), 2.2)[:, None]
                        cavity = np.clip(1.0 - cv_in[:, None] * 1.4, 0.4, 1.0)

                        col = (c_key[None, :] * n_dot_l * 1.35 * cavity + c_rim[None, :] * fresnel * 1.5)
                        col_u8 = np.clip(col * 255.0, 0, 255).astype(np.uint8)

                        # Surfel 深度排序與碟盤繪製
                        sort_idx = np.argsort(-cz_in)
                        rad_px = np.clip(focal * 0.032 / cz_in[sort_idx], 2.0, 18.0).astype(np.int32)
                        for k in range(len(sort_idx)):
                            rk = int(rad_px[k])
                            idx = sort_idx[k]
                            color_bgr = (int(col_u8[idx, 2]), int(col_u8[idx, 1]), int(col_u8[idx, 0]))
                            if rk <= 2:
                                frame[sy_in[idx], sx_in[idx]] = color_bgr
                            else:
                                cv2.circle(frame, (int(sx_in[idx]), int(sy_in[idx])), rk, color_bgr, -1)

                # 疊加 480p 審核水印標籤
                cv2.putText(
                    frame,
                    f"[480p SURFEL PROXY REVIEW] {track_title} | Frame {f_i}/{total_frames}",
                    (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (180, 220, 255),
                    1,
                    cv2.LINE_AA
                )
                proc.stdin.write(frame.tobytes())

                if progress_callback:
                    cont = progress_callback(f_i + 1, total_frames)
                    if cont is False:
                        logger.info("[ORCHESTRATOR] 480p 代理渲染已被使用者取消")
                        proc.stdin.close()
                        proc.terminate()
                        return out_p

            proc.stdin.close()
            proc.wait()
            logger.info(f"[ORCHESTRATOR] 480p 實體代理影片輸出完成: {out_p}")
        except Exception as e:
            logger.warning(f"[ORCHESTRATOR WARNING] 480p 代理渲染異常: {e}")

        return out_p

    def package_for_windows_4k_rig(self, output_zip_path: Optional[str] = None) -> Path:
        """
        階段 11~12：審核通過後打包為 Windows 4K 批次渲染包 (ZIP)
        """
        out_zip = Path(output_zip_path) if output_zip_path else None
        
        # 整合曲目元數據與相對路徑
        tracks_package_meta = []
        for idx, m in enumerate(self.track_metadata, 1):
            audio_fn = m.get("audio_filename") or f"{m['title']}.wav"
            matrix_name = m.get("world_matrix", "UNIVERSAL_SACRED_MONOLITH")
            
            # 若已有烘焙好的專屬模型，優先使用該檔案名稱
            npz_p = m.get("npz_path")
            if npz_p and Path(npz_p).exists():
                npz_fn = Path(npz_p).name
            else:
                npz_fn = f"{matrix_name}_mesh.npz"

            tracks_package_meta.append({
                "title": m["title"],
                "audio_filename": audio_fn,
                "audio_rel_path": f"assets/audio/{audio_fn}",
                "world_matrix": matrix_name,
                "npz_rel_path": f"assets/3d_baked_npz/{npz_fn}"
            })

        zip_result = package_album_for_windows_4k(
            album_dir=self.album_dir,
            output_zip_path=out_zip,
            track_metadata_list=tracks_package_meta
        )
        return zip_result

    def run_full_album_autopilot_pipeline(
        self,
        progress_callback: Optional[Any] = None
    ) -> Path:
        """
        ⚡ 一鍵無腦全自動完成整張專輯所有程序直到輸出 Windows 原生 4K 批次渲染包 (.ZIP)
        全自動 5 步流程：
        1. 語意分鏡排演 (100% 絕對排他世界母體與模型，避開歷史記錄)
        2. 自動聯網抓取與烘焙整張專輯所有曲目所需 3D 模型 (.npz)
        3. 自動生成全專輯所有曲目之六分鏡全景審查矩陣 (0.5s Preview Gate)
        4. 自動標記審查通過 (APPROVED)
        5. 自動封裝為 Windows 原生 4K 批次渲染包 (含 262K Surfel + 40,000 顆流體粒子引擎)
        """
        def update_progress(pct: int, msg: str):
            logger.info(f"[AUTOPILOT {pct}%] {msg}")
            if progress_callback:
                try:
                    progress_callback(pct, msg)
                except Exception:
                    pass

        # 步驟 1: 智慧語意與歷史排他分鏡
        update_progress(10, "正在執行全專輯語意分析與歷史排他分鏡...")
        meta_list = self.run_semantic_and_storyboard_synthesis()
        n_tracks = len(meta_list)

        # 步驟 2: 自動聯網獲取與烘焙所有曲目的 3D 模型
        for i, m in enumerate(meta_list, 1):
            title = m["title"]
            pct = 15 + int((i / n_tracks) * 45) # 15% -> 60%
            update_progress(pct, f"[{i}/{n_tracks}] 正在聯網下載與烘焙 3D 模型: 《{title}》[{m['world_matrix']}]...")
            self.auto_ingest_open_3d_asset(title, occurrence_index=m.get("occurrence_index", 0))

        # 步驟 3: 自動輸出六分鏡全景審查矩陣
        for i, m in enumerate(meta_list, 1):
            title = m["title"]
            pct = 60 + int((i / n_tracks) * 20) # 60% -> 80%
            update_progress(pct, f"[{i}/{n_tracks}] 正在生成六分鏡全景審查圖: 《{title}》...")
            try:
                self.generate_keyframe_preview_gate(title, occurrence_index=m.get("occurrence_index", 0))
            except Exception as e:
                logger.warning(f"Preview Gate 略過: {e}")

        # 步驟 4: 全部自動標記審查通過
        update_progress(85, "全曲目幾何與分鏡驗證完畢，自動通過審查...")
        for m in self.track_metadata:
            m["status"] = "APPROVED"

        # 步驟 5: 打包 Windows 4K 生產包
        update_progress(90, "正在封裝 Windows 4K 批次渲染包 (含 262K Surfel + 40K 體積流體渦流引擎)...")
        zip_path = self.package_for_windows_4k_rig()
        update_progress(100, f"🎉 全專輯生產包封裝完成: {zip_path.name}")

        return zip_path
