# -*- coding: utf-8 -*-
"""
SAVAP Module Evolution Lab Tab (v3.0)
=====================================
「基因模組智能創作與進化實驗室」：
1. 從 SQLite `ModuleVaultDB` 毫秒級挑選 1~2 個已驗證下載模組作為親本 (Parent A / Parent B)
2. 執行三層漸進式進化：
   - L1：零崩潰自動音畫接線 (`window.SAVAP_AUDIO`) + `@wizard` 推子 + 莫蘭迪彩度護欄
   - L2：定向美學突變（透過結構化 LLM）
   - L3：跨模組基因雜交 Crossover
3. 自動通過 `validate_js_viability`（含 `node --check` 語法檢核），產出 2×2 候選子代卡片
4. 支援一鍵送右側 16:9 隔離沙盒即時動態預覽，並由人類藝術總監點擊「💎 收編入庫」寫入完整血統 Lineage。
"""

import json
import os
from typing import Any, Dict, List, Optional

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.module_evolution_engine import EvolutionCandidate, ModuleEvolutionEngine
from core.module_vault_db import ModuleVaultDB


class _EvolutionWorker(QThread):
    finished_candidates = pyqtSignal(list)
    failed = pyqtSignal(str)

    def __init__(
        self,
        parent_a_code: str,
        parent_a_id: str,
        parent_a_meta: Dict[str, Any],
        parent_b_code: Optional[str],
        parent_b_id: Optional[str],
        parent_b_meta: Optional[Dict[str, Any]],
        level: str,
        directive: str,
    ):
        super().__init__()
        self.parent_a_code = parent_a_code
        self.parent_a_id = parent_a_id
        self.parent_a_meta = parent_a_meta
        self.parent_b_code = parent_b_code
        self.parent_b_id = parent_b_id
        self.parent_b_meta = parent_b_meta
        self.level = level
        self.directive = directive

    def run(self):
        try:
            engine = ModuleEvolutionEngine()
            quad = engine.generate_evolution_quad(
                parent_a_code=self.parent_a_code,
                parent_a_id=self.parent_a_id,
                parent_a_meta=self.parent_a_meta,
                parent_b_code=self.parent_b_code,
                parent_b_id=self.parent_b_id,
                parent_b_meta=self.parent_b_meta,
                level=self.level,
                directive=self.directive,
                use_llm=(self.level in ("L2", "L3")),
            )
            self.finished_candidates.emit(quad)
        except Exception as e:
            self.failed.emit(str(e))


class ModuleEvolutionLabTab(QWidget):
    """三層視覺模組智能進化與 2×2 選種實驗室。"""

    previewCodeRequested = pyqtSignal(str, str)  # (title, js_code)
    moduleEvolvedAndSaved = pyqtSignal(str)      # (new_module_id)

    def __init__(self, main_window=None, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        self.workspace_dir = os.path.dirname(os.path.abspath(__file__))
        self.custom_visuals_dir = os.path.join(self.workspace_dir, "custom_visuals")
        self.vault_db = ModuleVaultDB()
        self.current_candidates: List[EvolutionCandidate] = []
        self._worker: Optional[_EvolutionWorker] = None
        self._parent_rows: List[Dict[str, Any]] = []

        self._init_ui()
        self.refresh_parent_pool()

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Header
        header = QLabel("🧬 智能模組進化實驗室 (3-Tier Module Evolution Lab)")
        header.setStyleSheet("font-size: 15px; font-weight: bold; color: #f4f4f5;")
        root.addWidget(header)

        self.lbl_stats = QLabel("正在讀取 SQLite 基因庫...")
        self.lbl_stats.setStyleSheet("font-size: 11px; color: #a1a1aa;")
        root.addWidget(self.lbl_stats)

        # Parent Selection Box
        ctrl_frame = QFrame(self)
        ctrl_frame.setStyleSheet(
            "QFrame { background: #18181b; border: 1px solid #27272a; border-radius: 6px; }"
        )
        ctrl_layout = QVBoxLayout(ctrl_frame)
        ctrl_layout.setContentsMargins(10, 10, 10, 10)
        ctrl_layout.setSpacing(8)

        row_filter = QHBoxLayout()
        self.search_input = QLineEdit(self)
        self.search_input.setPlaceholderText("🔍 搜尋親本模組名稱 / 作者 / 標籤...")
        self.search_input.textChanged.connect(self.refresh_parent_pool)
        self.tier_combo = QComboBox(self)
        self.tier_combo.addItems(["S", "A", "ALL"])
        self.tier_combo.currentTextChanged.connect(self.refresh_parent_pool)
        btn_sync = QPushButton("🔄 同步基因庫", self)
        btn_sync.clicked.connect(self._sync_vault_from_disk)
        row_filter.addWidget(self.search_input, 3)
        row_filter.addWidget(QLabel("分級:", self))
        row_filter.addWidget(self.tier_combo, 1)
        row_filter.addWidget(btn_sync, 1)
        ctrl_layout.addLayout(row_filter)

        row_parents = QHBoxLayout()
        self.combo_parent_a = QComboBox(self)
        self.combo_parent_b = QComboBox(self)
        row_parents.addWidget(QLabel("親本 A (主拓撲):", self))
        row_parents.addWidget(self.combo_parent_a, 2)
        row_parents.addWidget(QLabel("親本 B (L3 雜交):", self))
        row_parents.addWidget(self.combo_parent_b, 2)
        ctrl_layout.addLayout(row_parents)

        row_mode = QHBoxLayout()
        self.combo_level = QComboBox(self)
        self.combo_level.addItems([
            "L1 — 零崩潰自動音畫賦能 & 參數突變 (離線秒產)",
            "L2 — 定向美學突變 (LLM 結構化改寫)",
            "L3 — 跨模組基因雜交 Crossover (親本 A × 親本 B)",
        ])
        self.directive_input = QLineEdit(self)
        self.directive_input.setPlaceholderText("美學進化指令（例：暗房莫蘭迪色階、增強低頻深呼吸、極簡留白）")
        self.directive_input.setText("暗房莫蘭迪電影質感、平滑低頻律動與克制留白")
        self.btn_evolve = QPushButton("🧬 演化 4 格候選子代", self)
        self.btn_evolve.setStyleSheet(
            "QPushButton { background: #dc2626; color: white; font-weight: bold; padding: 6px 14px; border-radius: 4px; }"
            "QPushButton:hover { background: #ef4444; }"
        )
        self.btn_evolve.clicked.connect(self._start_evolution)
        row_mode.addWidget(self.combo_level, 2)
        row_mode.addWidget(self.directive_input, 3)
        row_mode.addWidget(self.btn_evolve, 1)
        ctrl_layout.addLayout(row_mode)

        root.addWidget(ctrl_frame)

        # 2x2 Candidate Selection Grid
        grid_title = QLabel("👁️ 2×2 候選子代選種台（人類藝術總監點擊預覽並擇優收編）")
        grid_title.setStyleSheet("font-size: 12px; font-weight: bold; color: #e4e4e7;")
        root.addWidget(grid_title)

        self.grid_layout = QGridLayout()
        self.grid_layout.setSpacing(8)
        self.card_widgets: List[Dict[str, Any]] = []
        for idx in range(4):
            card = QFrame(self)
            card.setStyleSheet(
                "QFrame { background: #111114; border: 1px solid #27272a; border-radius: 6px; }"
            )
            cl = QVBoxLayout(card)
            cl.setContentsMargins(10, 8, 10, 8)
            cl.setSpacing(4)
            lbl_name = QLabel(f"候選 #{idx + 1} — 等待演化", card)
            lbl_name.setStyleSheet("font-weight: bold; color: #f4f4f5; font-size: 12px;")
            lbl_meta = QLabel("尚無子代", card)
            lbl_meta.setStyleSheet("color: #a1a1aa; font-size: 11px;")
            lbl_meta.setWordWrap(True)
            btn_row = QHBoxLayout()
            btn_prev = QPushButton("▶ 沙盒預覽", card)
            btn_prev.setEnabled(False)
            btn_prev.clicked.connect(lambda _=False, i=idx: self._preview_candidate(i))
            btn_save = QPushButton("💎 收編入庫 (Tier-S)", card)
            btn_save.setEnabled(False)
            btn_save.setStyleSheet("QPushButton { background: #059669; color: white; padding: 4px 8px; border-radius: 4px; }")
            btn_save.clicked.connect(lambda _=False, i=idx: self._save_candidate(i))
            btn_row.addWidget(btn_prev)
            btn_row.addWidget(btn_save)
            cl.addWidget(lbl_name)
            cl.addWidget(lbl_meta)
            cl.addLayout(btn_row)
            self.grid_layout.addWidget(card, idx // 2, idx % 2)
            self.card_widgets.append({
                "lbl_name": lbl_name,
                "lbl_meta": lbl_meta,
                "btn_prev": btn_prev,
                "btn_save": btn_save,
            })
        root.addLayout(self.grid_layout)

        # Log output
        self.log_box = QTextEdit(self)
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumHeight(110)
        self.log_box.setStyleSheet("background: #09090b; color: #a1a1aa; font-family: Menlo, monospace; font-size: 11px;")
        root.addWidget(self.log_box)

    def _log(self, msg: str):
        self.log_box.append(msg)

    def _sync_vault_from_disk(self):
        exp_db = os.path.join(self.workspace_dir, "module_expressive_db.json")
        res = self.vault_db.sync_from_disk(self.custom_visuals_dir, expressive_db_path=exp_db)
        self._log(f"🔄 基因庫同步完成：掃描 {res['scanned']} 檔，更新 {res['updated']} 檔。")
        self.refresh_parent_pool()

    def refresh_parent_pool(self):
        stats = self.vault_db.get_stats()
        self.lbl_stats.setText(
            f"SQLite 基因庫：共 {stats['total']} 檔 | Tier-S 藝廊池: {stats['tier_S']} | "
            f"Tier-A 可用池: {stats['tier_A']} | 已進化子代: {stats['evolved']} | 音畫就緒: {stats['audio_reactive']}"
        )
        tier = self.tier_combo.currentText()
        search = self.search_input.text()
        rows, _ = self.vault_db.query_modules(tier=tier, search=search, limit=250, offset=0)
        # 若預設 Tier-S 為空（尚未星標/精選），自動降階顯示 Tier-A 避免空白選單
        if not rows and tier == "S" and not search.strip() and stats["tier_A"] > 0:
            self.tier_combo.blockSignals(True)
            self.tier_combo.setCurrentText("A")
            self.tier_combo.blockSignals(False)
            rows, _ = self.vault_db.query_modules(tier="A", search="", limit=250, offset=0)
        self._parent_rows = rows

        self.combo_parent_a.clear()
        self.combo_parent_b.clear()
        for r in rows:
            label = f"[{r['tier']}·G{r['generation']}] {r['name']} ({r['module_id']})"
            self.combo_parent_a.addItem(label, r["module_id"])
            self.combo_parent_b.addItem(label, r["module_id"])
        if self.combo_parent_b.count() > 1:
            self.combo_parent_b.setCurrentIndex(1)

    def _load_module_json(self, module_id: str) -> Optional[Dict[str, Any]]:
        row = self.vault_db.get_module(module_id)
        if not row or not os.path.exists(row["file_path"]):
            return None
        with open(row["file_path"], "r", encoding="utf-8", errors="ignore") as f:
            return json.load(f)

    def _start_evolution(self):
        pa_id = self.combo_parent_a.currentData()
        pb_id = self.combo_parent_b.currentData()
        if not pa_id:
            QMessageBox.warning(self, "未選擇親本", "請先同步基因庫並選擇親本 A。")
            return
        pa_data = self._load_module_json(pa_id)
        if not pa_data:
            QMessageBox.warning(self, "讀取失敗", f"找不到親本檔案：{pa_id}")
            return
        pb_data = self._load_module_json(pb_id) if pb_id else None

        level_text = self.combo_level.currentText()
        level = "L1" if level_text.startswith("L1") else ("L2" if level_text.startswith("L2") else "L3")
        directive = self.directive_input.text().strip() or "暗房莫蘭迪電影質感"

        self.btn_evolve.setEnabled(False)
        self.btn_evolve.setText("⏳ 進化演算中...")
        self._log(f"🧬 啟動 {level} 進化：親本 A={pa_id}" + (f", 親本 B={pb_id}" if level == "L3" else ""))

        self._worker = _EvolutionWorker(
            parent_a_code=pa_data.get("code", ""),
            parent_a_id=pa_id,
            parent_a_meta=pa_data,
            parent_b_code=(pb_data.get("code", "") if pb_data else None),
            parent_b_id=pb_id,
            parent_b_meta=pb_data,
            level=level,
            directive=directive,
        )
        self._worker.finished_candidates.connect(self._on_evolution_done)
        self._worker.failed.connect(self._on_evolution_failed)
        self._worker.start()

    def _on_evolution_done(self, candidates: List[EvolutionCandidate]):
        self.btn_evolve.setEnabled(True)
        self.btn_evolve.setText("🧬 演化 4 格候選子代")
        self.current_candidates = candidates

        for idx in range(4):
            cw = self.card_widgets[idx]
            if idx < len(candidates):
                c = candidates[idx]
                badge = "✅ 活體通過" if c.viability_ok else "❌ 語法攔截"
                cw["lbl_name"].setText(f"#{idx + 1} {c.name}")
                cw["lbl_meta"].setText(
                    f"{badge} | {c.mutation_type} | Gen {c.generation} | "
                    f"親本: {', '.join(c.parent_ids)}\n" + " · ".join(c.viability_notes[:2])
                )
                cw["btn_prev"].setEnabled(c.viability_ok)
                cw["btn_save"].setEnabled(c.viability_ok)
            else:
                cw["lbl_name"].setText(f"候選 #{idx + 1} — 無")
                cw["btn_prev"].setEnabled(False)
                cw["btn_save"].setEnabled(False)
        self._log(f"✅ 4 格候選子代演化完成，通過活體檢核：{sum(1 for c in candidates if c.viability_ok)}/4")

    def _on_evolution_failed(self, err: str):
        self.btn_evolve.setEnabled(True)
        self.btn_evolve.setText("🧬 演化 4 格候選子代")
        self._log(f"❌ 演化失敗：{err}")

    def select_parent_module(self, module_id: str):
        """接收從資產庫送來的模組 ID，直接鎖定為親本 A。"""
        if not module_id:
            return
        self.tier_combo.blockSignals(True)
        self.tier_combo.setCurrentText("ALL")
        self.tier_combo.blockSignals(False)
        self.search_input.blockSignals(True)
        self.search_input.setText(module_id)
        self.search_input.blockSignals(False)
        self.refresh_parent_pool()
        for i in range(self.combo_parent_a.count()):
            if self.combo_parent_a.itemData(i) == module_id:
                self.combo_parent_a.setCurrentIndex(i)
                break
        self._log(f"📥 已從基因模組庫載入親本 A：{module_id}")

    def _preview_candidate(self, idx: int):
        if idx >= len(self.current_candidates):
            return
        cand = self.current_candidates[idx]
        self.previewCodeRequested.emit(cand.name, cand.code)
        if self.main_window and hasattr(self.main_window, "editor"):
            try:
                # 繼承親本 custom_html / custom_css / inline_assets / scaling_mode，避免殘留舊模組依賴
                assets = cand.inherited_assets or {}
                if hasattr(self.main_window, "current_custom_html"):
                    self.main_window.current_custom_html = assets.get("custom_html", "")
                if hasattr(self.main_window, "current_custom_css"):
                    self.main_window.current_custom_css = assets.get("custom_css", "")
                if hasattr(self.main_window, "current_inline_assets"):
                    self.main_window.current_inline_assets = assets.get("inline_assets", {})
                if hasattr(self.main_window, "name_input"):
                    self.main_window.name_input.setText(cand.candidate_id)
                self.main_window.editor.setPlainText(cand.code)
                if hasattr(self.main_window, "compile_and_run_sandbox"):
                    self.main_window.compile_and_run_sandbox()
                    self._log(f"▶ 已將候選 #{idx + 1} ({cand.candidate_id}) 送入右側 16:9 隔離沙盒即時預覽。")
            except Exception as e:
                self._log(f"⚠️ 沙盒預覽失敗：{e}")

    def _save_candidate(self, idx: int):
        if idx >= len(self.current_candidates):
            return
        cand = self.current_candidates[idx]
        out_path = self.vault_db.register_evolved_module(
            custom_visuals_dir=self.custom_visuals_dir,
            module_id=cand.candidate_id,
            name=cand.name,
            code=cand.code,
            parent_ids=cand.parent_ids,
            mutation_type=cand.mutation_type,
            generation=cand.generation,
            parent_licenses=cand.parent_licenses,
            tier="S",
            inherited_assets=cand.inherited_assets,
        )
        self._log(f"💎 已收編進化子代至 Tier-S 藝廊庫：{os.path.basename(out_path)}")
        self.moduleEvolvedAndSaved.emit(cand.candidate_id)
        self.refresh_parent_pool()
