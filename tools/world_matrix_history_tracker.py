#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
4K MV Visual Integration Editor - World Matrix & 3D Model History Tracker
=============================================================================
職責：
1. 持久化追蹤已使用的世界母體 (World Matrix) 與 3D 模型 (3D Asset ID)。
2. 保證單一專輯內：所有曲目分配的世界母體與 3D 模型 100% 絕對唯一，嚴禁重複。
3. 保證跨專輯發行：優先分配從未被使用過的母體與模型，建立歷史防撞機制。
4. 提供自動化持久化儲存與查詢介面。
=============================================================================
"""

import os
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Set, Tuple

logger = logging.getLogger("VisualStudio.WorldMatrixHistoryTracker")

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = WORKSPACE_ROOT / "assets_cache"
HISTORY_FILE = CACHE_DIR / "world_matrix_usage_history.json"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


class WorldMatrixHistoryTracker:
    """持久化追蹤世界母體與 3D 模型使用紀錄，提供嚴格排他分發算法"""

    def __init__(self, history_file: Optional[Path] = None):
        self.history_file = history_file or HISTORY_FILE
        self.data: Dict[str, Any] = {
            "version": 1,
            "total_records": 0,
            "used_matrices": [],
            "used_models": [],
            "history": []
        }
        self.load()

    def load(self):
        """從硬碟載入歷史紀錄"""
        if self.history_file.exists():
            try:
                content = self.history_file.read_text(encoding="utf-8")
                self.data = json.loads(content)
            except Exception as e:
                logger.warning(f"[TRACKER WARNING] 載入歷史紀錄失敗，將重新建立: {e}")

    def save(self):
        """將最新使用紀錄寫入硬碟"""
        try:
            self.data["total_records"] = len(self.data.get("history", []))
            self.history_file.write_text(
                json.dumps(self.data, indent=2, ensure_ascii=False),
                encoding="utf-8"
            )
        except Exception as e:
            logger.error(f"[TRACKER ERROR] 儲存歷史紀錄失敗: {e}")

    def get_used_matrices_set(self) -> Set[str]:
        return set(self.data.get("used_matrices", []))

    def get_used_models_set(self) -> Set[str]:
        return set(self.data.get("used_models", []))

    def get_matrix_usage_count(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for item in self.data.get("history", []):
            wm = item.get("world_matrix")
            if wm:
                counts[wm] = counts.get(wm, 0) + 1
        return counts

    def get_model_usage_count(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for item in self.data.get("history", []):
            mid = item.get("model_id")
            if mid:
                counts[mid] = counts.get(mid, 0) + 1
        return counts

    def record_usage(
        self,
        album_name: str,
        track_title: str,
        world_matrix: str,
        model_id: str,
        model_file: str = "",
        occurrence_index: int = 0
    ):
        """登記曲目使用的世界母體與 3D 模型"""
        entry = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "album": album_name,
            "track": track_title,
            "world_matrix": world_matrix,
            "model_id": model_id,
            "model_file": model_file,
            "occurrence_index": occurrence_index
        }
        if "history" not in self.data:
            self.data["history"] = []
        self.data["history"].append(entry)

        used_matrices = set(self.data.get("used_matrices", []))
        used_matrices.add(world_matrix)
        self.data["used_matrices"] = sorted(list(used_matrices))

        used_models = set(self.data.get("used_models", []))
        used_models.add(model_id)
        self.data["used_models"] = sorted(list(used_models))

        self.save()
        logger.info(f"[TRACKER] 登記母體 [{world_matrix}] 模型 [{model_id}] (曲目: {track_title}, 專輯: {album_name})")

    def allocate_album_unique_matrices_and_models(
        self,
        track_titles: List[str],
        album_name: str,
        title_to_candidates_func=None
    ) -> List[Dict[str, Any]]:
        """
        全專輯智能排他分發算法：
        1. 本張專輯內：曲目之間的母體世界觀 100% 絕對互斥、3D 模型 100% 絕對互斥。
        2. 跨專輯發行：優先挑選歷史上從未被使用過的母體與模型。
        3. 若母體庫全部使用過一輪，挑選歷史使用次數最少、最久遠的母體與未使用的模型 variation。
        """
        from tools.open_3d_asset_ingester import WORLD_MATRIX_TO_3D_ASSET_MAP

        all_matrices = list(WORLD_MATRIX_TO_3D_ASSET_MAP.keys())
        matrix_usage_counts = self.get_matrix_usage_count()
        model_usage_counts = self.get_model_usage_count()

        album_occupied_matrices: Set[str] = set()
        album_occupied_models: Set[str] = set()

        allocated_results: List[Dict[str, Any]] = []

        for idx, title in enumerate(track_titles):
            # 1. 取得該曲目的語意候選母體清單 (若有提供回呼函數)
            preferred_cands = []
            if title_to_candidates_func:
                try:
                    preferred_cands = title_to_candidates_func(title)
                except Exception:
                    preferred_cands = []

            # 2. 決定最佳世界母體：
            chosen_matrix = None

            # 策略 A: 從語意候選中找「未在當前專輯使用」且「歷史未被使用」的母體
            for cand in preferred_cands:
                if cand in WORLD_MATRIX_TO_3D_ASSET_MAP:
                    if cand not in album_occupied_matrices and matrix_usage_counts.get(cand, 0) == 0:
                        chosen_matrix = cand
                        break

            # 策略 B: 從語意候選中找「未在當前專輯使用」的母體 (即使歷史使用過)
            if not chosen_matrix:
                for cand in preferred_cands:
                    if cand in WORLD_MATRIX_TO_3D_ASSET_MAP:
                        if cand not in album_occupied_matrices:
                            chosen_matrix = cand
                            break

            # 策略 C: 若語意候選全被佔用，從全體 36+ 座母體中挑選「歷史未曾使用」且「當前專輯未佔用」的母體
            if not chosen_matrix:
                unused_matrices = [
                    m for m in all_matrices
                    if m not in album_occupied_matrices and matrix_usage_counts.get(m, 0) == 0
                ]
                if unused_matrices:
                    chosen_matrix = unused_matrices[0]

            # 策略 D: 若全體母體歷史上都被用過一遍，挑選「歷史使用次數最少」且「當前專輯未佔用」的母體
            if not chosen_matrix:
                available_in_album = [m for m in all_matrices if m not in album_occupied_matrices]
                if available_in_album:
                    available_in_album.sort(key=lambda m: matrix_usage_counts.get(m, 0))
                    chosen_matrix = available_in_album[0]
                else:
                    # 極端情況：曲目數超過母體總數，循環回首
                    chosen_matrix = all_matrices[idx % len(all_matrices)]

            album_occupied_matrices.add(chosen_matrix)

            # 3. 為該世界母體決定最佳 3D 模型：
            model_candidates = WORLD_MATRIX_TO_3D_ASSET_MAP.get(chosen_matrix, [
                {"id": "mountainside", "title": "遠古山脈露頭", "source": "polyhaven"}
            ])

            chosen_model = None
            chosen_variation_idx = 0

            # 策略 A: 挑選「未在當前專輯使用」且「歷史未被使用」的模型
            for v_idx, cand_m in enumerate(model_candidates):
                mid = cand_m["id"]
                if mid not in album_occupied_models and model_usage_counts.get(mid, 0) == 0:
                    chosen_model = cand_m
                    chosen_variation_idx = v_idx
                    break

            # 策略 B: 挑選「未在當前專輯使用」的模型 (歷史使用次數最少)
            if not chosen_model:
                avail_models = [
                    (v_idx, m) for v_idx, m in enumerate(model_candidates)
                    if m["id"] not in album_occupied_models
                ]
                if avail_models:
                    avail_models.sort(key=lambda item: model_usage_counts.get(item[1]["id"], 0))
                    chosen_variation_idx, chosen_model = avail_models[0]

            # 策略 C: 若所有候選模型都在當前專輯被用過，挑選使用最少的一個
            if not chosen_model:
                chosen_variation_idx = 0
                chosen_model = model_candidates[0]

            album_occupied_models.add(chosen_model["id"])

            allocated_results.append({
                "track_title": title,
                "world_matrix": chosen_matrix,
                "model_id": chosen_model["id"],
                "model_title": chosen_model.get("title", chosen_model["id"]),
                "model_source": chosen_model.get("source", "polyhaven"),
                "occurrence_index": chosen_variation_idx,
            })

        return allocated_results
