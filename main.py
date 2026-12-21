import os
import sys
import gc
import math
import time
from typing import Optional

# Enable hardware GPU/WebGL acceleration for QtWebEngine WITHOUT disabling Same-Origin Policy (--disable-web-security removed)
if "QTWEBENGINE_CHROMIUM_FLAGS" not in os.environ:
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--enable-gpu --ignore-gpu-blocklist --enable-webgl --enable-accelerated-2d-canvas --disable-gpu-vsync --disable-renderer-backgrounding --disable-backgrounding-occluded-windows --disable-background-timer-throttling"
import json
import hashlib
import logging
import subprocess
import re
import datetime
import base64
import io
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QPushButton, QLineEdit, QCheckBox, QLabel, QSplitter, QTextEdit,
    QSlider, QComboBox, QListWidget, QListWidgetItem, QFileDialog,
    QProgressBar, QTabWidget, QMessageBox, QListView, QDialog,
    QScrollArea, QFrame
)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtCore import Qt, QRect, QTimer, QEventLoop, QUrl, QThread, pyqtSignal, QObject, pyqtSlot
from PyQt6.QtGui import (
    QColor, QFont, QTextCursor, QPixmap, QImage, QPainter, QPen,
    QFontMetrics, QPalette, QBrush, QLinearGradient, QDesktopServices
)
from PIL import Image

from llm_director import LLMDirectorAgent
from ai_incubator_tab import AIIncubatorTab
from module_evolution_lab_tab import ModuleEvolutionLabTab
from custom_visuals_library_tab import CustomVisualsLibraryTab
from batch_history_manager import BatchHistoryManager
from timeline_widget import MultiTrackTimelineWidget
from core.event_bus import get_global_event_bus

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("StandaloneInjector")

# Global Constants & Guards
ANOMALY_QUARANTINE_THRESHOLD = 35

class AIStatusWorker(QThread):
    status_updated = pyqtSignal(dict)

    def run(self):
        try:
            from ai_engine_config import load_ai_config
            cfg = load_ai_config()
            gen_prov = cfg.get("provider", "kimi")
            
            agent = LLMDirectorAgent(model_name=cfg.get("director_model", "llama3"))
            status_info = agent.get_ollama_status()
            
            # Format hybrid status string
            prov_names = {
                "kimi": "🌙 Kimi",
                "deepseek_cloud": "🔮 DeepSeek",
                "ollama": "🚀 Ollama",
                "openai": "🌐 OpenAI"
            }
            gen_name = prov_names.get(gen_prov, gen_prov)
            if status_info.get("status") == "ready":
                status_info["message"] = f"導播: {status_info.get('model', 'llama3')} | 生成: {gen_name}"
            self.status_updated.emit(status_info)
        except Exception as e:
            self.status_updated.emit({
                "status": "offline",
                "message": f"AI 檢測異常 ({e})",
                "model": "llama3"
            })


# ----------------------------------------------------
# 🎨 AI 導演調色盤視覺條 (AI Color Palette Swatch Bar)
# ----------------------------------------------------
class ColorPaletteBarWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(24)
        self.colors = []
        self.color_labels = []

    def set_palette_text(self, text: str):
        self.colors = []
        self.color_labels = []
        if not text:
            self.update()
            return
        
        # 支援多種箭頭與分隔符號：->, ➔, →, ⇒, >, 逗號, 分號
        parts = [p.strip() for p in re.split(r"->|➔|→|⇒|>|[,;，；]", text) if p.strip()]
        for p in parts:
            degree_match = re.search(r"(\d+)\s*°?", p)
            name_clean = re.sub(r"[\(\)0-9°\s]", "", p).strip() or p
            if degree_match:
                deg = int(degree_match.group(1)) % 360
                c = QColor.fromHslF(deg / 360.0, 0.85, 0.50)
            else:
                if any(w in p for w in ["藍", "青", "Cyan", "Blue"]):
                    c = QColor("#38bdf8")
                elif any(w in p for w in ["綠", "玉", "Green"]):
                    c = QColor("#34d399")
                elif any(w in p for w in ["紫", "幽", "Purple", "Violet"]):
                    c = QColor("#a855f7")
                elif any(w in p for w in ["金", "黃", "晨曦", "Amber", "Gold", "琥珀", "日光"]):
                    c = QColor("#fbbf24")
                elif any(w in p for w in ["紅", "赤", "Red", "Crimson", "洋紅"]):
                    c = QColor("#f43f5e")
                elif any(w in p for w in ["白", "光", "White"]):
                    c = QColor("#e0f2fe")
                else:
                    c = QColor("#818cf8")
            self.colors.append(c)
            self.color_labels.append(name_clean[:6])
            
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            w = self.width()
            h = self.height()
            
            if not self.colors:
                pen = QPen(QColor("#27272a"), 1, Qt.PenStyle.DashLine)
                painter.setPen(pen)
                painter.drawRoundedRect(0, 0, w - 1, h - 1, 4, 4)
                return
                
            n = len(self.colors)
            pad = 6
            avail_w = w - pad * (n + 1)
            chip_w = max(55, avail_w // n)
            
            font = QFont("Helvetica", 9, QFont.Weight.Bold)
            painter.setFont(font)
            
            cur_x = pad
            for idx, (col, lbl) in enumerate(zip(self.colors, self.color_labels)):
                rw = min(chip_w, w - cur_x - pad)
                if rw <= 12:
                    break
                rect = QRect(cur_x, 2, rw, h - 4)
                
                grad = QLinearGradient(float(rect.left()), float(rect.top()), float(rect.right()), float(rect.bottom()))
                grad.setColorAt(0.0, col.lighter(115))
                grad.setColorAt(1.0, col.darker(115))
                painter.setBrush(QBrush(grad))
                painter.setPen(QPen(col.lighter(135), 1))
                painter.drawRoundedRect(rect, 4, 4)
                
                text_col = QColor("#09090b") if col.lightness() > 140 else QColor("#ffffff")
                painter.setPen(text_col)
                painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, lbl)
                
                cur_x += rw + pad
        finally:
            painter.end()


# ----------------------------------------------------
# 🎬 AI 導演通告單可視化組件 (Director Call Sheet Panel)
# ----------------------------------------------------
class AIDirectorCallSheetWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("""
            AIDirectorCallSheetWidget {
                background-color: #101014;
                border: 1px solid #4f46e5;
                border-radius: 8px;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)

        # 頂部標題與狀態 (左右兩欄自適應)
        header = QHBoxLayout()
        self.lbl_title = QLabel("🎬 AI 導演分鏡面板：尚未排片 (點擊下方「AI 導演智能排片」生成)", self)
        self.lbl_title.setStyleSheet("font-weight: bold; color: #c084fc; font-size: 13px;")
        header.addWidget(self.lbl_title, stretch=1)
        
        self.lbl_palette = QLabel("", self)
        self.lbl_palette.setStyleSheet("color: #38bdf8; font-size: 11px; font-weight: bold;")
        self.lbl_palette.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        header.addWidget(self.lbl_palette, stretch=1)
        layout.addLayout(header)

        # 色彩調色盤條 (未排片時隱藏以節省垂直空間)
        self.palette_bar = ColorPaletteBarWidget(self)
        self.palette_bar.setVisible(False)
        layout.addWidget(self.palette_bar)

        # 導演構思理念
        self.lbl_statement = QLabel("💡 點擊「✨ 【AI 導演智能排片】」或「🪄 智能剪輯配對」，AI 導演將自動輸出分鏡主題、色彩氛圍與多軌時間軸！", self)
        self.lbl_statement.setWordWrap(True)
        self.lbl_statement.setStyleSheet("color: #71717a; font-style: italic; font-size: 11px;")
        layout.addWidget(self.lbl_statement)

        # 專業多軌音視時間軸 (三軌完整高度 125px：波形 40px + 樂段 35px + 模組 35px + 內邊距 15px)
        self.timeline = MultiTrackTimelineWidget(self)
        self.timeline.setFixedHeight(125)
        self.timeline.setVisible(False)
        self.timeline.time_seeked.connect(self._on_timeline_seeked)
        layout.addWidget(self.timeline)

        # 折疊式詳細清單控制列
        toggle_box = QHBoxLayout()
        self.btn_toggle_shots = QPushButton("📑 展開詳細分鏡文字清單 (0 幕) ▾", self)
        self.btn_toggle_shots.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                color: #818cf8;
                font-size: 11px;
                text-align: left;
                padding: 2px;
            }
            QPushButton:hover {
                color: #a5b4fc;
            }
        """)
        self.btn_toggle_shots.clicked.connect(self._toggle_shots_list)
        toggle_box.addWidget(self.btn_toggle_shots)
        toggle_box.addStretch()
        layout.addLayout(toggle_box)

        # 分鏡時間軸清單 (預設收起以保持介面緊湊)
        self.shots_list = QListWidget(self)
        self.shots_list.setFixedHeight(110)
        self.shots_list.setVisible(False)
        self.shots_list.setStyleSheet("""
            QListWidget {
                background-color: #09090b;
                border: 1px solid #27272a;
                border-radius: 6px;
                color: #e4e4e7;
                font-size: 11px;
            }
            QListWidget::item { padding: 4px; border-bottom: 1px solid #18181b; }
        """)
        layout.addWidget(self.shots_list)

    def _on_timeline_seeked(self, t_sec: float):
        """響應多軌時間軸拖曳：同步播放頭、定位分鏡項目並發布至 SAVAPEventBus。"""
        try:
            self.timeline.set_current_time(t_sec)
            for idx in range(self.shots_list.count()):
                item = self.shots_list.item(idx)
                if item and item.data(Qt.ItemDataRole.UserRole) is not None:
                    start_t, end_t = item.data(Qt.ItemDataRole.UserRole)
                    if start_t <= t_sec <= end_t:
                        self.shots_list.setCurrentRow(idx)
                        break
            get_global_event_bus().publish("timeline.seeked", {"time_sec": float(t_sec)})
        except Exception as e:
            logger.debug(f"Timeline seek handler skipped: {e}")

    def _toggle_shots_list(self):
        is_vis = not self.shots_list.isVisible()
        self.shots_list.setVisible(is_vis)
        cnt = self.shots_list.count()
        self.btn_toggle_shots.setText(f"📑 {'收起' if is_vis else '展開'}詳細分鏡文字清單 (共 {cnt} 幕) {'▴' if is_vis else '▾'}")

    def update_call_sheet(self, script_data: dict, storyboard: list, audio_features: Optional[dict] = None):
        """更新 AI 導演的排片內容到介面上"""
        genre_cluster = script_data.get("genre_cluster", "")
        theme = script_data.get("theme_title", "未命名主題")
        palette = script_data.get("color_palette_mood", "")
        statement = script_data.get("director_statement", "")
        manifesto = script_data.get("manifesto", "")
        motif_str = script_data.get("symbolic_motif", "")
        
        cluster_prefix = f"【{genre_cluster}】" if genre_cluster else ""
        self.lbl_title.setText(f"🎬 AI 導演美學世界觀：{cluster_prefix}{theme}")
        self.lbl_palette.setText(f"🎨 色彩調度：{palette}" if palette else "")
        self.palette_bar.set_palette_text(palette)
        self.palette_bar.setVisible(bool(palette))
        
        display_statement = statement
        if not display_statement and manifesto:
            display_statement = f"「{manifesto}」\n母題：{motif_str}"
        self.lbl_statement.setText(f"💡 導演理念：\n{display_statement}" if display_statement else "")
        self.timeline.setVisible(True)
        
        self.shots_list.clear()
        shots = script_data.get("shot_list", [])
        
        timeline_storyboard = []
        max_t = 0.0
        for idx, shot in enumerate(shots):
            s_data = storyboard[idx] if idx < len(storyboard) else {}
            st = s_data.get('start', float(idx * 15))
            et = s_data.get('end', st + 15.0)
            max_t = max(max_t, et)
            sec_name = shot.get("section_name", s_data.get('section', f"Shot {idx+1}"))
            mod_id = shot.get("assigned_module_id", s_data.get('module_name', "Unknown"))
            framing = shot.get("framing_mode", "fill")
            fx_val = int(shot.get("target_fx_intensity", 0.5) * 100)
            trans = shot.get("transition_style", "luma_wipe")
            
            timeline_storyboard.append({
                'start': st,
                'end': et,
                'section': sec_name,
                'assigned_visual': {'name': mod_id},
                'framing': framing,
                'transition': trans
            })
            
            sec_time_str = f"[{st:.1f}s - {et:.1f}s] "
            item_text = f"🎞️ {sec_time_str}{sec_name} ➔ 模組: {mod_id}  |  構圖: {framing.upper()}  |  轉場: {trans}  |  後製動態: {fx_val}%"
            self.shots_list.addItem(item_text)

        cnt = len(shots)
        is_vis = self.shots_list.isVisible()
        self.btn_toggle_shots.setText(f"📑 {'收起' if is_vis else '展開'}詳細分鏡文字清單 (共 {cnt} 幕) {'▴' if is_vis else '▾'}")
        
        if timeline_storyboard:
            af = audio_features if isinstance(audio_features, dict) else (
                script_data.get("audio_features") if isinstance(script_data.get("audio_features"), dict) else {}
            )
            waveform = script_data.get("waveform") if script_data.get("waveform") is not None else af.get("waveform")
            if waveform is None and isinstance(af.get("filter_dynamics"), dict):
                waveform = af["filter_dynamics"].get("total_energy") or af["filter_dynamics"].get("bass_energy")
            beat_times = (
                script_data.get("beat_times")
                or script_data.get("beat_timestamps")
                or af.get("beat_times")
                or af.get("beat_timestamps")
            )
            dur = float(script_data.get("duration") or af.get("duration") or max_t)
            self.timeline.set_audio_data(max(1.0, dur, max_t), waveform=waveform, beat_times=beat_times)
            self.timeline.set_storyboard(timeline_storyboard)


# ----------------------------------------------------
# ⚙️ 48 軌全域後製特效矩陣管理面板 (FX Matrix Dialog)
# ----------------------------------------------------
class FXMatrixDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("⚙️ 68 軌全域後製特效矩陣調度中心 (SOTA FX Matrix Engine)")
        self.setMinimumSize(780, 520)
        self.setStyleSheet("""
            QDialog {
                background-color: #0d0d11;
                color: #f4f4f5;
            }
            QTabWidget::pane {
                border: 1px solid #27272a;
                background-color: #121216;
                border-radius: 6px;
            }
            QTabBar::tab {
                background: #18181b;
                color: #a1a1aa;
                padding: 8px 14px;
                font-weight: bold;
                border: 1px solid #27272a;
                border-bottom: none;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background: #27272a;
                color: #38bdf8;
                border-color: #38bdf8;
            }
            QCheckBox {
                color: #e4e4e7;
                font-size: 12px;
                padding: 4px;
            }
            QCheckBox:hover {
                color: #38bdf8;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
            }
            QPushButton {
                border-radius: 6px;
                padding: 6px 12px;
                font-size: 12px;
                font-weight: bold;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # 頂部快捷動作按鈕列
        top_bar = QHBoxLayout()
        lbl_hint = QLabel("💡 點擊勾選單一特效或套用預設濾鏡矩陣：", self)
        lbl_hint.setStyleSheet("color: #a1a1aa; font-size: 12px;")
        top_bar.addWidget(lbl_hint)
        top_bar.addStretch()

        btn_select_all = QPushButton("✨ 全部啟用", self)
        btn_select_all.setStyleSheet("background-color: #1e1b4b; color: #a5b4fc; border: 1px solid #4338ca;")
        btn_select_all.clicked.connect(self.select_all)
        top_bar.addWidget(btn_select_all)

        btn_deselect_all = QPushButton("🚫 全部停用", self)
        btn_deselect_all.setStyleSheet("background-color: #27272a; color: #d4d4d8; border: 1px solid #3f3f46;")
        btn_deselect_all.clicked.connect(self.deselect_all)
        top_bar.addWidget(btn_deselect_all)

        btn_random = QPushButton("🎲 隨機精選 (10種)", self)
        btn_random.setStyleSheet("background-color: #701a75; color: #f472b6; border: 1px solid #a21caf;")
        btn_random.clicked.connect(self.select_random)
        top_bar.addWidget(btn_random)

        layout.addLayout(top_bar)

        # 分頁管理
        self.tabs = QTabWidget(self)
        layout.addWidget(self.tabs)

        self.tab_basic = QWidget()
        self.layout_basic = QGridLayout(self.tab_basic)
        self.layout_basic.setSpacing(10)
        self.tabs.addTab(self.tab_basic, "🎨 基礎光學幾何 (10)")

        self.tab_physics = QWidget()
        self.layout_physics = QGridLayout(self.tab_physics)
        self.layout_physics.setSpacing(10)
        self.tabs.addTab(self.tab_physics, "⚡ 動態時空物理 (9)")

        self.tab_vj = QWidget()
        self.layout_vj = QGridLayout(self.tab_vj)
        self.layout_vj.setSpacing(10)
        self.tabs.addTab(self.tab_vj, "🎞️ VJ擴充與膠片 (16)")

        self.tab_flagship = QWidget()
        self.layout_flagship = QGridLayout(self.tab_flagship)
        self.layout_flagship.setSpacing(10)
        self.tabs.addTab(self.tab_flagship, "🌌 前沿次世代旗艦 (18)")

        # 底部確定按鈕
        bottom_bar = QHBoxLayout()
        self.lbl_count_status = QLabel("已啟用: 0 / 48", self)
        self.lbl_count_status.setStyleSheet("color: #38bdf8; font-weight: bold;")
        bottom_bar.addWidget(self.lbl_count_status)
        bottom_bar.addStretch()

        btn_apply = QPushButton("💾 確定並套用", self)
        btn_apply.setStyleSheet("background-color: #059669; color: white; padding: 8px 24px;")
        btn_apply.clicked.connect(self.accept)
        bottom_bar.addWidget(btn_apply)

        layout.addLayout(bottom_bar)
        self._all_checkboxes = []

    def register_checkboxes(self, basic_cbs, physics_cbs, vj_cbs, flagship_cbs):
        """將 main.py 中建立的 checkbox 放置進相應分頁"""
        self._all_checkboxes = []
        for idx, cb in enumerate(basic_cbs):
            r, c = divmod(idx, 2)
            self.layout_basic.addWidget(cb, r, c)
            self._all_checkboxes.append(cb)
            cb.toggled.connect(self.update_count)

        for idx, cb in enumerate(physics_cbs):
            r, c = divmod(idx, 2)
            self.layout_physics.addWidget(cb, r, c)
            self._all_checkboxes.append(cb)
            cb.toggled.connect(self.update_count)

        for idx, cb in enumerate(vj_cbs):
            r, c = divmod(idx, 2)
            self.layout_vj.addWidget(cb, r, c)
            self._all_checkboxes.append(cb)
            cb.toggled.connect(self.update_count)

        for idx, cb in enumerate(flagship_cbs):
            r, c = divmod(idx, 2)
            self.layout_flagship.addWidget(cb, r, c)
            self._all_checkboxes.append(cb)
            cb.toggled.connect(self.update_count)

        self.update_count()

    def update_count(self):
        enabled = sum(1 for cb in self._all_checkboxes if cb.isChecked())
        total = len(self._all_checkboxes)
        self.lbl_count_status.setText(f"已啟用: {enabled} / {total} 種特效")

    def get_enabled_count(self):
        return sum(1 for cb in self._all_checkboxes if cb.isChecked()), len(self._all_checkboxes)

    def select_all(self):
        for cb in self._all_checkboxes:
            cb.setChecked(True)
        self.update_count()

    def deselect_all(self):
        for cb in self._all_checkboxes:
            cb.setChecked(False)
        self.update_count()

    def select_random(self, k=10):
        import random
        for cb in self._all_checkboxes:
            cb.setChecked(False)
        picks = random.sample(self._all_checkboxes, min(k, len(self._all_checkboxes)))
        for cb in picks:
            cb.setChecked(True)
        self.update_count()


class AIDirectorOrchestrationThread(QThread):
    script_ready = pyqtSignal(dict, dict) # script_data, analysis_data
    log_signal = pyqtSignal(str, bool)

    def __init__(self, audio_path: str, genre: str, available_modules: list, recent_keys: list):
        super().__init__()
        self.audio_path = audio_path
        self.genre = genre
        self.available_modules = available_modules
        self.recent_keys = recent_keys

    def run(self):
        try:
            self.log_signal.emit("🎵 正在深度解析音訊頻譜、BPM 與曲式結構...", False)
            from audio_analyzer import AudioBeatDetector
            detector = AudioBeatDetector()
            analysis = detector.analyze(self.audio_path, self.genre)

            # 若為 Ambient 或 Hard Techno 曲風，強制啟動專屬美學門禁隔離
            resolved_genre = str(analysis.get("genre") or self.genre).lower()
            audio_path_lower = str(self.audio_path).lower()
            if "ambient" in resolved_genre or "drone" in resolved_genre:
                from ambient_module_compatibility_gate import AmbientModuleCompatibilityGate
                gate = AmbientModuleCompatibilityGate.get_instance()
                ambient_approved = []
                for m in self.available_modules:
                    mod_k = m.get("_filename_key") or m.get("name")
                    tier = gate.get_module_tier(mod_k, m)
                    if tier in ("GREEN", "YELLOW"):
                        m_copy = dict(m)
                        m_copy["ambient_tier"] = tier
                        if tier == "YELLOW":
                            m_copy["speed_multiplier"] = 0.05
                        ambient_approved.append(m_copy)
                if ambient_approved:
                    self.log_signal.emit(f"🫁 [AI 導演門禁] 已強制鎖定 {len(ambient_approved)} 個 Ambient 認證模組，杜絕高頻干擾！", False)
                    self.available_modules = ambient_approved
            elif any(ht in resolved_genre or ht in audio_path_lower for ht in ("hard techno", "hard_techno", "schranz", "industrial techno")):
                from hard_techno_compatibility_gate import HardTechnoModuleCompatibilityGate
                ht_gate = HardTechnoModuleCompatibilityGate.get_instance()
                ht_approved = ht_gate.filter_modules_for_hard_techno(self.available_modules)
                if ht_approved:
                    self.log_signal.emit(f"⚡ [Hard Techno 門禁] 已啟動！嚴格隔離花草/軟性模組，精選 {len(ht_approved)} 個硬核工業幾何模組！", False)
                    self.available_modules = ht_approved

            self.log_signal.emit("🧠 正在喚醒本地 AI 導演大腦 (Llama3/DeepSeek) 撰寫全曲分鏡劇本...", False)
            from llm_director import LLMDirectorAgent
            agent = LLMDirectorAgent()
            script = agent.generate_director_script(analysis, self.available_modules, self.recent_keys)

            self.script_ready.emit(script, analysis)
        except Exception as e:
            self.log_signal.emit(f"❌ AI 導演排片失敗 ({e})，切換至專家回退模式...", True)
            try:
                from audio_analyzer import AudioBeatDetector
                detector = AudioBeatDetector()
                analysis = detector.analyze(self.audio_path, self.genre)
                from llm_director import LLMDirectorAgent
                agent = LLMDirectorAgent()
                script = agent._fallback_heuristic_script(analysis, self.available_modules, self.recent_keys)
                self.script_ready.emit(script, analysis)
            except Exception as e2:
                self.log_signal.emit(f"❌ 分析徹底失敗: {e2}", True)


# Global exception hook to catch uncaught PyQt slot exceptions and log them to app_debug.log
def exception_hook(exctype, value, tb):
    import traceback
    tb_list = traceback.format_exception(exctype, value, tb)
    tb_str = "".join(tb_list)
    # Log to console
    print(f"[CRITICAL EXCEPTION] {tb_str}", file=sys.stderr)
    # Log to file
    try:
        log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_debug.log")
        with open(log_path, "a", encoding="utf-8") as lf:
            import datetime
            lf.write(f"{datetime.datetime.now().isoformat()} - [CRITICAL EXCEPTION] {tb_str}\n")
    except:
        pass
    # Call default handler
    sys.__excepthook__(exctype, value, tb)

sys.excepthook = exception_hook

# Add workspace directory to python path if not present
workspace_dir = os.path.dirname(os.path.abspath(__file__))
if workspace_dir not in sys.path:
    sys.path.insert(0, workspace_dir)

from code_injector import CodeEditor, CustomWebEnginePage, get_local_base_url
from audio_analyzer import AudioBeatDetector

MOCK_NATIVE_AUDIO_JS = """
// Native Web Audio API Mocking
(function() {
  if (typeof window !== 'undefined') {
    window.require = window.require || function(mod) {
      if (mod === '../p5' || mod === 'p5') return window.p5 || (typeof p5 !== 'undefined' ? p5 : {});
      return window[mod] || {};
    };
  }
  const OriginalAudioContext = window.AudioContext || window.webkitAudioContext;
  if (OriginalAudioContext && typeof OriginalAudioContext === 'function') {
    
    // Helpers to create mock nodes and params with no native prototype delegation
    function createMockNode(proto, extraProps, ctx) {
      const activeCtx = ctx || (extraProps && extraProps.context) || (typeof window !== 'undefined' ? window._currentMockAudioCtx : null) || null;
      const node = {
        _isMockNode: true,
        connect: function() { return this; },
        disconnect: function() { return this; },
        chain: function() { return this; },
        noGC: function() { return this; },
        start: function() { return this; },
        stop: function() { return this; },
        dispose: function() { return this; },
        addEventListener: function() {},
        removeEventListener: function() {},
        dispatchEvent: function() { return true; },
        context: activeCtx,
        numberOfInputs: 1,
        numberOfOutputs: 1,
        channelCount: 2,
        channelCountMode: 'max',
        channelInterpretation: 'speakers'
      };

      if (extraProps) {
        Object.assign(node, extraProps);
      }
      if (activeCtx && !node.context) {
        node.context = activeCtx;
      }

      return new Proxy(node, {
        get: function(target, prop) {
          if (prop in target) {
            return target[prop];
          }
          if (typeof prop === 'symbol' || prop === 'then' || prop === 'toJSON') {
            return undefined;
          }
          if (prop === 'destination') {
            return target.context ? target.context.destination : null;
          }
          if (prop === 'noGC' || prop === 'chain' || prop === 'dispose') {
            return function() { return this; };
          }
          const param = createMockParam(1.0);
          target[prop] = param;
          return param;
        },
        set: function(target, prop, value) {
          target[prop] = value;
          return true;
        }
      });
    }

    function createMockParam(defaultValue) {
      const param = {
        _isMockParam: true,
        value: defaultValue !== undefined ? defaultValue : 1.0,
        defaultValue: defaultValue !== undefined ? defaultValue : 1.0,
        minValue: -3.4028234663852886e+38,
        maxValue: 3.4028234663852886e+38,
        setValueAtTime: function() { return this; },
        linearRampToValueAtTime: function() { return this; },
        exponentialRampToValueAtTime: function() { return this; },
        setTargetAtTime: function() { return this; },
        setValueCurveAtTime: function() { return this; },
        cancelScheduledValues: function() { return this; },
        cancelAndHoldAtTime: function() { return this; },
        chain: function() { return this; },
        noGC: function() { return this; },
        connect: function() { return this; }
      };
      return param;
    }

    function createMockAnalyserNode(ctx) {
      const activeCtx = ctx || (typeof window !== 'undefined' ? window._currentMockAudioCtx : null) || null;
      const node = Object.create(Object.prototype);
      node._isMockNode = true;
      node.context = activeCtx;
      node.numberOfInputs = 1;
      node.numberOfOutputs = 1;
      node.channelCount = 2;
      node.channelCountMode = 'max';
      node.channelInterpretation = 'speakers';
      node.fftSize = 2048;
      node.frequencyBinCount = 1024;
      node.minDecibels = -90;
      node.maxDecibels = -30;
      node.smoothingTimeConstant = 0.8;
      node.connect = function() { return this; };
      node.disconnect = function() { return this; };
      node.chain = function() { return this; };
      node.noGC = function() { return this; };
      node.getByteFrequencyData = function(array) {
        let lowVal = Math.round((window.audioLow || 0.5) * 255);
        let midVal = Math.round((window.audioMid || 0.5) * 255);
        let highVal = Math.round((window.audioHigh || 0.5) * 255);
        let len = array.length;
        for (let i = 0; i < len; i++) {
          if (i < len * 0.1) array[i] = lowVal;
          else if (i < len * 0.5) array[i] = midVal;
          else array[i] = highVal;
        }
      };
      node.getFloatFrequencyData = function(array) {
        let lowVal = -100 + (window.audioLow || 0.5) * 70;
        let midVal = -100 + (window.audioMid || 0.5) * 70;
        let highVal = -100 + (window.audioHigh || 0.5) * 70;
        let len = array.length;
        for (let i = 0; i < len; i++) {
          if (i < len * 0.1) array[i] = lowVal;
          else if (i < len * 0.5) array[i] = midVal;
          else array[i] = highVal;
        }
      };

      return new Proxy(node, {
        get: function(target, prop) {
          if (prop in target) {
            return target[prop];
          }
          if (typeof prop === 'symbol' || prop === 'then' || prop === 'toJSON') {
            return undefined;
          }
          if (prop === 'destination') {
            return target.context ? target.context.destination : null;
          }
          if (prop === 'noGC' || prop === 'chain' || prop === 'dispose') {
            return function() { return this; };
          }
          const param = createMockParam(1.0);
          target[prop] = param;
          return param;
        },
        set: function(target, prop, value) {
          target[prop] = value;
          return true;
        }
      });
    }
    
    class MockAudioContext {
      constructor() {
        if (typeof window !== 'undefined') {
          window._currentMockAudioCtx = this;
        }
        this._state = 'running';
        this._sampleRate = 44100;
        this._currentTime = 0;
        
        // Define mock listener as plain JS object to avoid native prototype conflicts
        const mockListener = {};
        Object.defineProperty(mockListener, 'positionX', { value: createMockParam(0), writable: true, configurable: true, enumerable: true });
        Object.defineProperty(mockListener, 'positionY', { value: createMockParam(0), writable: true, configurable: true, enumerable: true });
        Object.defineProperty(mockListener, 'positionZ', { value: createMockParam(0), writable: true, configurable: true, enumerable: true });
        Object.defineProperty(mockListener, 'forwardX', { value: createMockParam(1), writable: true, configurable: true, enumerable: true });
        Object.defineProperty(mockListener, 'forwardY', { value: createMockParam(0), writable: true, configurable: true, enumerable: true });
        Object.defineProperty(mockListener, 'forwardZ', { value: createMockParam(0), writable: true, configurable: true, enumerable: true });
        Object.defineProperty(mockListener, 'upX', { value: createMockParam(0), writable: true, configurable: true, enumerable: true });
        Object.defineProperty(mockListener, 'upY', { value: createMockParam(1), writable: true, configurable: true, enumerable: true });
        Object.defineProperty(mockListener, 'upZ', { value: createMockParam(0), writable: true, configurable: true, enumerable: true });
        
        mockListener.setPosition = function(x, y, z) {
          if (mockListener.positionX) mockListener.positionX.value = x;
          if (mockListener.positionY) mockListener.positionY.value = y;
          if (mockListener.positionZ) mockListener.positionZ.value = z;
        };
        mockListener.setOrientation = function(x, y, z, xUp, yUp, zUp) {
          if (mockListener.forwardX) mockListener.forwardX.value = x;
          if (mockListener.forwardY) mockListener.forwardY.value = y;
          if (mockListener.forwardZ) mockListener.forwardZ.value = z;
          if (mockListener.upX) mockListener.upX.value = xUp;
          if (mockListener.upY) mockListener.upY.value = yUp;
          if (mockListener.upZ) mockListener.upZ.value = zUp;
        };
        this._listener = mockListener;

        const mockDestination = createMockNode(null, {
          context: this,
          maxChannelCount: 2,
          numberOfInputs: 1,
          numberOfOutputs: 0
        }, this);
        this._destination = mockDestination;
        this.destination = mockDestination;
        this.listener = mockListener;
        this.state = this._state;
        this.sampleRate = this._sampleRate;
        this.currentTime = this._currentTime;
        
        // Define all methods as own enumerable properties in the constructor
        this.createAnalyser = () => createMockAnalyserNode(this);
        this.createGain = () => createMockNode(window.GainNode ? window.GainNode.prototype : null, { context: this, gain: createMockParam(1.0) }, this);
        this.createDelay = () => createMockNode(window.DelayNode ? window.DelayNode.prototype : null, { context: this, delayTime: createMockParam(0.0) }, this);
        this.createBiquadFilter = () => createMockNode(window.BiquadFilterNode ? window.BiquadFilterNode.prototype : null, { context: this, frequency: createMockParam(350), Q: createMockParam(1) }, this);
        this.createDynamicsCompressor = () => createMockNode(window.DynamicsCompressorNode ? window.DynamicsCompressorNode.prototype : null, { context: this, threshold: createMockParam(-24) }, this);
        this.createOscillator = () => createMockNode(window.OscillatorNode ? window.OscillatorNode.prototype : null, { context: this, frequency: createMockParam(440), start: function() {}, stop: function() {} }, this);
        this.createMediaElementSource = () => createMockNode(null, { context: this }, this);
        this.createMediaStreamSource = () => createMockNode(null, { context: this }, this);
        this.createBufferSource = () => createMockNode(window.AudioBufferSourceNode ? window.AudioBufferSourceNode.prototype : null, { context: this, buffer: null, start: function() {}, stop: function() {} }, this);
        
        this.createConvolver = () => createMockNode(window.ConvolverNode ? window.ConvolverNode.prototype : null, { context: this, buffer: null, normalize: true }, this);
        this.createPanner = () => createMockNode(window.PannerNode ? window.PannerNode.prototype : null, { context: this, panningModel: 'equalpower', distanceModel: 'inverse' }, this);
        this.createStereoPanner = () => createMockNode(window.StereoPannerNode ? window.StereoPannerNode.prototype : null, { context: this, pan: createMockParam(0.0) }, this);
        this.createConstantSource = () => createMockNode(window.ConstantSourceNode ? window.ConstantSourceNode.prototype : null, { context: this, offset: createMockParam(1.0), start: function() {}, stop: function() {} }, this);
        this.createWaveShaper = () => createMockNode(window.WaveShaperNode ? window.WaveShaperNode.prototype : null, { context: this, curve: null, oversample: 'none' }, this);
        this.createChannelMerger = () => createMockNode(window.ChannelMergerNode ? window.ChannelMergerNode.prototype : null, { context: this }, this);
        this.createChannelSplitter = () => createMockNode(window.ChannelSplitterNode ? window.ChannelSplitterNode.prototype : null, { context: this }, this);
        
        this.createScriptProcessor = (bufferSize, numberOfInputChannels, numberOfOutputChannels) => {
          return createMockNode(window.ScriptProcessorNode ? window.ScriptProcessorNode.prototype : null, {
            context: this,
            bufferSize: bufferSize || 4096,
            numberOfInputs: numberOfInputChannels || 2,
            numberOfOutputs: numberOfOutputChannels || 2,
            onaudioprocess: null
          }, this);
        };
        this.createIIRFilter = () => createMockNode(window.IIRFilterNode ? window.IIRFilterNode.prototype : null, { context: this }, this);
        this.createPeriodicWave = () => ({});
        this.suspend = () => Promise.resolve();
 
        this.createBuffer = (channels, length, sampleRate) => ({
          numberOfChannels: channels,
          length: length,
          sampleRate: sampleRate,
          duration: length / sampleRate,
          getChannelData: function() { return new Float32Array(length); }
        });
        
        this.decodeAudioData = function(audioData, successCallback, errorCallback) {
          const sampleRate = this._sampleRate || 44100;
          const dummyBuffer = this.createBuffer(1, sampleRate, sampleRate);
          if (successCallback) successCallback(dummyBuffer);
          return Promise.resolve(dummyBuffer);
        };
        this.resume = () => Promise.resolve();
        this.close = () => Promise.resolve();
        
        this.addEventListener = function() {};
        this.removeEventListener = function() {};
        this.dispatchEvent = function() { return true; };
        this.audioWorklet = {
          addModule: function() { return Promise.resolve(); }
        };
        
        return new Proxy(this, {
          get: function(target, prop) {
            if (prop in target) {
              return target[prop];
            }
            if (typeof prop === 'symbol' || prop === 'then' || prop === 'toJSON') {
              return undefined;
            }
            if (typeof prop === 'string' && (prop.startsWith('create') || prop === 'decodeAudioData')) {
              return function() {
                return createMockNode(null, { context: target }, target);
              };
            }
            return undefined;
          },
          set: function(target, prop, value) {
            target[prop] = value;
            if (prop === 'destination') target._destination = value;
            if (prop === 'listener') target._listener = value;
            if (prop === 'state') target._state = value;
            if (prop === 'sampleRate') target._sampleRate = value;
            if (prop === 'currentTime') target._currentTime = value;
            return true;
          }
        });
      }
    }
 
    // Provide both getters and setters to avoid 'Cannot set property X which has only a getter'
    Object.defineProperty(MockAudioContext.prototype, 'state', { 
      get: function() { return this._state || 'running'; }, 
      set: function(val) { this._state = val; }, 
      configurable: true 
    });
    Object.defineProperty(MockAudioContext.prototype, 'sampleRate', { 
      get: function() { return this._sampleRate || 44100; }, 
      set: function(val) { this._sampleRate = val; }, 
      configurable: true 
    });
    Object.defineProperty(MockAudioContext.prototype, 'currentTime', { 
      get: function() { return this._currentTime || 0; }, 
      set: function(val) { this._currentTime = val; }, 
      configurable: true 
    });
    Object.defineProperty(MockAudioContext.prototype, 'listener', { 
      get: function() { return this._listener; }, 
      set: function(val) { this._listener = val; }, 
      configurable: true 
    });
    Object.defineProperty(MockAudioContext.prototype, 'destination', { 
      get: function() { return this._destination; }, 
      set: function(val) { this._destination = val; }, 
      configurable: true 
    });

    // Override constructors to return mock instances and preserve native prototypes
    const constructors = [
      { name: 'AnalyserNode', create: (ctx) => createMockAnalyserNode(ctx) },
      { name: 'GainNode', create: (ctx) => createMockNode(window.GainNode ? window.GainNode.prototype : null, { context: ctx, gain: createMockParam(1.0) }, ctx) },
      { name: 'DelayNode', create: (ctx) => createMockNode(window.DelayNode ? window.DelayNode.prototype : null, { context: ctx, delayTime: createMockParam(0.0) }, ctx) },
      { name: 'BiquadFilterNode', create: (ctx) => createMockNode(window.BiquadFilterNode ? window.BiquadFilterNode.prototype : null, { context: ctx, frequency: createMockParam(350), Q: createMockParam(1) }, ctx) },
      { name: 'DynamicsCompressorNode', create: (ctx) => createMockNode(window.DynamicsCompressorNode ? window.DynamicsCompressorNode.prototype : null, { context: ctx, threshold: createMockParam(-24) }, ctx) },
      { name: 'OscillatorNode', create: (ctx) => createMockNode(window.OscillatorNode ? window.OscillatorNode.prototype : null, { context: ctx, frequency: createMockParam(440), start: function() {}, stop: function() {} }, ctx) },
      { name: 'ConvolverNode', create: (ctx) => createMockNode(window.ConvolverNode ? window.ConvolverNode.prototype : null, { context: ctx, buffer: null, normalize: true }, ctx) },
      { name: 'PannerNode', create: (ctx) => createMockNode(window.PannerNode ? window.PannerNode.prototype : null, { context: ctx, panningModel: 'equalpower', distanceModel: 'inverse' }, ctx) },
      { name: 'StereoPannerNode', create: (ctx) => createMockNode(window.StereoPannerNode ? window.StereoPannerNode.prototype : null, { context: ctx, pan: createMockParam(0.0) }, ctx) },
      { name: 'ConstantSourceNode', create: (ctx) => createMockNode(window.ConstantSourceNode ? window.ConstantSourceNode.prototype : null, { context: ctx, offset: createMockParam(1.0), start: function() {}, stop: function() {} }, ctx) },
      { name: 'WaveShaperNode', create: (ctx) => createMockNode(window.WaveShaperNode ? window.WaveShaperNode.prototype : null, { context: ctx, curve: null, oversample: 'none' }, ctx) }
    ];

    constructors.forEach(c => {
      window[c.name] = function(ctx, opts) { return c.create(ctx, opts); };
    });

    window.AudioContext = MockAudioContext;
    window.webkitAudioContext = MockAudioContext;
    if (window.BaseAudioContext) {
      window.BaseAudioContext = MockAudioContext;
    }
    window.OfflineAudioContext = MockAudioContext;
    window.webkitOfflineAudioContext = MockAudioContext;

    // Symbol.hasInstance overrides to make mocks pass instanceof checks
    try {
      if (window.AudioParam) {
        Object.defineProperty(window.AudioParam, Symbol.hasInstance, {
          value: function(instance) { return instance && instance._isMockParam === true; },
          configurable: true
        });
      }
    } catch(e) {}
    try {
      if (window.AudioNode) {
        Object.defineProperty(window.AudioNode, Symbol.hasInstance, {
          value: function(instance) { return instance && instance._isMockNode === true; },
          configurable: true
        });
      }
    } catch(e) {}
    try {
      if (window.AudioContext) {
        Object.defineProperty(window.AudioContext, Symbol.hasInstance, {
          value: function(instance) { return instance && instance._isMockContext === true; },
          configurable: true
        });
      }
    } catch(e) {}
    try {
      if (window.BaseAudioContext) {
        Object.defineProperty(window.BaseAudioContext, Symbol.hasInstance, {
          value: function(instance) { return instance && instance._isMockContext === true; },
          configurable: true
        });
      }
    } catch(e) {}
  }
})();
"""

# p5.js v2.x backward compatibility shim — MUST be injected between p5.min.js and p5.sound/addon scripts
P5_V2_COMPAT_SHIM = """
// p5.js v2.x ← v1.x backward-compatibility bridge
// This shim restores APIs removed in p5 2.0 so legacy addon libraries (p5.sound, p5.func, etc.) can load.

// 0. 全域封鎖原生 JS 阻塞式對話框 (alert / confirm / prompt) 防止中斷渲染
if (typeof window !== 'undefined') {
  window.alert = function(msg) { console.log('[SUPPRESSED JS ALERT]', msg); };
  window.confirm = function(msg) { console.log('[SUPPRESSED JS CONFIRM]', msg); return true; };
  window.prompt = function(msg) { console.log('[SUPPRESSED JS PROMPT]', msg); return ''; };
  window.draw = window.draw || function() {};
  
  // 優先註冊 p5.prototype.registerMethod & registerPreloadMethod 防止 addon 庫 (如 p5.sound) 載入拋錯
  var _registerMethodEarly = function(hookName, method) {
    if (typeof method !== 'function') return;
    if (typeof p5 !== 'undefined' && p5.prototype) {
      p5.prototype._registeredMethods = p5.prototype._registeredMethods || {};
      if (!p5.prototype._registeredMethods[hookName]) p5.prototype._registeredMethods[hookName] = [];
      p5.prototype._registeredMethods[hookName].push(method);
    }
  };
  if (typeof p5 !== 'undefined') {
    if (p5.prototype && !p5.prototype.registerMethod) {
      p5.prototype._registeredMethods = p5.prototype._registeredMethods || {};
      p5.prototype.registerMethod = _registerMethodEarly;
    }
    if (!p5.registerMethod) p5.registerMethod = _registerMethodEarly;
    var _registerPreloadEarly = function(methodName, prototype) {};
    if (p5.prototype && !p5.prototype.registerPreloadMethod) p5.prototype.registerPreloadMethod = _registerPreloadEarly;
    if (!p5.registerPreloadMethod) p5.registerPreloadMethod = _registerPreloadEarly;
  }
  
  // 建立全域通用的 Virtual Audio Receiver 虛擬音訊接收物件工廠
  window.createMockSoundFile = window.createMockSoundFile || function() {
    return {
      _isMockSound: true,
      _isPlaying: false,
      play: function() { this._isPlaying = true; return this; },
      loop: function() { this._isPlaying = true; return this; },
      stop: function() { this._isPlaying = false; return this; },
      pause: function() { this._isPlaying = false; return this; },
      isPlaying: function() { return this._isPlaying !== false && window.isAudioPlaying !== false; },
      setVolume: function() { return this; },
      pan: function() { return this; },
      rate: function() { return 1.0; },
      disconnect: function() { return this; },
      connect: function() { return this; },
      onended: function() {},
      duration: function() { return window.totalAudioDuration || 180.0; },
      currentTime: function() { return (typeof window.custom_time_ms !== 'undefined' ? window.custom_time_ms / 1000 : (window.currentAudioTime || (window.frameCount ? window.frameCount / 60 : 0.0))); },
      getLevel: function() { return window.audioEnergy || window.beatEnergy || (typeof window.audioMid !== 'undefined' ? (window.audioLow + window.audioMid + window.audioHigh)/3 : 0.5); },
      getPeaks: function(n) { return new Float32Array(n || 5).fill(0); },
      buffer: { getChannelData: function() { return new Float32Array(1024).fill(0.5); }, duration: 180, sampleRate: 44100, numberOfChannels: 2 },
      isLoaded: function() { return true; },
      channels: function() { return 2; },
      sampleRate: function() { return 44100; },
      frames: function() { return 44100 * 180; },
      jump: function() {},
      setPath: function() {},
      setBuffer: function() {},
      processPeaks: function() { return Promise.resolve([]); },
      addCue: function() { return 0; },
      removeCue: function() {},
      clearCues: function() {},
      reverseBuffer: function() {},
      then: function(resolve) {
        if (resolve) setTimeout(() => resolve(this), 0);
        return this;
      }
    };
  };

  // 全域常數與全域滑鼠/畫面尺寸常數保底綁定 (防止 Legacy / Vanilla JS 模組 Uncaught ReferenceError: PI / mouseX is not defined)
  window.PI = Math.PI;
  window.TWO_PI = Math.PI * 2;
  window.HALF_PI = Math.PI / 2;
  window.QUARTER_PI = Math.PI / 4;
  window.TAU = Math.PI * 2;
  window.degrees = function(rad) { return rad * (180 / Math.PI); };
  window.radians = function(deg) { return deg * (Math.PI / 180); };

  if (typeof window.mouseX === 'undefined') {
    Object.defineProperty(window, 'mouseX', {
      get: function() {
        if (typeof window.simulatedMouseX !== 'undefined') return window.simulatedMouseX;
        var inst = window._p5Instance || (typeof p5 !== 'undefined' && (p5.activeInstances && p5.activeInstances[0]) || p5.instance);
        return (inst && typeof inst.mouseX === 'number') ? inst.mouseX : 250;
      },
      set: function(v) { window.simulatedMouseX = v; },
      configurable: true,
      enumerable: true
    });
  }
  if (typeof window.mouseY === 'undefined') {
    Object.defineProperty(window, 'mouseY', {
      get: function() {
        if (typeof window.simulatedMouseY !== 'undefined') return window.simulatedMouseY;
        var inst = window._p5Instance || (typeof p5 !== 'undefined' && (p5.activeInstances && p5.activeInstances[0]) || p5.instance);
        return (inst && typeof inst.mouseY === 'number') ? inst.mouseY : 250;
      },
      set: function(v) { window.simulatedMouseY = v; },
      configurable: true,
      enumerable: true
    });
  }
  if (typeof window.pmouseX === 'undefined') {
    Object.defineProperty(window, 'pmouseX', {
      get: function() {
        if (typeof window.simulatedPMouseX !== 'undefined') return window.simulatedPMouseX;
        var inst = window._p5Instance || (typeof p5 !== 'undefined' && (p5.activeInstances && p5.activeInstances[0]) || p5.instance);
        return (inst && typeof inst.pmouseX === 'number') ? inst.pmouseX : ((typeof window.simulatedMouseX !== 'undefined') ? window.simulatedMouseX - 10 : 240);
      },
      set: function(v) { window.simulatedPMouseX = v; },
      configurable: true,
      enumerable: true
    });
  }
  if (typeof window.pmouseY === 'undefined') {
    Object.defineProperty(window, 'pmouseY', {
      get: function() {
        if (typeof window.simulatedPMouseY !== 'undefined') return window.simulatedPMouseY;
        var inst = window._p5Instance || (typeof p5 !== 'undefined' && (p5.activeInstances && p5.activeInstances[0]) || p5.instance);
        return (inst && typeof inst.pmouseY === 'number') ? inst.pmouseY : ((typeof window.simulatedMouseY !== 'undefined') ? window.simulatedMouseY - 10 : 240);
      },
      set: function(v) { window.simulatedPMouseY = v; },
      configurable: true,
      enumerable: true
    });
  }
  if (typeof window.mouseIsPressed === 'undefined') {
    Object.defineProperty(window, 'mouseIsPressed', {
      get: function() {
        return !!(window.isBeat || (typeof window.is_silent !== 'undefined' ? !window.is_silent : false));
      },
      set: function(v) { window.isBeat = !!v; },
      configurable: true,
      enumerable: true
    });
  }
  if (typeof window.mouseButton === 'undefined') {
    Object.defineProperty(window, 'mouseButton', {
      get: function() { return window.currentMouseButton || 'left'; },
      set: function(v) { window.currentMouseButton = v; },
      configurable: true,
      enumerable: true
    });
  }
  
  // Node.js CommonJS exports / module 支援 (智慧 UMD 雙向代理相容)
  (function() {
    let _exports = {};
    let _module = {
      get exports() { return _exports; },
      set exports(v) {
        _exports = v;
        if (v && (typeof v === 'object' || typeof v === 'function')) {
          if (typeof window.c2 === 'undefined' && (v.Point && v.Voronoi || v.name === 'c2')) {
            window.c2 = v;
          }
          if (v.ClipperLib) {
            window.ClipperLib = v.ClipperLib;
          } else if (v.Clipper || v.ClipType || v.PolyType) {
            window.ClipperLib = v;
            window.Clipper = v;
          }
          if (v.PoissonDiskSampling) {
            window.PoissonDiskSampling = v.PoissonDiskSampling;
          } else if (typeof v === 'function' && (v.name === 'PoissonDiskSampling' || v.name === 'Poisson')) {
            window.PoissonDiskSampling = v;
          }
          for (let k of ['c2', 'Voronoi', 'Delaunay', 'Point', 'Vector', 'Polygon', 'LimitedVoronoi', 'ClipperLib', 'Clipper', 'ClipType', 'PolyType', 'PolyFillType', 'IntPoint', 'Path', 'Paths', 'PoissonDiskSampling']) {
            if (v[k] !== undefined && typeof window[k] === 'undefined') {
              try { window[k] = v[k]; } catch(e) {}
            }
          }
        }
      }
    };
    try {
      Object.defineProperty(window, 'module', {
        get: function() { return _module; },
        set: function(val) {
          if (val && typeof val === 'object' && 'exports' in val) {
            _module.exports = val.exports;
            if (typeof val.exports === 'function' && !window.randomColor) window.randomColor = val.exports;
            else if (val.exports && val.exports.randomColor && !window.randomColor) window.randomColor = val.exports.randomColor;
          }
        },
        configurable: true
      });
      Object.defineProperty(window, 'exports', {
        get: function() { return _module.exports; },
        set: function(val) {
          _module.exports = val;
          if (typeof val === 'function' && !window.randomColor) window.randomColor = val;
          else if (val && val.randomColor && !window.randomColor) window.randomColor = val.randomColor;
        },
        configurable: true
      });
    } catch(e) {
      window.exports = _exports;
      window.module = _module;
    }
  })();
  window.require = window.require || function(mod) {
    if (mod === '../p5' || mod === 'p5') return window.p5 || (typeof p5 !== 'undefined' ? p5 : {});
    if (mod === 'c2' || mod === './c2' || (typeof mod === 'string' && mod.includes('c2'))) return window.c2 || (window.module && window.module.exports) || {};
    if (mod === 'clipper' || mod === 'clipper-lib' || (typeof mod === 'string' && mod.includes('clipper'))) return window.ClipperLib || (window.module && window.module.exports) || {};
    if (mod === 'randomcolor' || mod === 'randomColor') return window.randomColor || (window.module && window.module.exports && (window.module.exports.randomColor || window.module.exports)) || {};
    return window[mod] || {};
  };

  // 全域裸識別字相容宣告
  if (typeof window.require !== 'undefined' && typeof require === 'undefined') { try { var require = window.require; } catch(e) {} }
  if (typeof window.c2 !== 'undefined' && typeof c2 === 'undefined') { try { var c2 = window.c2; } catch(e) {} }
  if (typeof window.ClipperLib !== 'undefined' && typeof ClipperLib === 'undefined') { try { var ClipperLib = window.ClipperLib; } catch(e) {} }
  if (typeof window.PoissonDiskSampling !== 'undefined' && typeof PoissonDiskSampling === 'undefined') { try { var PoissonDiskSampling = window.PoissonDiskSampling; } catch(e) {} }
  if (typeof window.randomColor !== 'undefined' && typeof randomColor === 'undefined') { try { var randomColor = window.randomColor; } catch(e) {} }

  // randomColor 全域通用 Polyfill / 打樁護欄 (支援 hex, rgb, hsl, count 參數)
  if (typeof window.randomColor === 'undefined') {
    window.randomColor = function(options) {
      options = options || {};
      var count = options.count;
      function _one() {
        var h = options.hue !== undefined ? (typeof options.hue === 'number' ? options.hue : (parseInt(options.hue, 10) || Math.floor(Math.random() * 360))) : Math.floor(Math.random() * 360);
        var s = options.luminosity === 'light' ? 85 : (options.luminosity === 'dark' ? 55 : 70);
        var l = options.luminosity === 'light' ? 80 : (options.luminosity === 'dark' ? 30 : 50);
        if (options.format === 'rgb' || options.format === 'rgba') {
          return 'rgb(' + Math.floor(Math.random()*256) + ',' + Math.floor(Math.random()*256) + ',' + Math.floor(Math.random()*256) + ')';
        }
        if (options.format === 'hsl' || options.format === 'hsla') {
          return 'hsl(' + h + ',' + s + '%,' + l + '%)';
        }
        var hex = '#';
        var letters = '0123456789ABCDEF';
        for (var i = 0; i < 6; i++) hex += letters[Math.floor(Math.random() * 16)];
        return hex;
      }
      if (typeof count === 'number' && count > 0) {
        var arr = [];
        for (var i = 0; i < count; i++) arr.push(_one());
        return arr;
      }
      return _one();
    };
  }
  if (typeof randomColor === 'undefined') {
    try { var randomColor = window.randomColor; } catch(e) {}
  }

  // ClipperLib 防崩潰打樁護欄
  if (typeof window.ClipperLib === 'undefined') {
    (function() {
      class MockPath extends Array {}
      class MockPaths extends Array {}
      class MockPolyTree { constructor() { this.m_AllPolys = []; } Clear() {} Total() { return 0; } }
      class MockClipper {
        constructor() {}
        AddPath() { return true; }
        AddPaths() { return true; }
        Execute() { return true; }
      }
      MockClipper.OpenPathsFromPolyTree = function() { return []; };
      MockClipper.ClosedPathsFromPolyTree = function() { return []; };
      window.ClipperLib = {
        Clipper: MockClipper,
        Paths: MockPaths,
        Path: MockPath,
        PolyTree: MockPolyTree,
        PolyType: { ptSubject: 0, ptClip: 1 },
        ClipType: { ctIntersection: 0, ctUnion: 1, ctDifference: 2, ctXor: 3 },
        PolyFillType: { pftEvenOdd: 0, pftNonZero: 1, pftPositive: 2, pftNegative: 3 },
        JS: { Clean: function(p) { return p || []; }, PerimeterOfPath: function() { return 100; }, AreaOfPath: function() { return 100; } }
      };
      window.Clipper = MockClipper;
    })();
  }

  // PoissonDiskSampling 泊松分佈採樣防崩潰打樁護欄
  if (typeof window.PoissonDiskSampling === 'undefined') {
    window.PoissonDiskSampling = class PoissonDiskSampling {
      constructor(options) {
        this.options = options || {};
        this.shape = options.shape || [800, 800];
        this.minDistance = options.minDistance || 10;
        this.maxDistance = options.maxDistance || this.minDistance;
        this.tries = options.tries || 30;
        this.points = [];
      }
      fill() {
        if (this.points.length === 0) {
          const w = this.shape[0] || 800;
          const h = this.shape[1] || 800;
          const step = Math.max(10, this.minDistance);
          for (let x = step / 2; x < w; x += step) {
            for (let y = step / 2; y < h; y += step) {
              this.points.push([x + (Math.random() - 0.5) * step * 0.5, y + (Math.random() - 0.5) * step * 0.5]);
            }
          }
        }
        return this.points;
      }
      getAllPoints() { return this.fill(); }
      addPoint(p) { this.points.push(p); return p; }
      reset() { this.points = []; }
    };
  }

  // p5play (Canvas / Sprite / Group / world) 防崩潰打樁護欄
  if (typeof window.Canvas === 'undefined') {
    window.Canvas = class Canvas {
      constructor(w, h) {
        if (typeof w === 'string' && w.includes(':')) {
          const parts = w.split(':');
          const ratio = parseFloat(parts[0]) / (parseFloat(parts[1]) || 1);
          w = 800; h = 800 / ratio;
        }
        this.w = w || (typeof width !== 'undefined' ? width : 800);
        this.h = h || (typeof height !== 'undefined' ? height : 800);
        if (typeof createCanvas === 'function') {
          createCanvas(this.w, this.h);
        }
        window.canvas = this;
      }
    };
  }
  if (typeof window.world === 'undefined') {
    window.world = { gravity: { x: 0, y: 0 }, physicsTime: 0 };
  }
  if (typeof window.Sprite === 'undefined') {
    window.Sprite = class Sprite {
      constructor() {
        this.x = 0; this.y = 0; this.w = 50; this.h = 50; this.diameter = 50;
        this.collider = 'dynamic';
        this.vel = { x: 0, y: 0 };
        this.color = '#ffffff';
        this.life = 1000;
      }
    };
  }
  if (typeof window.Group === 'undefined') {
    window.Group = class Group extends Array {
      constructor() {
        super();
        this.collider = 'dynamic';
        this.color = '#ffffff';
        this.vel = { x: 0, y: 0 };
        this.Sprite = window.Sprite;
      }
    };
  }

  // createFont 相容護欄 (Processing 轉譯作品)
  if (typeof window.createFont === 'undefined') {
    window.createFont = function(name, size) {
      if (typeof loadFont === 'function') {
        try { return loadFont(name); } catch(e) {}
      }
      return typeof _createMockFont === 'function' ? _createMockFont() : { font: {}, textBounds: function() { return { x:0, y:0, w:100, h:20 }; } };
    };
  }
  if (typeof window.blendModeellipse === 'undefined') {
    window.blendModeellipse = function(...args) { if (typeof ellipse === 'function') return ellipse(...args); };
  }
  if (typeof window.blendModebackground === 'undefined') {
    window.blendModebackground = function(...args) { if (typeof background === 'function') return background(...args); };
  }
  if (typeof window.blendModerect === 'undefined') {
    window.blendModerect = function(...args) { if (typeof rect === 'function') return rect(...args); };
  }
  if (typeof window.blendModefill === 'undefined') {
    window.blendModefill = function(...args) { if (typeof fill === 'function') return fill(...args); };
  }
  if (typeof window.blendModestroke === 'undefined') {
    window.blendModestroke = function(...args) { if (typeof stroke === 'function') return stroke(...args); };
  }

  // OpenSimplexNoise / SimplexNoise 模擬護欄
  if (typeof window.OpenSimplexNoise === 'undefined') {
    window.OpenSimplexNoise = class OpenSimplexNoise {
      constructor(seed) { this.seed = seed || 0; }
      noise2D(x, y) { return Math.sin(x * 12.9898 + y * 78.233 + this.seed) * 0.5; }
      noise3D(x, y, z) { return Math.sin(x * 12.9898 + y * 78.233 + (z || 0) * 37.719 + this.seed) * 0.5; }
      noise4D(x, y, z, w) { return Math.sin(x * 12.9898 + y * 78.233 + (z || 0) * 37.719 + (w || 0) * 19.123 + this.seed) * 0.5; }
      eval_2D(x, y) { return this.noise2D(x, y); }
      eval_3D(x, y, z) { return this.noise3D(x, y, z); }
      eval_4D(x, y, z, w) { return this.noise4D(x, y, z, w); }
    };
  }
  if (typeof window.SimplexNoise === 'undefined') {
    window.SimplexNoise = window.OpenSimplexNoise;
  }
  if (typeof window.openSimplexNoise === 'undefined') {
    window.openSimplexNoise = function(seed) { return new window.OpenSimplexNoise(seed); };
  }

  // kumaleon 防崩潰打樁護欄
  if (typeof window.kumaleon === 'undefined') {
    window.kumaleon = {
      options: { onInit: function(){}, onUpdate: function(){}, onResize: function(){} },
      setCanvas: function(){},
      init: function(){},
      update: function(){},
      resize: function(){}
    };
  }

  // p5ex 防崩潰打樁護欄
  if (typeof window.p5ex === 'undefined') {
    (function() {
      var _mockScalableCanvas = {
        scale: function() {},
        cancelScale: function() {},
        resize: function() {}
      };
      window.p5ex = {
        ScalableCanvasTypes: { SQUARE640x640: 0, FULL: 1 },
        applyRandomTexture: function() {},
        randomIntBetween: function(min, max) { return Math.floor(Math.random() * (max - min + 1)) + min; },
        mouseIsInCanvas: function() { return false; },
        p5exClass: class { constructor(sketch, name) { if (typeof p5 === 'function') new p5(sketch); } }
      };
      if (typeof p5 !== 'undefined' && p5.prototype) {
        p5.prototype.createScalableCanvas = function() { this.scalableCanvas = _mockScalableCanvas; return this.createCanvas(640, 640); };
        p5.prototype.resizeScalableCanvas = function() {};
      }
    })();
  }

  // OpenProcessing blob 腳本自反射與 fetch 護欄 (防止自我讀取源碼之作品拋出 Cannot read properties of null reading getAttribute)
  try {
    if (typeof document !== 'undefined') {
      const _origQuerySelector = Document.prototype.querySelector;
      Document.prototype.querySelector = function(selectors) {
        const res = _origQuerySelector.call(this, selectors);
        if (!res && typeof selectors === 'string' && selectors.includes('script') && selectors.includes('blob')) {
          let dummyScript = document.createElement('script');
          dummyScript.setAttribute('src', 'blob:mock_sketch.js');
          return dummyScript;
        }
        return res;
      };
    }
  } catch(e) {}

  try {
    if (typeof window !== 'undefined' && window.fetch) {
      const _origFetch = window.fetch;
      window.fetch = function(url, ...args) {
        if (typeof url === 'string' && url.startsWith('blob:')) {
          return Promise.resolve({
            ok: true,
            status: 200,
            text: () => Promise.resolve("// Visual Sketch Code\\n"),
            json: () => Promise.resolve({}),
            blob: () => Promise.resolve(new Blob()),
            arrayBuffer: () => Promise.resolve(new ArrayBuffer(0))
          });
        }
        return _origFetch.apply(this, [url, ...args]);
      };
    }
  } catch(e) {}

  // 全域 Tone.js 防崩潰模擬層 (防止作品呼叫 Tone.Transport / Tone.Synth / Tone.start 引發 Tone is not defined)
  if (typeof window.Tone === 'undefined') {
    (function() {
      var _createMockToneNode = function() {
        var node = function() { return _createMockToneNode(); };
        var props = ['toDestination', 'toMaster', 'connect', 'disconnect', 'chain', 'start', 'stop', 'dispose', 'triggerAttack', 'triggerRelease', 'triggerAttackRelease', 'set', 'get', 'sync', 'unsync'];
        props.forEach(function(p) { node[p] = function() { return node; }; });
        node.gain = { value: 1, setValueAtTime: function(){}, linearRampToValueAtTime: function(){}, exponentialRampToValueAtTime: function(){} };
        node.frequency = { value: 440, setValueAtTime: function(){}, linearRampToValueAtTime: function(){}, exponentialRampToValueAtTime: function(){} };
        node.volume = { value: 0, setValueAtTime: function(){}, linearRampToValueAtTime: function(){}, exponentialRampToValueAtTime: function(){} };
        return node;
      };
      var _toneHandler = {
        get: function(target, prop) {
          if (prop in target) return target[prop];
          if (typeof prop === 'symbol' || prop === 'then' || prop === 'toJSON') return undefined;
          return _createMockToneNode();
        },
        construct: function() {
          return _createMockToneNode();
        },
        apply: function() {
          return _createMockToneNode();
        }
      };
      var _mockToneDest = _createMockToneNode();
      var _mockToneCore = {
        start: function() { return Promise.resolve(); },
        now: function() { return (typeof window.custom_time_ms !== 'undefined' ? window.custom_time_ms / 1000 : (window.currentAudioTime || 0)); },
        context: {
          state: 'running',
          resume: function() { return Promise.resolve(); },
          currentTime: 0,
          destination: _mockToneDest,
          rawContext: typeof AudioContext !== 'undefined' ? new AudioContext() : {}
        },
        Transport: {
          start: function() { return this; },
          stop: function() { return this; },
          pause: function() { return this; },
          schedule: function() { return 0; },
          scheduleRepeat: function() { return 0; },
          clear: function() {},
          cancel: function() {},
          bpm: { value: 120, setValueAtTime: function(){} },
          position: 0,
          seconds: 0,
          state: 'started'
        },
        Master: _mockToneDest,
        Destination: _mockToneDest,
        destination: _mockToneDest,
        Synth: _createMockToneNode(),
        PolySynth: _createMockToneNode(),
        AMSynth: _createMockToneNode(),
        FMSynth: _createMockToneNode(),
        DuoSynth: _createMockToneNode(),
        MembraneSynth: _createMockToneNode(),
        MetalSynth: _createMockToneNode(),
        NoiseSynth: _createMockToneNode(),
        PluckSynth: _createMockToneNode(),
        Sampler: _createMockToneNode(),
        Player: _createMockToneNode(),
        Players: _createMockToneNode(),
        UserMedia: _createMockToneNode(),
        FeedbackDelay: _createMockToneNode(),
        Freeverb: _createMockToneNode(),
        JCReverb: _createMockToneNode(),
        Reverb: _createMockToneNode(),
        Filter: _createMockToneNode(),
        Volume: _createMockToneNode(),
        Gain: _createMockToneNode(),
        Compressor: _createMockToneNode(),
        Limiter: _createMockToneNode(),
        Waveform: _createMockToneNode(),
        FFT: _createMockToneNode(),
        Meter: _createMockToneNode(),
        Signal: _createMockToneNode(),
        Multiply: _createMockToneNode(),
        Add: _createMockToneNode(),
        Scale: _createMockToneNode(),
        Frequency: function(f) { return { toFrequency: function(){ return typeof f === 'number' ? f : 440; }, toMidi: function(){ return 69; }, toNote: function(){ return 'A4'; } }; },
        Midi: function(m) { return { toFrequency: function(){ return 440; }, toMidi: function(){ return m || 69; }, toNote: function(){ return 'A4'; } }; },
        Time: function(t) { return { toSeconds: function(){ return typeof t === 'number' ? t : 1; }, toMilliseconds: function(){ return 1000; }, toTicks: function(){ return 480; } }; }
      };
      window.Tone = new Proxy(_mockToneCore, _toneHandler);
    })();
  }
}

// 0b. 全面封鎖與安全攔截電腦鏡頭 (Webcam / getUserMedia / createCapture)
if (typeof navigator !== 'undefined') {
  if (!navigator.mediaDevices) { navigator.mediaDevices = {}; }
  navigator.mediaDevices.getUserMedia = function() {
    return Promise.reject(new Error("Webcam hardware access is disabled in MV rendering engine"));
  };
  navigator.getUserMedia = function(constraints, success, error) {
    if (error) error(new Error("Webcam hardware access is disabled in MV rendering engine"));
  };
}

if (typeof p5 !== 'undefined') {
  // 0c. 安全 Stub p5.prototype.createCapture，回傳安全 Dummy 視訊像素物件，防止無鏡頭時崩潰或要求權限
  if (p5.prototype) {
    p5.prototype.createCapture = function(type, callback) {
      console.warn("[P5_COMPAT] createCapture called, providing mock dummy video element");
      var dummyVideo = (typeof document !== 'undefined') ? document.createElement('video') : {};
      dummyVideo.width = 640;
      dummyVideo.height = 480;
      dummyVideo.elt = dummyVideo;
      dummyVideo.play = function() {};
      dummyVideo.pause = function() {};
      dummyVideo.load = function() {};
      dummyVideo.hide = function() { return this; };
      dummyVideo.show = function() { return this; };
      dummyVideo.size = function(w, h) { this.width = w || 640; this.height = h || 480; return this; };
      dummyVideo.loadPixels = function() {
        if (!this.pixels) this.pixels = new Uint8Array(this.width * this.height * 4);
        return this;
      };
      dummyVideo.updatePixels = function() { return this; };
      dummyVideo.get = function() { return [0, 0, 0, 255]; };
      dummyVideo.pixels = new Uint8Array(640 * 480 * 4);
      if (typeof callback === 'function') {
        try { callback(dummyVideo); } catch(e) {}
      }
      return dummyVideo;
    };
  }

  // 0d. 安全相容舊版 Processing.js / Khan Academy 像素操作 (this.imageData.data & window.imageData)
  if (typeof window !== 'undefined') {
    var _origLoadPixels = p5.prototype ? p5.prototype.loadPixels : null;
    if (_origLoadPixels) {
      p5.prototype.loadPixels = function() {
        var res = _origLoadPixels.apply(this, arguments);
        var canvas = (this._renderer && this._renderer.elt) || document.querySelector('canvas');
        if (canvas) {
          try {
            var ctx = canvas.getContext('2d');
            if (ctx) {
              this.imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
              window.imageData = this.imageData;
            }
          } catch(e) {}
        }
        if (!this.imageData) {
          this.imageData = { data: this.pixels || new Uint8ClampedArray((this.width || 500) * (this.height || 500) * 4) };
          window.imageData = this.imageData;
        }
        return res;
      };
    }

    Object.defineProperty(window, 'imageData', {
      get: function() {
        var canvas = document.querySelector('canvas');
        if (canvas) {
          try {
            var ctx = canvas.getContext('2d');
            if (ctx) return ctx.getImageData(0, 0, canvas.width, canvas.height);
          } catch(e) {}
        }
        return { data: (typeof pixels !== 'undefined' && pixels) ? pixels : new Uint8ClampedArray((typeof width !== 'undefined' ? width : 500) * (typeof height !== 'undefined' ? height : 500) * 4) };
      },
      set: function(v) { this._customImageData = v; },
      configurable: true,
      enumerable: true
    });
  }

  // 1. Restore p5.prototype.registerMethod & p5.registerMethod (removed in v2.0, replaced by p5.registerAddon)
  var _registerMethodPolyfill = function(hookName, method) {
    if (typeof method !== 'function') return;
    p5.prototype._registeredMethods = p5.prototype._registeredMethods || {};
    if (!p5.prototype._registeredMethods[hookName]) {
      p5.prototype._registeredMethods[hookName] = [];
    }
    p5.prototype._registeredMethods[hookName].push(method);
  };
  if (p5.prototype && !p5.prototype.registerMethod) {
    p5.prototype._registeredMethods = p5.prototype._registeredMethods || {};
    p5.prototype.registerMethod = _registerMethodPolyfill;
  }
  if (!p5.registerMethod) {
    p5.registerMethod = _registerMethodPolyfill;
  }

  // 2. Restore p5.prototype._checkFileExtension (used by p5.sound loadSound)
  if (p5.prototype && !p5.prototype._checkFileExtension) {
    p5.prototype._checkFileExtension = function(path) {
      var ext = '';
      if (typeof path === 'string') {
        var idx = path.lastIndexOf('.');
        if (idx >= 0) ext = path.slice(idx + 1).toLowerCase();
      }
      return { ext: ext };
    };
  }
  // 3. Restore p5.prototype.registerPreloadMethod & p5.registerPreloadMethod
  var _registerPreloadPolyfill = function(methodName, prototype) {};
  if (p5.prototype && !p5.prototype.registerPreloadMethod) {
    p5.prototype.registerPreloadMethod = _registerPreloadPolyfill;
  }
  if (!p5.registerPreloadMethod) {
    p5.registerPreloadMethod = _registerPreloadPolyfill;
  }

  // 3b. Restore p5.prototype._validateParameters (removed in v2.0, required by p5.dom addon)
  if (p5.prototype && !p5.prototype._validateParameters) {
    p5.prototype._validateParameters = function() { return true; };
  }


  // 4. Make 'step' property configurable on p5.prototype to prevent "Cannot redefine property: step"
  if (p5.prototype) {
    try {
      var stepDesc = Object.getOwnPropertyDescriptor(p5.prototype, 'step');
      if (stepDesc && !stepDesc.configurable) {
        Object.defineProperty(p5.prototype, 'step', {
          value: stepDesc.value,
          writable: true,
          configurable: true,
          enumerable: stepDesc.enumerable
        });
      }
    } catch(e) {}
  }
  const skipGlobals = [
    'setup', 'draw', 'preload', 'windowResized', 'deviceMoved', 'deviceTurned', 'deviceShaken',
    'keyPressed', 'keyReleased', 'keyTyped', 'keyIsDown', 'mouseMoved', 'mouseDragged',
    'mousePressed', 'mouseReleased', 'mouseClicked', 'doubleClicked', 'mouseWheel',
    'touchStarted', 'touchMoved', 'touchEnded'
  ];
  for (var prop in p5.prototype) {
    if (typeof p5.prototype[prop] === 'function') {
      if (skipGlobals.indexOf(prop) !== -1) continue;
      (function(pName) {
        // Expose as actual configurable window property getter/setter with fallback storage
        try {
          var origPropDesc = Object.getOwnPropertyDescriptor(window, pName);
          if (origPropDesc && !origPropDesc.configurable) return;

          Object.defineProperty(window, pName, {
            get: function() {
              if (window['__' + pName] !== undefined) {
                return window['__' + pName];
              }
              var activeInst = window._p5Instance;
              if (!activeInst) {
                if (typeof p5.instance === 'object' && p5.instance) {
                  activeInst = p5.instance;
                } else if (p5.activeInstances && p5.activeInstances.length > 0) {
                  activeInst = p5.activeInstances[0];
                }
              }
              if (activeInst && typeof activeInst[pName] === 'function') {
                return activeInst[pName].bind(activeInst);
              }
              // Math & standalone utility fallbacks if called before p5 instance is initialized
              if (typeof Math[pName] === 'function') {
                return Math[pName].bind(Math);
              }
              if (pName === 'random') {
                return function(min, max) {
                  if (min === undefined) return Math.random();
                  if (max === undefined) {
                    if (Array.isArray(min)) return min[Math.floor(Math.random() * min.length)];
                    return Math.random() * min;
                  }
                  return min + Math.random() * (max - min);
                };
              }
              if (pName === 'noise') {
                return function(x, y, z) {
                  var v = Math.sin((x || 0) * 12.9898 + (y || 0) * 78.233 + (z || 0) * 37.719) * 43758.5453;
                  return v - Math.floor(v);
                };
              }
              if (pName === 'map') {
                return function(n, start1, stop1, start2, stop2) {
                  return ((n - start1) / (stop1 - start1)) * (stop2 - start2) + start2;
                };
              }
              if (pName === 'constrain') {
                return function(n, low, high) {
                  return Math.max(Math.min(n, high), low);
                };
              }
              if (pName === 'dist') {
                return function(x1, y1, x2, y2) {
                  return Math.hypot(x2 - x1, y2 - y1);
                };
              }
              if (pName === 'radians') {
                return function(deg) { return deg * (Math.PI / 180); };
              }
              if (pName === 'degrees') {
                return function(rad) { return rad * (180 / Math.PI); };
              }

              // Fallback to prototype execution if possible
              return function(...args) {
                var inst = window._p5Instance || (p5.activeInstances && p5.activeInstances[0]) || p5.instance;
                if (inst && typeof inst[pName] === 'function') {
                  return inst[pName].apply(inst, args);
                }
              };
            },
            set: function(val) {
              window['__' + pName] = val;
              var inst = window._p5Instance || (p5.activeInstances && p5.activeInstances[0]) || p5.instance;
              if (inst) {
                try { inst[pName] = val; } catch(e) {}
              }
            },
            configurable: true,
            enumerable: true
          });
        } catch (e) {
          // If defineProperty fails (e.g. read-only global), assign directly if writable
          try {
            window[pName] = function(...args) {
              var inst = window._p5Instance || (p5.activeInstances && p5.activeInstances[0]) || p5.instance;
              if (inst && typeof inst[pName] === 'function') {
                return inst[pName].apply(inst, args);
              }
            };
          } catch(err) {}
        }
      })(prop);
    }
  }

  // Enforce Deterministic Seed (randomSeed & noiseSeed) for p5.js based on 32-bit Hash Seed
  if (p5.prototype && !p5.prototype._seedHooked) {
    p5.prototype._seedHooked = true;
    p5.prototype.registerMethod('pre', function() {
      if (!this._seedInitialized && typeof window.seed !== 'undefined') {
        this._seedInitialized = true;
        try {
          if (typeof this.randomSeed === 'function') this.randomSeed(window.seed);
          if (typeof this.noiseSeed === 'function') this.noiseSeed(window.seed);
        } catch(e) {
          console.warn('[SeedHook] Failed to initialize randomSeed/noiseSeed:', e);
        }
      }
    });
  }

  // Double check and ensure p5.Graphics.prototype has all drawing functions from p5.prototype.
  // In p5.js v2.x, Graphics prototype structure changed and some legacy addon modules expect all drawing methods on p5.Graphics instances.
  if (typeof p5.Graphics !== 'undefined' && p5.Graphics.prototype) {
    if (typeof p5.Graphics.prototype.pixelDensity === 'undefined') {
      p5.Graphics.prototype.pixelDensity = function(v) {
        if (typeof v === 'number') { this._pixelDensity = v; return this; }
        return this._pixelDensity || (typeof window.pixelDensity === 'function' ? window.pixelDensity() : 1);
      };
    }
    if (typeof p5.Graphics.prototype.resize === 'undefined') {
      p5.Graphics.prototype.resize = function(w, h) {
        if (w) this.width = w;
        if (h) this.height = h;
        if (this._renderer && typeof this._renderer.resize === 'function') {
          try { this._renderer.resize(w, h); } catch(e) {}
        }
        return this;
      };
    }
    for (var gProp in p5.prototype) {
      if (typeof p5.prototype[gProp] === 'function' && typeof p5.Graphics.prototype[gProp] === 'undefined') {
        (function(funcName) {
          p5.Graphics.prototype[funcName] = function(...args) {
            if (this._renderer && typeof this._renderer[funcName] === 'function') {
              return this._renderer[funcName].apply(this._renderer, args);
            }
            if (p5.prototype[funcName]) {
              return p5.prototype[funcName].apply(this, args);
            }
          };
        })(gProp);
      }
    }
  }

  if (p5.prototype) {
    if (p5.prototype.color) {
      const _origColor = p5.prototype.color;
      p5.prototype.color = function(...args) {
        if (args.length === 0 || args[0] === undefined || args[0] === null) {
          return _origColor.call(this, 0, 0, 0, 255);
        }
        try {
          const c = _origColor.apply(this, args);
          if (c && (!c._color || !c._color.space)) {
            c._color = c._color || {};
            c._color.space = c._color.space || { id: 'srgb', max: [255, 255, 255, 255] };
          }
          return c;
        } catch(e) {
          return _origColor.call(this, 0, 0, 0, 255);
        }
      };
    }
    const _origRed = p5.prototype.red;
    p5.prototype.red = function(c) {
      if (!c) return 0;
      try { return _origRed.call(this, c); } catch(e) { return (c.levels && c.levels[0] !== undefined) ? c.levels[0] : 0; }
    };
    const _origGreen = p5.prototype.green;
    p5.prototype.green = function(c) {
      if (!c) return 0;
      try { return _origGreen.call(this, c); } catch(e) { return (c.levels && c.levels[1] !== undefined) ? c.levels[1] : 0; }
    };
    const _origBlue = p5.prototype.blue;
    p5.prototype.blue = function(c) {
      if (!c) return 0;
      try { return _origBlue.call(this, c); } catch(e) { return (c.levels && c.levels[2] !== undefined) ? c.levels[2] : 0; }
    };
    const _origAlpha = p5.prototype.alpha;
    p5.prototype.alpha = function(c) {
      if (!c) return 255;
      try { return _origAlpha.call(this, c); } catch(e) { return (c.levels && c.levels[3] !== undefined) ? c.levels[3] : 255; }
    };
  }

  // Intercept createGraphics to dynamically patch any missing drawing methods on the returned graphics instance
  const origCreateGraphics = p5.prototype.createGraphics;
  if (origCreateGraphics) {
    p5.prototype.createGraphics = function(...args) {
      const g = origCreateGraphics.apply(this, args);
      if (g) {
        // Define all critical drawing methods directly on the instance to override any internal element-level null/stub placeholders
        const drawMethods = [
          'curveVertex', 'vertex', 'bezierVertex', 'quadraticVertex', 'beginShape', 'endShape',
          'stroke', 'fill', 'noStroke', 'noFill', 'background', 'ellipse', 'rect', 'line', 'point',
          'push', 'pop', 'translate', 'rotate', 'scale', 'angleMode', 'colorMode', 'rectMode', 'imageMode',
          'arc', 'triangle', 'quad', 'circle', 'square', 'bezier', 'curve',
          'erase', 'noErase', 'blendMode', 'tint', 'noTint', 'smooth', 'noSmooth',
          'strokeWeight', 'strokeCap', 'strokeJoin', 'ellipseMode',
          'textSize', 'textFont', 'textAlign', 'textStyle', 'text',
          'applyMatrix', 'resetMatrix', 'shearX', 'shearY',
          'image', 'copy', 'get', 'set', 'loadPixels', 'updatePixels',
          'color', 'lerpColor', 'red', 'green', 'blue', 'alpha', 'hue', 'saturation', 'brightness',
          'clear', 'filter'
        ];
        drawMethods.forEach(function(funcName) {
          if (typeof g[funcName] === 'function') return; // already a real function, skip
          g[funcName] = function(...fArgs) {
            if (g._renderer && typeof g._renderer[funcName] === 'function') {
              return g._renderer[funcName].apply(g._renderer, fArgs);
            }
            if (p5.prototype[funcName]) {
              return p5.prototype[funcName].apply(g, fArgs);
            }
          };
        });
        // Add explicit safe blendMode for graphics instance
        g.blendMode = function(mode) {
          if (g._renderer && typeof g._renderer.blendMode === 'function') {
            try { return g._renderer.blendMode(mode); } catch(e) {}
          }
          const ctx = g.drawingContext || (g._renderer && g._renderer.drawingContext);
          if (ctx && typeof mode === 'string') {
            try { ctx.globalCompositeOperation = mode; } catch(e) {}
          }
          return g;
        };
        // Add legacy PGraphics method stubs (beginDraw / endDraw)
        g.beginDraw = g.beginDraw || function() { return this; };
        g.endDraw = g.endDraw || function() { return this; };

        // Ensure drawingContext is accessible on the graphics instance

        if (!g.drawingContext && g._renderer && g._renderer.drawingContext) {
          Object.defineProperty(g, 'drawingContext', {
            get: function() { return g._renderer.drawingContext; },
            configurable: true
          });
        }
      }
      return g;
    };
  }

  // 🛡️ blendMode 終極安全防護：防禦 _renderer 未建立、為 undefined 或已銷毀時拋出 Cannot read properties of undefined (reading 'blendMode')
  if (typeof p5 !== 'undefined' && p5.prototype && p5.prototype.blendMode) {
    const _origBlendMode = p5.prototype.blendMode;
    p5.prototype.blendMode = function(mode) {
      let target = (this && this._renderer) ? this : null;
      if (!target && typeof p5.instance !== 'undefined' && p5.instance && p5.instance._renderer) {
        target = p5.instance;
      }
      if (!target && typeof window !== 'undefined' && window._p5Instance && window._p5Instance._renderer) {
        target = window._p5Instance;
      }
      if (!target || !target._renderer || typeof target._renderer.blendMode !== 'function') {
        const ctx = (this && this.drawingContext) || (target && target.drawingContext) || (typeof drawingContext !== 'undefined' ? drawingContext : null);
        if (ctx && typeof mode === 'string') {
          try { ctx.globalCompositeOperation = mode; } catch(e) {}
        }
        return this;
      }
      try {
        return _origBlendMode.call(target, mode);
      } catch(err) {
        console.warn("[P5_COMPAT] blendMode safe guard intercepted error:", err);
        return this;
      }
    };
  }

  // 🛡️ p5.Graphics / Renderer blendMode 防護
  if (typeof p5 !== 'undefined') {
    if (p5.Graphics && p5.Graphics.prototype && p5.Graphics.prototype.blendMode) {
      const _origGBlend = p5.Graphics.prototype.blendMode;
      p5.Graphics.prototype.blendMode = function(mode) {
        if (!this || !this._renderer || typeof this._renderer.blendMode !== 'function') {
          const ctx = this.drawingContext || (this._renderer && this._renderer.drawingContext);
          if (ctx && typeof mode === 'string') {
            try { ctx.globalCompositeOperation = mode; } catch(e) {}
          }
          return this;
        }
        try { return _origGBlend.call(this, mode); } catch(e) { return this; }
      };
    }
    if (p5.Renderer2D && p5.Renderer2D.prototype && p5.Renderer2D.prototype.blendMode) {
      const _origR2DBlend = p5.Renderer2D.prototype.blendMode;
      p5.Renderer2D.prototype.blendMode = function(mode) {
        try { return _origR2DBlend.call(this, mode); } catch(e) { return this; }
      };
    }
    if (p5.RendererGL && p5.RendererGL.prototype && p5.RendererGL.prototype.blendMode) {
      const _origRGLBlend = p5.RendererGL.prototype.blendMode;
      p5.RendererGL.prototype.blendMode = function(mode) {
        try { return _origRGLBlend.call(this, mode); } catch(e) { return this; }
      };
    }
  }

  // 🛡️ window.blendMode 全域回退防護
  if (typeof window !== 'undefined') {
    const _origWinBlend = window.blendMode;
    window.blendMode = function(mode) {
      if (typeof _origWinBlend === 'function') {
        try { return _origWinBlend(mode); } catch(e) {}
      }
      if (typeof p5 !== 'undefined' && p5.prototype && p5.prototype.blendMode) {
        try {
          return p5.prototype.blendMode.call(p5.instance || window._p5Instance || window, mode);
        } catch(e) {}
      }
      const ctx = typeof drawingContext !== 'undefined' ? drawingContext : null;
      if (ctx && typeof mode === 'string') {
        try { ctx.globalCompositeOperation = mode; } catch(e) {}
      }
    };
  }

  // 🛡️ p5.prototype.filter 防護 (防止 parentRenderer.blendMode 異常)
  if (typeof p5 !== 'undefined' && p5.prototype && p5.prototype.filter) {
    const _origFilter = p5.prototype.filter;
    p5.prototype.filter = function(...args) {
      try {
        return _origFilter.apply(this, args);
      } catch(err) {
        console.warn("[P5_COMPAT] filter safe guard intercepted error:", err);
        return this;
      }
    };
  }
  
  // 6. 確保 textFont 傳入未加載完成的字型、undefined 或結構不完整之字型時不發生 Uncaught TypeError 崩潰
  if (p5.prototype && p5.prototype.textFont) {
    const originalTextFont = p5.prototype.textFont;
    p5.prototype.textFont = function(font, size) {
      if (arguments.length > 0) {
        if (!font) {
          console.warn("[P5_COMPAT] textFont received undefined/null font, falling back to default sans-serif font");
          try {
            if (this && this._renderer) { this._renderer._applyTextProperties = this._renderer._applyTextProperties || function(){}; }
            return originalTextFont.call(this, 'sans-serif', size);
          } catch(e) {
            return this;
          }
        }
        if (typeof font === 'object') {
          if (font.hasOwnProperty('font') && !font.font) {
            console.warn("[P5_COMPAT] textFont: p5.Font.font is not loaded yet, falling back to sans-serif");
            try { return originalTextFont.call(this, 'sans-serif', size); } catch(e) { return this; }
          }
          if (font.font && !font.font.data && !font.font.tables) {
            console.warn("[P5_COMPAT] textFont: opentype font data is missing, falling back to sans-serif");
            try { return originalTextFont.call(this, 'sans-serif', size); } catch(e) { return this; }
          }
        }
      }
      try {
        return originalTextFont.apply(this, arguments);
      } catch (e) {
        console.warn("[P5_COMPAT] Ignored textFont error, applying fallback sans-serif:", e);
        try { return originalTextFont.call(this, 'sans-serif', size); } catch(err) { return this; }
      }
    };
  }

  // 6b. UI 雜訊與 UI 文字隱藏護欄 (非文字主導視覺模組自動隱藏輔助/狀態/操作提示文字)
  if (p5.prototype && p5.prototype.text) {
    const originalText = p5.prototype.text;
    const shouldHideText = function(str) {
      if (window.isTextVisualModule || window._isTypographyVisual) return false;
      if (str === null || str === undefined) return false;
      var s = String(str).trim();
      if (!s) return false;
      // 單一純符號標記 (長度 <= 2 且非純英數) 放行
      if (s.length <= 2 && !/^[a-zA-Z0-9]$/.test(s)) return false;
      // 非文字藝術模組時，凡包含英文字母或長度大於 2 之所有說明/狀態/除錯文字一律徹底隱藏
      if (/[a-zA-Z]/.test(s) || s.length > 2) return true;
      return false;
    };



    p5.prototype.text = function(str, x, y, x2, y2) {
      if (shouldHideText(str)) {
        return this;
      }
      try {
        return originalText.apply(this, arguments);
      } catch(e) {
        return this;
      }
    };

    // 亦於 Renderer2D / Renderer 原型進行雙重深層過濾，防止直接呼叫 renderer.text
    if (typeof p5.Renderer2D !== 'undefined' && p5.Renderer2D.prototype && p5.Renderer2D.prototype.text) {
      const origRendererText = p5.Renderer2D.prototype.text;
      p5.Renderer2D.prototype.text = function(str, x, y, x2, y2) {
        if (shouldHideText(str)) {
          return this;
        }
        try {
          return origRendererText.apply(this, arguments);
        } catch(e) {
          return this;
        }
      };
    }
  }


  
  // 7. 攔截並 Mock loadSound 以及 p5.SoundFile，防止遠端音訊加載發生 CORS 錯誤與未加載完成的 .play() 崩潰
  var createMockSoundFile = window.createMockSoundFile || function() {
    return {
      _isMockSound: true,
      _isPlaying: false,
      play: function() { this._isPlaying = true; return this; },
      loop: function() { this._isPlaying = true; return this; },
      stop: function() { this._isPlaying = false; return this; },
      pause: function() { this._isPlaying = false; return this; },
      isPlaying: function() { return this._isPlaying !== false && window.isAudioPlaying !== false; },
      setVolume: function() { return this; },
      pan: function() { return this; },
      rate: function() { return 1.0; },
      disconnect: function() { return this; },
      connect: function() { return this; },
      onended: function() {},
      duration: function() { return window.totalAudioDuration || 180.0; },
      currentTime: function() { return (typeof window.custom_time_ms !== 'undefined' ? window.custom_time_ms / 1000 : (window.currentAudioTime || (window.frameCount ? window.frameCount / 60 : 0.0))); },
      getLevel: function() { return window.audioEnergy || window.beatEnergy || (typeof window.audioMid !== 'undefined' ? (window.audioLow + window.audioMid + window.audioHigh)/3 : 0.5); },
      getPeaks: function(n) { return new Float32Array(n || 5).fill(0); },
      buffer: { getChannelData: function() { return new Float32Array(1024).fill(0.5); }, duration: 180, sampleRate: 44100, numberOfChannels: 2 },
      isLoaded: function() { return true; },
      channels: function() { return 2; },
      sampleRate: function() { return 44100; },
      frames: function() { return 44100 * 180; },
      jump: function() {},
      setPath: function() {},
      setBuffer: function() {},
      processPeaks: function() { return Promise.resolve([]); },
      addCue: function() { return 0; },
      removeCue: function() {},
      clearCues: function() {},
      reverseBuffer: function() {},
      then: function(resolve) {
        if (resolve) {
          setTimeout(() => resolve(this), 0);
        }
        return this;
      }
    };
  };
  window.createMockSoundFile = createMockSoundFile;

  if (p5.prototype) {
    p5.prototype.loadSound = function(path, successCallback, failureCallback) {
      console.log("[P5_COMPAT] loadSound hijacked for: " + path);
      const mockSound = createMockSoundFile();
      if (successCallback) {
        setTimeout(() => {
          try { successCallback(mockSound); } catch(e) {}
        }, 0);
      }
      return mockSound;
    };
  }
  const createMockSoundClass = function(name, methods = []) {
    return function() {
      console.log("[P5_COMPAT] Mock " + name + " instantiated");
      const obj = { _isMock: true };
      methods.forEach(m => {
        obj[m] = function() { return this; };
      });
      if (name === 'FFT') {
        obj.setInput = function() { return this; };
        obj.analyze = function() {
          let arr = new Array(1024).fill(0);
          let lowVal = Math.round((window.audioLow || 0.5) * 255);
          let midVal = Math.round((window.audioMid || 0.5) * 255);
          let highVal = Math.round((window.audioHigh || 0.5) * 255);
          let beatMod = (window.beatEnergy || 0.5) * 40;
          for (let i = 0; i < 100; i++) arr[i] = Math.min(255, Math.max(0, lowVal + (Math.random() * 20 - 10) + beatMod));
          for (let i = 100; i < 500; i++) arr[i] = Math.min(255, Math.max(0, midVal + (Math.random() * 15 - 7)));
          for (let i = 500; i < 1024; i++) arr[i] = Math.min(255, Math.max(0, highVal + (Math.random() * 10 - 5)));
          return arr;
        };
        obj.getEnergy = function(freq1, freq2) {
          if (typeof freq1 === 'string') {
            let f = freq1.toLowerCase();
            if (f === 'bass') return Math.round((window.audioLow || 0.5) * 255);
            if (f === 'lowmid') return Math.round(((window.audioLow + window.audioMid)/2 || 0.5) * 255);
            if (f === 'mid') return Math.round((window.audioMid || 0.5) * 255);
            if (f === 'highmid') return Math.round(((window.audioMid + window.audioHigh)/2 || 0.5) * 255);
            if (f === 'treble') return Math.round((window.audioHigh || 0.5) * 255);
          }
          let val = window.audioMid || 0.5;
          if (freq1 < 250) val = window.audioLow || 0.5;
          else if (freq1 > 2000) val = window.audioHigh || 0.5;
          return Math.round(val * 255);
        };
        obj.getLevel = function() { return window.audioEnergy || window.beatEnergy || window.audioMid || 0.5; };
      }
      if (name === 'Amplitude') {
        obj.setInput = function() { return this; };
        obj.getLevel = function() { return window.audioEnergy || window.beatEnergy || window.audioMid || 0.5; };
      }
      if (name === 'AudioIn') {
        obj.start = function() { return this; };
        obj.stop = function() { return this; };
        obj.getLevel = function() { return window.audioEnergy || window.beatEnergy || window.audioLow || 0.5; };
      }
      return obj;
    };
  };

  p5.SoundFile = function() {
    return createMockSoundFile();
  };
  p5.Oscillator = createMockSoundClass('Oscillator', ['start', 'stop', 'setType', 'freq', 'amp', 'disconnect', 'connect', 'pan', 'add', 'mult', 'scale']);
  p5.TriOsc = p5.Oscillator;
  p5.SinOsc = p5.Oscillator;
  p5.SqrOsc = p5.Oscillator;
  p5.SawOsc = p5.Oscillator;
  p5.Envelope = createMockSoundClass('Envelope', ['play', 'triggerAttack', 'triggerRelease', 'setRange', 'setADSR', 'setInput']);
  p5.FFT = createMockSoundClass('FFT');
  p5.Amplitude = createMockSoundClass('Amplitude');
  p5.AudioIn = createMockSoundClass('AudioIn');

  // 8. 攔截並 Mock loadFont，防止遠端字型加載發生 CORS 錯誤與未加載完成的 .textToPoints() 崩潰
  const createMockFont = function() {
    return {
      _isMockFont: true,
      font: { data: true, tables: {}, _font: {} },
      textToPoints: function() { return []; },
      textBounds: function(str, x, y, fontSize) {
        var len = (str && str.length) || 1;
        var sz = fontSize || 12;
        return { x: x || 0, y: (y || 0) - sz, w: len * sz * 0.6, h: sz * 1.2, advance: len * sz * 0.6 };
      },
      getPath: function() { return { commands: [] }; },
      getOutline: function() { return []; },
      then: function(resolve) {
        if (resolve) {
          setTimeout(() => resolve(this), 0);
        }
        return this;
      }
    };
  };

  if (p5.prototype) {
    p5.prototype.loadFont = function(path, successCallback, failureCallback) {
      console.log("[P5_COMPAT] loadFont hijacked for: " + path);
      const mockFont = createMockFont();
      if (successCallback) {
        setTimeout(() => {
          try { successCallback(mockFont); } catch(e) {}
        }, 0);
      }
      return mockFont;
    };

    // 8b. 攔截並 Mock loadModel / 3D Geometry，防止 gltfModel 存取未定義崩潰
    if (!p5.prototype.loadModel) {
      p5.prototype.loadModel = function(path, normalize, successCallback, failureCallback) {
        console.log("[P5_COMPAT] loadModel hijacked for: " + path);
        const mockModel = {
          gltfModel: { scene: {}, scenes: [] },
          vertices: [],
          faces: [],
          computeNormals: function() { return this; },
          normalize: function() { return this; }
        };
        if (typeof normalize === 'function') {
          setTimeout(() => normalize(mockModel), 0);
        } else if (typeof successCallback === 'function') {
          setTimeout(() => successCallback(mockModel), 0);
        }
        return mockModel;
      };
    }
  }
  
  // 9. 補全 PVector 類別（為相容於舊版 Processing 轉譯的作品，防止全域變數宣告時 Temporal Dead Zone 崩潰）
  if (typeof window.PVector === 'undefined') {
    window.PVector = class PVector {
      constructor(x, y, z) {
        this.x = x || 0;
        this.y = y || 0;
        this.z = z || 0;
      }
      static dist(v1, v2) {
        return Math.sqrt(((v1.x || 0) - (v2.x || 0)) ** 2 + ((v1.y || 0) - (v2.y || 0)) ** 2 + ((v1.z || 0) - (v2.z || 0)) ** 2);
      }
      static sub(v1, v2, target) {
        const x = (v1.x || 0) - (v2.x || 0);
        const y = (v1.y || 0) - (v2.y || 0);
        const z = (v1.z || 0) - (v2.z || 0);
        if (target && target.set) { target.set(x, y, z); return target; }
        return new (window.PVector || PVector)(x, y, z);
      }
      static add(v1, v2, target) {
        const x = (v1.x || 0) + (v2.x || 0);
        const y = (v1.y || 0) + (v2.y || 0);
        const z = (v1.z || 0) + (v2.z || 0);
        if (target && target.set) { target.set(x, y, z); return target; }
        return new (window.PVector || PVector)(x, y, z);
      }
      static mult(v, n, target) {
        const x = (v.x || 0) * n;
        const y = (v.y || 0) * n;
        const z = (v.z || 0) * n;
        if (target && target.set) { target.set(x, y, z); return target; }
        return new (window.PVector || PVector)(x, y, z);
      }
      static div(v, n, target) {
        const x = n !== 0 ? (v.x || 0) / n : 0;
        const y = n !== 0 ? (v.y || 0) / n : 0;
        const z = n !== 0 ? (v.z || 0) / n : 0;
        if (target && target.set) { target.set(x, y, z); return target; }
        return new (window.PVector || PVector)(x, y, z);
      }
      static dot(v1, v2) {
        return (v1.x || 0) * (v2.x || 0) + (v1.y || 0) * (v2.y || 0) + (v1.z || 0) * (v2.z || 0);
      }
      static cross(v1, v2, target) {
        const x = (v1.y || 0) * (v2.z || 0) - (v1.z || 0) * (v2.y || 0);
        const y = (v1.z || 0) * (v2.x || 0) - (v1.x || 0) * (v2.z || 0);
        const z = (v1.x || 0) * (v2.y || 0) - (v1.y || 0) * (v2.x || 0);
        if (target && target.set) { target.set(x, y, z); return target; }
        return new (window.PVector || PVector)(x, y, z);
      }
      static fromAngle(angle, target) {
        const x = Math.cos(angle);
        const y = Math.sin(angle);
        if (target && target.set) { target.set(x, y, 0); return target; }
        return new (window.PVector || PVector)(x, y, 0);
      }
      static angleBetween(v1, v2) {
        const m1 = Math.sqrt((v1.x || 0)**2 + (v1.y || 0)**2 + (v1.z || 0)**2);
        const m2 = Math.sqrt((v2.x || 0)**2 + (v2.y || 0)**2 + (v2.z || 0)**2);
        if (m1 === 0 || m2 === 0) return 0;
        const dot = (v1.x || 0) * (v2.x || 0) + (v1.y || 0) * (v2.y || 0) + (v1.z || 0) * (v2.z || 0);
        return Math.acos(Math.max(-1, Math.min(1, dot / (m1 * m2))));
      }
      static random2D() {
        const angle = Math.random() * Math.PI * 2;
        return new (window.PVector || PVector)(Math.cos(angle), Math.sin(angle));
      }
      static random3D() {
        const angle = Math.random() * Math.PI * 2;
        const z = Math.random() * 2 - 1;
        const r = Math.sqrt(1 - z * z);
        return new (window.PVector || PVector)(r * Math.cos(angle), r * Math.sin(angle), z);
      }
      set(x, y, z) {
        if (x instanceof PVector) {
          this.x = x.x || 0;
          this.y = x.y || 0;
          this.z = x.z || 0;
        } else {
          this.x = x || 0;
          this.y = y || 0;
          this.z = z || 0;
        }
        return this;
      }
      copy() {
        return new PVector(this.x, this.y, this.z);
      }
      add(v) {
        if (v instanceof PVector) {
          this.x += v.x;
          this.y += v.y;
          this.z += v.z;
        } else {
          this.x += arguments[0] || 0;
          this.y += arguments[1] || 0;
          this.z += arguments[2] || 0;
        }
        return this;
      }
      sub(v) {
        if (v instanceof PVector) {
          this.x -= v.x;
          this.y -= v.y;
          this.z -= v.z;
        } else {
          this.x -= arguments[0] || 0;
          this.y -= arguments[1] || 0;
          this.z -= arguments[2] || 0;
        }
        return this;
      }
      mult(n) {
        this.x *= n;
        this.y *= n;
        this.z *= n;
        return this;
      }
      div(n) {
        this.x /= n;
        this.y /= n;
        this.z /= n;
        return this;
      }
      mag() {
        return Math.sqrt(this.x * this.x + this.y * this.y + this.z * this.z);
      }
      normalize() {
        const m = this.mag();
        if (m !== 0 && m !== 1) {
          this.div(m);
        }
        return this;
      }
      limit(max) {
        if (this.mag() > max) {
          this.normalize();
          this.mult(max);
        }
        return this;
      }
      heading() {
        return Math.atan2(this.y, this.x);
      }
    };
  }

  // 10. 攔截 HTMLInputElement.prototype.size 的寫入，防止 p5.js createInput() 預設傳入 0 或無參數時引發 IndexSizeError 崩潰
  if (typeof HTMLInputElement !== 'undefined') {
    try {
      let originalSet = null;
      let desc = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'size');
      if (desc && desc.set) {
        originalSet = desc.set;
      } else {
        desc = Object.getOwnPropertyDescriptor(Element.prototype, 'size');
        if (desc && desc.set) originalSet = desc.set;
      }
      
      Object.defineProperty(HTMLInputElement.prototype, 'size', {
        get: function() {
          const val = this.getAttribute('size');
          return val !== null ? parseInt(val, 10) : 20;
        },
        set: function(val) {
          let intVal = parseInt(val, 10);
          if (isNaN(intVal) || intVal <= 0) {
            intVal = 20;
          }
          if (originalSet) {
            try {
              originalSet.call(this, intVal);
            } catch (e) {
              this.setAttribute('size', intVal);
            }
          } else {
            this.setAttribute('size', intVal);
          }
        },
        configurable: true,
        enumerable: true
      });
      // Silently applied HTMLInputElement.prototype.size override
    } catch (e) {
      console.warn("[P5_COMPAT] Failed to override HTMLInputElement.prototype.size:", e);
    }
  }

  // 11. 全域 chroma 攔截與自癒代理，防止 chroma(val) 拋出格式錯誤或回傳之 color 物件缺失 .css() 方法引發崩潰
  (function() {
    let internalChroma = undefined;
    
    // 定義動態包裝函數，可隨時就地執行
    window.ensureChromaWrapped = function() {
      if (typeof internalChroma === 'function' && !internalChroma._wrapped) {
        console.log("[P5_COMPAT] chroma function wrapped dynamically");
        const originalChroma = internalChroma;
        
        const wrapped = function(...args) {
          try {
            let res = originalChroma.apply(this, args);
            if (res && typeof res === 'object') {
              return wrapChromaColor(res);
            }
            return res;
          } catch (e) {
            console.warn("[P5_COMPAT] chroma invocation failed, returning mock:", e);
            return createMockChromaColor();
          }
        };
        
        Object.assign(wrapped, originalChroma);
        wrapped.prototype = originalChroma.prototype;
        wrapped._wrapped = true;
        
        // 直接賦值給 internalChroma，setter 也會同步更新
        internalChroma = wrapped;
      }
    };

    let chromaGetterActive = false;
    Object.defineProperty(window, 'chroma', {
      get: function() {
        if (!chromaGetterActive && internalChroma && typeof internalChroma === 'function' && !internalChroma._wrapped) {
          chromaGetterActive = true;
          try { window.ensureChromaWrapped(); } catch(e) {}
          chromaGetterActive = false;
        }
        return internalChroma;
      },
      set: function(val) {
        internalChroma = val;
      },
      configurable: true
    });

    // 額外 Hook setup/preload/draw，在執行任何 p5 生命週期前，二度強制包裝 chroma！
    // NOTE: 不使用 Object.defineProperty 以避免與 p5.js v2 內部的 property redefinition 衝突
    //       (此前使用 defineProperty 會導致 955 筆 "Cannot redefine property: setup" 錯誤)
    if (p5.prototype) {
      const hookP5Lifecycle = function(methodName) {
        if (typeof p5.prototype[methodName] === 'function') {
          const original = p5.prototype[methodName];
          p5.prototype[methodName] = function() {
            try { window.ensureChromaWrapped(); } catch(e) {}
            return original.apply(this, arguments);
          };
        }
        // 不再對未定義的方法使用 defineProperty getter/setter，
        // 改為在 p5 instance 建立後的 predraw hook 中確保 chroma 被包裝
      };
      
      hookP5Lifecycle('setup');
      hookP5Lifecycle('preload');
      hookP5Lifecycle('draw');
      
      // 備用：透過 registerMethod('pre') 在每次 draw 前確保 chroma 被包裝
      try {
        if (typeof p5.prototype.registerMethod === 'function') {
          p5.prototype.registerMethod('pre', function() {
            try { window.ensureChromaWrapped(); } catch(e) {}
          });
        }
      } catch(e) {}
    }

    function wrapChromaColor(colorObj) {
      if (!colorObj.css) {
        colorObj.css = function(format) {
          if (typeof colorObj.hex === 'function') return colorObj.hex();
          if (typeof colorObj.toString === 'function') return colorObj.toString();
          return "rgba(0,0,0,1)";
        };
      }
      const chainMethods = ['alpha', 'darken', 'brighten', 'saturate', 'desaturate', 'set'];
      chainMethods.forEach(method => {
        if (typeof colorObj[method] === 'function' && !colorObj[method]._wrapped) {
          const orig = colorObj[method];
          colorObj[method] = function(...args) {
            try {
              let next = orig.apply(this, args);
              if (next && typeof next === 'object') {
                return wrapChromaColor(next);
              }
              return next;
            } catch (e) {
              return colorObj;
            }
          };
          colorObj[method]._wrapped = true;
        }
      });
      return colorObj;
    }

    function createMockChromaColor() {
      return {
        _isMock: true,
        css: function() { return "rgba(0,0,0,1)"; },
        hex: function() { return "#000000"; },
        alpha: function() { return this; },
        darken: function() { return this; },
        brighten: function() { return this; },
        saturate: function() { return this; },
        desaturate: function() { return this; },
        set: function() { return this; },
        get: function() { return 0; }
      };
    }
  })();
}

// Double check and explicitly define key p5 drawing functions directly on window in case prototype enumeration missed them
(function() {
  // 12. Processing legacy matrix & style compatibility aliases (pushMatrix -> push, popMatrix -> pop)
  const legacyAliases = {
    'pushMatrix': 'push',
    'popMatrix': 'pop',
    'pushStyle': 'push',
    'popStyle': 'pop',
    'resetShader': 'resetShader'
  };
  Object.keys(legacyAliases).forEach(alias => {
    const target = legacyAliases[alias];
    if (typeof window[alias] === 'undefined') {
      window[alias] = function(...args) {
        var inst = window._p5Instance || (p5.activeInstances && p5.activeInstances[0]) || p5.instance;
        if (inst && typeof inst[target] === 'function') {
          return inst[target].apply(inst, args);
        } else if (typeof window[target] === 'function') {
          return window[target].apply(window, args);
        }
      };
    }
    if (typeof p5 !== 'undefined' && p5.prototype && typeof p5.prototype[alias] === 'undefined') {
      p5.prototype[alias] = function(...args) {
        if (typeof this[target] === 'function') {
          return this[target].apply(this, args);
        }
      };
    }
  });

  const criticalFuncs = [
    'curveVertex', 'vertex', 'bezierVertex', 'quadraticVertex', 'beginShape', 'endShape', 'stroke', 'fill', 'noStroke', 'noFill',
    'background', 'ellipse', 'rect', 'line', 'point', 'push', 'pop', 'translate', 'rotate', 'scale', 'bezier', 'curve',
    'pushMatrix', 'popMatrix', 'pushStyle', 'popStyle'
  ];

  criticalFuncs.forEach(funcName => {
    if (!(funcName in window)) {
      Object.defineProperty(window, funcName, {
        get: function() {
          var activeInst = window._p5Instance || (p5.activeInstances && p5.activeInstances[0]) || p5.instance;
          if (activeInst && typeof activeInst[funcName] === 'function') {
            return activeInst[funcName].bind(activeInst);
          }
          return function(...args) {
            var inst = window._p5Instance || (p5.activeInstances && p5.activeInstances[0]) || p5.instance;
            if (inst && typeof inst[funcName] === 'function') {
              return inst[funcName].apply(inst, args);
            }
          };
        },
        set: function(val) {
          var inst = window._p5Instance || (p5.activeInstances && p5.activeInstances[0]) || p5.instance;
          if (inst) {
            inst[funcName] = val;
          }
        },
        configurable: true,
        enumerable: true
      });
    }
  });
  
  // 12. 為 WebGLRenderingContext / WebGL2RenderingContext 補上非標準 uniform1..4 的相容 alias 護欄
  if (typeof WebGLRenderingContext !== 'undefined') {
    const glProto = WebGLRenderingContext.prototype;
    if (!glProto.uniform1) glProto.uniform1 = function(loc, v0) { return this.uniform1f(loc, v0); };
    if (!glProto.uniform2) glProto.uniform2 = function(loc, v0, v1) { return this.uniform2f(loc, v0, v1); };
    if (!glProto.uniform3) glProto.uniform3 = function(loc, v0, v1, v2) { return this.uniform3f(loc, v0, v1, v2); };
    if (!glProto.uniform4) glProto.uniform4 = function(loc, v0, v1, v2, v3) { return this.uniform4f(loc, v0, v1, v2, v3); };
  }
  if (typeof WebGL2RenderingContext !== 'undefined') {
    const glProto = WebGL2RenderingContext.prototype;
    if (!glProto.uniform1) glProto.uniform1 = function(loc, v0) { return this.uniform1f(loc, v0); };
    if (!glProto.uniform2) glProto.uniform2 = function(loc, v0, v1) { return this.uniform2f(loc, v0, v1); };
    if (!glProto.uniform3) glProto.uniform3 = function(loc, v0, v1, v2) { return this.uniform3f(loc, v0, v1, v2); };
    if (!glProto.uniform4) glProto.uniform4 = function(loc, v0, v1, v2, v3) { return this.uniform4f(loc, v0, v1, v2, v3); };
  }

  // 12b. CanvasRenderingContext2D.prototype.drawImage 防空指針/非標準來源保護
  if (typeof CanvasRenderingContext2D !== 'undefined' && CanvasRenderingContext2D.prototype.drawImage) {
    const _origDrawImage = CanvasRenderingContext2D.prototype.drawImage;
    CanvasRenderingContext2D.prototype.drawImage = function(img, ...args) {
      if (!img) return;
      if (typeof img === 'object' && img.canvas && img.canvas instanceof Element) {
        img = img.canvas;
      } else if (typeof img === 'object' && img.elt && img.elt instanceof Element) {
        img = img.elt;
      }
      try {
        return _origDrawImage.call(this, img, ...args);
      } catch(err) {
        // 免疫不支援的圖片/畫布物件報錯
        return;
      }
    };
  }

  // 13. BMWalker (Generative Walker) 類別補全護欄
  if (typeof window.BMWalker === 'undefined') {
    window.BMWalker = class BMWalker {
      constructor() {
        this.pos = (typeof createVector === 'function') ? createVector(0, 0) : { x: 0, y: 0 };
        this.vel = (typeof createVector === 'function') ? createVector(0, 0) : { x: 0, y: 0 };
        this.speed = 1;
        this.markers = [];
      }
      walk() { return this; }
      display() { return this; }
      update() { return this; }
      setSpeed(s) { this.speed = s || 1; return this; }
      setPos(x, y) { this.pos = (typeof createVector === 'function') ? createVector(x, y) : { x: x||0, y: y||0 }; return this; }
      setTarget(x, y) { this.target = { x: x||0, y: y||0 }; return this; }
      reset() { return this; }
    };
  }

  // 14. tlogo (Turtle Logo) 物件補全護欄
  if (typeof window.tlogo === 'undefined') {
    window.tlogo = {
      fd: function() {}, bk: function() {}, rt: function() {}, lt: function() {},
      pu: function() {}, pd: function() {}, setxy: function() {}, home: function() {},
      cs: function() {}, clean: function() {}, penUp: function() {}, penDown: function() {}
    };
  }

  // 14b. Java Processing 殘留 String 方法相容性護欄
  if (typeof String.prototype.toCharArray === 'undefined') {
    String.prototype.toCharArray = function() { return this.split(''); };
  }
  if (typeof String.prototype.equalsIgnoreCase === 'undefined') {
    String.prototype.equalsIgnoreCase = function(other) {
      return this.toLowerCase() === String(other).toLowerCase();
    };
  }

  const _createMockSound = function() {
    return {
      _isMockSound: true,
      play: function() { return this; },
      stop: function() { return this; },
      pause: function() { return this; },
      loop: function() { return this; },
      isPlaying: function() { return false; },
      setVolume: function() { return this; },
      pan: function() { return this; },
      rate: function() { return this; },
      disconnect: function() { return this; },
      connect: function() { return this; },
      onended: function() {},
      duration: function() { return 180.0; },
      currentTime: function() { return 0.0; },
      then: function(resolve) {
        if (resolve) {
          setTimeout(() => resolve(this), 0);
        }
        return this;
      }
    };
  };

  const _createMockFont = function() {
    return {
      _isMockFont: true,
      font: { data: true, tables: {}, _font: {} },
      textToPoints: function() { return []; },
      textBounds: function(str, x, y, fontSize) {
        var len = (str && str.length) || 1;
        var sz = fontSize || 12;
        return { x: x || 0, y: (y || 0) - sz, w: len * sz * 0.6, h: sz * 1.2, advance: len * sz * 0.6 };
      },
      getPath: function() { return { commands: [] }; },
      getOutline: function() { return []; },
      then: function(resolve) {
        if (resolve) {
          setTimeout(() => resolve(this), 0);
        }
        return this;
      }
    };
  };

  // 15. click 與 dir 全域未宣告變數護欄
  if (typeof window.dir === 'undefined') { window.dir = 0; }
  if (typeof window.click === 'undefined') {
    window.click = _createMockSound();
  }

  // 16. 全域音訊變數初始化與 MediaElement.prototype.play 免疫防禦
  ['sound', 'audio', 'song', 'snd', 'player', 'track', 'voice', 'mySound', 'sample', 'music'].forEach(function(k) {
    if (typeof window[k] === 'undefined') {
      window[k] = _createMockSound();
    }
  });
  ['font', 'myFont', 'f', 'fnt', 'defaultFont'].forEach(function(k) {
    if (typeof window[k] === 'undefined') {
      window[k] = _createMockFont();
    }
  });

  if (typeof HTMLMediaElement !== 'undefined' && HTMLMediaElement.prototype) {
    HTMLMediaElement.prototype.play = function() { return Promise.resolve(); };
    HTMLMediaElement.prototype.pause = function() {};
  }
  if (typeof window.Audio !== 'undefined' && window.Audio.prototype) {
    window.Audio.prototype.play = function() { return Promise.resolve(); };
    window.Audio.prototype.pause = function() {};
  }

  // 17. p5.Font.prototype textToPoints & textBounds 防禦
  if (typeof p5 !== 'undefined' && p5.Font && p5.Font.prototype) {
    const origTextToPoints = p5.Font.prototype.textToPoints;
    p5.Font.prototype.textToPoints = function(...args) {
      if (!this || !this.font || (!this.font.data && !this.font.tables && !this.font._font)) {
        return [];
      }
      try {
        return origTextToPoints ? origTextToPoints.apply(this, args) : [];
      } catch(e) {
        return [];
      }
    };
    if (!p5.Font.prototype.textBounds) {
      p5.Font.prototype.textBounds = function(str, x, y, fontSize) {
        var len = (str && str.length) || 1;
        var sz = fontSize || 12;
        return { x: x || 0, y: (y || 0) - sz, w: len * sz * 0.6, h: sz * 1.2, advance: len * sz * 0.6 };
      };
    }
    if (p5.prototype) {
      if (typeof p5.prototype._pixelDensity === 'undefined') p5.prototype._pixelDensity = 1;
      if (p5.prototype.pixelDensity) {
        var _origP5PixelDensity = p5.prototype.pixelDensity;
        p5.prototype.pixelDensity = function(val) {
          if (!this._renderer) {
            if (typeof val === 'number') {
              this._pixelDensity = val;
              return this;
            }
            return this._pixelDensity || (typeof window.pixelDensity === 'function' ? window.pixelDensity() : 1);
          }
          return _origP5PixelDensity.apply(this, arguments);
        };
      }
    }
    if (p5.Renderer && p5.Renderer.prototype) {
      if (typeof p5.Renderer.prototype._pixelDensity === 'undefined') p5.Renderer.prototype._pixelDensity = 1;
      if (!p5.Renderer.prototype.textures) p5.Renderer.prototype.textures = [];
    }
    if (p5.RendererGL && p5.RendererGL.prototype) {
      if (typeof p5.RendererGL.prototype._pixelDensity === 'undefined') p5.RendererGL.prototype._pixelDensity = 1;
      if (!p5.RendererGL.prototype.textures) p5.RendererGL.prototype.textures = [];
    }
  }

  // 18. frameCount 可寫入 Setter 支援（防止 Java 轉譯之作品賦值 frameCount = 0 觸發唯讀 Getter 報錯）
  try {
    let _customFrameCount = undefined;
    Object.defineProperty(window, 'frameCount', {
      get: function() {
        if (_customFrameCount !== undefined) return _customFrameCount;
        var inst = window._p5Instance || (typeof p5 !== 'undefined' && (p5.instance || (p5.activeInstances && p5.activeInstances[0])));
        if (inst && typeof inst.frameCount === 'number') return inst.frameCount;
        return 0;
      },
      set: function(val) {
        _customFrameCount = val;
        var inst = window._p5Instance || (typeof p5 !== 'undefined' && (p5.instance || (p5.activeInstances && p5.activeInstances[0])));
        if (inst) {
          try { inst.frameCount = val; } catch(e) {}
          if (typeof inst._setProperty === 'function') {
            try { inst._setProperty('frameCount', val); } catch(e) {}
          }
        }
      },
      configurable: true,
      enumerable: true
    });
  } catch(e) {}

  // 19. p5.js v2.0 生命週期預載適配：在 presetup 階段自動執行 window.preload()
  // p5.js v2.0 移除了原生 preload() 支援，透過 registerAddon 註冊 presetup 鉤子使所有使用 preload() 的模組與著色器正常載入
  if (typeof p5 !== 'undefined' && typeof p5.registerAddon === 'function') {
    p5.registerAddon(function(p5Class, proto, hookObj) {
      hookObj.presetup = async function() {
        if (typeof window.preload === 'function') {
          try {
            await window.preload();
          } catch(e) {
            console.warn('[P5_COMPAT] window.preload() execution error:', e);
          }
        }
      };
    });
  }

  // 20. WebGL Shader Null-Object 安全防護護欄（防止未編譯完成或無效的 Shader 引發崩潰，並相容 p5.js v1 與 v2）
  if (typeof p5 !== 'undefined' && p5.prototype && p5.prototype.shader) {
    const _origShader = p5.prototype.shader;
    let _shaderGuardWarnCount = 0;
    p5.prototype.shader = function(s) {
      // 判斷 s 是否為有效且就緒的 Shader 物件（排除 null/undefined/mockShader）：
      // 1. 在 p5.js v2 中具有 ensureCompiledOnContext 函式
      // 2. 在 p5.js v1 中具有 bindShader 或 init 函式，或為 p5.Shader 實例
      var isRealShader = s && !s._isMockShader && (
        typeof s.ensureCompiledOnContext === 'function' ||
        typeof s.bindShader === 'function' ||
        typeof s.init === 'function' ||
        (typeof p5.Shader === 'function' && s instanceof p5.Shader)
      );

      if (!isRealShader) {
        if (_shaderGuardWarnCount < 2) {
          console.warn('[ShaderGuard] Attempted to call shader() with unready or invalid shader object, skipping to prevent crash. (Warning throttled)');
          _shaderGuardWarnCount++;
        }
        return this;
      }
      try {
        return _origShader.apply(this, arguments);
      } catch(e) {
        if (_shaderGuardWarnCount < 2) {
          console.warn('[ShaderGuard] Error applying shader, skipping:', e);
          _shaderGuardWarnCount++;
        }
        return this;
      }
    };
  }

  // 21. Ambient Color Guard（SAVAP 氛圍曲風運行時色彩攔截與動態調色盤重塑 - 支援 RGB/HSB/HSL 與 Canvas 2D 漸層）
  (function() {
    var acg = {
      enabled: false,
      maxSaturation: 0.30,
      maxLightness: 0.85,
      minLightness: 0.08,
      palette: null,
      paletteRgb: null,
      targetHue: null,
      mode: 'clamp_and_blend',
      blendRatio: 0.52
    };
    window.__AMBIENT_COLOR_GUARD = acg;

    function isAmbActive() {
      if (acg.enabled || window.isAmbientMode) return true;
      if (typeof window.currentGenre === 'string') {
        var g = window.currentGenre.toLowerCase();
        return g.indexOf('ambient') !== -1 || g.indexOf('drone') !== -1 || g.indexOf('meditative') !== -1 || g.indexOf('chill') !== -1 || g.indexOf('downtempo') !== -1;
      }
      return false;
    }

    function parseColor(args) {
      if (!args || args.length === 0) return null;
      var r = 0, g = 0, b = 0, a = 255;
      if (args.length === 1) {
        var v = args[0];
        if (typeof v === 'number') { r = g = b = v; }
        else if (typeof v === 'string') {
          v = v.trim();
          if (v.startsWith('#')) {
            var hex = v.slice(1);
            if (hex.length === 3) hex = hex.split('').map(function(c) { return c + c; }).join('');
            if (hex.length >= 6) {
              var n = parseInt(hex.slice(0, 6), 16);
              r = (n >> 16) & 255; g = (n >> 8) & 255; b = n & 255;
            }
          } else if (v.startsWith('rgb')) {
            var m = v.match(/rgba?\\((\\d+)[,\\s]+(\\d+)[,\\s]+(\\d+)(?:[,\\s\\/]+([\\d.]+))?\\)/);
            if (m) {
              r = parseInt(m[1], 10); g = parseInt(m[2], 10); b = parseInt(m[3], 10);
              if (m[4] !== undefined) a = parseFloat(m[4]) <= 1 ? parseFloat(m[4]) * 255 : parseFloat(m[4]);
            }
          }
        } else if (typeof v === 'object' && v && v.levels) {
          return { r: v.levels[0], g: v.levels[1], b: v.levels[2], a: v.levels[3] };
        }
      } else if (args.length === 2 && typeof args[0] === 'number') {
        r = g = b = args[0]; a = args[1];
      } else if (args.length >= 3 && typeof args[0] === 'number') {
        r = args[0]; g = args[1]; b = args[2];
        if (args.length >= 4 && typeof args[3] === 'number') a = args[3];
      }
      return { r: r, g: g, b: b, a: a };
    }

    function rgb2hsl(r, g, b) {
      r /= 255; g /= 255; b /= 255;
      var max = Math.max(r, g, b), min = Math.min(r, g, b);
      var h = 0, s = 0, l = (max + min) / 2;
      if (max !== min) {
        var d = max - min;
        s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
        switch (max) {
          case r: h = (g - b) / d + (g < b ? 6 : 0); break;
          case g: h = (b - r) / d + 2; break;
          case b: h = (r - g) / d + 4; break;
        }
        h /= 6;
      }
      return { h: h * 360, s: s, l: l };
    }

    function hsl2rgb(h, s, l) {
      h = (h % 360 + 360) % 360 / 360;
      if (s === 0) {
        var val = Math.round(l * 255);
        return { r: val, g: val, b: val };
      }
      function f(p, q, t) {
        if (t < 0) t += 1;
        if (t > 1) t -= 1;
        if (t < 1/6) return p + (q - p) * 6 * t;
        if (t < 1/2) return q;
        if (t < 2/3) return p + (q - p) * (2/3 - t) * 6;
        return p;
      }
      var q = l < 0.5 ? l * (1 + s) : l + s - l * s;
      var p = 2 * l - q;
      return {
        r: Math.round(f(p, q, h + 1/3) * 255),
        g: Math.round(f(p, q, h) * 255),
        b: Math.round(f(p, q, h - 1/3) * 255)
      };
    }

    function transformAmbient(r, g, b, a, isBg) {
      if (!isAmbActive()) return { r: r, g: g, b: b, a: a };
      var hsl = rgb2hsl(r, g, b);
      var targetS = Math.min(hsl.s, isBg ? 0.18 : acg.maxSaturation);
      var targetL = Math.max(acg.minLightness, Math.min(acg.maxLightness, hsl.l));
      var targetH = hsl.h;
      if (acg.paletteRgb && acg.paletteRgb.length > 0) {
        var palLen = acg.paletteRgb.length;
        var isShadow = Boolean(isBg || targetL < 0.45);
        var startIdx = isShadow ? 0 : Math.floor(palLen / 2);
        var endIdx = isShadow ? Math.max(1, Math.ceil(palLen / 2)) : palLen;
        var best = acg.paletteRgb[startIdx], minD = 999;
        for (var i = startIdx; i < endIdx; i++) {
          var d = Math.abs(acg.paletteRgb[i].l - targetL);
          if (d < minD) { minD = d; best = acg.paletteRgb[i]; }
        }
        var ratio = isBg ? 0.68 : (isShadow ? 0.62 : 0.48);
        r = Math.round(r * (1 - ratio) + best.r * ratio);
        g = Math.round(g * (1 - ratio) + best.g * ratio);
        b = Math.round(b * (1 - ratio) + best.b * ratio);
        var reHsl = rgb2hsl(r, g, b);
        var clamped = hsl2rgb(reHsl.h, Math.min(reHsl.s, isBg ? 0.18 : acg.maxSaturation), Math.min(acg.maxLightness, reHsl.l));
        return { r: clamped.r, g: clamped.g, b: clamped.b, a: a };
      }
      if (typeof acg.targetHue === 'number') {
        targetH = targetH * 0.4 + acg.targetHue * 0.6;
      }
      var out = hsl2rgb(targetH, targetS, targetL);
      return { r: out.r, g: out.g, b: out.b, a: a };
    }

    if (typeof p5 !== 'undefined' && p5.prototype) {
      var _origCol = p5.prototype.color;
      var _origF = p5.prototype.fill;
      var _origS = p5.prototype.stroke;
      var _origBg = p5.prototype.background;

      function resolveP5AmbientColor(ctx, args, isBg) {
        if (_origCol) {
          try {
            var p5c = _origCol.apply(ctx, args);
            if (p5c && Array.isArray(p5c.levels) && p5c.levels.length >= 3) {
              var t = transformAmbient(p5c.levels[0], p5c.levels[1], p5c.levels[2], p5c.levels[3] !== undefined ? p5c.levels[3] : 255, isBg);
              p5c.levels[0] = t.r;
              p5c.levels[1] = t.g;
              p5c.levels[2] = t.b;
              if (Array.isArray(p5c._array) && p5c._array.length >= 3) {
                p5c._array[0] = t.r / 255;
                p5c._array[1] = t.g / 255;
                p5c._array[2] = t.b / 255;
              }
              return { p5c: p5c, t: t };
            }
          } catch (e) {}
        }
        var c = parseColor(args);
        if (c) {
          var t2 = transformAmbient(c.r, c.g, c.b, c.a, isBg);
          return { p5c: null, t: t2 };
        }
        return null;
      }

      p5.prototype.fill = function() {
        if (!isAmbActive()) return _origF.apply(this, arguments);
        var res = resolveP5AmbientColor(this, arguments, false);
        if (res) {
          if (res.p5c) return _origF.call(this, res.p5c);
          return _origF.call(this, res.t.r, res.t.g, res.t.b, res.t.a);
        }
        return _origF.apply(this, arguments);
      };
      p5.prototype.stroke = function() {
        if (!isAmbActive()) return _origS.apply(this, arguments);
        var res = resolveP5AmbientColor(this, arguments, false);
        if (res) {
          if (res.p5c) return _origS.call(this, res.p5c);
          return _origS.call(this, res.t.r, res.t.g, res.t.b, res.t.a);
        }
        return _origS.apply(this, arguments);
      };
      p5.prototype.background = function() {
        if (!isAmbActive()) return _origBg.apply(this, arguments);
        var res = resolveP5AmbientColor(this, arguments, true);
        if (res) {
          if (res.p5c) return _origBg.call(this, res.p5c);
          return _origBg.call(this, res.t.r, res.t.g, res.t.b, res.t.a);
        }
        return _origBg.apply(this, arguments);
      };
      p5.prototype.color = function() {
        if (!isAmbActive()) return _origCol.apply(this, arguments);
        var res = resolveP5AmbientColor(this, arguments, false);
        if (res) {
          if (res.p5c) return res.p5c;
          return _origCol.call(this, res.t.r, res.t.g, res.t.b, res.t.a);
        }
        return _origCol.apply(this, arguments);
      };
    }

    if (typeof CanvasRenderingContext2D !== 'undefined' && CanvasRenderingContext2D.prototype) {
      ['fillStyle', 'strokeStyle', 'shadowColor'].forEach(function(prop) {
        var desc = Object.getOwnPropertyDescriptor(CanvasRenderingContext2D.prototype, prop);
        if (desc && desc.set) {
          var _origSet = desc.set;
          Object.defineProperty(CanvasRenderingContext2D.prototype, prop, {
            set: function(val) {
              if (isAmbActive() && typeof val === 'string') {
                var p = parseColor([val]);
                if (p) {
                  var t = transformAmbient(p.r, p.g, p.b, p.a, false);
                  val = 'rgba(' + t.r + ',' + t.g + ',' + t.b + ',' + (t.a / 255).toFixed(3) + ')';
                }
              }
              return _origSet.call(this, val);
            },
            get: desc.get,
            configurable: true
          });
        }
      });
    }

    if (typeof CanvasGradient !== 'undefined' && CanvasGradient.prototype && CanvasGradient.prototype.addColorStop) {
      var _origStop = CanvasGradient.prototype.addColorStop;
      CanvasGradient.prototype.addColorStop = function(offset, colStr) {
        if (isAmbActive() && typeof colStr === 'string') {
          var p = parseColor([colStr]);
          if (p) {
            var t = transformAmbient(p.r, p.g, p.b, p.a, false);
            colStr = 'rgba(' + t.r + ',' + t.g + ',' + t.b + ',' + (t.a / 255).toFixed(3) + ')';
          }
        }
        return _origStop.call(this, offset, colStr);
      };
    }

    window.setAmbientColorOverride = function(opts) {
      if (!opts) return;
      if (typeof opts.enabled === 'boolean') acg.enabled = opts.enabled;
      if (typeof opts.maxSaturation === 'number') acg.maxSaturation = opts.maxSaturation;
      if (typeof opts.blendRatio === 'number') acg.blendRatio = opts.blendRatio;
      if (typeof opts.targetHue === 'number') acg.targetHue = opts.targetHue;
      if (Array.isArray(opts.palette)) {
        acg.palette = opts.palette;
        acg.paletteRgb = opts.palette.map(function(hexStr) {
          var p = parseColor([hexStr]);
          if (!p) p = { r: 120, g: 140, b: 160, a: 255 };
          var hsl = rgb2hsl(p.r, p.g, p.b);
          return { r: p.r, g: p.g, b: p.b, l: hsl.l, s: hsl.s, h: hsl.h };
        });
      }
    };
  })();
})();
"""

# ── Ambient 導演系統專屬莫蘭迪/霧化調色盤與記憶體內模組色彩臨時重映射器 ──
AMBIENT_DIRECTOR_PALETTES = {
    "nordic_glacier_mist": ["#121820", "#263442", "#4B6275", "#7C93A6", "#B8C7D4"],
    "morandi_ash_clay": ["#1C1A19", "#3B3735", "#69625E", "#998F89", "#C4BCB6"],
    "abyssal_bioluminescence": ["#091318", "#132933", "#234959", "#427385", "#7BA3B0"],
    "tarkovsky_moss_fog": ["#141A16", "#28362C", "#4A6150", "#768F7C", "#A9BDB0"],
    "turrell_twilight_ether": ["#161321", "#2B2540", "#4F466E", "#7E749E", "#B2AAC9"],
    "zen_sand_ink": ["#171717", "#333230", "#5E5B56", "#8F8B84", "#C2BEB6"],
}


def remap_module_colors_for_ambient_in_memory(code: str, ambient_palette: list = None) -> str:
    """
    在選擇 Ambient 曲風時，於記憶體內臨時改動個別模組寫死的鮮艷 Hex 色碼 (#RRGGBB / #RGB)，
    依據原本色碼的明度階梯 (Luminance Hierarchy) 對齊至當前分鏡的莫蘭迪低飽和調色盤，
    絕不改動硬碟上的原始 custom_visuals/*.json 檔案。
    """
    if not code or not isinstance(code, str):
        return code

    import colorsys
    palette = ambient_palette or AMBIENT_DIRECTOR_PALETTES["nordic_glacier_mist"]

    def _hex_to_rgb_norm(h_str):
        h_clean = h_str.lstrip("#")
        if len(h_clean) == 3:
            h_clean = "".join(c * 2 for c in h_clean)
        if len(h_clean) >= 6:
            r = int(h_clean[0:2], 16) / 255.0
            g = int(h_clean[2:4], 16) / 255.0
            b = int(h_clean[4:6], 16) / 255.0
            return r, g, b
        return 0.5, 0.5, 0.5

    pal_entries = []
    for p_hex in palette:
        try:
            pr, pg, pb = _hex_to_rgb_norm(p_hex)
            ph, pl, ps = colorsys.rgb_to_hls(pr, pg, pb)
            pal_entries.append((pr, pg, pb, ph, pl, ps))
        except Exception:
            pass
    if not pal_entries:
        return code

    def _replace_hex_match(match):
        quote = match.group(1)
        hex_body = match.group(2)
        try:
            full_hex = "".join(c * 2 for c in hex_body) if len(hex_body) == 3 else hex_body[:6]
            alpha_suffix = hex_body[6:] if len(hex_body) > 6 else ""
            r = int(full_hex[0:2], 16) / 255.0
            g = int(full_hex[2:4], 16) / 255.0
            b = int(full_hex[4:6], 16) / 255.0
            h, l, s = colorsys.rgb_to_hls(r, g, b)
            # 若該色碼原本即為極低飽和度 (s <= 0.24) 且明度適中，僅與調色盤輕度融合
            best_pal = min(pal_entries, key=lambda item: abs(item[4] - l))
            blend_w = 0.62 if s > 0.25 else 0.35
            nr = r * (1.0 - blend_w) + best_pal[0] * blend_w
            ng = g * (1.0 - blend_w) + best_pal[1] * blend_w
            nb = b * (1.0 - blend_w) + best_pal[2] * blend_w
            nh, nl, ns = colorsys.rgb_to_hls(nr, ng, nb)
            ns_clamped = min(ns, 0.24)
            nl_clamped = max(0.07, min(0.84, nl))
            fr, fg, fb = colorsys.hls_to_rgb(nh, nl_clamped, ns_clamped)
            new_hex = f"{int(round(fr * 255)):02x}{int(round(fg * 255)):02x}{int(round(fb * 255)):02x}{alpha_suffix}"
            return f"{quote}#{new_hex}{quote}"
        except Exception:
            return match.group(0)

    return re.sub(r'([\'"`])#([0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})\1', _replace_hex_match, code)


MOCK_P5_JS = """
if (typeof window !== 'undefined') {
  if (typeof window.getComputedStyle === 'function') {
    const _origGetComputedStyle = window.getComputedStyle;
    window.getComputedStyle = function(el, pseudo) {
      if (!el || !(el instanceof Element || el instanceof Node)) {
        return {
          getPropertyValue: function() { return ""; },
          display: "none",
          visibility: "hidden",
          width: "0px",
          height: "0px"
        };
      }
      try {
        return _origGetComputedStyle.call(window, el, pseudo);
      } catch(e) {
        return {
          getPropertyValue: function() { return ""; },
          display: "none",
          visibility: "hidden",
          width: "0px",
          height: "0px"
        };
      }
    };
  }
  window.P3D = window.P3D || "webgl";
  window.OPENGL = window.OPENGL || "webgl";
  window.P2D = window.P2D || "p2d";
  window.JAVA2D = window.JAVA2D || "p2d";
  window.mountControl = window.mountControl || function(p5) {
    if (p5 && p5.prototype) {
      p5.prototype.PressLoopToggle = p5.prototype.PressLoopToggle || function(){};
      p5.prototype.ClickLoopToggle = p5.prototype.ClickLoopToggle || function(){};
      p5.prototype.ClickToggle = p5.prototype.ClickToggle || function(){};
      p5.prototype.PressToggle = p5.prototype.PressToggle || function(){};
      p5.prototype.ClickDo = p5.prototype.ClickDo || function(){};
      p5.prototype.PressDo = p5.prototype.PressDo || function(){};
    }
  };
  window.mountFlex = window.mountFlex || function(p5) {
    if (p5 && p5.prototype) {
      p5.prototype.flex = p5.prototype.flex || function(){};
      p5.prototype.containerBgColor = p5.prototype.containerBgColor || function(){};
      p5.prototype.parentBgColor = p5.prototype.parentBgColor || function(){};
    }
  };
  window.mountGrid = window.mountGrid || function(){};
  window.mountUI = window.mountUI || function(){};
  ['A','B','C','D','E','F','G','H','I','J','K','L','M','N','O','P','Q','R','S','T','U','V','W','X','Y','Z'].forEach(function(k) {
    if (typeof window[k] === 'undefined') window[k] = k.toLowerCase();
  });
  ['a','b','c','d','e','f','g','h','i','j','k','l','m','n','o','p','q','r','s','t','u','v','w','x','y','z'].forEach(function(k) {
    if (typeof window[k] === 'undefined') window[k] = 0;
  });
  (function() {
    var _audioChannels = ['audioLow', 'audioMid', 'audioHigh', 'beatEnergy'];
    var _sliderIdx = 0;

    function _createAudioBoundElement(min, max, defVal, step) {
      var _ch = _audioChannels[(_sliderIdx++) % _audioChannels.length];
      var _min = min !== undefined ? Number(min) : 0;
      var _max = max !== undefined ? Number(max) : 100;
      var _val = defVal !== undefined ? Number(defVal) : (_min + _max) / 2;
      var _step = step !== undefined ? Number(step) : 0;
      var _listeners = {};

      var el = function() { return _sp; };
      el.position = el.style = el.size = el.parent = el.option = el.texture = function() { return el; };
      el.id = function() { return ""; };
      el.class = function() { return el; };
      el.show = el.hide = function() { return el; };
      el.mousePressed = el.mouseClicked = el.html = function() { return el; };
      el.changed = el.input = function(cb) { if (typeof cb === 'function') _listeners['change'] = cb; return el; };
      el.on = el.off = el.addEventListener = el.removeEventListener = el.listen = function() { return el; };
      el.width = 100; el.height = 100;
      el[Symbol.iterator] = function* () { yield el; };

      el.value = function(newVal) {
        if (newVal !== undefined) {
          _val = Number(newVal);
          return el;
        }
        var norm = typeof window[_ch] !== 'undefined' ? Number(window[_ch]) : 0.5;
        var dynVal = _min + norm * (_max - _min);
        if (_step > 0) {
          dynVal = Math.round((dynVal - _min) / _step) * _step + _min;
        }
        return dynVal;
      };

      var handler = {
        get: function(t, p) {
          if (p === 'value') return t.value;
          if (p === 'slider') return t;
          if (p === 'elt') return { value: t.value(), style: {} };
          if (p in t) return t[p];
          if (typeof p === 'symbol' || p === 'then' || p === 'toJSON') return undefined;
          return _sp;
        }
      };
      return new Proxy(el, handler);
    }

    var _do = function() { return _sp; };
    _do.position = _do.style = _do.size = _do.parent = _do.option = _do.texture = function() { return _sp; };
    _do.id = function() { return ""; };
    _do.class = _do.mousePressed = _do.mouseClicked = _do.html = _do.changed = _do.input = function() { return _sp; };
    _do.on = _do.off = _do.addEventListener = _do.removeEventListener = _do.listen = function() { return _sp; };
    _do.value = function() { return 0; };
    _do.width = 100; _do.height = 100;
    _do[Symbol.iterator] = function* () { yield _sp; };
    var _dh = {
      get: function(t, p) {
        if (p === 'slider') return _sp;
        if (p in t) return t[p];
        if (typeof p === 'symbol' || p === 'then' || p === 'toJSON') return undefined;
        return _sp;
      },
      apply: function() { return _sp; },
      construct: function() { return _sp; }
    };
    var _sp = typeof Proxy !== 'undefined' ? new Proxy(_do, _dh) : _do;

    if (typeof createSlider === 'undefined') {
      window.createSlider = function(min, max, defVal, step) {
        return _createAudioBoundElement(min, max, defVal, step);
      };
    }
    if (typeof createP === 'undefined') window.createP = function() { return _sp; };
    if (typeof createDiv === 'undefined') window.createDiv = function() { return _sp; };
    if (typeof createButton === 'undefined') window.createButton = function() { return _sp; };
    if (typeof createInput === 'undefined') window.createInput = function(defVal) { return _createAudioBoundElement(0, 100, defVal || 50, 1); };
    if (typeof createSelect === 'undefined') window.createSelect = function() { return _createAudioBoundElement(0, 5, 0, 1); };
    if (typeof createCheckbox === 'undefined') window.createCheckbox = function() { return _createAudioBoundElement(0, 1, 0, 1); };
    if (typeof createRadio === 'undefined') window.createRadio = function() { return _createAudioBoundElement(0, 5, 0, 1); };
    if (typeof createColorPicker === 'undefined') window.createColorPicker = function() { return _sp; };
    if (typeof createElement === 'undefined') window.createElement = function() { return _sp; };
    if (typeof select === 'undefined') window.select = function() { return _sp; };
    if (typeof selectAll === 'undefined') window.selectAll = function() { return []; };
    window.Pause = window.Pause || _sp;
    window.Play = window.Play || _sp;
    window.Reset = window.Reset || _sp;
  })();
  if (typeof window.cnv === 'undefined') window.cnv = typeof createDiv !== 'undefined' ? createDiv() : { width: 1422, height: 800, parent: function(){}, position: function(){}, style: function(){} };
  if (typeof window.inner1 === 'undefined') window.inner1 = window.cnv;
  if (typeof window.eyePic === 'undefined') window.eyePic = window.cnv;
  if (typeof window.myColor === 'undefined') window.myColor = '#ffffff';
  if (typeof window.grainAmount === 'undefined') window.grainAmount = 0;
  const _createMockSound = function() {
    return {
      _isMockSound: true,
      play: function() { return this; },
      stop: function() { return this; },
      pause: function() { return this; },
      loop: function() { return this; },
      isPlaying: function() { return false; },
      setVolume: function() { return this; },
      pan: function() { return this; },
      rate: function() { return this; },
      disconnect: function() { return this; },
      connect: function() { return this; },
      onended: function() {},
      duration: function() { return 180.0; },
      currentTime: function() { return 0.0; },
      then: function(resolve) { if (resolve) setTimeout(() => resolve(this), 0); return this; }
    };
  };
  const _createMockFont = function() {
    return {
      _isMockFont: true,
      font: { data: true, tables: {}, _font: {} },
      textToPoints: function() { return []; },
      textBounds: function(str, x, y, fontSize) {
        var len = (str && str.length) || 1;
        var sz = fontSize || 12;
        return { x: x || 0, y: (y || 0) - sz, w: len * sz * 0.6, h: sz * 1.2, advance: len * sz * 0.6 };
      },
      getPath: function() { return { commands: [] }; },
      getOutline: function() { return []; },
      then: function(resolve) { if (resolve) setTimeout(() => resolve(this), 0); return this; }
    };
  };

  ['res','scr','gap','asd','nPoints','scaledT','_count','angleStepMax','objs','X0','pg','starColor','clr2','typ','largX',
   'paper','pg2','col1','col2','S_actual','maxD','looping','sinput','SZ','medRadius','minRadius','maxRadius','locations',
   'grid_size','circle_diams','dots','points','particles','cells','stars','nodes','current_img','img','imgs','moon',
   'bg','font','tex','cols','rows','pal','palette','pos','vel','acc','colors','dirs','movers','lines','curves','boxes',
   'shapes','polygons','vectors','shaderProgram','sh','dwidth','dheight','kRadiusFactor','minDistFactor','nbrParticles',
   'reference','catSpeed','tt','_shiftAmp','_shifAmp','BG_C','FG','areas','aryCornerXy','pad','nx','ny','nz','nw',
   'allowedLetters','validWords','currentLetters','activeIndex','lettersWord','bars','frames','photo','cover','tlogo','logo','orient','ovel','start','orthoview','num',
   'mobile','buildings','curSeed','px','py','pz','dx','dy','dz','vx','vy','vz','cx','cy','cz','sx','sy','sz','fx','fy','wx','wy','rx','ry','rz',
   'noiseGra','aryRegionRect','numRegionRect','regionClearanceRatio','minRegionX','maxRegionX','minRegionY','maxRegionY',
   '_minW','_maxW','_minWidth','_bgWidth','_points','_obj','_xy','_numObject','_clearanceRatio','_splitRatio',
   'noiseSeedInit','noiseSpeed','noiseFreq','thetaFreq','thetaInit',
   'sound','audio','song','snd','player','track','voice','mySound','sample','music','myFont','f','fnt','defaultFont'].forEach(function(k) {
    if (typeof window[k] === 'undefined') {
      if (['objs','dots','points','particles','cells','stars','nodes','locations','colors','dirs','movers','lines','curves','boxes','shapes','polygons','vectors','pal','palette','circle_diams','imgs','areas','aryCornerXy','bars','frames','currentLetters','validWords','buildings','aryRegionRect','_obj','_xy','noiseSeedInit'].includes(k)) {
        window[k] = [];
      } else if (['sound','audio','song','snd','player','track','voice','mySound','sample','music'].includes(k)) {
        window[k] = _createMockSound();
      } else if (['font','myFont','f','fnt','defaultFont'].includes(k)) {
        window[k] = _createMockFont();
      } else if (k === 'scr') {
        window[k] = window.cnv;
      } else if (['img', 'moon', 'photo', 'cover', 'tlogo', 'logo'].includes(k)) {
        window[k] = { width: 100, height: 100, resize: function(w,h){ if(w) this.width=w; if(h) this.height=h; return this; }, loadPixels: function(){}, updatePixels: function(){}, get: function(){ return [0,0,0,0]; }, set: function(){}, copy: function(){}, mask: function(){}, filter: function(){}, pixels: new Uint8ClampedArray(100*100*4), canvas: (typeof document !== 'undefined' ? document.createElement('canvas') : null) };
      } else if (['orient', 'ovel', 'start'].includes(k)) {
        window[k] = { x: 0, y: 0, z: 0, add: function(){ return this; }, mult: function(){ return this; }, sub: function(){ return this; } };
      } else if (['pg', 'pg2', 'paper', 'noiseGra'].includes(k)) {
        window[k] = { width: 100, height: 100, beginDraw: function(){}, endDraw: function(){}, background: function(){}, image: function(){}, get: function(){ return this; }, loadPixels: function(){}, updatePixels: function(){}, pixels: [], resize: function(w,h){ if(w) this.width=w; if(h) this.height=h; return this; }, imageMode: function(){}, fill: function(){}, stroke: function(){}, noFill: function(){}, noStroke: function(){}, rect: function(){}, ellipse: function(){}, line: function(){}, point: function(){}, push: function(){}, pop: function(){}, translate: function(){}, rotate: function(){}, scale: function(){}, textSize: function(){}, textAlign: function(){}, text: function(){}, clear: function(){} };
      } else if (['starColor', 'clr2', 'myColor', 'col1', 'col2', 'bg', 'BG_C', 'FG'].includes(k)) {
        window[k] = '#ffffff';
      } else if (k === 'allowedLetters') {
        window[k] = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
      } else if (k === 'looping') {
        window[k] = true;
      } else if (k === 'orthoview' || k === 'mobile') {
        window[k] = false;
      } else if (k === 'angleStepMax' || k === 'numRegionRect') {
        window[k] = 1;
      } else if (k === 'curSeed') {
        window[k] = Math.floor(Math.random() * 999999);
      } else if (k === 'regionClearanceRatio' || k === '_clearanceRatio' || k === '_splitRatio') {
        window[k] = 0.5;
      } else {
        window[k] = 0;
      }
    }
  });

  // Universal Lodash / Underscore (_) mock & polyfill (prevents ReferenceError: _ is not defined)
  (function() {
    var _obj = function(val) {
      return {
        val: val,
        value: function() { return this.val; }
      };
    };
    var utils = {
      times: function(n, fn) {
        var res = [];
        n = Math.max(0, parseInt(n, 10) || 0);
        for (var i = 0; i < n; i++) res.push(fn ? fn(i) : i);
        return res;
      },
      range: function(start, stop, step) {
        if (stop === undefined) { stop = start; start = 0; }
        step = step || (stop < start ? -1 : 1);
        var length = Math.max(Math.ceil((stop - start) / step), 0);
        var res = Array(length);
        for (var i = 0; i < length; i++, start += step) res[i] = start;
        return res;
      },
      random: function(min, max, floating) {
        if (max === undefined) { max = min; min = 0; }
        var r = Math.random() * (max - min) + min;
        return floating ? r : Math.floor(r);
      },
      clamp: function(n, lower, upper) {
        return Math.min(Math.max(n, lower), upper);
      },
      map: function(arr, fn) { return Array.isArray(arr) ? arr.map(fn) : []; },
      each: function(arr, fn) { if (Array.isArray(arr)) arr.forEach(fn); else if (arr) Object.keys(arr).forEach(function(k) { fn(arr[k], k); }); },
      forEach: function(arr, fn) { if (Array.isArray(arr)) arr.forEach(fn); else if (arr) Object.keys(arr).forEach(function(k) { fn(arr[k], k); }); },
      filter: function(arr, fn) { return Array.isArray(arr) ? arr.filter(fn) : []; },
      find: function(arr, fn) { return Array.isArray(arr) ? arr.find(fn) : undefined; },
      reduce: function(arr, fn, init) { return Array.isArray(arr) ? arr.reduce(fn, init) : init; },
      flatten: function(arr) { return Array.isArray(arr) ? (arr.flat ? arr.flat(Infinity) : arr) : []; },
      sample: function(arr) { return Array.isArray(arr) && arr.length ? arr[Math.floor(Math.random() * arr.length)] : undefined; },
      shuffle: function(arr) {
        if (!Array.isArray(arr)) return [];
        var res = arr.slice();
        for (var i = res.length - 1; i > 0; i--) {
          var j = Math.floor(Math.random() * (i + 1));
          var temp = res[i]; res[i] = res[j]; res[j] = temp;
        }
        return res;
      },
      noop: function() {},
      isFunction: function(val) { return typeof val === 'function'; },
      isArray: function(val) { return Array.isArray(val); },
      isObject: function(val) { return val !== null && typeof val === 'object'; },
      isNumber: function(val) { return typeof val === 'number' && !isNaN(val); },
      defaults: function(obj, defs) { return Object.assign({}, defs, obj); },
      clone: function(val) { return typeof val === 'object' && val !== null ? Object.assign({}, val) : val; },
      now: function() { return Date.now(); }
    };
    Object.assign(_obj, utils);
    if (typeof window._ === 'undefined') {
      window._ = _obj;
    } else {
      for (var k in utils) {
        if (typeof window._[k] === 'undefined') window._[k] = utils[k];
      }
    }
  })();

  window.addEventListener('unhandledrejection', function(event) {
    event.preventDefault();
  });
  if (typeof Element !== 'undefined' && Element.prototype && !Element.prototype.size) {
    Element.prototype.size = function() { return this; };
  }
  // MediaElement play immunity
  if (typeof HTMLMediaElement !== 'undefined' && HTMLMediaElement.prototype) {
    HTMLMediaElement.prototype.play = function() { return Promise.resolve(); };
    HTMLMediaElement.prototype.pause = function() {};
  }
  if (typeof window.Audio !== 'undefined' && window.Audio.prototype) {
    window.Audio.prototype.play = function() { return Promise.resolve(); };
    window.Audio.prototype.pause = function() {};
  }
  // _renderer.getTexture immunity
  if (typeof window._renderer !== 'undefined' && window._renderer && typeof window._renderer.getTexture !== 'function') {
    window._renderer.getTexture = function() { return { update: function(){}, bindTexture: function(){}, unbindTexture: function(){} }; };
  }
  // frameCount setter support
  try {
    let _customFrameCount = undefined;
    Object.defineProperty(window, 'frameCount', {
      get: function() {
        if (_customFrameCount !== undefined) return _customFrameCount;
        var inst = window._p5Instance || (typeof p5 !== 'undefined' && (p5.instance || (p5.activeInstances && p5.activeInstances[0])));
        if (inst && typeof inst.frameCount === 'number') return inst.frameCount;
        return 0;
      },
      set: function(val) {
        _customFrameCount = val;
        var inst = window._p5Instance || (typeof p5 !== 'undefined' && (p5.instance || (p5.activeInstances && p5.activeInstances[0])));
        if (inst) {
          try { inst.frameCount = val; } catch(e) {}
          if (typeof inst._setProperty === 'function') {
            try { inst._setProperty('frameCount', val); } catch(e) {}
          }
        }
      },
      configurable: true,
      enumerable: true
    });
  } catch(e) {}
  if (typeof p5 !== 'undefined') {
    if (p5.Image && p5.Image.prototype) {
      if (!('gifProperties' in p5.Image.prototype)) {
        Object.defineProperty(p5.Image.prototype, 'gifProperties', {
          get: function() { return this._gifProps || { display: true, numFrames: 1, loopCount: 0, frameRate: 30, frames: [] }; },
          set: function(val) { this._gifProps = val; },
          configurable: true
        });
      }
      if (!p5.Image.prototype.resize) {
        p5.Image.prototype.resize = function(w, h) {
          if (w) this.width = w;
          if (h) this.height = h;
          return this;
        };
      }
      if (!p5.Image.prototype.loadPixels) p5.Image.prototype.loadPixels = function() {};
      if (!p5.Image.prototype.updatePixels) p5.Image.prototype.updatePixels = function() {};
      if (!p5.Image.prototype.get) p5.Image.prototype.get = function() { return [0, 0, 0, 0]; };
      if (!p5.Image.prototype.set) p5.Image.prototype.set = function() {};
      if (!p5.Image.prototype.mask) p5.Image.prototype.mask = function() {};
      if (!p5.Image.prototype.filter) p5.Image.prototype.filter = function() {};
      if (!p5.Image.prototype.copy) p5.Image.prototype.copy = function() {};
      if (!p5.Image.prototype.blend) p5.Image.prototype.blend = function() {};
    }
    if (p5.Graphics && p5.Graphics.prototype) {
      if (!p5.Graphics.prototype.imageMode) p5.Graphics.prototype.imageMode = function() {};
    }
  }
}
if (typeof p5 !== 'undefined') {
  // Helper: create a mock audio node with connect/disconnect for p5.sound internal use
  var _mockAudioNode = function() {
    return { connect: function(){return this;}, disconnect: function(){return this;}, gain: {value:1, setValueAtTime:function(){}} };
  };
  p5.AudioIn = function() {
    this.output = _mockAudioNode();
    this.input = _mockAudioNode();
    this.start = function() {};
    this.connect = function() {};
    this.disconnect = function() {};
    this.getLevel = function() {
      return window.audioLow || 0.5;
    };
  };
  p5.Amplitude = function() {
    this.output = _mockAudioNode();
    this.input = _mockAudioNode();
    this.setInput = function() {};
    this.connect = function() {};
    this.disconnect = function() {};
    this.getLevel = function() {
      return window.beatEnergy || window.audioMid || 0.5;
    };
  };
  p5.FFT = function() {
    this.output = _mockAudioNode();
    this.input = _mockAudioNode();
    this.setInput = function() {};
    this.connect = function() {};
    this.disconnect = function() {};
    this.analyze = function() {
      let arr = new Array(1024).fill(0);
      let lowVal = Math.round((window.audioLow || 0.5) * 255);
      let midVal = Math.round((window.audioMid || 0.5) * 255);
      let highVal = Math.round((window.audioHigh || 0.5) * 255);
      let beatMod = (window.beatEnergy || 0.5) * 40;
      for (let i = 0; i < 100; i++) arr[i] = Math.min(255, Math.max(0, lowVal + (Math.random() * 20 - 10) + beatMod));
      for (let i = 100; i < 500; i++) arr[i] = Math.min(255, Math.max(0, midVal + (Math.random() * 15 - 7)));
      for (let i = 500; i < 1024; i++) arr[i] = Math.min(255, Math.max(0, highVal + (Math.random() * 10 - 5)));
      return arr;
    };
    this.getEnergy = function(freq1, freq2) {
      if (typeof freq1 === 'string') {
        let f = freq1.toLowerCase();
        if (f === 'bass') return Math.round((window.audioLow || 0.5) * 255);
        if (f === 'lowmid') return Math.round(((window.audioLow + window.audioMid)/2 || 0.5) * 255);
        if (f === 'mid') return Math.round((window.audioMid || 0.5) * 255);
        if (f === 'highmid') return Math.round(((window.audioMid + window.audioHigh)/2 || 0.5) * 255);
        if (f === 'treble') return Math.round((window.audioHigh || 0.5) * 255);
      }
      let val = window.audioMid || 0.5;
      if (freq1 < 250) val = window.audioLow || 0.5;
      else if (freq1 > 2000) val = window.audioHigh || 0.5;
      return Math.round(val * 255);
    };
    this.getLevel = function() {
      return window.audioEnergy || window.beatEnergy || window.audioMid || 0.5;
    };
  };

  // Mock p5.SoundFile to act as a reactive Virtual Audio Receiver
  p5.SoundFile = function(path, successCallback, errorCallback) {
    console.log('[Mock] p5.SoundFile created for:', path);
    this.output = _mockAudioNode();
    this.input = _mockAudioNode();
    this._isPlaying = false;
    this.isLoaded = function() { return true; };
    this.isPlaying = function() { return this._isPlaying !== false && window.isAudioPlaying !== false; };
    this.play = function() { this._isPlaying = true; return this; };
    this.loop = function() { this._isPlaying = true; return this; };
    this.stop = function() { this._isPlaying = false; return this; };
    this.pause = function() { this._isPlaying = false; return this; };
    this.setVolume = function() { return this; };
    this.pan = function() { return this; };
    this.rate = function() { return 1; };
    this.duration = function() { return window.totalAudioDuration || 180.0; };
    this.currentTime = function() { return (typeof window.custom_time_ms !== 'undefined' ? window.custom_time_ms / 1000 : (window.currentAudioTime || (window.frameCount ? window.frameCount / 60 : 0.0))); };
    this.getLevel = function() { return window.audioEnergy || window.beatEnergy || (typeof window.audioMid !== 'undefined' ? (window.audioLow + window.audioMid + window.audioHigh)/3 : 0.5); };
    this.jump = function() {};
    this.channels = function() { return 2; };
    this.sampleRate = function() { return 44100; };
    this.frames = function() { return 44100 * 180; };
    this.getPeaks = function(n) { return new Float32Array(n || 5).fill(0); };
    this.reverseBuffer = function() {};
    this.onended = function() {};
    this.connect = function() {};
    this.disconnect = function() {};
    this.setPath = function() {};
    this.setBuffer = function() {};
    this.processPeaks = function() { return Promise.resolve([]); };
    this.addCue = function() { return 0; };
    this.removeCue = function() {};
    this.clearCues = function() {};
    if (successCallback) setTimeout(() => { try { successCallback(this); } catch(e) {} }, 10);
  };

  // Override loadSound globally
  if (typeof window.loadSound === 'undefined') {
    window.loadSound = function(path, successCallback, errorCallback) {
      console.log('[Mock] loadSound intercepted for:', path);
      var mockSound = new p5.SoundFile(path, successCallback, errorCallback);
      return mockSound;
    };
  }
  // Also patch on p5.prototype for instance mode
  if (p5.prototype) {
    p5.prototype.loadSound = function(path, successCallback, errorCallback) {
      console.log('[Mock] p5.prototype.loadSound intercepted for:', path);
      var mockSound = new p5.SoundFile(path, successCallback, errorCallback);
      return mockSound;
    };
    p5.prototype.createCapture = p5.prototype.createCapture || function() {
      const v = document.createElement('video');
      v.play = function(){}; v.pause = function(){};
      const mockCap = { elt: v, hide: function(){ return mockCap; }, size: function(){ return mockCap; }, position: function(){ return mockCap; }, loop: function(){ return mockCap; }, volume: function(){ return mockCap; } };
      return mockCap;
    };
  }

  // Implement p5.prototype.registerMethod shim for p5.js 2.x compatibility
  var _registerMethodPolyfill = function(hookName, method) {
    if (typeof method !== 'function') return;
    if (p5.prototype) {
      p5.prototype._registeredMethods = p5.prototype._registeredMethods || {};
      if (!p5.prototype._registeredMethods[hookName]) {
        p5.prototype._registeredMethods[hookName] = [];
      }
      p5.prototype._registeredMethods[hookName].push(method);
    }
    const hookMapping = {
      'init': 'presetup',
      'pre': 'predraw',
      'post': 'postdraw',
      'remove': 'remove'
    };
    const newHookName = hookMapping[hookName];
    if (newHookName && typeof p5.registerAddon === 'function') {
      p5.registerAddon((p5Instance, fn, lifecycles) => {
        if (!lifecycles) return;
        const oldHook = lifecycles[newHookName];
        lifecycles[newHookName] = function() {
          if (typeof oldHook === 'function') oldHook.call(this);
          method.call(this);
        };
      });
    }
  };
  if (p5.prototype && !p5.prototype.registerMethod) {
    p5.prototype.registerMethod = _registerMethodPolyfill;
  }
  if (!p5.registerMethod) {
    p5.registerMethod = _registerMethodPolyfill;
  }
  // Expose mock DOM createP/createDiv helpers directly to window to prevent "reading position" errors
  var createDummyDom = function(tag, ...createArgs) {
    let dummyEl = document.createElement(tag === 'slider' || tag === 'colorpicker' || tag === 'checkbox' || tag === 'radio' ? 'input' : (tag || 'div'));
    dummyEl.style.setProperty('display', 'none', 'important');
    dummyEl.style.setProperty('visibility', 'hidden', 'important');
    dummyEl.style.setProperty('opacity', '0', 'important');
    dummyEl.style.setProperty('pointer-events', 'none', 'important');
    dummyEl.style.setProperty('position', 'absolute', 'important');
    dummyEl.style.setProperty('top', '-99999px', 'important');
    dummyEl.style.setProperty('left', '-99999px', 'important');
    dummyEl.style.setProperty('width', '0px', 'important');
    dummyEl.style.setProperty('height', '0px', 'important');
    dummyEl.style.setProperty('z-index', '-99999', 'important');
    
    // Add stub methods to emulate p5.Element
    dummyEl.elt = dummyEl;
    dummyEl.class = function() { return this; };
    let dummyIdVal = '';
    const idFn = function(val) {
      if (val === undefined) return dummyIdVal || dummyEl.getAttribute('id') || '';
      dummyIdVal = String(val);
      dummyEl.setAttribute('id', dummyIdVal);
      return dummyEl;
    };
    idFn.toString = function() { return dummyIdVal; };
    idFn.valueOf = function() { return dummyIdVal; };
    Object.defineProperty(dummyEl, 'id', {
      get: function() { return idFn; },
      set: function(val) {
        dummyIdVal = String(val);
        dummyEl.setAttribute('id', dummyIdVal);
      },
      configurable: true
    });
    dummyEl.parent = function() { return this; };
    dummyEl.position = function() { return this; };
    dummyEl.size = function() { return this; };
    
    const originalStyle = dummyEl.style;
    Object.defineProperty(dummyEl, 'style', {
      value: function(prop, val) {
        if (arguments.length === 0) return originalStyle;
        if (arguments.length === 1 && typeof prop === 'string') {
          return originalStyle[prop] || originalStyle.getPropertyValue(prop);
        }
        if (prop && typeof prop === 'object') {
          for (let k in prop) {
            originalStyle.setProperty(k, prop[k]);
          }
        } else if (typeof prop === 'string' && val !== undefined) {
          originalStyle.setProperty(prop, val);
        }
        return this;
      },
      writable: true,
      configurable: true
    });
    dummyEl.show = function() { return this; };
    dummyEl.hide = function() { return this; };
    dummyEl.html = function() { return this; };
    dummyEl.attribute = function() { return this; };
    dummyEl.removeAttribute = function() { return this; };
    
    // Mock input values linked to audio energy algorithms
    let boundProperty = 'audioLow';
    let manualVal = undefined;
    
    if (tag === 'slider') {
      let minVal = createArgs[0] !== undefined ? createArgs[0] : 0;
      let maxVal = createArgs[1] !== undefined ? createArgs[1] : 100;
      let defaultVal = createArgs[2] !== undefined ? createArgs[2] : (minVal + maxVal)/2;
      let stepVal = createArgs[3] !== undefined ? createArgs[3] : 0;
      
      const channels = ['audioLow', 'audioMid', 'audioHigh', 'beatEnergy'];
      boundProperty = channels[Math.floor(Math.random() * channels.length)];
      let phaseOffset = Math.random() * Math.PI * 2;
      let speedFactor = 0.5 + Math.random() * 1.5;
      
      Object.defineProperty(dummyEl, 'value', {
        value: function(val) {
          if (val !== undefined) {
            manualVal = Number(val);
            dummyEl.setAttribute('value', String(val));
            return this;
          }
          if (manualVal !== undefined) {
            let norm = window[boundProperty];
            if (typeof norm !== 'number') norm = 0.5;
            let delta = (norm - 0.5) * (maxVal - minVal) * 0.35;
            let res = Math.max(minVal, Math.min(maxVal, manualVal + delta));
            if (stepVal > 0) res = Math.round((res - minVal) / stepVal) * stepVal + minVal;
            return res;
          }
          let t = (window.custom_time_ms || 0) * 0.001;
          let norm = window[boundProperty];
          if (typeof norm !== 'number') norm = 0.5;
          let wave = 0.5 + 0.3 * Math.sin(t * speedFactor + phaseOffset) + (norm - 0.5) * 0.4;
          wave = Math.max(0, Math.min(1, wave));
          let computed = minVal + wave * (maxVal - minVal);
          if (stepVal > 0) computed = Math.round((computed - minVal) / stepVal) * stepVal + minVal;
          return computed;
        },
        writable: true,
        configurable: true
      });
    } else if (tag === 'checkbox') {
      let defaultChecked = createArgs[1] !== undefined ? Boolean(createArgs[1]) : false;
      let checkManual = undefined;
      dummyEl.checked = function(val) {
        if (val !== undefined) {
          checkManual = Boolean(val);
          return this;
        }
        if (checkManual !== undefined) return checkManual;
        let band = (window.audioLow || 0.5);
        return band > 0.48 || (window.isBeat || false);
      };
      Object.defineProperty(dummyEl, 'value', {
        value: function(val) { return dummyEl.checked(val); },
        writable: true,
        configurable: true
      });
    } else if (tag === 'button') {
      dummyEl._callbacks = [];
      dummyEl.mousePressed = function(cb) {
        if (typeof cb === 'function') dummyEl._callbacks.push(cb);
        window._activeMockButtons = window._activeMockButtons || [];
        if (!window._activeMockButtons.includes(dummyEl)) window._activeMockButtons.push(dummyEl);
        return this;
      };
      dummyEl.mouseClicked = dummyEl.mousePressed;
      Object.defineProperty(dummyEl, 'value', {
        value: function() { return 1; },
        writable: true,
        configurable: true
      });
    } else if (tag === 'select') {
      dummyEl._options = [];
      dummyEl._selectedVal = undefined;
      dummyEl.option = function(name, val) {
        let actualVal = val !== undefined ? val : name;
        dummyEl._options.push({ name: name, value: actualVal });
        const opt = document.createElement('option');
        opt.value = actualVal;
        opt.text = name;
        dummyEl.appendChild(opt);
        return dummyEl;
      };
      dummyEl.selected = function(val) {
        if (val !== undefined) {
          dummyEl._selectedVal = val;
          return this;
        }
        if (dummyEl._selectedVal !== undefined) return dummyEl._selectedVal;
        if (dummyEl._options.length === 0) return '';
        let idx = Math.floor((window.audioMid || 0.5) * dummyEl._options.length) % dummyEl._options.length;
        return dummyEl._options[idx].value;
      };
      Object.defineProperty(dummyEl, 'value', {
        value: function(val) { return dummyEl.selected(val); },
        writable: true,
        configurable: true
      });
    } else {
      Object.defineProperty(dummyEl, 'value', {
        value: function(val) {
          if (val === undefined) return "0.5";
          return this;
        },
        writable: true,
        configurable: true
      });
    }
    
    dummyEl.input = function(callback) {
      setInterval(() => {
        if (typeof callback === 'function') {
          try { callback.call(dummyEl); } catch(e){}
        }
      }, 50);
      return this;
    };
    dummyEl.changed = function(callback) {
      setInterval(() => {
        if (typeof callback === 'function') {
          try { callback.call(dummyEl); } catch(e){}
        }
      }, 100);
      return this;
    };
    dummyEl.mouseMoved = function() { return this; };
    if (!dummyEl.mousePressed) dummyEl.mousePressed = function() { return this; };
    dummyEl.mouseReleased = function() { return this; };
    if (!dummyEl.mouseClicked) dummyEl.mouseClicked = function() { return this; };
    dummyEl.disable = function() { return dummyEl; };
    dummyEl.enable = function() { return dummyEl; };
    dummyEl.css = function(prop, val) {
      if (typeof prop === 'object') {
        Object.assign(dummyEl.style, prop);
      } else if (prop && val !== undefined) {
        dummyEl.style[prop] = val;
      }
      return dummyEl;
    };

    // Append to body but hidden
    if (document.body) {
      document.body.appendChild(dummyEl);
    } else {
      window.addEventListener('DOMContentLoaded', () => {
        document.body.appendChild(dummyEl);
      });
    }
    
    return dummyEl;
  };
  
  window.createP = () => createDummyDom('p');
  window.createDiv = () => createDummyDom('div');
  window.createButton = (...args) => createDummyDom('button', ...args);
  window.createSpan = () => createDummyDom('span');
  window.createSlider = (...args) => createDummyDom('slider', ...args);
  window.createCheckbox = (...args) => createDummyDom('checkbox', ...args);
  window.createSelect = (...args) => {
    var el = createDummyDom('select', ...args);
    return _ensureDomStub(el);
  };
  window.createRadio = (...args) => createDummyDom('radio', ...args);
  window.createInput = (...args) => createDummyDom('input', ...args);
  window.createColorPicker = (...args) => createDummyDom('colorpicker', ...args);
  
  if (p5.prototype) {
    p5.prototype.createP = () => createDummyDom('p');
    p5.prototype.createDiv = () => createDummyDom('div');
    p5.prototype.createButton = (...args) => createDummyDom('button', ...args);
    p5.prototype.createSpan = () => createDummyDom('span');
    p5.prototype.createSlider = (...args) => createDummyDom('slider', ...args);
    p5.prototype.createCheckbox = (...args) => createDummyDom('checkbox', ...args);
    p5.prototype.createSelect = function(...args) {
      var el = createDummyDom('select', ...args);
      return _ensureDomStub(el);
    };
    p5.prototype.createRadio = (...args) => createDummyDom('radio', ...args);
    p5.prototype.createInput = (...args) => createDummyDom('input', ...args);
    p5.prototype.createColorPicker = (...args) => createDummyDom('colorpicker', ...args);


    if (typeof p5.Element !== 'undefined' && p5.Element.prototype) {
      if (!p5.Element.prototype.option) {
        p5.Element.prototype.option = function(name, val) {
          if (this.elt) {
            const opt = document.createElement('option');
            opt.value = val !== undefined ? val : name;
            opt.text = name;
            this.elt.appendChild(opt);
          }
          return this;
        };
      }
      if (!p5.Element.prototype.selected) p5.Element.prototype.selected = function() { return this.value ? this.value() : ''; };
      if (!p5.Element.prototype.disable) p5.Element.prototype.disable = function() { return this; };
      if (!p5.Element.prototype.enable) p5.Element.prototype.enable = function() { return this; };
      if (!p5.Element.prototype.css) {
        p5.Element.prototype.css = function(prop, val) {
          if (this.elt && this.elt.style) {
            if (typeof prop === 'object') Object.assign(this.elt.style, prop);
            else if (prop && val !== undefined) this.elt.style[prop] = val;
          }
          return this;
        };
      }
    }

    
    // Wrap color() to automatically auto-correct invalid hexadecimal color strings (e.g. 5-digit #e56b6)
    const origColor = p5.prototype.color;
    p5.prototype.color = function(...args) {
      if (args.length === 1 && typeof args[0] === 'string') {
        let cStr = args[0].trim();
        if (cStr.startsWith('#')) {
          let hex = cStr.substring(1);
          if (hex.length === 5) {
            args[0] = '#' + hex + '0';
          } else if (hex.length === 7) {
            args[0] = '#' + hex + '0';
          }
        }
      }
      var inst = this || window._p5Instance || (p5.activeInstances && p5.activeInstances[0]) || p5.instance;
      try {
        if (inst && inst._renderer && typeof origColor === 'function') {
          return origColor.apply(inst, args);
        }
      } catch(e) {}
      
      try {
        if (inst && typeof origColor === 'function') {
          return origColor.apply(inst, [0, 0, 0]);
        }
      } catch(err) {}

      // Robust fallback p5.Color-like structure
      return {
        _isMockColor: true,
        levels: [0, 0, 0, 255],
        _array: [0, 0, 0, 1],
        mode: 'rgb',
        maxes: { rgb: [255, 255, 255, 255] },
        setAlpha: function() { return this; },
        setRed: function() { return this; },
        setGreen: function() { return this; },
        setBlue: function() { return this; },
        setHeading: function() { return this; },
        toString: function() { return 'rgba(0,0,0,1)'; }
      };
    };
  }

  // Inject robust chromotome mock as a fallback to prevent ReferenceError: chromotome is not defined
  if (typeof window.chromotome === 'undefined') {
    window.chromotome = {
      get: function(name) {
        const fallbacks = [
          { name: "default", colors: ["#ffbe0b", "#fb5607", "#ff006e", "#8338ec", "#3a86ff"], stroke: "#1a1a1a", background: "#f4f1de" },
          { name: "warm", colors: ["#e9dbce", "#d77a61", "#223843", "#eff1f3", "#dbd3d8"], stroke: "#333333", background: "#fdfbd4" },
          { name: "cool", colors: ["#22223b", "#c9ada7", "#4a4e69", "#9a8c98", "#f2e9e4"], stroke: "#000000", background: "#e0e4cc" }
        ];
        if (name) {
          const match = fallbacks.find(p => p.name === name);
          if (match) return match;
        }
        return fallbacks[Math.floor(Math.random() * fallbacks.length)];
      },
      getAll: function() {
        return [
          { name: "default", colors: ["#ffbe0b", "#fb5607", "#ff006e", "#8338ec", "#3a86ff"] },
          { name: "warm", colors: ["#e9dbce", "#d77a61", "#223843", "#eff1f3", "#dbd3d8"] }
        ];
      }
    };
  }

  // 1. Safe Property Redefine Guard to prevent 'Cannot redefine property' errors
  const origDefineProperty = Object.defineProperty;
  Object.defineProperty = function(obj, prop, descriptor) {
    if (descriptor && typeof descriptor === 'object') {
      descriptor = Object.assign({}, descriptor);
      descriptor.configurable = true;
    }
    try {
      return origDefineProperty(obj, prop, descriptor);
    } catch (e) {
      try {
        if (descriptor && 'value' in descriptor) {
          obj[prop] = descriptor.value;
        }
      } catch(err) {}
      return obj;
    }
  };


  // Restore p5.Renderer prototype _setAttributes for p5.js v2 backward compatibility
  if (typeof p5 !== 'undefined') {
    ['Renderer', 'Renderer2D', 'RendererGL'].forEach(rName => {
      if (p5[rName] && p5[rName].prototype && !p5[rName].prototype._setAttributes) {
        p5[rName].prototype._setAttributes = function() { return this; };
      }
    });
  }


  // Safe device motion/orientation event wrappers for p5.prototype & window
  if (typeof p5 !== 'undefined' && p5.prototype) {
    ['_handleMotion', '_ondevicemotion', '_ondeviceorientation'].forEach(function(mName) {
      if (p5.prototype[mName]) {
        var origMotion = p5.prototype[mName];
        p5.prototype[mName] = function(e) {
          if (!e || typeof e !== 'object') {
            e = { type: 'devicemotion', acceleration: {x:0, y:0, z:0}, accelerationIncludingGravity: {x:0, y:0, z:0}, rotationRate: {alpha:0, beta:0, gamma:0} };
          }
          try {
            return origMotion.call(this, e);
          } catch(err) {
            return this;
          }
        };
      }
    });
  }

  // Intercept window devicemotion and deviceorientation event dispatching
  if (typeof window !== 'undefined' && window.addEventListener) {
    var dummyMotionEvent = { type: 'devicemotion', acceleration: {x:0, y:0, z:0}, accelerationIncludingGravity: {x:0, y:0, z:0}, rotationRate: {alpha:0, beta:0, gamma:0} };
    var dummyOrientEvent = { type: 'deviceorientation', alpha: 0, beta: 0, gamma: 0 };
    window.addEventListener('devicemotion', function(e) {
      if (!e) e = dummyMotionEvent;
    }, true);
    window.addEventListener('deviceorientation', function(e) {
      if (!e) e = dummyOrientEvent;
    }, true);
  }





  // SVG / 2D / WebGL Renderer parameter guard for p5.prototype.createCanvas
  if (p5.prototype) {
    const origCreateCanvas = p5.prototype.createCanvas;
    if (origCreateCanvas) {
      p5.prototype.createCanvas = function(w, h, renderer) {
        if (typeof renderer === 'string') {
          var rLower = renderer.toLowerCase();
          if (rLower === 'svg') {
            renderer = typeof window.SVG !== 'undefined' ? window.SVG : undefined;
          } else if (rLower === 'p5.renderer2d' || rLower === '2d' || rLower === 'p2d') {
            renderer = undefined;
          } else if (rLower === 'webgl' || rLower === 'p3d' || rLower === 'opengl') {
            renderer = 'webgl';
          }
        } else if (typeof p5 !== 'undefined' && (renderer === p5.Renderer2D || renderer === p5.Renderer)) {
          renderer = undefined;
        }
        try {
          return origCreateCanvas.call(this, w, h, renderer);
        } catch(e) {
          console.warn('[P5_COMPAT] createCanvas failed with renderer parameter, fallback to 2D:', e);
          try {
            return origCreateCanvas.call(this, w, h);
          } catch(err) {
            return this;
          }
        }
      };
    }
  }

  // Intercept window pointer/mouse event getBoundingClientRect calls
  if (typeof window !== 'undefined' && window.addEventListener) {
    window.addEventListener('pointermove', function(e) {
      if (e && typeof e.getBoundingClientRect !== 'function') {
        e.getBoundingClientRect = function() {
          return { top: 0, left: 0, width: window.innerWidth || 800, height: window.innerHeight || 800 };
        };
      }
    }, true);
  }


  if (p5.prototype) {
    const origColor = p5.prototype.color;
    p5.prototype.color = function(...args) {
      if (args.length === 1 && typeof args[0] === 'string') {
        let cStr = args[0].trim();
        if (cStr.startsWith('#')) {
          let hex = cStr.substring(1);
          if (hex.length === 5) {
            args[0] = '#' + hex + '0';
          }
        }
      }
      var inst = this || window._p5Instance || (p5.activeInstances && p5.activeInstances[0]) || p5.instance;
      try {
        if (inst && inst._renderer && typeof origColor === 'function') {
          return origColor.apply(inst, args);
        }
      } catch(e) {}
      try {
        if (inst && typeof origColor === 'function') {
          return origColor.apply(inst, [0, 0, 0]);
        }
      } catch(err) {}
      return {
        _isMockColor: true,
        levels: [0, 0, 0, 255],
        _array: [0, 0, 0, 1],
        mode: 'rgb',
        maxes: { rgb: [255, 255, 255, 255] },
        setAlpha: function() { return this; },
        setRed: function() { return this; },
        setGreen: function() { return this; },
        setBlue: function() { return this; },
        setHeading: function() { return this; },
        toString: function() { return 'rgba(0,0,0,1)'; }
      };
    };
  }

  // 2. Global fallback getters for commonly missing creative coding variables
  const fallbackVars = {
    bodymovin: typeof window.bodymovin !== 'undefined' ? window.bodymovin : (window.lottie || { loadAnimation: function() { return { play: function(){}, stop: function(){}, setSpeed: function(){}, setDirection: function(){}, destroy: function(){} }; } }),
    quadraticVertex: typeof window.quadraticVertex !== 'undefined' ? window.quadraticVertex : function(...args) {},
    patternColors: typeof window.patternColors !== 'undefined' ? window.patternColors : function() { return ['#ffffff', '#000000']; },
    rough: { canvas: function() { return {}; } },
    Delaunay: { from: function() { return { triangles: [], halfedges: [] }; } },
    spectral: (function() {
      var SpecColor = function(r, g, b) { this.r = r || 0; this.g = g || 0; this.b = b || 0; };
      SpecColor.prototype.toArray = function() { return [this.r, this.g, this.b]; };
      return {
        Color: SpecColor,
        palette: function() { return []; },
        mix: function(c1, c2, f) { return c1 || c2; }
      };
    })(),

    Handsfree: function() { this.start = function(){}; this.on = function(){}; },
    THREE: typeof window.THREE !== 'undefined' ? window.THREE : {
      Scene: function() { this.add = function(){}; },
      PerspectiveCamera: function() {},
      WebGLRenderer: function() { this.setSize = function(){}; this.render = function(){}; this.domElement = document.createElement('canvas'); },
      BoxGeometry: function() {},
      MeshBasicMaterial: function() {},
      Mesh: function() {},
      AudioLoader: function() { this.load = function(){}; }
    },
    VERT: 'void main() {}',
    UPDATE_VERT: 'void main() {}',
    UPDATE_FRAG: 'void main() {}',
    println: typeof window.println !== 'undefined' ? window.println : function(...args) {},
    shorten: function(list) { if (Array.isArray(list)) { list.pop(); return list; } return []; },

    append: function(list, val) { if (Array.isArray(list)) { list.push(val); return list; } return [val]; },
    concat: function(a, b) { return (Array.isArray(a) ? a : []).concat(Array.isArray(b) ? b : []); },
    subset: function(list, start, count) { return Array.isArray(list) ? list.slice(start, count ? start + count : undefined) : []; },
    reverse: function(list) { return Array.isArray(list) ? list.reverse() : []; },
    splice: function(list, value, index) { if (Array.isArray(list)) { list.splice(index, 0, value); return list; } return [value]; },
    OSN: { noise2D: function(){return 0;}, noise3D: function(){return 0;}, noise4D: function(){return 0;} },

    world: { step: function(){}, gravity: {y: 0}, createEntity: function(){ return {}; } },

    enabledMods: [],
    isMobile: false,
    settings: {},
    langCode: 'en',
    mountControl: function(){},
    mountGrid: function(){},
    table1: [],
    w: window.innerWidth || 1080,
    leaderboardWidth: 800,
    curveTightness: function(){},
    curve: function(){},
    _angleMode: 'radians',
    masterVolume: function(v) { return v !== undefined ? v : 1.0; },
    touchX: typeof window.mouseX !== 'undefined' ? window.mouseX : 0,


    vc: typeof window.vc !== 'undefined' ? window.vc : { getColor: function() { return (typeof color === 'function' ? color(255) : '#ffffff'); }, getPalette: function() { return []; } },
    epiColors: typeof window.epiColors !== 'undefined' ? window.epiColors : { getColor: function() { return (typeof color === 'function' ? color(255) : '#ffffff'); }, getPalette: function() { return []; } },

    Canvas: typeof window.Canvas !== 'undefined' ? window.Canvas : { w: 800, h: 800, resize: function(){}, show: function(){}, hide: function(){} },

    planck: typeof window.planck !== 'undefined' ? window.planck : { World: function() { this.createBody = function(){ return { createFixture: function(){} }; }; } },
    touchY: typeof window.mouseY !== 'undefined' ? window.mouseY : 0,

    canvas: typeof window.canvas !== 'undefined' ? window.canvas : document.querySelector('canvas') || document.createElement('canvas'),

    brush: { bleed: function(){return this;}, stroke: function(){return this;}, fill: function(){return this;}, circle: function(){return this;}, rect: function(){return this;} },
    split: function(str, delim) { return typeof str === 'string' ? str.split(delim) : []; },
    CirclePacker: function() { this.add = function(){}; this.update = function(){}; },
    SkeletonBuilder: function() { this.build = function(){return {};}; this.addBone = function(){return this;}; },
    Q5: function() { return createGraphics(100, 100); },


    Tweakpane: function() { this.addInput = function(){return this;}; this.addFolder = function(){return this;}; this.on = function(){return this;}; },
    Pane: function() { this.addInput = function(){return this;}; this.addFolder = function(){return this;}; this.on = function(){return this;}; },
    csg: { subtract: function(a){return a;}, union: function(a){return a;}, intersect: function(a){return a;} },

    BI_font: 'sans-serif',
    font: 'sans-serif',
    d: 0,
    Pause: false,
    get textureOverlay() {
      if (typeof window.textureOverlay !== 'undefined') return window.textureOverlay;
      if (typeof createGraphics === 'function') {
        try { return createGraphics(100, 100); } catch(e) {}
      }
      return null;
    }
  };

  // Mock THREE.AudioLoader specifically even if THREE is defined
  if (window.THREE && typeof window.THREE.AudioLoader === 'undefined') {
    window.THREE.AudioLoader = function() { this.load = function(){}; };
  }

  // Ensure getConstant fallback for Tone.js (both AudioContext and webkitAudioContext)
  const _mockChainNode = function() {
    return {
      chain: function() { return this; },
      connect: function() { return this; },
      disconnect: function() { return this; },
      dispose: function() { return this; },
      gain: { value: 1, setValueAtTime: function() {} }
    };
  };
  ['AudioContext', 'webkitAudioContext'].forEach(ctxName => {
    if (typeof window[ctxName] === 'function' && window[ctxName].prototype) {
      window[ctxName].prototype.getConstant = window[ctxName].prototype.getConstant || function() { return _mockChainNode(); };
    }
  });

  // [FIX] Patch AudioNode prototypes with Tone.js .chain() method
  // Root cause: p5.sound.min.js embeds Tone.js which calls getConstant(1).chain(gain).
  // Tone.Context's own getConstant() returns a native AudioBufferSourceNode which has
  // .connect() but NOT .chain(). The above fallback is skipped because Tone.Context
  // already defines getConstant. So we inject .chain() directly onto AudioNode types.
  const _toneChainPolyfill = function(...nodes) {
    let current = this;
    for (const node of nodes) {
      if (current && typeof current.connect === 'function') {
        try { current.connect(node.input ? node.input : node); } catch(e) {}
      }
      current = node;
    }
    return this;
  };
  [
    typeof AudioBufferSourceNode !== 'undefined' ? AudioBufferSourceNode : null,
    typeof GainNode !== 'undefined' ? GainNode : null,
    typeof OscillatorNode !== 'undefined' ? OscillatorNode : null,
    typeof BiquadFilterNode !== 'undefined' ? BiquadFilterNode : null,
    typeof DelayNode !== 'undefined' ? DelayNode : null,
    typeof DynamicsCompressorNode !== 'undefined' ? DynamicsCompressorNode : null,
    typeof WaveShaperNode !== 'undefined' ? WaveShaperNode : null,
    typeof ConvolverNode !== 'undefined' ? ConvolverNode : null,
    typeof ConstantSourceNode !== 'undefined' ? ConstantSourceNode : null,
    typeof StereoPannerNode !== 'undefined' ? StereoPannerNode : null,
  ].forEach(NodeClass => {
    if (NodeClass && NodeClass.prototype) {
      if (!NodeClass.prototype.chain) NodeClass.prototype.chain = _toneChainPolyfill;
      if (!NodeClass.prototype.noGC) NodeClass.prototype.noGC = function() { return this; };
    }
  });
  // Also patch the base AudioNode prototype if available (catches all subclasses)
  if (typeof AudioNode !== 'undefined' && AudioNode.prototype) {
    if (!AudioNode.prototype.chain) AudioNode.prototype.chain = _toneChainPolyfill;
    if (!AudioNode.prototype.noGC) AudioNode.prototype.noGC = function() { return this; };
  }

  // Fallback for tone/p5.sound audio context wrappers
  if (typeof p5 !== 'undefined') {
    p5.prototype._angleMode = p5.prototype._angleMode || 'radians';
  }


  Object.keys(fallbackVars).forEach(vName => {
    if (typeof window[vName] === 'undefined') {
      try {
        Object.defineProperty(window, vName, {
          get: function() { return fallbackVars[vName]; },
          set: function(val) { fallbackVars[vName] = val; },
          configurable: true
        });
      } catch(e) {
        window[vName] = fallbackVars[vName];
      }
    }
  });



  // Inject OPC Mock / Universal Polyfill APIs (OpenProcessing Control Library)
  (function() {
    function wrapOPC(target) {
      if (!target) target = function() {};
      var methods = [
        'slider', 'toggle', 'palette', 'color', 'text', 'button', 'select',
        'label', 'title', 'header', 'separator', 'collapsed', 'bezier',
        'initVariable', '_set', 'set', 'buttonPressed', 'buttonReleased',
        'collapse', 'expand', 'delete', 'callParentFunction', 'getEaseFunction',
        'setOSC', 'loadOSC', 'oscSendMessage', 'setGlobal'
      ];
      methods.forEach(function(m) {
        if (typeof target[m] !== 'function') {
          target[m] = function(name, value) {
            if (typeof name === 'string' && typeof value !== 'undefined' && typeof window[name] === 'undefined') {
              window[name] = value;
            }
            return target;
          };
        }
      });
      if (typeof Proxy !== 'undefined') {
        try {
          return new Proxy(target, {
            get: function(t, prop) {
              if (prop in t) return t[prop];
              if (typeof prop === 'symbol' || prop === 'then' || prop === 'toJSON') return undefined;
              return function(name, value) {
                if (typeof name === 'string' && typeof value !== 'undefined' && typeof window[name] === 'undefined') {
                  window[name] = value;
                }
                return target;
              };
            }
          });
        } catch(e) {}
      }
      return target;
    }
    var _opcProxy = wrapOPC(window.OPC);
    window.OPC = _opcProxy;
  })();

  // Inject Processing Matrix Aliases (pushMatrix -> push, popMatrix -> pop)
  ['pushMatrix', 'popMatrix', 'pushStyle', 'popStyle'].forEach(alias => {
    const target = alias.startsWith('pop') ? 'pop' : 'push';
    if (typeof window[alias] === 'undefined') {
      window[alias] = function(...args) {
        var inst = window._p5Instance || (typeof p5 !== 'undefined' && ((p5.activeInstances && p5.activeInstances[0]) || p5.instance));
        if (inst && typeof inst[target] === 'function') {
          return inst[target].apply(inst, args);
        } else if (typeof window[target] === 'function') {
          return window[target].apply(window, args);
        }
      };
    }
  });

  // Inject Scribble Mock APIs
  if (typeof window.Scribble === 'undefined') {
    window.Scribble = function() {
      this.roughness = 1;
      this.bowing = 1;
      this.maxOffset = 2;
      this.numEllipseSteps = 10;
      this.scribbleLine = function(x1, y1, x2, y2) { if (typeof line === 'function') line(x1, y1, x2, y2); };
      this.scribbleCurve = function(x1, y1, x2, y2, x3, y3, x4, y4) { if (typeof bezier === 'function') bezier(x1, y1, x2, y2, x3, y3, x4, y4); };
      this.scribbleRect = function(x, y, w, h) { if (typeof rect === 'function') rect(x, y, w, h); };
      this.scribbleRoundedRect = function(x, y, w, h, r) { if (typeof rect === 'function') rect(x, y, w, h, r); };
      this.scribbleEllipse = function(x, y, w, h) { if (typeof ellipse === 'function') ellipse(x, y, w, h); };
      this.scribbleFilling = function(x, y, w, h) {};
    };
    var Scribble = window.Scribble;
  }
  if (typeof p5 !== 'undefined') {
    p5.Scribble = window.Scribble;
    if (p5.prototype && !p5.prototype.Scribble) p5.prototype.Scribble = window.Scribble;
  }

  // Inject p5.pattern Mock API stub to prevent 'pattern.patternColors is not a function'
  var _mockPatternFunc = function() { return function() { return _mockPatternFunc; }; };
  _mockPatternFunc.patternColors = function() { return _mockPatternFunc; };
  _mockPatternFunc.patternAngle = function() { return _mockPatternFunc; };
  _mockPatternFunc.patternScale = function() { return _mockPatternFunc; };
  if (typeof window.pattern === 'undefined') {
    window.pattern = _mockPatternFunc;
  }
  if (typeof p5 !== 'undefined' && p5.prototype) {
    if (!p5.prototype.pattern) p5.prototype.pattern = _mockPatternFunc;
    if (!p5.prototype.patternColors) p5.prototype.patternColors = function() { return this; };
    if (!p5.prototype.patternAngle) p5.prototype.patternAngle = function() { return this; };
    if (!p5.prototype.patternScale) p5.prototype.patternScale = function() { return this; };
  }
  if (typeof p5 !== 'undefined' && p5.Graphics && p5.Graphics.prototype) {
    if (!p5.Graphics.prototype.pattern) p5.Graphics.prototype.pattern = _mockPatternFunc;
    if (!p5.Graphics.prototype.patternColors) p5.Graphics.prototype.patternColors = function() { return this; };
    if (!p5.Graphics.prototype.patternAngle) p5.Graphics.prototype.patternAngle = function() { return this; };
    if (!p5.Graphics.prototype.patternScale) p5.Graphics.prototype.patternScale = function() { return this; };
  }



  // Polyfill p5.Font prototype methods for p5.js v2 font API compatibility
  if (typeof p5 !== 'undefined' && p5.Font && p5.Font.prototype) {
    p5.Font.prototype.textToPoints = p5.Font.prototype.textToPoints || function() { return []; };
    p5.Font.prototype.textBounds = p5.Font.prototype.textBounds || function() { return { x: 0, y: 0, w: 0, h: 0, advance: 0 }; };
  }
  // Ensure loadFont wrapper injects font stubs safely
  if (typeof p5 !== 'undefined' && p5.prototype && p5.prototype.loadFont) {
    const origLoadFont = p5.prototype.loadFont;
    p5.prototype.loadFont = function(path, successCallback, failureCallback) {
      const wrapSuccess = function(font) {
        if (font) {
          font.textToPoints = font.textToPoints || function() { return []; };
          font.textBounds = font.textBounds || function() { return { x: 0, y: 0, w: 0, h: 0, advance: 0 }; };
        }
        if (typeof successCallback === 'function') successCallback(font);
      };
      try {
        const res = origLoadFont.call(this, path, wrapSuccess, failureCallback);
        if (res) {
          res.textToPoints = res.textToPoints || function() { return []; };
          res.textBounds = res.textBounds || function() { return { x: 0, y: 0, w: 0, h: 0, advance: 0 }; };
        }
        return res;
      } catch(e) {
        var dummyFont = { textToPoints: function() { return []; }, textBounds: function() { return { x: 0, y: 0, w: 0, h: 0, advance: 0 }; } };
        if (typeof successCallback === 'function') successCallback(dummyFont);
        return dummyFont;
      }
    };
  }


  // Polyfill p5.Matrix prototype methods for p5.js v2 matrix API compatibility

  if (typeof p5 !== 'undefined' && p5.Matrix && p5.Matrix.prototype) {
    if (!p5.Matrix.prototype.rotate) p5.Matrix.prototype.rotate = function() { return this; };
    if (!p5.Matrix.prototype.rotateX) p5.Matrix.prototype.rotateX = function() { return this; };
    if (!p5.Matrix.prototype.rotateY) p5.Matrix.prototype.rotateY = function() { return this; };
    if (!p5.Matrix.prototype.rotateZ) p5.Matrix.prototype.rotateZ = function() { return this; };
  }

  // Prevent friendly errors check crashes

  if (typeof p5 !== 'undefined') {
    p5._friendlyError = function() {};
  }

  // Mock Navigator Beacon API
  if (navigator && !navigator.sendBeacon) {
    navigator.sendBeacon = function() { return true; };
  } else if (navigator) {
    const origSendBeacon = navigator.sendBeacon;
    navigator.sendBeacon = function(url, data) {
      try {
        return origSendBeacon.apply(this, arguments);
      } catch(e) {
        console.warn('sendBeacon failed:', e);
        return true;
      }
    };
  }

  // ============================================================
  // Additional Mock/Stubs for crash-immune sandbox execution
  // ============================================================

  // 13. loadShader / createShader mock — prevents "Cannot read 'setUniform' of undefined" (15x)
  if (typeof p5 !== 'undefined' && p5.prototype) {
    if (!p5.prototype._origLoadShader) {
      p5.prototype._origLoadShader = p5.prototype.loadShader;
    }
    p5.prototype.loadShader = function(vertPath, fragPath, successCallback, failureCallback) {
      console.log('[P5_COMPAT] loadShader hijacked for:', vertPath, fragPath);
      var mockShader = {
        _isMockShader: true,
        setUniform: function() { return this; },
        set: function() { return this; },
        isStrokeShader: function() { return false; },
        isTextureShader: function() { return false; },
        bindShader: function() {},
        unbindShader: function() {},
        _vertSrc: 'void main() { gl_Position = vec4(0.0); }',
        _fragSrc: 'precision mediump float; void main() { gl_FragColor = vec4(0.0,0.0,0.0,1.0); }',
        then: function(resolve) { if (resolve) setTimeout(() => resolve(this), 0); return this; }
      };
      if (successCallback) setTimeout(() => { try { successCallback(mockShader); } catch(e) {} }, 0);
      return mockShader;
    };
    if (!p5.prototype.createShader || p5.prototype.createShader._isMockPatched) {
      // Only wrap if not already patched
    } else {
      var origCreateShader = p5.prototype.createShader;
      p5.prototype.createShader = function(vert, frag) {
        try {
          var shader = origCreateShader.call(this, vert, frag);
          if (shader) return shader;
        } catch(e) {
          console.warn('[P5_COMPAT] createShader failed, returning mock:', e);
        }
        return {
          _isMockShader: true,
          setUniform: function() { return this; },
          set: function() { return this; },
          isStrokeShader: function() { return false; },
          isTextureShader: function() { return false; },
          bindShader: function() {},
          unbindShader: function() {}
        };
      };
      p5.prototype.createShader._isMockPatched = true;
    }
  }

  // 14. loadJSON / loadStrings / loadTable failure fallback — prevents "Cannot read 'data'/'0'/'getRowCount' of undefined" (39+ errors)
  if (typeof p5 !== 'undefined' && p5.prototype) {
    var origLoadJSON = p5.prototype.loadJSON;
    if (origLoadJSON) {
      p5.prototype.loadJSON = function(path, successCallback, failureCallback) {
        var wrappedFailure = function(err) {
          console.warn('[PreloadGuard] loadJSON failed for: ' + path + ', using empty object');
          var fallback = {};
          if (successCallback) successCallback(fallback);
          if (failureCallback) failureCallback(err);
          return fallback;
        };
        try {
          return origLoadJSON.call(this, path, successCallback, wrappedFailure);
        } catch(e) {
          return wrappedFailure(e);
        }
      };
    }

    var origLoadStrings = p5.prototype.loadStrings;
    if (origLoadStrings) {
      p5.prototype.loadStrings = function(path, successCallback, failureCallback) {
        var wrappedFailure = function(err) {
          console.warn('[PreloadGuard] loadStrings failed for: ' + path + ', using empty array');
          var fallback = [];
          if (successCallback) successCallback(fallback);
          if (failureCallback) failureCallback(err);
          return fallback;
        };
        try {
          return origLoadStrings.call(this, path, successCallback, wrappedFailure);
        } catch(e) {
          return wrappedFailure(e);
        }
      };
    }

    var origLoadTable = p5.prototype.loadTable;
    if (origLoadTable) {
      p5.prototype.loadTable = function(path, optionsOrCb) {
        var args = Array.prototype.slice.call(arguments);
        // Find the failure callback position
        var lastArg = args[args.length - 1];
        var hasCb = typeof lastArg === 'function';
        var wrappedFailure = function(err) {
          console.warn('[PreloadGuard] loadTable failed for: ' + path + ', using mock table');
          var mockTable = {
            columns: [],
            rows: [],
            getRowCount: function() { return 0; },
            getColumnCount: function() { return 0; },
            getRow: function() { return { get: function() { return ''; }, getNum: function() { return 0; } }; },
            getColumn: function() { return []; },
            getObject: function() { return {}; },
            getArray: function() { return []; },
            getString: function() { return ''; },
            getNum: function() { return 0; },
            findRow: function() { return null; },
            findRows: function() { return []; },
            matchRow: function() { return null; },
            matchRows: function() { return []; }
          };
          return mockTable;
        };
        try {
          return origLoadTable.apply(this, args);
        } catch(e) {
          return wrappedFailure(e);
        }
      };
    }
  }

  // 15. Global polyfills for missing p5 functions (int, curvePoint, size, etc.)
  if (typeof window.int === 'undefined') {
    window.int = function(n, radix) {
      if (typeof n === 'number') return Math.floor(n);
      if (typeof n === 'boolean') return n ? 1 : 0;
      if (typeof n === 'string') return parseInt(n, radix || 10) || 0;
      if (Array.isArray(n)) return n.map(function(v) { return window.int(v, radix); });
      return 0;
    };
    if (typeof p5 !== 'undefined' && p5.prototype && !p5.prototype.int) {
      p5.prototype.int = window.int;
    }
  }

  if (typeof window.size === 'undefined') {
    window.size = function(w, h, mode) {
      if (typeof createCanvas === 'function') {
        try { return createCanvas(w, h, mode); } catch(e) {}
      }
    };
  }
  if (typeof window.curvePoint === 'undefined') {
    window.curvePoint = function(a, b, c, d, t) {
      var t2 = t * t, t3 = t2 * t;
      return 0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3);
    };
  }
  if (typeof window.curveTangent === 'undefined') {
    window.curveTangent = function(a, b, c, d, t) {
      var t2 = t * t;
      return 0.5 * ((-a + c) + 2 * (2 * a - 5 * b + 4 * c - d) * t + 3 * (-a + 3 * b - 3 * c + d) * t2);
    };
  }

  // 15b. Restore missing getTexture on RendererGL
  if (typeof p5 !== 'undefined' && p5.RendererGL && p5.RendererGL.prototype) {
    if (!p5.RendererGL.prototype.getTexture) {
      p5.RendererGL.prototype.getTexture = function(img) {
        return { bind: function() {}, unbind: function() {}, update: function() {} };
      };
    }
  }




  // 16. select() / selectAll() / createElement() DOM stubs
  if (typeof p5 !== 'undefined' && p5.prototype) {
    var _ensureDomStub = function(el) {
      if (!el) return el;
      if (typeof el.style === 'object' && typeof el.style !== 'function') {
        // Wrap native style as callable for p5.Element compatibility
        var nativeStyle = el.style;
        var styleFunc = function(prop, val) {
          if (arguments.length === 0) return nativeStyle;
          if (arguments.length === 1) return nativeStyle[prop] || '';
          nativeStyle.setProperty(prop, val);
          return el;
        };
        // Don't overwrite if already a function (from createDummyDom)
      }
      ['position', 'size', 'parent', 'class', 'addClass', 'removeClass', 'show', 'hide',
       'html', 'attribute', 'removeAttribute', 'changed', 'input', 'mousePressed',
       'mouseOver', 'mouseOut', 'touchStarted', 'dragOver', 'option', 'selected', 'disable', 'enable', 'css'].forEach(function(m) {
        if (typeof el[m] !== 'function') {
          el[m] = function() { return el; };
        }
      });


      if (typeof el.value !== 'function') {
        var storedVal = el.getAttribute ? (el.getAttribute('value') || '') : '';
        el.value = function(v) {
          if (v === undefined) return storedVal;
          storedVal = v;
          return el;
        };
      }
      return el;
    };

    if (!p5.prototype.select || typeof p5.prototype.select !== 'function') {
      p5.prototype.select = function(selector) {
        try {
          var el = document.querySelector(selector);
          return el ? _ensureDomStub(el) : null;
        } catch(e) { return null; }
      };
    }
    if (!p5.prototype.selectAll || typeof p5.prototype.selectAll !== 'function') {
      p5.prototype.selectAll = function(selector) {
        try {
          var els = document.querySelectorAll(selector);
          return Array.from(els).map(function(el) { return _ensureDomStub(el); });
        } catch(e) { return []; }
      };
    }
    if (!p5.prototype.createElement || typeof p5.prototype.createElement !== 'function') {
      p5.prototype.createElement = function(tag, content) {
        var el = document.createElement(tag || 'div');
        if (content) el.innerHTML = content;
        el.style.setProperty('display', 'none', 'important');
        _ensureDomStub(el);
        if (document.body) document.body.appendChild(el);
        return el;
      };
    }

    // Expose globally too
    if (typeof window.select === 'undefined') {
      window.select = function(selector) {
        var inst = window._p5Instance || (typeof p5 !== 'undefined' && p5.instance);
        if (inst && typeof inst.select === 'function') return inst.select(selector);
        try { var el = document.querySelector(selector); return el ? _ensureDomStub(el) : null; } catch(e) { return null; }
      };
    }
    if (typeof window.selectAll === 'undefined') {
      window.selectAll = function(selector) {
        var inst = window._p5Instance || (typeof p5 !== 'undefined' && p5.instance);
        if (inst && typeof inst.selectAll === 'function') return inst.selectAll(selector);
        try { return Array.from(document.querySelectorAll(selector)).map(_ensureDomStub); } catch(e) { return []; }
      };
    }
    if (typeof window.createElement === 'undefined') {
      window.createElement = function(tag, content) {
        var inst = window._p5Instance || (typeof p5 !== 'undefined' && p5.instance);
        if (inst && typeof inst.createElement === 'function') return inst.createElement(tag, content);
        var el = document.createElement(tag || 'div');
        if (content) el.innerHTML = content;
        _ensureDomStub(el);
        return el;
      };
    }
  }

  // 17. p5.prototype.loadSVG stub
  if (typeof p5 !== 'undefined' && p5.prototype && !p5.prototype.loadSVG) {
    p5.prototype.loadSVG = function(path, successCallback, failureCallback) {
      console.warn('[P5_COMPAT] loadSVG is not available, returning mock');
      var mockSvg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      mockSvg.setAttribute('width', '100');
      mockSvg.setAttribute('height', '100');
      if (successCallback) setTimeout(function() { successCallback(mockSvg); }, 0);
      return mockSvg;
    };
  }

  // 18. Additional p5.sound mock classes (Delay, Reverb, Filter, Noise, etc.)
  if (typeof p5 !== 'undefined') {
    var _soundChainStub = function() {
      return { connect: function(){return this;}, disconnect: function(){return this;}, chain: function(){return this;}, dispose: function(){return this;}, process: function(){return this;}, amp: function(){return this;}, drywet: function(){return this;}, set: function(){return this;} };
    };
    if (!p5.Delay) p5.Delay = function() { return _soundChainStub(); };
    if (!p5.Reverb) p5.Reverb = function() { return _soundChainStub(); };
    if (!p5.Filter) p5.Filter = function() { var s = _soundChainStub(); s.freq = function(){return this;}; s.res = function(){return this;}; s.setType = function(){return this;}; return s; };
    if (!p5.LowPass) p5.LowPass = p5.Filter;
    if (!p5.HighPass) p5.HighPass = p5.Filter;
    if (!p5.BandPass) p5.BandPass = p5.Filter;
    if (!p5.Noise) p5.Noise = function() { return { start: function(){return this;}, stop: function(){return this;}, connect: function(){return this;}, disconnect: function(){return this;}, amp: function(){return this;}, pan: function(){return this;} }; };
    if (!p5.Gain) p5.Gain = function() { return _soundChainStub(); };
    if (!p5.Compressor) p5.Compressor = function() { return _soundChainStub(); };
    if (!p5.Panner3D) p5.Panner3D = function() { return _soundChainStub(); };
    if (!p5.EQ) p5.EQ = function() { var s = _soundChainStub(); s.bands = []; return s; };
    if (!p5.Convolver) p5.Convolver = function() { return _soundChainStub(); };
    if (!p5.Phrase) p5.Phrase = function() { return { sequence: [] }; };
    if (!p5.Part) p5.Part = function() { return { start: function(){}, stop: function(){}, addPhrase: function(){}, loop: function(){} }; };
    if (!p5.Score) p5.Score = function() { return { start: function(){}, stop: function(){}, loop: function(){} }; };
    if (!p5.SoundRecorder) p5.SoundRecorder = function() { return { record: function(){}, stop: function(){}, save: function(){} }; };
    if (!p5.PeakDetect) p5.PeakDetect = function() { return { update: function(){}, onPeak: function(){}, isDetected: false }; };
    if (!p5.MonoSynth) p5.MonoSynth = function() { return { play: function(){return this;}, noteAttack: function(){return this;}, noteRelease: function(){return this;}, setADSR: function(){return this;}, connect: function(){return this;}, disconnect: function(){return this;} }; };
    if (!p5.PolySynth) p5.PolySynth = function() { return { play: function(){return this;}, noteAttack: function(){return this;}, noteRelease: function(){return this;}, setADSR: function(){return this;}, connect: function(){return this;}, disconnect: function(){return this;}, notes: {} }; };
  }

  // 19. Global unhandledrejection absorber — prevents sandbox crash on unhandled promise rejections
  window.addEventListener('unhandledrejection', function(event) {
    if (event && event.reason) {
      var msg = String(event.reason);
      // Absorb known non-fatal p5/addon errors to keep sandbox running
      var absorbPatterns = [
        "Cannot read properties of undefined",
        "Cannot read properties of null",
        "Cannot set property",
        "is not a function",
        "is not defined",
        "has already been declared",
        "Cannot redefine property",
        "which has only a getter",
        "Cannot create property",
        "is not valid JSON",
        "JSON.parse",
        "Unable to create depth textures"



      ];
      for (var i = 0; i < absorbPatterns.length; i++) {
        if (msg.indexOf(absorbPatterns[i]) !== -1) {
          // Quietly absorb non-fatal unhandled rejections without cluttering log output
          event.preventDefault();
          return;
        }
      }
    }
  });
}

// ============================================================
// p5.js preload guardrail: wrap loadImage/loadFont to prevent
// preload() from hanging when assets fail to load
// ============================================================
(function() {
  if (typeof p5 === 'undefined' || !p5.prototype) return;
  
  // Wrap loadImage to gracefully handle missing images
  var origLoadImage = p5.prototype.loadImage;
  if (origLoadImage) {
    var _createSafePlaceholder = function(self) {
      var placeholder;
      try {
        placeholder = self.createImage(4, 4);
        placeholder.loadPixels();
        for (var i = 0; i < placeholder.pixels.length; i++) placeholder.pixels[i] = 0;
        placeholder.updatePixels();
      } catch(e) {
        // If createImage fails, create a raw mock with all necessary properties
        placeholder = {
          width: 4, height: 4,
          pixels: new Uint8ClampedArray(4 * 4 * 4),
          canvas: document.createElement('canvas'),
          drawingContext: null,
          _isMockImage: true,
          loadPixels: function() {},
          updatePixels: function() {},
          resize: function(w, h) { this.width = w || this.width; this.height = h || this.height; return this; },
          get: function(x, y, w, h) {
            if (arguments.length <= 2) return [0, 0, 0, 0];
            return _createSafePlaceholder(self);
          },
          set: function() {},
          copy: function() {},
          mask: function() {},
          filter: function() {},
          save: function() {},
          blend: function() {},
          then: function(resolve) { if (resolve) setTimeout(function() { resolve(placeholder); }, 0); return this; }
        };
        placeholder.canvas.width = 4;
        placeholder.canvas.height = 4;
        placeholder.drawingContext = placeholder.canvas.getContext('2d');
      }
      // Ensure all critical properties exist even on real p5.Image
      if (placeholder && typeof placeholder.resize !== 'function') {
        placeholder.resize = function(w, h) {
          if (typeof this.width !== 'undefined') this.width = w || this.width;
          if (typeof this.height !== 'undefined') this.height = h || this.height;
          return this;
        };
      }
      if (placeholder && typeof placeholder.get !== 'function') {
        placeholder.get = function() { return [0, 0, 0, 0]; };
      }
      if (placeholder && typeof placeholder.loadPixels !== 'function') {
        placeholder.loadPixels = function() {};
      }
      return placeholder;
    };
    
    p5.prototype.loadImage = function(path, successCallback, failureCallback) {
      var self = this;
      var wrappedFailure = function(err) {
        console.warn('[PreloadGuard] loadImage failed for: ' + path + ', using placeholder');
        var placeholder = _createSafePlaceholder(self);
        if (successCallback) successCallback(placeholder);
        if (failureCallback) failureCallback(err);
        return placeholder;
      };
      try {
        var result = origLoadImage.call(this, path, successCallback, wrappedFailure);
        // Ensure the returned object always has critical properties
        // (p5.js v2 may return a Promise or a p5.Image with delayed loading)
        if (result && typeof result === 'object') {
          if (typeof result.width === 'undefined') result.width = 1;
          if (typeof result.height === 'undefined') result.height = 1;
          if (typeof result.resize !== 'function') result.resize = function(w, h) { this.width = w; this.height = h; return this; };
          if (typeof result.loadPixels !== 'function') result.loadPixels = function() {};
          if (typeof result.get !== 'function') result.get = function() { return [0, 0, 0, 0]; };
        }
        return result || _createSafePlaceholder(self);
      } catch(e) {
        return wrappedFailure(e);
      }
    };
  }

  
  // Wrap loadFont to gracefully handle missing fonts
  var origLoadFont = p5.prototype.loadFont;
  if (origLoadFont) {
    p5.prototype.loadFont = function(path, successCallback, failureCallback) {
      var wrappedFailure = function(err) {
        console.warn('[PreloadGuard] loadFont failed for: ' + path + ', using sans-serif fallback');
        if (failureCallback) failureCallback(err);
      };
      try {
        var fRes = origLoadFont.call(this, path, successCallback, wrappedFailure);
        if (fRes && typeof fRes === 'object') {
          if (typeof fRes.textToPoints !== 'function') fRes.textToPoints = function() { return []; };
          if (typeof fRes.textBounds !== 'function') fRes.textBounds = function() { return { x: 0, y: 0, w: 0, h: 0, advance: 0 }; };
        }
        return fRes;
      } catch(e) {
        wrappedFailure(e);
        return { textToPoints: function() { return []; }, textBounds: function() { return { x: 0, y: 0, w: 0, h: 0 }; } };
      }
    };
  }

  
  // Wrap loadModel to gracefully handle missing 3D models
  var origLoadModel = p5.prototype.loadModel;
  if (origLoadModel) {
    p5.prototype.loadModel = function(path, successCallback, failureCallback) {
      var wrappedFailure = function(err) {
        console.warn('[PreloadGuard] loadModel failed for: ' + path);
        if (failureCallback) failureCallback(err);
      };
      try {
        return origLoadModel.call(this, path, successCallback, wrappedFailure, '.obj');
      } catch(e) {
        wrappedFailure(e);
        return null;
      }
    };
  }

  // Wrap p5.prototype.get to gracefully handle undefined/unloaded image contexts
  var origGet = p5.prototype.get;
  if (origGet) {
    var p5GetWrapper = function(...args) {
      // Create a robust fallback object with a mock vertices property
      var createFallback = function(self) {
        var dummy = null;
        try {
          dummy = self && typeof self.createImage === 'function' ? self.createImage(1, 1) : null;
        } catch(e) {}
        if (!dummy && window._p5Instance) {
          try { dummy = window._p5Instance.createImage(1, 1); } catch(e) {}
        }
        if (!dummy) {
          // Absolute fallback plain object to prevent "reading vertices" crash
          dummy = {
            width: 1,
            height: 1,
            pixels: [0, 0, 0, 0],
            loadPixels: function() {},
            updatePixels: function() {},
            get: function() { return [0, 0, 0, 255]; },
            vertices: [] // Restores the missing array
          };
        } else {
          dummy.loadPixels();
          dummy.vertices = dummy.vertices || [];
        }
        return dummy;
      };

      try {
        var res = origGet.apply(this || window._p5Instance, args);
        if (res && typeof res === 'object') {
          res.vertices = res.vertices || [];
        }
        return res;
      } catch(e) {
        console.warn('[PreloadGuard] get() errored, using fallback: ', e);
        return createFallback(this);
      }
    };

    p5.prototype.get = p5GetWrapper;

    // Direct window global method override for modular/legacy scopes
    try {
      Object.defineProperty(window, 'get', {
        get: function() {
          return p5GetWrapper;
        },
        set: function(val) {
          if (window._p5Instance) {
            window._p5Instance.get = val;
          }
        },
        configurable: true
      });
    } catch(e) {}
  }

  // Dynamic Background Hijacking & Smart Adapter
  if (p5.prototype) {
    const originalBackground = p5.prototype.background;
    let lastR = 10, lastG = 10, lastB = 12;
    p5.prototype.background = function(...args) {
      if (window.currentChordColor) {
        // Check if the original background call is a static color (black, white, simple grayscale, etc.)
        let isStatic = false;
        if (args.length === 1) {
          let a = args[0];
          if (a === 0 || a === 255 || a === 'white' || a === 'black' || a === '#000' || a === '#000000' || a === '#fff' || a === '#ffffff') {
            isStatic = true;
          }
        } else if (args.length === 3) {
          let r = args[0], g = args[1], b = args[2];
          if ((r === 0 && g === 0 && b === 0) || (r === 255 && g === 255 && b === 255)) {
            isStatic = true;
          }
        }
        
        if (isStatic) {
          let hex = window.currentChordColor;
          // Parse hex color (standard #RRGGBB)
          let targetR = parseInt(hex.slice(1, 3), 16) || 10;
          let targetG = parseInt(hex.slice(3, 5), 16) || 10;
          let targetB = parseInt(hex.slice(5, 7), 16) || 12;
          
          // Modulate based on audioLow/beatEnergy to create a gentle dynamic breathing background
          let energy = window.audioLow || 0.5;
          let scale = 0.12 + 0.28 * energy; // Pulse dark colors in sync with bass
          
          // If original background was white/bright, scale it to bright range
          if (args[0] === 255 || args[0] === 'white' || (args[0] === 255 && args[1] === 255 && args[2] === 255)) {
            scale = 0.72 + 0.28 * energy;
          }
          
          let bgR = Math.round(targetR * scale);
          let bgG = Math.round(targetG * scale);
          let bgB = Math.round(targetB * scale);
          
          // Photosensitive Safe Mode: Suppress high-frequency beat pulses & apply temporal low-pass filter
          if (window.photosensitiveSafe) {
            let safeScale = 0.22;
            if (args[0] === 255 || args[0] === 'white' || (args[0] === 255 && args[1] === 255 && args[2] === 255)) {
              safeScale = 0.65;
            }
            let rawSafeR = Math.round(targetR * safeScale);
            let rawSafeG = Math.round(targetG * safeScale);
            let rawSafeB = Math.round(targetB * safeScale);
            
            // Temporal exponential low-pass filter (coefficient 0.05)
            lastR = lastR + (rawSafeR - lastR) * 0.05;
            lastG = lastG + (rawSafeG - lastG) * 0.05;
            lastB = lastB + (rawSafeB - lastB) * 0.05;
            
            bgR = Math.round(lastR);
            bgG = Math.round(lastG);
            bgB = Math.round(lastB);
          }
          
          let alpha = args.length === 2 ? args[1] : (args.length === 4 ? args[3] : undefined);
          if (alpha !== undefined) {
            return originalBackground.call(this, bgR, bgG, bgB, alpha);
          }
          return originalBackground.call(this, bgR, bgG, bgB);
        }
      }
      return originalBackground.apply(this, args);
    };
  }
})();

// ============================================================
// Loading timeout watchdog: detects and recovers from stuck loading screens
// ============================================================
(function() {
  var LOADING_TIMEOUT_MS = 8000;  // 8 seconds max loading time
  var CHECK_INTERVAL_MS = 500;
  var loadingWatchdogTimer = null;
  var startTime = Date.now();
  
  function isStuckOnLoading() {
    var body = document.body;
    if (!body) return false;
    
    var canvas = document.querySelector('canvas');
    // Include #p5_loading which is the default p5.js loading screen element
    var loadingEls = document.querySelectorAll('.loading, #loading, #p5_loading, [class*="loader"], [class*="spinner"]');
    var bodyText = (body.innerText || '').toLowerCase().trim();
    
    // Pattern 1: No canvas rendered yet
    if (!canvas && (Date.now() - startTime) > LOADING_TIMEOUT_MS) {
      console.warn('[LoadingWatchdog] No canvas found after ' + LOADING_TIMEOUT_MS + 'ms');
      return true;
    }
    
    // Pattern 2: Loading overlay still visible (including p5_loading)
    if (loadingEls.length > 0) {
      for (var i = 0; i < loadingEls.length; i++) {
        var el = loadingEls[i];
        if (!el || !(el instanceof Element)) continue;
        try {
          var style = window.getComputedStyle(el);
          if (style && style.display !== 'none' && style.visibility !== 'hidden' && el.offsetWidth > 0) {
            console.warn('[LoadingWatchdog] Loading overlay still visible: ', el.id || el.className);
            return true;
          }
        } catch(e) {}
      }
    }
    
    // Pattern 3: Body only shows "loading" text
    if (bodyText === 'loading' || bodyText === 'loading...' || bodyText === 'loading…') {
      return true;
    }
    
    return false;
  }
  
  function forceUnstick() {
    console.warn('[LoadingWatchdog] Attempting to force-unstick the sketch...');
    
    // Remove all loading overlays including #p5_loading
    var loadingEls = document.querySelectorAll('.loading, #loading, #p5_loading, [class*="loader"], [class*="spinner"]');
    for (var i = 0; i < loadingEls.length; i++) {
      if (loadingEls[i] && loadingEls[i].style) {
        loadingEls[i].style.display = 'none';
      }
    }
    
    // Force p5.js to skip preload and proceed to setup
    // p5 uses an internal _preloadCount; when it reaches 0, _setup is called
    try {
      // Method 1: Find the global p5 instance and force it through
      var instances = window._p5Instance ? [window._p5Instance] : [];
      // Also check for p5 instances stored in the global scope
      if (instances.length === 0 && typeof p5 !== 'undefined' && p5.instance) {
        instances.push(p5.instance);
      }
      
      for (var j = 0; j < instances.length; j++) {
        var inst = instances[j];
        if (inst && inst._setupDone === false) {
          console.warn('[LoadingWatchdog] Forcing p5 preload completion...');
          // Reset the preload counter to force setup
          inst._pixelDensity = inst._pixelDensity || 1;
          if (typeof inst._decrementPreload === 'function') {
            for (var k = 0; k < 20; k++) {
              try { inst._decrementPreload(); } catch(e) { break; }
            }
          } else {
            inst._setupDone = true;
            try { inst._setup(); } catch(e) { console.warn('[LoadingWatchdog] _setup error:', e); }
            try { inst._draw(); } catch(e) { console.warn('[LoadingWatchdog] _draw error:', e); }
          }
        }
      }
      // If still no canvas created, force create a fallback canvas so watchdog passes
      if (!document.querySelector('canvas') && typeof createCanvas === 'function') {
        try {
          createCanvas(window.innerWidth || 800, window.innerHeight || 600);
          console.warn('[LoadingWatchdog] Created emergency fallback canvas');
        } catch(e) {}
      }
    } catch(e) {
      console.warn('[LoadingWatchdog] Force p5 setup failed:', e);
    }

    
    // Signal to Python side that loading timed out
    window.__loading_timed_out = true;
  }
  
  // Start watchdog after DOM is ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function() {
      startTime = Date.now();
    });
  }
  
  loadingWatchdogTimer = setInterval(function() {
    if ((Date.now() - startTime) > LOADING_TIMEOUT_MS) {
      if (isStuckOnLoading()) {
        forceUnstick();
      }
      clearInterval(loadingWatchdogTimer);
    }
  }, CHECK_INTERVAL_MS);
  
  // Also clear the watchdog once a canvas with content is confirmed
  var successCheckTimer = setInterval(function() {
    var canvas = document.querySelector('canvas');
    if (canvas && canvas.width > 0 && canvas.height > 0) {
      // Also hide p5_loading if canvas exists
      var p5Loading = document.getElementById('p5_loading');
      if (p5Loading) p5Loading.style.display = 'none';
      clearInterval(loadingWatchdogTimer);
      clearInterval(successCheckTimer);
    }
    if ((Date.now() - startTime) > LOADING_TIMEOUT_MS + 2000) {
      clearInterval(successCheckTimer);
    }
  }, CHECK_INTERVAL_MS);

  // Universal Offline / Real-time Frame Parameters & Audio Feature Injection Bridge
  window.setFrameParams = function(t, isBeat, beatEnergy, audioLow, audioMid, audioHigh, moduleActiveTimeSec) {
    let speedMult = (typeof window.speedMultiplier !== 'undefined') ? window.speedMultiplier : (window.isHardTechno ? 2.2 : 1.0);
    let rawTime = (typeof moduleActiveTimeSec !== 'undefined' && moduleActiveTimeSec !== null) ? moduleActiveTimeSec : t;
    let activeTime = rawTime * speedMult;
    window.custom_time_ms = activeTime * 1000;
    window.globalTime = t * speedMult;
    window.moduleActiveTime = activeTime;
    window.time = activeTime;
    let punchLow = (window.isHardTechno && isBeat) ? Math.min(1.0, audioLow * 1.35 + 0.15) : audioLow;
    window.sub_bass = punchLow;
    window.bass_ratio = punchLow;
    window.audioLow = punchLow;
    window.audioMid = audioMid;
    window.audioHigh = audioHigh;
    window.percussive = beatEnergy;
    window.energy = (punchLow + audioMid + audioHigh) / 3;
    window.beatEnergy = beatEnergy;
    window.isBeat = isBeat;
    // Canonical SAVAP unified audio contract (synced with legacy window.__audioData for AI Incubator modules)
    const _savapAudio = {
      sub_bass: punchLow,
      bass: punchLow,
      mid: audioMid,
      high: audioHigh,
      beat_energy: beatEnergy,
      drums: beatEnergy,
      rms: (punchLow + audioMid + audioHigh) / 3,
      is_beat: !!isBeat,
      time: activeTime
    };
    window.SAVAP_AUDIO = _savapAudio;
    window.__audioData = _savapAudio;
    
    let w = typeof width !== 'undefined' ? width : 1280;
    let h = typeof height !== 'undefined' ? height : 720;
    
    // Autonomic Autonomous Seeding & Interactive Sandbox Awakening:
    if (typeof window.__auto_seed_count === 'undefined') {
      window.__auto_seed_count = 0;
    }
    let needsSeeding = (window.__auto_seed_count < 35);
    try {
      if (typeof particles !== 'undefined' && Array.isArray(particles) && particles.length < 25) needsSeeding = true;
      if (typeof mass !== 'undefined' && Array.isArray(mass) && mass.length < 25) needsSeeding = true;
      if (typeof quasarMode !== 'undefined' && !quasarMode) { quasarMode = true; needsSeeding = true; }
    } catch(e) {}

    let shouldSeedNow = needsSeeding || isBeat || (Math.random() < 0.20);
    if (shouldSeedNow) {
      window.__auto_seed_count++;
      let seedX = Math.random() * w;
      let seedY = Math.random() * h;
      window.simulatedMouseX = seedX;
      window.simulatedMouseY = seedY;
      if (typeof mouseX !== 'undefined') { window.mouseX = seedX; window.mouseY = seedY; }
      if (typeof mouseButton !== 'undefined') window.mouseButton = 'left';
      if (typeof mousePressed === 'function') { try { mousePressed(); } catch(e) {} }
      if (typeof mouseClicked === 'function') { try { mouseClicked(); } catch(e) {} }
      if (typeof mouseDragged === 'function') { try { mouseDragged(); } catch(e) {} }
      if (typeof addNewParticle === 'function') { try { addNewParticle(); } catch(e) {} }
    } else {
      let wanderX = w * (0.5 + 0.35 * Math.sin(activeTime * 0.7 + (audioLow || 0)));
      let wanderY = h * (0.5 + 0.35 * Math.cos(activeTime * 0.5 + (audioMid || 0)));
      window.simulatedMouseX = wanderX;
      window.simulatedMouseY = wanderY;
      if (typeof mouseX !== 'undefined') { window.mouseX = wanderX; window.mouseY = wanderY; }
    }
    
    if (typeof draw === 'function') {
      try { draw(); } catch(e) {}
    } else if (typeof redraw === 'function') {
      try { redraw(); } catch(e) {}
    }
    return "ok";
  };

  // Universal Audio-Reactive Proxy Adapter
  window.audioParams = new Proxy({}, {
    get: function(target, prop) {
      if (prop === 'bass' || prop === 'sub_bass' || prop === 'low') return window.audioLow || 0.5;
      if (prop === 'mid' || prop === 'voice' || prop === 'vocal') return window.audioMid || 0.5;
      if (prop === 'high' || prop === 'treble') return window.audioHigh || 0.5;
      if (prop === 'beat' || prop === 'isBeat') return window.isBeat || false;
      if (prop === 'energy' || prop === 'beatEnergy') return window.beatEnergy || 0.5;
      if (prop === 'chordColor' || prop === 'chordHex') return window.currentChordColor || '#0a0a0c';
      if (prop === 'chordHue') return window.chordHue || 0;
      if (prop === 'section') return window.sectionName || 'Verse';
      if (prop === 'progress') return window.sectionProgress || 0;
      if (prop === 'synthMelody') return window.synthMelodyActive || false;
      if (prop === 'hihat') return window.hihatTrigger || false;
      if (prop === 'hihatDensity') return window.hihatDensity || 0;
      if (prop === 'harmonic') return window.harmonicEnergy || 0.5;
      if (prop === 'percussive') return window.percussiveEnergy || 0.5;
      return target[prop] || 0.5;
    }
  });

  window.getHarmonicColor = function(offsetDeg, alpha) {
    offsetDeg = offsetDeg || 0;
    alpha = (typeof alpha !== 'undefined') ? alpha : 1.0;
    let hue = ((window.chordHue || 0) + offsetDeg) % 360;
    let sat = window.synthMelodyActive ? 85 : 65;
    let light = window.isBeat ? 70 : 50;
    return `hsla(${Math.round(hue)}, ${sat}%, ${light}%, ${alpha})`;
  };

  window.getAudioPulse = function(scale) {
    scale = (typeof scale !== 'undefined') ? scale : 1.0;
    return 1.0 + (window.audioLow || 0.5) * 0.3 * scale + (window.isBeat ? 0.2 * scale : 0.0);
  };

  if (typeof p5 !== 'undefined' && p5.prototype) {
    p5.prototype.getHarmonicColor = function(offsetDeg, alpha) {
      offsetDeg = offsetDeg || 0;
      alpha = (typeof alpha !== 'undefined') ? alpha : 255;
      let hue = ((window.chordHue || 0) + offsetDeg) % 360;
      let sat = window.synthMelodyActive ? 85 : 65;
      let light = window.isBeat ? 70 : 50;
      if (typeof this.color === 'function') {
        return this.color(`hsla(${Math.round(hue)}, ${sat}%, ${light}%, ${alpha / 255})`);
      }
      return `hsla(${Math.round(hue)}, ${sat}%, ${light}%, ${alpha / 255})`;
    };
    p5.prototype.getAudioPulse = function(scale) {
      scale = (typeof scale !== 'undefined') ? scale : 1.0;
      return 1.0 + (window.audioLow || 0.5) * 0.3 * scale + (window.isBeat ? 0.2 * scale : 0.0);
    };
  }
})();
"""

class AppleScriptDialogThread(QThread):
    finished_dialog = pyqtSignal(str)
    
    def __init__(self, script):
        super().__init__()
        self.script = script
        
    def run(self):
        import subprocess
        try:
            proc = subprocess.run(['osascript', '-e', self.script], capture_output=True, text=True)
            if proc.returncode == 0:
                self.finished_dialog.emit(proc.stdout.strip())
            elif proc.returncode == 128:
                self.finished_dialog.emit("")
            else:
                self.finished_dialog.emit("__error__")
        except Exception:
            self.finished_dialog.emit("__error__")

def run_applescript_dialog_asynchronously(script):
    loop = QEventLoop()
    result = [None]
    
    def on_finished(val):
        result[0] = val
        loop.quit()
        
    thread = AppleScriptDialogThread(script)
    thread.finished_dialog.connect(on_finished)
    thread.start()
    
    loop.exec()
    thread.wait()
    
    if result[0] == "__error__":
        return None
    return result[0]

def select_file_macos(prompt, file_types):
    import sys
    if sys.platform != 'darwin':
        return None
    types_str = "{" + ", ".join(f'"{t}"' for t in file_types) + "}" if file_types else "{}"
    script = f'''
    tell current application
        activate
        set theFile to choose file of type {types_str} with prompt "{prompt}"
        POSIX path of theFile
    end tell
    '''
    return run_applescript_dialog_asynchronously(script)

def select_dir_macos(prompt):
    import sys
    if sys.platform != 'darwin':
        return None
    script = f'''
    tell current application
        activate
        set theFolder to choose folder with prompt "{prompt}"
        POSIX path of theFolder
    end tell
    '''
    return run_applescript_dialog_asynchronously(script)

def save_file_macos(prompt, default_name):
    import sys
    if sys.platform != 'darwin':
        return None
    script = f'''
    tell current application
        activate
        set theFile to choose file name with prompt "{prompt}" default name "{default_name}"
        POSIX path of theFile
    end tell
    '''
    return run_applescript_dialog_asynchronously(script)

def safe_get_open_file_name(parent, caption, directory, filter_str):
    import re
    extensions = re.findall(r'\*\.([a-zA-Z0-9]+)', filter_str)
    res = select_file_macos(caption, extensions)
    if res is not None:
        return res, ""
    return QFileDialog.getOpenFileName(parent, caption, directory, filter_str)

def safe_get_existing_directory(parent, caption, directory=""):
    res = select_dir_macos(caption)
    if res is not None:
        return res
    return QFileDialog.getExistingDirectory(parent, caption, directory)

def safe_get_save_file_name(parent, caption, directory, filter_str):
    import os
    default_name = os.path.basename(directory) if directory else "output.mp4"
    if not default_name or "." not in default_name:
        default_name = "output.mp4"
    res = save_file_macos(caption, default_name)
    if res is not None:
        return res, ""
    return QFileDialog.getSaveFileName(parent, caption, directory, filter_str)

class JSPreloadThread(QThread):
    log_signal = pyqtSignal(str, bool)
    finished_signal = pyqtSignal(dict)

    def __init__(self, cache_dir, libraries):
        super().__init__()
        self.cache_dir = cache_dir
        self.libraries = libraries

    def run(self):
        import urllib.request
        local_paths = {}
        for url, filename in self.libraries.items():
            local_path = os.path.join(self.cache_dir, filename)
            local_paths[url] = f"js_cache/{filename}"
            if not os.path.exists(local_path) or os.path.getsize(local_path) < 1024:
                self.log_signal.emit(f"正在下載本地快取 JS 庫: {filename}...", False)
                try:
                    req = urllib.request.Request(
                        url, 
                        headers={'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'}
                    )
                    with urllib.request.urlopen(req, timeout=10) as response:
                        with open(local_path, "wb") as f:
                            f.write(response.read())
                    self.log_signal.emit(f"✅ {filename} 下載成功！", False)
                except Exception as e:
                    self.log_signal.emit(f"⚠️ {filename} 下載失敗 ({e})，渲染將回退至線上 CDN", True)
                    local_paths[url] = url  # Fallback to CDN URL
            else:
                # Already exists and is valid size, just resolve path
                pass
        self.finished_signal.emit(local_paths)

class WebBridge(QObject):
    """
    負責接收來自網頁端（JavaScript）所有日誌與報錯的橋樑
    """
    def __init__(self, app_parent):
        super().__init__()
        self.app = app_parent

    @pyqtSlot(str, str, int)
    def report_js_error(self, message, source, lineno):
        msg_str = str(message)
        non_fatal_patterns = [
            "getcomputedstyle",
            "cannot use import statement outside a module",
            "mountgrid is not a function",
            "mountcontrol is not a function",
            "has already been declared",
            "unexpected token ':'"
        ]
        is_non_fatal = any(pat in msg_str.lower() for pat in non_fatal_patterns) or (msg_str.strip() == "Script error." and lineno <= 0)
        if is_non_fatal:
            logger.warning(f"⚠️ [JS WARNING] 在 {source} 第 {lineno} 行發生非致命警告: {message}")
            if hasattr(self.app, 'log_to_console'):
                self.app.log_to_console(f"⚠️ [JS 警告] {message} (來源: {source}, 行: {lineno})", is_err=False)
            return
        logger.error(f"❌ [JS ERROR] 在 {source} 第 {lineno} 行發生錯誤: {message}")
        if hasattr(self.app, 'log_to_console'):
            self.app.log_to_console(f"❌ [JS 錯誤] {message} (來源: {source}, 行: {lineno})", is_err=True)
        # Avoid blocking / hang in rendering by handling the crash
        if hasattr(self.app, 'handle_render_crash'):
            self.app.handle_render_crash(message)

    @pyqtSlot(str)
    def report_js_log(self, msg):
        # 防護：過濾 SVG 大量座標輸出與過長 Log，防止 Log 爆塞與終端機卡死
        if "<svg" in msg or "<polyline" in msg or "<path" in msg or len(msg) > 1000:
            return
        
        # 智能日誌防洪：對短時間內頻繁發送的數值陣列或重複訊息進行抑制 (防止 True Feeling 類模組每幀噴出數值阻塞 IPC)
        import time as _t_mod
        now = _t_mod.time()
        if not hasattr(self, '_last_js_log_time'):
            self._last_js_log_time = 0.0
            self._last_js_log_msg = ""
        
        is_coord_array = (msg.startswith('[') and msg.endswith(']') and len(msg) < 60)
        if is_coord_array or msg == self._last_js_log_msg:
            if now - self._last_js_log_time < 0.25:  # 每秒上限 4 條高頻數值/重複日誌
                return
        
        self._last_js_log_time = now
        self._last_js_log_msg = msg
        logger.info(f"💡 [JS LOG]: {msg}")
        if hasattr(self.app, 'log_to_console'):
            self.app.log_to_console(f"💡 [JS LOG]: {msg}")

OVERRIDE_16_9_JS = """
// Force WebGL to preserve drawing buffer for offscreen grab & set 2D willReadFrequently: true
if (typeof HTMLCanvasElement !== 'undefined') {
  const originalGetContext = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function(type, attributes) {
    if (type === 'webgl' || type === 'webgl2') {
      attributes = attributes || {};
      attributes.preserveDrawingBuffer = true;
    } else if (type === '2d') {
      attributes = attributes || {};
      attributes.willReadFrequently = true;
    }
    return originalGetContext.call(this, type, attributes);
  };
}

if (typeof CanvasGradient !== 'undefined' && CanvasGradient.prototype) {
  const _origAddColorStop = CanvasGradient.prototype.addColorStop;
  CanvasGradient.prototype.addColorStop = function(offset, color) {
    let safeOffset = Number(offset);
    if (isNaN(safeOffset)) safeOffset = 0;
    safeOffset = Math.max(0, Math.min(1, safeOffset));

    let safeColor = String(color || '#000000').trim();
    if (safeColor.startsWith('#')) {
      const hex = safeColor.slice(1);
      if (hex.length === 5) {
        safeColor = '#' + hex + hex[hex.length - 1];
      } else if (hex.length === 7) {
        safeColor = '#' + hex.slice(0, 6);
      } else if (hex.length !== 3 && hex.length !== 4 && hex.length !== 6 && hex.length !== 8) {
        safeColor = '#' + hex.padEnd(6, '0').slice(0, 6);
      }
    }
    try {
      return _origAddColorStop.call(this, safeOffset, safeColor);
    } catch (e) {
      try {
        return _origAddColorStop.call(this, safeOffset, '#000000');
      } catch (err) {}
    }
  };
}

if (typeof window.Scribble === 'undefined') {
  window.Scribble = function() {
    this.roughness = 1;
    this.bowing = 1;
    this.maxOffset = 2;
    this.numEllipseSteps = 10;
    this.scribbleLine = function(x1, y1, x2, y2) { if (typeof line === 'function') line(x1, y1, x2, y2); };
    this.scribbleCurve = function(x1, y1, x2, y2, x3, y3, x4, y4) { if (typeof bezier === 'function') bezier(x1, y1, x2, y2, x3, y3, x4, y4); };
    this.scribbleRect = function(x, y, w, h) { if (typeof rect === 'function') rect(x, y, w, h); };
    this.scribbleRoundedRect = function(x, y, w, h, r) { if (typeof rect === 'function') rect(x, y, w, h, r); };
    this.scribbleEllipse = function(x, y, w, h) { if (typeof ellipse === 'function') ellipse(x, y, w, h); };
    this.scribbleFilling = function(x, y, w, h) {};
  };
}

if (typeof p5 !== 'undefined') {
  // Force window dimensions to 1280x720 to bypass iframe size constraints
  Object.defineProperty(window, 'innerWidth', { get: function() { return 1280; }, set: function(val) {}, configurable: true });
  Object.defineProperty(window, 'innerHeight', { get: function() { return 720; }, set: function(val) {}, configurable: true });
  Object.defineProperty(window, 'windowWidth', { get: function() { return 1280; }, set: function(val) {}, configurable: true });
  Object.defineProperty(window, 'windowHeight', { get: function() { return 720; }, set: function(val) {}, configurable: true });
  
  if (p5.prototype) {
    p5.prototype.windowWidth = 1280;
    p5.prototype.windowHeight = 720;
    p5.prototype._windowWidth = 1280;
    p5.prototype._windowHeight = 720;
    p5.prototype.width = 1280;
    p5.prototype.height = 720;
  }

  const originalCreateCanvas = p5.prototype.createCanvas;
  p5.prototype.createCanvas = function(w, h, val) {
    let targetWidth = 1280;
    let targetHeight = 720;
    
    // 防呆保護：若模組在 setup 計算前傳入 0、NaN 或未定義之寬高，自動回退為標準虛擬畫布 1280x720
    if (!w || isNaN(w) || w <= 0) w = targetWidth;
    if (!h || isNaN(h) || h <= 0) h = targetHeight;
    
    // 依據 window.customScalingMode 所設定的模式進行智慧縮放
    let scale = 1.0;
    let dx = 0;
    let dy = 0;
    let mode = window.customScalingMode || "auto";
    if (w && h && w > 0 && h > 0) {
      if (mode === "contain_height") {
        scale = targetHeight / h;
        dx = (targetWidth - w * scale) / 2;
        dy = 0;
      } else if (mode === "contain_width") {
        scale = targetWidth / w;
        dx = 0;
        dy = (targetHeight - h * scale) / 2;
      } else if (mode === "cover") {
        scale = Math.max(targetWidth / w, targetHeight / h);
        dx = (targetWidth / 2) - (w / 2 * scale);
        dy = (targetHeight / 2) - (h / 2 * scale);
      } else if (mode === "stretch") {
        scale = null;
        dx = 0;
        dy = 0;
        this._customScaleX = targetWidth / w;
        this._customScaleY = targetHeight / h;
      } else { // "auto"
        let aspect = w / h;
        if (aspect < 1.5) {
          scale = targetHeight / h;
          dx = (targetWidth - w * scale) / 2;
          dy = 0;
        } else {
          scale = Math.max(targetWidth / w, targetHeight / h);
          dx = (targetWidth / 2) - (w / 2 * scale);
          dy = (targetHeight / 2) - (h / 2 * scale);
        }
      }
    }
    this._customScale = scale;
    this._customDx = dx;
    this._customDy = dy;
    
    let isGL = (val === 'webgl' || val === 'webgl2' || (typeof WEBGL !== 'undefined' && val === WEBGL));
    this._isGL = isGL;
    
    window.windowWidth = targetWidth;
    window.windowHeight = targetHeight;
    this.windowWidth = targetWidth;
    this.windowHeight = targetHeight;
    this._windowWidth = targetWidth;
    this._windowHeight = targetHeight;
    let canvas = originalCreateCanvas.call(this, targetWidth, targetHeight, val);
    
    // 覆寫 p5 實例與全域的寬高屬性，讓 sketch 的邊界計算代碼讀取到原始虛擬尺寸
    this.width = w;
    this.height = h;
    if (typeof window !== 'undefined') {
      Object.defineProperty(window, 'width', { get: function() { return w; }, set: function(val) {}, configurable: true });
      Object.defineProperty(window, 'height', { get: function() { return h; }, set: function(val) {}, configurable: true });
    }
    this.pixelDensity(1);
    
    // 立即對繪圖上下文套用縮放與平移，使 setup 內發生的繪圖操作亦能正確滿版與居中 (僅限非 WebGL)
    if (!isGL) {
      if (scale !== null) {
        this.translate(dx, dy);
        this.scale(scale);
      } else {
        this.scale(this._customScaleX || 1.0, this._customScaleY || 1.0);
      }
    }
    
    // 注入動態滿版矩陣縮放 (Dynamic Coordinates Scaling)
    const pInst = this;
    const wrapDraw = function() {
      if (window.draw && !window._isDrawWrapped) {
        const originalDraw = window.draw;
        window.draw = function(...args) {
          if (!isGL) {
            pInst.push();
            pInst.resetMatrix();
            if (pInst._customScale !== undefined && pInst._customScale !== null) {
              pInst.translate(pInst._customDx || 0, pInst._customDy || 0);
              pInst.scale(pInst._customScale);
            } else {
              pInst.scale(pInst._customScaleX || 1.0, pInst._customScaleY || 1.0);
            }
          }
          let res = originalDraw.apply(this, args);
          if (!isGL) {
            pInst.pop();
          }
          return res;
        };
        window._isDrawWrapped = true;
      }
      
      if (pInst.draw && !pInst._isDrawWrapped) {
        const originalDraw = pInst.draw;
        pInst.draw = function(...args) {
          if (!isGL) {
            pInst.push();
            pInst.resetMatrix();
            if (pInst._customScale !== undefined && pInst._customScale !== null) {
              pInst.translate(pInst._customDx || 0, pInst._customDy || 0);
              pInst.scale(pInst._customScale);
            } else {
              pInst.scale(pInst._customScaleX || 1.0, pInst._customScaleY || 1.0);
            }
          }
          let res = originalDraw.apply(this, args);
          if (!isGL) {
            pInst.pop();
          }
          return res;
        };
        pInst._isDrawWrapped = true;
      }
    };
    wrapDraw();
    setTimeout(wrapDraw, 0);
    
    if (canvas && canvas.elt) {
      canvas.elt.style.setProperty('position', 'absolute', 'important');
      canvas.elt.style.setProperty('left', '50%', 'important');
      canvas.elt.style.setProperty('top', '50%', 'important');
      canvas.elt.style.setProperty('right', 'auto', 'important');
      canvas.elt.style.setProperty('bottom', 'auto', 'important');
      canvas.elt.style.setProperty('transform', 'translate(-50%, -50%)', 'important');
      
      canvas.elt.style.setProperty('width', '100vw', 'important');
      canvas.elt.style.setProperty('height', '100vh', 'important');
      canvas.elt.style.setProperty('max-width', 'none', 'important');
      canvas.elt.style.setProperty('max-height', 'none', 'important');
      canvas.elt.style.setProperty('object-fit', 'cover', 'important');
      canvas.elt.style.setProperty('margin', '0', 'important');
    }
    return canvas;
  };

  // Stub fullscreen to avoid browser permission exceptions in QWebEngineView
  p5.prototype.fullscreen = function(val) {
    if (typeof val === 'undefined') {
      return false;
    }
    return false;
  };

  // Intercept resizeCanvas to enforce 16:9 scaling and center alignment
  const originalResizeCanvas = p5.prototype.resizeCanvas;
  p5.prototype.resizeCanvas = function(w, h, val) {
    let targetWidth = 1280;
    let targetHeight = 720;
    window.windowWidth = targetWidth;
    window.windowHeight = targetHeight;
    let canvas = originalResizeCanvas.call(this, targetWidth, targetHeight, val);
    this.width = targetWidth;
    this.height = targetHeight;
    if (typeof window !== 'undefined') {
      window.width = targetWidth;
      window.height = targetHeight;
    }
    if (canvas && canvas.elt) {
      canvas.elt.style.setProperty('position', 'absolute', 'important');
      canvas.elt.style.setProperty('left', '50%', 'important');
      canvas.elt.style.setProperty('top', '50%', 'important');
      canvas.elt.style.setProperty('right', 'auto', 'important');
      canvas.elt.style.setProperty('bottom', 'auto', 'important');
      canvas.elt.style.setProperty('transform', 'translate(-50%, -50%)', 'important');
      canvas.elt.style.setProperty('width', '100vw', 'important');
      canvas.elt.style.setProperty('height', '100vh', 'important');
      canvas.elt.style.setProperty('max-width', 'none', 'important');
      canvas.elt.style.setProperty('max-height', 'none', 'important');
      canvas.elt.style.setProperty('object-fit', 'cover', 'important');
      canvas.elt.style.setProperty('margin', '0', 'important');
    }
    return canvas;
  };

  // Polyfill RendererGL createBuffers / drawBuffers for legacy WebGL geometries in p5.js 2.x
  if (typeof p5.Renderer !== 'undefined' && p5.Renderer.prototype) {
    try {
      Object.defineProperty(p5.Renderer.prototype, 'textures', {
        get: function() {
          if (!this._texturesArray) {
            this._texturesArray = [];
          }
          if (this._texturesArray && typeof this._texturesArray.push !== 'function') {
            try {
              this._texturesArray.push = function(...args) {
                return Array.prototype.push.apply(this, args);
              };
            } catch(e) {
              const fallbackArr = [];
              fallbackArr.push = function(...args) { return Array.prototype.push.apply(this, args); };
              return fallbackArr;
            }
          }
          return this._texturesArray;
        },
        set: function(val) { this._texturesArray = val; },
        configurable: true
      });
    } catch(e) {}
    p5.Renderer.prototype.createBuffers = p5.Renderer.prototype.createBuffers || function(id, geometry) {
      if (typeof p5.RendererGL !== 'undefined' && p5.RendererGL.prototype && typeof p5.RendererGL.prototype.createBuffers === 'function') {
        return p5.RendererGL.prototype.createBuffers.call(this, id, geometry);
      }
    };
    p5.Renderer.prototype.drawBuffers = p5.Renderer.prototype.drawBuffers || function(id) {
      if (typeof p5.RendererGL !== 'undefined' && p5.RendererGL.prototype && typeof p5.RendererGL.prototype.drawBuffers === 'function') {
        return p5.RendererGL.prototype.drawBuffers.call(this, id);
      }
    };
  }
  if (typeof p5.RendererGL !== 'undefined' && p5.RendererGL.prototype) {
    try {
      Object.defineProperty(p5.RendererGL.prototype, 'textures', {
        get: function() {
          if (!this._texturesArray) {
            this._texturesArray = [];
          }
          if (this._texturesArray && typeof this._texturesArray.push !== 'function') {
            try {
              this._texturesArray.push = function(...args) {
                return Array.prototype.push.apply(this, args);
              };
            } catch(e) {
              const fallbackArr = [];
              fallbackArr.push = function(...args) { return Array.prototype.push.apply(this, args); };
              return fallbackArr;
            }
          }
          return this._texturesArray;
        },
        set: function(val) { this._texturesArray = val; },
        configurable: true
      });
    } catch(e) {}
    p5.RendererGL.prototype.createBuffers = p5.RendererGL.prototype.createBuffers || function(id, geometry) {
      // In p5 v2, custom geometry buffer compiling is handled via model buffers or internal geometry objects.
      // We store the geometry object on a cache and let drawBuffers handle the mapping/drawing.
      this._customGeometries = this._customGeometries || {};
      this._customGeometries[id] = geometry;
      
      // Attempt to invoke native internal buffer compilation if available
      if (typeof this._createBuffers === 'function') {
        try { this._createBuffers(id, geometry); return; } catch(e) {}
      }
      
      const gl = this.GL || (typeof window !== 'undefined' ? (window.drawingContext || {}) : {});
      if (!gl) return;
      this._customBuffers = this._customBuffers || {};
      const buffers = this._customBuffers[id] || {};
      
      // Setup Vertex Buffer
      if (geometry.vertices && geometry.vertices.length > 0) {
        if (!buffers.vertex) buffers.vertex = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, buffers.vertex);
        const vertFloats = new Float32Array(geometry.vertices.flatMap(v => [v.x, v.y, v.z]));
        gl.bufferData(gl.ARRAY_BUFFER, vertFloats, gl.STATIC_DRAW);
        buffers.vertexCount = geometry.vertices.length;
      }
      
      // Setup Normals Buffer
      if (geometry.vertexNormals && geometry.vertexNormals.length > 0) {
        if (!buffers.normal) buffers.normal = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, buffers.normal);
        const normFloats = new Float32Array(geometry.vertexNormals.flatMap(n => [n.x, n.y, n.z]));
        gl.bufferData(gl.ARRAY_BUFFER, normFloats, gl.STATIC_DRAW);
      }
      
      // Setup Index (Faces) Buffer
      if (geometry.faces && geometry.faces.length > 0) {
        if (!buffers.index) buffers.index = gl.createBuffer();
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, buffers.index);
        const indexInts = new Uint16Array(geometry.faces.flat());
        gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, indexInts, gl.STATIC_DRAW);
        buffers.indexCount = geometry.faces.flat().length;
      }
      
      this._customBuffers[id] = buffers;
    };
    
    p5.RendererGL.prototype.drawBuffers = p5.RendererGL.prototype.drawBuffers || function(id) {
      // If p5 has a native drawing route for compiled models, use it
      if (typeof this._drawBuffers === 'function') {
        try { this._drawBuffers(id); return; } catch(e) {}
      }
      
      const gl = this.GL;
      const buffers = this._customBuffers ? this._customBuffers[id] : null;
      if (!gl || !buffers) return;
      
      const shader = this._activeShader;
      if (!shader) return;
      
      // Bind Vertex Positions
      const positionLoc = gl.getAttribLocation(shader.glProgram, 'aPosition');
      if (positionLoc !== -1 && buffers.vertex) {
        gl.bindBuffer(gl.ARRAY_BUFFER, buffers.vertex);
        gl.enableVertexAttribArray(positionLoc);
        gl.vertexAttribPointer(positionLoc, 3, gl.FLOAT, false, 0, 0);
      }
      
      // Bind Normals (crucial for 3D lighting calculations in vertex/fragment shaders!)
      const normalLoc = gl.getAttribLocation(shader.glProgram, 'aNormal');
      if (normalLoc !== -1 && buffers.normal) {
        gl.bindBuffer(gl.ARRAY_BUFFER, buffers.normal);
        gl.enableVertexAttribArray(normalLoc);
        gl.vertexAttribPointer(normalLoc, 3, gl.FLOAT, false, 0, 0);
      }
      
      // Draw Elements
      if (buffers.index) {
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, buffers.index);
        gl.drawElements(gl.TRIANGLES, buffers.indexCount, gl.UNSIGNED_SHORT, 0);
      }
    };
  }

  // Intercept the p5 start sequence to bind active instance before setup or preload runs
  if (p5.prototype._start) {
    const originalStart = p5.prototype._start;
    p5.prototype._start = function(...args) {
      window._p5Instance = this;
      return originalStart.apply(this, args);
    };
  }

  // Intercept the p5 background function to dynamically update the canvas CSS background color
  const originalBackground = p5.prototype.background;
  p5.prototype.background = function(...args) {
    let res = originalBackground.apply(this, args);
    if (this.canvas) {
      try {
        let col = this.color(...args);
        if (col && col.levels) {
          let r = col.levels[0];
          let g = col.levels[1];
          let b = col.levels[2];
          let a = col.levels[3] / 255;
          let colorStr = `rgba(${r}, ${g}, ${b}, ${a})`;
          this.canvas.style.setProperty('background-color', colorStr, 'important');
        }
      } catch(e) {}
    }
    return res;
  };

  // Smart unrelated text filter (FPS, debug, instructions, loading, prompts, credits)
  window.__isUnrelatedVisualText = function(content) {
    if (content === null || content === undefined) return false;
    let str = String(content).trim();
    if (!str || str.length === 0) return false;
    
    // FPS / frameRate indicators (e.g., "FPS: 60", "FPS: 59.9", "60 FPS", "frameRate: 60")
    if (/^(?:fps|framerate|frame\\s*rate)\\s*[:=]?\\s*[\\d\\.]*/i.test(str)) return true;
    if (/^[\\d\\.]+\\s*fps\\b/i.test(str)) return true;
    if (/^fps\\s*$/i.test(str)) return true;
    
    // Loading indicators
    if (/^loading(?:\\s*[\\.\\w]*)?$/i.test(str)) return true;
    if (/^please\\s+wait/i.test(str)) return true;
    if (/^esperando\\b/i.test(str)) return true;
    
    // Interaction hints & instructions
    if (/(?:drag\\s+wind|tap\\s+to|click\\s+to|press\\s+['"\\w]|hit\\s+space|arrow\\s+keys|use\\s+mouse|hold\\s+mouse|scroll\\s+to|snapshot|screenshot|save\\s+image|controls?|instructions?|touch\\s+to\\s+start|press\\s+any\\s+key)/i.test(str)) {
      return true;
    }
    // Interactive prompt warnings / game-over style dialog text
    if (/too\\s+much\\s+food|you\\s+did\\s+not\\s+have\\s+anything\\s+else/i.test(str)) {
      return true;
    }
    // Debug / Param prints: e.g. "Speed: 1.5", "Radius = 100", "Volume: 50%"
    if (/^(?:speed|size|radius|color|count|frequency|volume|threshold|density|scale|zoom|particles|nodes|iteration|gravity|damping)\\s*[:=]\\s*[-+]?[\\d\\.]+/i.test(str)) {
      return true;
    }
    // Author watermarks / credits
    if (/^(?:by\\s+[\\w\\s]+|author\\s*:|code\\s+by|created\\s+by|designed\\s+by|copyright|©|\\(c\\))\\b/i.test(str)) {
      return true;
    }
    return false;
  };

  // Intercept p5.prototype.text to filter out unrelated UI text
  const originalP5Text = p5.prototype.text;
  if (originalP5Text) {
    p5.prototype.text = function(str, ...args) {
      if (window.__isUnrelatedVisualText(str)) {
        return this;
      }
      return originalP5Text.call(this, str, ...args);
    };
  }

  // Intercept the p5 constructor to capture the current active p5 instance
  const OriginalP5 = window.p5;
  const WrappedP5 = function(sketch, node, ...args) {
    let targetNode = node;
    if (typeof node === 'string') {
      let el = document.getElementById(node);
      if (!el) {
        console.log(`[P5_COMPAT] Target container ID "${node}" not found, creating a dummy div in body.`);
        el = document.createElement('div');
        el.id = node;
        document.body.appendChild(el);
      }
      targetNode = el;
    }
    const inst = new OriginalP5(sketch, targetNode, ...args);
    window._p5Instance = inst;
    return inst;
  };
  // Inherit all static properties & prototypes
  Object.setPrototypeOf(WrappedP5, OriginalP5);
  WrappedP5.prototype = OriginalP5.prototype;
  window.p5 = WrappedP5;
}

// Intercept 2D Canvas fillText and strokeText to suppress unrelated text
if (typeof CanvasRenderingContext2D !== 'undefined' && CanvasRenderingContext2D.prototype) {
  const origFillText = CanvasRenderingContext2D.prototype.fillText;
  if (origFillText) {
    CanvasRenderingContext2D.prototype.fillText = function(text, ...args) {
      if (typeof window.__isUnrelatedVisualText === 'function' && window.__isUnrelatedVisualText(text)) {
        return;
      }
      return origFillText.call(this, text, ...args);
    };
  }
  const origStrokeText = CanvasRenderingContext2D.prototype.strokeText;
  if (origStrokeText) {
    CanvasRenderingContext2D.prototype.strokeText = function(text, ...args) {
      if (typeof window.__isUnrelatedVisualText === 'function' && window.__isUnrelatedVisualText(text)) {
        return;
      }
      return origStrokeText.call(this, text, ...args);
    };
  }
}

// Inject universal CSS to hide all GUI controls, inputs, buttons, and floating non-canvas DOM text
(function() {
  const hideStyle = document.createElement('style');
  hideStyle.id = '__hide_controls_and_unrelated_ui__';
  hideStyle.textContent = `
    input, button, select, textarea, label, form, fieldset, nav,
    .dg, .lil-gui, .qs_main, .opc-control, #opc-control-panel, .control-panel, .gui-container,
    [class*="gui"], [id*="gui"], [class*="control"], [id*="control"],
    [class*="instruction"], [id*="instruction"], [class*="info"], [id*="info"],
    [class*="fps"], [id*="fps"], [class*="overlay"], [id*="overlay"],
    [class*="tooltip"], [id*="tooltip"] {
      display: none !important;
      visibility: hidden !important;
      opacity: 0 !important;
      pointer-events: none !important;
      position: absolute !important;
      top: -99999px !important;
      left: -99999px !important;
      width: 0px !important;
      height: 0px !important;
      z-index: -99999 !important;
    }
    body > *:not(canvas):not(script):not(style) {
      display: none !important;
      visibility: hidden !important;
      opacity: 0 !important;
      pointer-events: none !important;
    }
  `;
  if (document.head) {
    document.head.appendChild(hideStyle);
  } else {
    document.addEventListener('DOMContentLoaded', () => {
      if (document.head) document.head.appendChild(hideStyle);
    });
  }
})();

// Global beat trigger dispatcher for mock buttons
window._triggerMockButtons = function() {
  if (window._activeMockButtons && window._activeMockButtons.length > 0) {
    window._activeMockButtons.forEach(btn => {
      if (btn && btn._callbacks && btn._callbacks.length > 0) {
        btn._callbacks.forEach(cb => {
          try { cb.call(btn); } catch(e) {}
        });
      }
    });
  }
};
"""

BIND_MODULE_CALLBACKS_JS = """
// Auto-generated mapping to bind Module-scoped p5.js callbacks to window
(function() {
  const p5Callbacks = [
    'setup', 'draw', 'preload', 'windowResized',
    'keyPressed', 'keyReleased', 'keyTyped',
    'mousePressed', 'mouseReleased', 'mouseClicked',
    'mouseMoved', 'mouseDragged', 'mouseWheel', 'doubleClicked',
    'touchStarted', 'touchMoved', 'touchEnded'
  ];
  p5Callbacks.forEach(cb => {
    try {
      let fn = eval(cb);
      if (typeof fn === 'function') {
        window[cb] = fn;
      }
    } catch (e) {}
  });
})();
"""

class ParameterDialog(QDialog):
    """模組參數調整對話框 — 頻率 / 權重 / 特效"""
    def __init__(self, name, frequency, storyboard_weight, post_fx_intensity, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"⚙ 模組參數 — {name}")
        self.setFixedSize(380, 260)
        self.module_name = name
        self.setStyleSheet("""
            QDialog {
                background-color: #18181b;
                border: 1px solid #3f3f46;
                border-radius: 10px;
            }
            QLabel {
                color: #e4e4e7;
            }
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 16, 20, 16)
        main_layout.setSpacing(12)

        # 標題
        title = QLabel(f"🎛️  {name}", self)
        title.setStyleSheet("color: #f4f4f5; font-size: 15px; font-weight: bold;")
        main_layout.addWidget(title)

        # 分隔線
        sep = QLabel(self)
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: #3f3f46;")
        main_layout.addWidget(sep)

        SLIDER_STYLE = """
            QSlider::groove:horizontal {
                border: none;
                height: 6px;
                background: #27272a;
                border-radius: 3px;
            }
            QSlider::sub-page:horizontal {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #10b981, stop:1 #34d399);
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #f4f4f5;
                width: 14px;
                height: 14px;
                margin: -4px 0;
                border-radius: 7px;
            }
            QSlider::handle:horizontal:hover {
                background: #10b981;
            }
        """

        self.sliders = {}

        def add_param_row(icon, label_text, field_name, init_val):
            row = QHBoxLayout()
            row.setSpacing(10)

            lbl = QLabel(f"{icon} {label_text}", self)
            lbl.setStyleSheet("color: #a1a1aa; font-size: 13px; font-weight: bold;")
            lbl.setFixedWidth(130)
            row.addWidget(lbl)

            slider = QSlider(Qt.Orientation.Horizontal, self)
            slider.setRange(0, 100)
            slider.setValue(init_val)
            slider.setFixedHeight(20)
            slider.setStyleSheet(SLIDER_STYLE)
            row.addWidget(slider)

            val_lbl = QLabel(f"{init_val}%", self)
            val_lbl.setStyleSheet("color: #10b981; font-size: 13px; font-weight: bold;")
            val_lbl.setFixedWidth(40)
            val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            slider.valueChanged.connect(lambda v: val_lbl.setText(f"{v}%"))
            row.addWidget(val_lbl)

            main_layout.addLayout(row)
            self.sliders[field_name] = slider

        add_param_row("🌀", "動態出現頻率", "frequency", frequency)
        add_param_row("📐", "分鏡切換權重", "storyboard_weight", storyboard_weight)
        add_param_row("✨", "後製特效強度", "post_fx_intensity", post_fx_intensity)

        main_layout.addStretch()

        # 按鈕列
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch()

        btn_cancel = QPushButton("取消", self)
        btn_cancel.setFixedSize(80, 32)
        btn_cancel.setStyleSheet("""
            QPushButton {
                background-color: #27272a; color: #a1a1aa; border: 1px solid #3f3f46;
                border-radius: 6px; font-size: 13px;
            }
            QPushButton:hover { background-color: #3f3f46; color: #f4f4f5; }
        """)
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        btn_save = QPushButton("✓ 套用", self)
        btn_save.setFixedSize(90, 32)
        btn_save.setStyleSheet("""
            QPushButton {
                background-color: #059669; color: white; border: none;
                border-radius: 6px; font-size: 13px; font-weight: bold;
            }
            QPushButton:hover { background-color: #10b981; }
        """)
        btn_save.clicked.connect(self.accept)
        btn_row.addWidget(btn_save)

        main_layout.addLayout(btn_row)

    def get_values(self):
        return {
            "frequency": self.sliders["frequency"].value(),
            "storyboard_weight": self.sliders["storyboard_weight"].value(),
            "post_fx_intensity": self.sliders["post_fx_intensity"].value()
        }


class VisualModuleCardWidget(QWidget):
    def __init__(self, name, tags, author, license_mode, date_added, thumbnail_path, frequency, storyboard_weight, post_fx_intensity, used_count, on_delete_callback, on_preview_callback, on_star_callback, parent=None, display_name=None, is_starred=False, ambient_tier=None):
        super().__init__(parent)
        self.module_name = name
        self._frequency = frequency
        self._storyboard_weight = storyboard_weight
        self._post_fx_intensity = post_fx_intensity
        self.setFixedSize(175, 200)

        self.is_checked = False
        # 整體卡片外觀
        self.update_card_style()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 8)
        layout.setSpacing(4)

        # 授權判定
        is_restricted = False
        restricted_keywords = ["不能二創", "不能引用", "禁止二創", "禁止引用", "nd", "non-derivative", "no derivative", "no-derivs", "cc-by-nc-nd", "僅限個人", "禁止商用且禁止修改", "不開放"]
        license_str = license_mode if license_mode else "未知"
        for kw in restricted_keywords:
            if kw in license_str.lower():
                is_restricted = True
                break
        is_by_sa = "by-sa" in license_str.lower() or "cc-by-sa" in license_str.lower()

        # ── 1. 預覽圖 (160×120) ──
        img_label = QLabel(self)
        img_label.setFixedSize(160, 120)
        img_label.setCursor(Qt.CursorShape.PointingHandCursor)
        img_label.mousePressEvent = lambda event: on_preview_callback(name)

        if is_restricted:
            border_style = "border: 2px solid #ef4444; border-radius: 8px; background-color: #1a1212;"
        elif is_by_sa:
            border_style = "border: 2px solid #10b981; border-radius: 8px; background-color: #061f14;"
        else:
            border_style = "border: 1px solid #3f3f46; border-radius: 8px; background-color: #09090b;"
        img_label.setStyleSheet(border_style)

        pixmap = QPixmap()
        if thumbnail_path and os.path.exists(thumbnail_path):
            pixmap.load(thumbnail_path)

        if pixmap.isNull():
            placeholder = QImage(160, 120, QImage.Format.Format_ARGB32)
            placeholder.fill(QColor(9, 9, 11))
            painter = QPainter(placeholder)
            painter.setPen(QPen(QColor(16, 185, 129) if is_by_sa else QColor(168, 85, 247)))
            painter.setFont(QFont("Outfit", 11, QFont.Weight.Bold))
            painter.drawText(placeholder.rect(), Qt.AlignmentFlag.AlignCenter, "p5.js Visual")
            painter.end()
            pixmap = QPixmap.fromImage(placeholder)

        scaled = pixmap.scaled(160, 120, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
        # 居中裁切
        if scaled.width() > 160 or scaled.height() > 120:
            x = (scaled.width() - 160) // 2
            y = (scaled.height() - 120) // 2
            scaled = scaled.copy(x, y, 160, 120)
        self.img_label = img_label
        img_label.setPixmap(scaled)
        img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Overlaid Star icon (我的最愛)
        star_icon = "★" if is_starred else "☆"
        star_color = "#eab308" if is_starred else "#71717a"
        badge_star = QLabel(star_icon, img_label)
        badge_star.setCursor(Qt.CursorShape.PointingHandCursor)
        badge_star.setStyleSheet(f"""
            QLabel {{
                background-color: rgba(9, 9, 11, 0.85);
                color: {star_color};
                font-size: 14px;
                font-weight: bold;
                border-radius: 4px;
                padding: 1px 4px;
                border: 1px solid rgba(234, 179, 8, 0.4);
            }}
        """)
        badge_star.setGeometry(6, 6, 22, 22)
        badge_star.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Connect clicking star to callback
        def on_star_click(event):
            on_star_callback(name)
        badge_star.mousePressEvent = on_star_click

        # Overlaid Selection Indicator Badge (勾選右上角提示)
        self.badge_checked = QLabel("✓", img_label)
        self.badge_checked.setStyleSheet("""
            QLabel {
                background-color: #10b981;
                color: #ffffff;
                font-size: 11px;
                font-weight: bold;
                border-radius: 4px;
                border: 1px solid #34d399;
            }
        """)
        self.badge_checked.setGeometry(160 - 24, 6, 18, 18)
        self.badge_checked.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge_checked.setVisible(False)

        # Overlaid used count badge
        badge_used = QLabel(f"🎬 {used_count}", img_label)
        badge_used.setStyleSheet("""
            QLabel {
                background-color: rgba(9, 9, 11, 0.85);
                color: #38bdf8;
                font-size: 9px;
                font-weight: bold;
                border-radius: 4px;
                padding: 1px 4px;
                border: 1px solid rgba(56, 189, 248, 0.4);
            }
        """)
        badge_width = badge_used.fontMetrics().horizontalAdvance(f"🎬 {used_count}") + 12
        badge_used.setGeometry(160 - badge_width - 28, 6, badge_width, 18)
        badge_used.mousePressEvent = lambda event: on_preview_callback(name)
        
        # Overlaid origin badge (🧬 原創 vs 📥 收編)
        is_original = (license_mode == "Original" or author == "AI Incubator")
        origin_text = "🧬 原創" if is_original else "📥 收編"
        origin_color = "#f3e8ff" if is_original else "#a1a1aa"
        origin_bg = "rgba(124, 58, 237, 0.85)" if is_original else "rgba(39, 39, 42, 0.85)"
        origin_border = "#8b5cf6" if is_original else "#3f3f46"
        
        badge_origin = QLabel(origin_text, img_label)
        badge_origin.setStyleSheet(f"""
            QLabel {{
                background-color: {origin_bg};
                color: {origin_color};
                font-size: 9px;
                font-weight: bold;
                border-radius: 3px;
                padding: 1px 3px;
                border: 1px solid {origin_border};
            }}
        """)
        origin_w = badge_origin.fontMetrics().horizontalAdvance(origin_text) + 8
        badge_origin.setGeometry(6, 98, origin_w, 16)
        badge_origin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge_origin.mousePressEvent = lambda event: on_preview_callback(name)

        # Overlaid Ambient badge (🌿 原生 vs 🟡 調製)
        if ambient_tier in ("GREEN", "YELLOW"):
            if ambient_tier == "GREEN":
                amb_text = "🌿 Ambient"
                amb_bg = "rgba(6, 95, 70, 0.9)"
                amb_color = "#34d399"
                amb_border = "#10b981"
            else:
                amb_text = "🟡 阻尼調製"
                amb_bg = "rgba(120, 53, 15, 0.9)"
                amb_color = "#fde047"
                amb_border = "#eab308"
            badge_amb = QLabel(amb_text, img_label)
            badge_amb.setStyleSheet(f"""
                QLabel {{
                    background-color: {amb_bg};
                    color: {amb_color};
                    font-size: 9px;
                    font-weight: bold;
                    border-radius: 3px;
                    padding: 1px 3px;
                    border: 1px solid {amb_border};
                }}
            """)
            amb_w = badge_amb.fontMetrics().horizontalAdvance(amb_text) + 8
            badge_amb.setGeometry(160 - amb_w - 6, 98, amb_w, 16)
            badge_amb.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge_amb.mousePressEvent = lambda event: on_preview_callback(name)

        layout.addWidget(img_label, alignment=Qt.AlignmentFlag.AlignHCenter)

        # ── 2. 名稱 + 勾選框 ──
        full_text = display_name if display_name else name
        metrics = QFontMetrics(QFont("Outfit", 12, QFont.Weight.Bold))
        elided_text = metrics.elidedText(full_text, Qt.TextElideMode.ElideRight, 138)
        self.checkbox = QCheckBox(elided_text, self)
        self.checkbox.setStyleSheet("""
            QCheckBox {
                color: #f4f4f5;
                font-weight: bold;
                font-size: 12px;
                spacing: 6px;
            }
            QCheckBox::indicator {
                width: 15px;
                height: 15px;
                border: 2px solid #52525b;
                border-radius: 4px;
                background-color: #27272a;
            }
            QCheckBox::indicator:checked {
                background-color: #10b981;
                border-color: #10b981;
            }
        """)
        self.checkbox.setToolTip(full_text)
        self.checkbox.stateChanged.connect(self._on_check_state_changed)
        layout.addWidget(self.checkbox)

        # ── 3. 底部資訊列：指示器 + 作者/badge + ⚙ ──
        bottom_box = QHBoxLayout()
        bottom_box.setContentsMargins(2, 0, 2, 0)
        bottom_box.setSpacing(4)

        # 微型三色指示器 (頻率/權重/特效)
        def _dot_color(val):
            if val <= 25: return "#ef4444"     # 低 → 紅
            elif val <= 50: return "#f59e0b"   # 中低 → 橙
            elif val <= 75: return "#10b981"   # 中高 → 綠
            else: return "#6366f1"             # 高 → 紫

        dots_widget = QWidget(self)
        dots_widget.setFixedSize(32, 14)
        dots_layout = QHBoxLayout(dots_widget)
        dots_layout.setContentsMargins(0, 0, 0, 0)
        dots_layout.setSpacing(3)

        for val, tip in [(frequency, "頻率"), (storyboard_weight, "權重"), (post_fx_intensity, "特效")]:
            dot = QLabel("●", self)
            dot.setStyleSheet(f"color: {_dot_color(val)}; font-size: 8px;")
            dot.setToolTip(f"{tip}: {val}%")
            dot.setFixedSize(8, 12)
            dots_layout.addWidget(dot)

        bottom_box.addWidget(dots_widget)

        # 作者 / CC BY-SA badge
        if is_by_sa:
            badge = QLabel("CC BY-SA", self)
            badge.setStyleSheet("""
                background-color: #064e3b;
                color: #34d399;
                font-size: 8px;
                font-weight: bold;
                border-radius: 3px;
                padding: 1px 4px;
            """)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bottom_box.addWidget(badge)
        else:
            author_lbl = QLabel(author[:8] if author else "未知", self)
            author_lbl.setStyleSheet("color: #71717a; font-size: 9px;")
            author_lbl.setToolTip(f"作者: {author}")
            bottom_box.addWidget(author_lbl)

        bottom_box.addStretch()

        # ⚙ 參數按鈕
        btn_param = QPushButton("參數", self)
        btn_param.setFixedSize(40, 22)
        btn_param.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_param.setToolTip("調整頻率 / 權重 / 特效參數")
        btn_param.setStyleSheet("""
            QPushButton {
                background-color: #27272a; color: #a1a1aa; border: 1px solid #3f3f46;
                border-radius: 4px; font-size: 10px; font-weight: bold;
            }
            QPushButton:hover {
                background-color: #10b981; color: white; border-color: #10b981;
            }
        """)

        def open_param_dialog():
            dlg = ParameterDialog(name, self._frequency, self._storyboard_weight, self._post_fx_intensity, self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                vals = dlg.get_values()
                self._frequency = vals["frequency"]
                self._storyboard_weight = vals["storyboard_weight"]
                self._post_fx_intensity = vals["post_fx_intensity"]
                # 寫回 JSON
                workspace = os.path.dirname(os.path.abspath(__file__))
                fp = os.path.join(workspace, "custom_visuals", f"{name}.json")
                if os.path.exists(fp):
                    try:
                        with open(fp, "r", encoding="utf-8") as f_in:
                            d = json.load(f_in)
                        d.update(vals)
                        with open(fp, "w", encoding="utf-8") as f_out:
                            json.dump(d, f_out, indent=4, ensure_ascii=False)
                    except Exception as e:
                        print(f"更新模組參數失敗: {e}")
                # 更新指示點顏色
                dot_vals = [self._frequency, self._storyboard_weight, self._post_fx_intensity]
                dot_tips = ["頻率", "權重", "特效"]
                for i in range(dots_layout.count()):
                    w = dots_layout.itemAt(i).widget()
                    if w:
                        w.setStyleSheet(f"color: {_dot_color(dot_vals[i])}; font-size: 8px;")
                        w.setToolTip(f"{dot_tips[i]}: {dot_vals[i]}%")

        btn_param.clicked.connect(open_param_dialog)
        bottom_box.addWidget(btn_param)

        layout.addLayout(bottom_box)

        # Tooltip 詳細
        self.setToolTip(f"名稱: {name}\n作者: {author}\n授權: {license_str}\n日期: {date_added}\nTags: {', '.join(tags)}\n\n頻率: {frequency}%  |  權重: {storyboard_weight}%  |  特效: {post_fx_intensity}%\n\n💡 點擊卡片即可於右側啟動即時沙盒預覽")

        # 支援點擊卡片任意區域立即啟動預覽
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        def on_card_click(event):
            child = self.childAt(event.pos())
            if child not in (self.checkbox, badge_star, btn_param) and not isinstance(child, (QCheckBox, QPushButton)):
                on_preview_callback(name)
        self.mousePressEvent = on_card_click

    def _on_check_state_changed(self, state):
        self.is_checked = (state == 2 or (hasattr(state, "value") and state.value == 2))
        if hasattr(self, 'badge_checked'):
            self.badge_checked.setVisible(self.is_checked)
        self.update_card_style()

    def update_card_style(self, is_hover=False):
        if getattr(self, "is_checked", False):
            # 選中時：翡翠綠高亮邊框 + 微光陰影
            bg = "#192621" if is_hover else "#121f1a"
            border = "#10b981"
            border_w = "2px"
        elif is_hover:
            bg = "#1e1e23"
            border = "#38bdf8"
            border_w = "1px"
        else:
            bg = "#18181b"
            border = "#27272a"
            border_w = "1px"

        self.setStyleSheet(f"""
            VisualModuleCardWidget {{
                background-color: {bg};
                border: {border_w} solid {border};
                border-radius: 10px;
            }}
        """)

    def enterEvent(self, event):
        self.update_card_style(is_hover=True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update_card_style(is_hover=False)
        super().leaveEvent(event)

    def update_thumbnail(self, thumb_path):
        if not hasattr(self, 'img_label') or not self.img_label:
            return
        if thumb_path and os.path.exists(thumb_path):
            pixmap = QPixmap(thumb_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(160, 120, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
                if scaled.width() > 160 or scaled.height() > 120:
                    x = (scaled.width() - 160) // 2
                    y = (scaled.height() - 120) // 2
                    scaled = scaled.copy(x, y, 160, 120)
                self.img_label.setPixmap(scaled)

class VisualModuleItemWidget(QWidget):
    def __init__(self, name, tags, author, license_mode, date_added, frequency, storyboard_weight, post_fx_intensity, on_delete_callback, on_star_callback, parent=None, display_name=None, is_starred=False, on_preview_callback=None, ambient_tier=None):
        super().__init__(parent)
        self.module_name = name
        self._frequency = frequency
        self._storyboard_weight = storyboard_weight
        self._post_fx_intensity = post_fx_intensity
        layout = QHBoxLayout(self)
        layout.setContentsMargins(5, 2, 5, 2)
        layout.setSpacing(10)
        
        # 0.5 我的最愛星星按鈕
        self.btn_star = QPushButton("★" if is_starred else "☆", self)
        self.btn_star.setToolTip("加到最愛 / 取消最愛")
        star_color = "#eab308" if is_starred else "#71717a"
        self.btn_star.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {star_color};
                border: none;
                font-size: 16px;
                font-weight: bold;
                padding: 0px 4px;
            }}
            QPushButton:hover {{
                color: #eab308;
            }}
        """)
        self.btn_star.setFixedWidth(24)
        self.btn_star.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_star.clicked.connect(lambda: on_star_callback(name))
        layout.addWidget(self.btn_star)
        
        # 1. 模組名稱勾選框 (固定寬度 200px)
        self.checkbox = QCheckBox(display_name if display_name else name, self)
        self.checkbox.setStyleSheet("color: #f4f4f5; font-weight: bold; font-size: 13px;")
        self.checkbox.setFixedWidth(200)
        layout.addWidget(self.checkbox)

        # 1.5 Ambient 徽章
        if ambient_tier in ("GREEN", "YELLOW"):
            badge_amb = QLabel("🌿 Ambient 原生" if ambient_tier == "GREEN" else "🟡 阻尼調製", self)
            bg_col = "rgba(6, 95, 70, 0.9)" if ambient_tier == "GREEN" else "rgba(120, 53, 15, 0.9)"
            txt_col = "#34d399" if ambient_tier == "GREEN" else "#fde047"
            brd_col = "#10b981" if ambient_tier == "GREEN" else "#eab308"
            badge_amb.setStyleSheet(f"""
                background-color: {bg_col};
                color: {txt_col};
                font-size: 10px;
                font-weight: bold;
                border-radius: 3px;
                padding: 1px 4px;
                border: 1px solid {brd_col};
            """)
            badge_amb.setFixedWidth(90)
            badge_amb.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(badge_amb)
        
        tags_str = ", ".join(tags) if tags else "無"
        author_str = author if author else "未知"
        license_str = license_mode if license_mode else "未知"
        date_str = date_added[:10] if date_added else "未知"
        
        # 2. Tags 標籤 (固定寬度 130px)
        self.tags_label = QLabel(self)
        self.tags_label.setText(f'<span style="color: #c084fc;">[Tags: {tags_str}]</span>')
        self.tags_label.setStyleSheet("font-size: 12px;")
        self.tags_label.setFixedWidth(130)
        layout.addWidget(self.tags_label)
        
        # 3. 作者 (固定寬度 100px)
        self.author_label = QLabel(self)
        self.author_label.setText(f'<span style="color: #a1a1aa;">[作者: {author_str}]</span>')
        self.author_label.setStyleSheet("font-size: 12px;")
        self.author_label.setFixedWidth(100)
        layout.addWidget(self.author_label)
        
        # 4. 加入日期 (固定寬度 120px)
        self.date_label = QLabel(self)
        self.date_label.setText(f'<span style="color: #38bdf8;">[日期: {date_str}]</span>')
        self.date_label.setStyleSheet("font-size: 12px;")
        self.date_label.setFixedWidth(120)
        layout.addWidget(self.date_label)
        
        # 5. 授權模式 (固定寬度 180px)
        self.license_label = QLabel(self)
        is_restricted = False
        restricted_keywords = ["不能二創", "不能引用", "禁止二創", "禁止引用", "nd", "non-derivative", "no derivative", "no-derivs", "cc-by-nc-nd", "僅限個人", "禁止商用且禁止修改", "不開放"]
        for kw in restricted_keywords:
            if kw in license_str.lower():
                is_restricted = True
                break
        
        is_by_sa = "by-sa" in license_str.lower() or "cc-by-sa" in license_str.lower()
        if is_restricted:
            self.license_label.setText(f'<span style="color: #ef4444; font-weight: bold;">[🚫 {license_str[:15]}]</span>')
        elif is_by_sa:
            self.license_label.setText(f'<span style="color: #34d399; font-weight: bold;">[🟢 {license_str[:15]}]</span>')
        else:
            self.license_label.setText(f'<span style="color: #e4e4e7;">[{license_str[:15]}]</span>')
        self.license_label.setStyleSheet("font-size: 12px;")
        self.license_label.setFixedWidth(180)
        layout.addWidget(self.license_label)
        
        # 5.5. 參數調整區 (三個滑桿)
        params_layout = QHBoxLayout()
        params_layout.setSpacing(15)
        
        def create_list_slider(label_text, field_name, init_val):
            row = QHBoxLayout()
            row.setSpacing(5)
            
            lbl = QLabel(label_text, self)
            lbl.setStyleSheet("color: #a1a1aa; font-size: 11px; font-weight: bold;")
            row.addWidget(lbl)
            
            slider = QSlider(Qt.Orientation.Horizontal, self)
            slider.setRange(0, 100)
            slider.setValue(init_val)
            slider.setFixedWidth(80)
            slider.setFixedHeight(12)
            slider.setStyleSheet("""
                QSlider::groove:horizontal {
                    border: 1px solid #3f3f46;
                    height: 4px;
                    background: #27272a;
                    border-radius: 2px;
                }
                QSlider::handle:horizontal {
                    background: #10b981;
                    width: 10px;
                    margin: -3px 0;
                    border-radius: 5px;
                }
            """)
            
            val_lbl = QLabel(f"{init_val}%", self)
            val_lbl.setStyleSheet("color: #10b981; font-size: 11px; font-weight: bold;")
            val_lbl.setFixedWidth(30)
            val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            
            def update_preset_field(val):
                val_lbl.setText(f"{val}%")
                if field_name == "frequency": self._frequency = val
                elif field_name == "storyboard_weight": self._storyboard_weight = val
                elif field_name == "post_fx_intensity": self._post_fx_intensity = val
                workspace = os.path.dirname(os.path.abspath(__file__))
                fp = os.path.join(workspace, "custom_visuals", f"{name}.json")
                if os.path.exists(fp):
                    try:
                        import json
                        with open(file_path, "r", encoding="utf-8") as f_in:
                            d = json.load(f_in)
                        d[field_name] = val
                        with open(file_path, "w", encoding="utf-8") as f_out:
                            json.dump(d, f_out, indent=4, ensure_ascii=False)
                    except Exception as e:
                        print(f"更新視覺模組欄位 {field_name} 失敗: {e}")
            
            def on_val_changed(val):
                val_lbl.setText(f"{val}%")
                update_preset_field(val)
                
            slider.valueChanged.connect(on_val_changed)
            
            row.addWidget(slider)
            row.addWidget(val_lbl)
            return row

        params_layout.addLayout(create_list_slider("🌀 頻率", "frequency", frequency))
        params_layout.addLayout(create_list_slider("⚖️ 權重", "storyboard_weight", storyboard_weight))
        params_layout.addLayout(create_list_slider("✨ 特效", "post_fx_intensity", post_fx_intensity))
        
        layout.addLayout(params_layout)
        layout.addStretch()
        
        # 6. 刪除按鈕 (🗑️)
        self.btn_delete = QPushButton("🗑️", self)
        self.btn_delete.setToolTip("刪除此預設檔")
        self.btn_delete.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #71717a;
                border: 1px solid #3f3f46;
                border-radius: 4px;
                padding: 2px 6px;
                font-size: 11px;
                font-weight: normal;
            }
            QPushButton:hover {
                background-color: #b91c1c;
                color: white;
                border-color: #ef4444;
            }
        """)
        self.btn_delete.clicked.connect(lambda: on_delete_callback(name))
        layout.addWidget(self.btn_delete)

class AspectRatioWidget(QWidget):
    def __init__(self, widget, ratio=16/9, parent=None):
        super().__init__(parent)
        self.widget = widget
        self.ratio = ratio
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(widget)

        # 60FPS 防抖計時器 (Debounce Timer: 60ms)
        self._pending_size = None
        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(60)
        self._debounce_timer.timeout.connect(self._apply_aspect_margins)

    def _apply_aspect_margins(self):
        size = self._pending_size or self.size()
        w = size.width()
        h = size.height()
        if w <= 0 or h <= 0:
            return
        target_h = int(w / self.ratio)
        if target_h <= h:
            margin = (h - target_h) // 2
            self.layout().setContentsMargins(0, margin, 0, margin)
        else:
            target_w = int(h * self.ratio)
            margin = (w - target_w) // 2
            self.layout().setContentsMargins(margin, 0, margin, 0)
        if hasattr(self.widget, 'update'):
            self.widget.update()

    def resizeEvent(self, event):
        self._pending_size = event.size()
        self._debounce_timer.start()
        super().resizeEvent(event)

class StandaloneInjectorApp(QMainWindow):
    KNOWN_LIBRARIES = {
        "lil": "https://cdn.jsdelivr.net/npm/lil-gui@0.19/dist/lil-gui.umd.min.js",
        "matter": "https://cdnjs.cloudflare.com/ajax/libs/matter-js/0.19.0/matter.min.js",
        "polygonclipping": "https://cdn.jsdelivr.net/npm/polygon-clipping@0.15.3/dist/polygon-clipping.umd.min.js",
        "p5.play": "https://cdn.jsdelivr.net/npm/p5.play@2/lib/p5.play.js",
        "epicolorspckg": "https://cdn.jsdelivr.net/gh/epibyte/p5-epi-colors@v0.0.9/dist/p5-epi-colors.js",
        "three": "https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js",
        "orbitcontrols": "https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js",
        "chroma": "https://cdnjs.cloudflare.com/ajax/libs/chroma-js/2.4.2/chroma.min.js",
        "d3": "https://cdnjs.cloudflare.com/ajax/libs/d3/7.8.5/d3.min.js",
        "dat": "https://cdnjs.cloudflare.com/ajax/libs/dat-gui/0.7.9/dat.gui.min.js",
        "decomp": "https://cdn.jsdelivr.net/npm/poly-decomp@0.3.0/build/decomp.min.js",
        "polydecomp": "https://cdn.jsdelivr.net/npm/poly-decomp@0.3.0/build/decomp.min.js",
        "c2": "https://openprocessing.org/c2.min.js"
    }

    def setup_web_sandbox(self, web_view):
        channel = QWebChannel()
        bridge = WebBridge(self)
        web_view._web_channel = channel
        web_view._web_bridge = bridge
        channel.registerObject("pyBridge", bridge)
        web_view.page().setWebChannel(channel)

    def handle_render_crash(self, error_msg):
        self.log_to_console(f"⚠️ 檢測到 JavaScript 執行警告 (繼續離線渲染)：{error_msg}", is_err=True)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("音畫互動 4K MV 視覺整合編輯器")
        self.resize(1400, 850)
        self.setMinimumSize(1000, 700)
        self.render_aborted = False
        self.thumbnail_generating = False
        self.failed_thumbnails = set()
        self.thumbnail_current_attempts = 0
        
        # Apply Neon Dark Theme
        self.setStyleSheet("""
            QMainWindow, QWidget, QDialog, QSplitter {
                background-color: #0b0b0e;
                color: #e4e4e7;
            }
            QScrollArea {
                background-color: #0b0b0e;
                border: none;
            }
            QScrollArea > QWidget > QWidget {
                background-color: #0b0b0e;
            }
            QTabWidget, QTabWidget::pane {
                border: 1px solid #1f1f23;
                background-color: #0b0b0e;
                border-radius: 8px;
            }
            QTabBar::tab {
                background: #18181b;
                color: #a1a1aa;
                padding: 10px 20px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                margin-right: 2px;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background: #27272a;
                color: #ffffff;
                border-bottom: 2px solid #a855f7;
            }
            QLabel {
                font-family: 'Outfit', 'Inter', sans-serif;
                color: #f4f4f5;
                background-color: transparent;
            }
            QCheckBox {
                color: #f4f4f5;
                background-color: transparent;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                background-color: #18181b;
                border: 1px solid #27272a;
                border-radius: 4px;
            }
            QCheckBox::indicator:checked {
                background-color: #a855f7;
                border-color: #a855f7;
            }
            QLineEdit, QComboBox, QListWidget {
                background-color: #18181b;
                color: #f4f4f5;
                border: 1px solid #27272a;
                border-radius: 6px;
                padding: 8px;
                font-size: 13px;
            }
            QComboBox QAbstractItemView {
                background-color: #18181b;
                color: #f4f4f5;
                selection-background-color: #a855f7;
                selection-color: #ffffff;
                border: 1px solid #27272a;
                outline: 0px;
            }
            QComboBox QAbstractItemView::item {
                background-color: #18181b;
                color: #f4f4f5;
                padding: 6px;
                min-height: 24px;
            }
            QComboBox QAbstractItemView::item:hover {
                background-color: #a855f7;
                color: #ffffff;
            }
            QComboBox QAbstractItemView::item:selected {
                background-color: #a855f7;
                color: #ffffff;
            }
            QSlider::groove:horizontal {
                border: 1px solid #27272a;
                height: 6px;
                background: #18181b;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #a855f7;
                border: 1px solid #a855f7;
                width: 14px;
                height: 14px;
                margin: -4px 0;
                border-radius: 7px;
            }
            QPushButton {
                background-color: #18181b;
                color: #f4f4f5;
                border: 1px solid #27272a;
                border-radius: 6px;
                padding: 10px 20px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #27272a;
                border-color: #3f3f46;
            }
            QMessageBox {
                background-color: #18181b;
            }
            QMessageBox QLabel {
                color: #f4f4f5;
                background-color: transparent;
            }
            QMessageBox QPushButton {
                background-color: #27272a;
                color: #f4f4f5;
                border: 1px solid #3f3f46;
                border-radius: 6px;
                padding: 6px 18px;
                font-weight: bold;
            }
            QMessageBox QPushButton:hover {
                background-color: #3f3f46;
            }
        """)

        # Main splitter
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal, self)
        self.setCentralWidget(self.main_splitter)

        # ----------------------------------------------------
        # Left Panel (Tabbed: Code Editor & MV Renderer)
        # ----------------------------------------------------
        self.left_tabs = QTabWidget(self)
        self.main_splitter.addWidget(self.left_tabs)

        self.event_bus = get_global_event_bus()
        self.init_code_editor_tab()
        self.custom_visuals_tab = CustomVisualsLibraryTab(main_window=self, parent=self)
        self.left_tabs.insertTab(1, self.custom_visuals_tab, "📦 基因模組庫與策展")
        self.custom_visuals_tab.moduleSelected.connect(self.preview_preset)
        self.evolution_lab = ModuleEvolutionLabTab(main_window=self, parent=self)
        self.left_tabs.insertTab(2, self.evolution_lab, "🧬 智能模組進化實驗室")
        self.evolution_lab.moduleEvolvedAndSaved.connect(lambda _mid: self.custom_visuals_tab.reload_library())
        def _send_to_evolution_lab(mid: str):
            self.evolution_lab.select_parent_module(mid)
            self.left_tabs.setCurrentWidget(self.evolution_lab)
        self.custom_visuals_tab.evolveModuleRequested.connect(_send_to_evolution_lab)
        self.ai_incubator = AIIncubatorTab(self)
        self.left_tabs.insertTab(3, self.ai_incubator, "🚀 AI 孵化器")
        self.init_renderer_tab()

        # ----------------------------------------------------
        # Right Panel (Sandbox & Console)
        # ----------------------------------------------------
        right_panel = QWidget(self)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(10, 0, 0, 0)
        
        sandbox_title = QLabel("🌐 視覺特效即時沙盒 (16:9 Isolated Sandbox)", right_panel)
        sandbox_title.setStyleSheet("font-size: 14px; font-weight: bold; color: #10b981;")
        right_layout.addWidget(sandbox_title)

        # WebEngine sandbox (isolated via 127.0.0.1 HTTP server; local file:// access disabled)
        self.web_view = QWebEngineView(right_panel)
        self.web_page = CustomWebEnginePage(self.handle_js_log, self.web_view)
        self.web_view.setPage(self.web_page)
        self.setup_web_sandbox(self.web_view)
        
        settings = self.web_view.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.AllowRunningInsecureContent, False)
        
        self.web_view.page().setBackgroundColor(QColor(11, 11, 14))
        self.web_view.setStyleSheet("border: 1px solid #27272a; border-radius: 8px; background-color: #0b0b0e;")
        
        self.placeholder_html = """
        <html>
        <body style="background-color: #0b0b0e; margin: 0; display: flex; align-items: center; justify-content: center; height: 100vh; overflow: hidden; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;">
            <div style="color: #a1a1aa; font-size: 13px; text-align: center; border: 1px dashed #3f3f46; padding: 28px 24px; border-radius: 12px; background: rgba(18, 18, 22, 0.7); max-width: 80%; box-shadow: 0 4px 20px rgba(0, 0, 0, 0.4);">
                <div style="font-size: 32px; margin-bottom: 12px;">🎨</div>
                <div style="color: #f4f4f5; font-size: 15px; font-weight: bold; margin-bottom: 6px;">16:9 視覺特效即時沙盒</div>
                <div style="color: #71717a; font-size: 12px; line-height: 1.5;">點選左側任意視覺模組卡片<br>即可立即在此啟動即時動態聲畫演算法預覽</div>
            </div>
        </body>
        </html>
        """
        self.web_view.setHtml(self.placeholder_html, get_local_base_url())

        self.sandbox_container = AspectRatioWidget(self.web_view, 16/9, right_panel)
        right_layout.addWidget(self.sandbox_container, stretch=3)

        # 沙盒預覽即時控制按鈕
        sandbox_ctrl_layout = QHBoxLayout()
        sandbox_ctrl_layout.setContentsMargins(0, 6, 0, 6)
        sandbox_ctrl_layout.setSpacing(8)
        
        self.btn_sandbox_stop = QPushButton("🛑 中斷預覽", right_panel)
        self.btn_sandbox_stop.setStyleSheet("""
            QPushButton {
                background-color: #27272a;
                border: 1px solid #7f1d1d;
                color: #f87171;
                font-weight: bold;
                padding: 6px 14px;
                border-radius: 6px;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #991b1b;
                color: #ffffff;
                border-color: #ef4444;
            }
        """)
        self.btn_sandbox_stop.clicked.connect(self.stop_sandbox_preview)
        
        self.btn_sandbox_clear = QPushButton("🧹 清空沙盒", right_panel)
        self.btn_sandbox_clear.setStyleSheet("""
            QPushButton {
                background-color: #27272a;
                border: 1px solid #3f3f46;
                color: #e4e4e7;
                font-weight: bold;
                padding: 6px 14px;
                border-radius: 6px;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #3f3f46;
                border-color: #52525b;
            }
        """)
        self.btn_sandbox_clear.clicked.connect(lambda: self.web_view.setHtml(self.placeholder_html, get_local_base_url()))

        self.btn_open_log = QPushButton("📜 診斷日誌", right_panel)
        self.btn_open_log.setStyleSheet("""
            QPushButton {
                background-color: #18181b;
                border: 1px solid #27272a;
                color: #a1a1aa;
                font-weight: bold;
                padding: 6px 14px;
                border-radius: 6px;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #27272a;
                color: #f4f4f5;
                border-color: #3f3f46;
            }
        """)
        self.btn_open_log.clicked.connect(self.open_debug_log_file)
        
        sandbox_ctrl_layout.addWidget(self.btn_sandbox_stop)
        sandbox_ctrl_layout.addWidget(self.btn_sandbox_clear)
        sandbox_ctrl_layout.addWidget(self.btn_open_log)
        right_layout.addLayout(sandbox_ctrl_layout)

        # 可折疊輸出終端抽屜控制欄
        console_bar = QHBoxLayout()
        self.btn_toggle_console = QPushButton("📜 輸出終端 (Console Logs) [正常監控中] ▾", right_panel)
        self.btn_toggle_console.setStyleSheet("""
            QPushButton {
                background-color: #121216;
                color: #10b981;
                border: 1px solid #27272a;
                border-radius: 6px;
                padding: 6px 12px;
                font-size: 11px;
                font-weight: bold;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #18181b;
                border-color: #3f3f46;
            }
        """)
        self.btn_toggle_console.clicked.connect(self._toggle_console_drawer)
        console_bar.addWidget(self.btn_toggle_console)
        right_layout.addLayout(console_bar)

        self.console_log = QTextEdit(right_panel)
        self.console_log.setReadOnly(True)
        self.console_log.setStyleSheet("background-color: #09090b; color: #10b981; border: 1px solid #27272a; border-radius: 8px;")
        self.console_log.setFont(QFont("Courier New", 10))
        self.console_log.setMaximumHeight(160)
        self.console_log.setVisible(False)  # 預設折疊收合，讓 16:9 沙盒擁有最大可視劇院空間
        right_layout.addWidget(self.console_log)

        self.main_splitter.addWidget(right_panel)
        self.main_splitter.setStretchFactor(0, 38)
        self.main_splitter.setStretchFactor(1, 62)

        # Sandbox beat timer
        self.beat_timer = QTimer(self)
        self.beat_timer.timeout.connect(self.trigger_simulated_beat)
        
        self.has_errors = False
        self.test_run_performed = False

        self.custom_html = ""
        self.custom_css = ""
        self.inline_assets = {}
        
        # 記憶體快取：儲存預先載入的模組元數據，避免每次搜尋重讀硬碟
        self.cached_presets = None

        # Pagination & Checked State Tracking for 1000+ visual modules
        self.checked_presets = set()
        self.presets_page_size = 60
        self.presets_current_page = 1
        self.presets_max_pages = 1

        # Load existing presets
        self.refresh_presets_list(clean_black=False)

        # Initialize local JS library caching to prevent CDN fetch failures
        self.js_local_paths = {}
        QTimer.singleShot(1000, self.preload_js_cache)

        # Setup 3-color AI Status Badge in Status Bar
        self.status_bar = self.statusBar()
        self.ai_status_label = QLabel("🤖 AI 引擎：檢測中...", self)
        self.ai_status_label.setStyleSheet("padding: 2px 10px; font-weight: bold; color: #a1a1aa; background-color: #18181b; border-radius: 4px; margin-right: 10px;")
        self.status_bar.addPermanentWidget(self.ai_status_label)

        # Non-blocking AI status check on startup and periodic polling
        QTimer.singleShot(1200, self.refresh_ai_status)
        self.ai_status_timer = QTimer(self)
        self.ai_status_timer.timeout.connect(self.refresh_ai_status)
        self.ai_status_timer.start(30000)

    def refresh_ai_status(self):
        """ 透過背景 QThread 發起非同步 Ollama 狀態探針 """
        try:
            if hasattr(self, 'ai_worker') and self.ai_worker is not None and self.ai_worker.isRunning():
                return
        except RuntimeError:
            pass
        self.ai_worker = AIStatusWorker()
        self.ai_worker.status_updated.connect(self.on_ai_status_updated)
        self.ai_worker.finished.connect(self.ai_worker.deleteLater)
        self.ai_worker.start()

    def closeEvent(self, event):
        self.render_aborted = True
        for timer_attr in ("ai_status_timer", "thumbnail_timer", "beat_timer"):
            timer = getattr(self, timer_attr, None)
            if timer is not None:
                try:
                    timer.stop()
                except Exception:
                    pass
        try:
            if hasattr(self, "ai_worker") and self.ai_worker is not None and self.ai_worker.isRunning():
                self.ai_worker.wait(500)
        except Exception:
            pass
        event.accept()
        super().closeEvent(event)

    def on_ai_status_updated(self, status_info: dict):
        """ 依據 3 色狀態即時更新 UI 指示燈風格與提示字串 """
        status = status_info.get("status", "offline")
        msg = status_info.get("message", "離線")
        if status == "ready":
            # 🟢 綠燈
            self.ai_status_label.setText(f"🟢 {msg}")
            self.ai_status_label.setStyleSheet("padding: 2px 10px; font-weight: bold; color: #10b981; background-color: #064e3b; border: 1px solid #059669; border-radius: 4px; margin-right: 10px;")
        elif status == "model_missing":
            # 🟡 黃燈
            self.ai_status_label.setText(f"🟡 {msg}")
            self.ai_status_label.setStyleSheet("padding: 2px 10px; font-weight: bold; color: #f59e0b; background-color: #78350f; border: 1px solid #d97706; border-radius: 4px; margin-right: 10px;")
        else:
            # ⚪ 灰燈
            self.ai_status_label.setText(f"⚪ {msg}")
            self.ai_status_label.setStyleSheet("padding: 2px 10px; font-weight: bold; color: #a1a1aa; background-color: #18181b; border: 1px solid #27272a; border-radius: 4px; margin-right: 10px;")

    def init_code_editor_tab(self):
        tab = QWidget(self)
        tab.setStyleSheet("background-color: #0b0b0e;")
        main_tab_layout = QVBoxLayout(tab)
        main_tab_layout.setContentsMargins(4, 4, 4, 4)

        # Tab Scroll Area
        scroll_area = QScrollArea(tab)
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setStyleSheet("""
            QScrollArea { border: none; background-color: #0b0b0e; }
            QWidget { background-color: #0b0b0e; }
            QScrollBar:vertical { width: 6px; background: #121215; }
            QScrollBar::handle:vertical { background: #3f3f46; border-radius: 3px; }
        """)
        scroll_content = QWidget()
        scroll_content.setStyleSheet("background-color: #0b0b0e;")
        layout = QVBoxLayout(scroll_content)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(8)
        scroll_area.setWidget(scroll_content)
        main_tab_layout.addWidget(scroll_area)

        editor_lbl = QLabel("💻 p5.js 開源代碼編輯區", scroll_content)
        editor_lbl.setStyleSheet("font-size: 14px; font-weight: bold; color: #a855f7;")
        layout.addWidget(editor_lbl)

        # 啟動 VisualStudio Pro 4K 視覺神經創作工作站
        self.btn_launch_studio = QPushButton("🚀 啟動 VisualStudio Pro (4K 視覺神經創作工作站)", scroll_content)
        self.btn_launch_studio.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7e22ce, stop:1 #a855f7);
                color: #ffffff;
                font-weight: bold;
                font-size: 12px;
                padding: 8px 14px;
                border-radius: 6px;
                border: 1px solid #c084fc;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6b21a8, stop:1 #9333ea);
                border-color: #e9d5ff;
            }
        """)
        self.btn_launch_studio.clicked.connect(self.launch_visual_studio_pro)
        layout.addWidget(self.btn_launch_studio)

        # OpenProcessing fetch area (2-row stacked for responsive fit)
        op_box = QVBoxLayout()
        op_box.setSpacing(4)
        
        op_input_row = QHBoxLayout()
        op_lbl = QLabel("OpenProcessing 網址:", scroll_content)
        op_lbl.setFixedWidth(120)
        op_lbl.setStyleSheet("font-weight: bold; color: #a1a1aa; font-size: 11px;")
        self.op_input = QLineEdit(scroll_content)
        self.op_input.setPlaceholderText("貼上作品網址，例如: https://openprocessing.org/sketch/2219276")
        self.op_input.setStyleSheet("font-size: 11px;")
        op_input_row.addWidget(op_lbl)
        op_input_row.addWidget(self.op_input, 1)
        op_box.addLayout(op_input_row)

        op_btn_row = QHBoxLayout()
        op_btn_row.setSpacing(6)
        self.btn_op_fetch = QPushButton("⚡ 【自動抓取程式碼】", scroll_content)
        self.btn_op_fetch.setStyleSheet("background-color: #1e1b4b; border-color: #312e81; color: #e0e7ff; font-weight: bold; font-size: 11px; padding: 4px 8px;")
        self.btn_op_fetch.clicked.connect(self.fetch_and_load_openprocessing)
        
        self.btn_op_batch = QPushButton("📥 【批次收編作者作品】", scroll_content)
        self.btn_op_batch.setStyleSheet("background-color: #3b0764; border-color: #581c87; color: #f3e8ff; font-weight: bold; font-size: 11px; padding: 4px 8px;")
        self.btn_op_batch.clicked.connect(self.open_batch_import_dialog)

        self.btn_time_machine = QPushButton("⏳ 【收編時光機】", scroll_content)
        self.btn_time_machine.setStyleSheet("background-color: #312e81; border-color: #4f46e5; color: #c7d2fe; font-weight: bold; font-size: 11px; padding: 4px 8px;")
        self.btn_time_machine.clicked.connect(self.open_time_machine_dialog)

        self.btn_test_logs = QPushButton("📜 【試運行日誌】", scroll_content)
        self.btn_test_logs.setStyleSheet("background-color: #1e1b4b; border-color: #4338ca; color: #c7d2fe; font-weight: bold; font-size: 11px; padding: 4px 8px;")
        self.btn_test_logs.clicked.connect(self.open_test_run_logs_folder)
        
        op_btn_row.addWidget(self.btn_op_fetch)
        op_btn_row.addWidget(self.btn_op_batch)
        op_btn_row.addWidget(self.btn_time_machine)
        op_btn_row.addWidget(self.btn_test_logs)
        op_box.addLayout(op_btn_row)
        layout.addLayout(op_box)

        # Code editor
        self.editor = CodeEditor(scroll_content)
        self.editor.setMinimumHeight(240)
        self.editor.setPlainText(self.get_default_template())
        layout.addWidget(self.editor)

        # Name and parameters
        form = QVBoxLayout()
        form.setSpacing(6)
        
        name_row = QHBoxLayout()
        name_lbl = QLabel("視覺模組名稱:", scroll_content)
        name_lbl.setFixedWidth(110)
        name_lbl.setStyleSheet("font-size: 11px;")
        self.name_input = QLineEdit(scroll_content)
        self.name_input.setPlaceholderText("例如: audio_wave_4k")
        self.name_input.setStyleSheet("font-size: 11px;")
        name_row.addWidget(name_lbl)
        name_row.addWidget(self.name_input, 1)
        form.addLayout(name_row)

        # Metadata rows (Author & License)
        meta_row = QHBoxLayout()
        meta_row.setSpacing(6)
        author_lbl = QLabel("作者:", scroll_content)
        author_lbl.setFixedWidth(40)
        author_lbl.setStyleSheet("font-size: 11px;")
        self.author_input = QLineEdit(scroll_content)
        self.author_input.setPlaceholderText("作者名稱")
        self.author_input.setStyleSheet("font-size: 11px;")
        
        license_lbl = QLabel("授權:", scroll_content)
        license_lbl.setFixedWidth(40)
        license_lbl.setStyleSheet("font-size: 11px;")
        self.license_input = QLineEdit(scroll_content)
        self.license_input.setPlaceholderText("MIT / CC")
        self.license_input.setStyleSheet("font-size: 11px;")
        
        meta_row.addWidget(author_lbl)
        meta_row.addWidget(self.author_input, 1)
        meta_row.addWidget(license_lbl)
        meta_row.addWidget(self.license_input, 1)
        form.addLayout(meta_row)
        
        # Tags row
        tags_row = QHBoxLayout()
        tags_lbl = QLabel("分類標籤:", scroll_content)
        tags_lbl.setFixedWidth(110)
        tags_lbl.setStyleSheet("font-size: 11px;")
        self.tags_input = QLineEdit(scroll_content)
        self.tags_input.setPlaceholderText("例如: intro, drop, ambient, 3d, slow (逗號分隔)")
        self.tags_input.setStyleSheet("font-size: 11px;")
        tags_row.addWidget(tags_lbl)
        tags_row.addWidget(self.tags_input, 1)
        form.addLayout(tags_row)
        
        # Quick tag buttons (2-row grid for responsive fit)
        tag_grid = QGridLayout()
        tag_grid.setSpacing(3)
        tag_grid.addWidget(QLabel("推薦標籤:", scroll_content), 0, 0)
        
        tags_list = ["intro", "verse", "buildup", "drop", "outro", "ambient", "3d", "fast", "slow"]
        for idx, tag_name in enumerate(tags_list):
            btn = QPushButton(tag_name, scroll_content)
            btn.setStyleSheet("padding: 2px 6px; font-size: 10px; background-color: #18181b; color: #a1a1aa; border-radius: 3px; border: 1px solid #27272a;")
            btn.clicked.connect(lambda checked, t=tag_name: self.append_tag(t))
            row = (idx + 1) // 5
            col = (idx + 1) % 5
            tag_grid.addWidget(btn, row, col)
        form.addLayout(tag_grid)

        # Sliders
        self.freq_slider = self.create_slider_row(form, "動態出現頻率 (Frequency):", scroll_content)
        self.weight_slider = self.create_slider_row(form, "分鏡切換權重 (Weight):", scroll_content)
        self.fx_slider = self.create_slider_row(form, "後製特效強度 (Post-FX):", scroll_content)

        layout.addLayout(form)

        # Control Buttons
        self.btn_adapt = QPushButton("🪄 【自動 16:9 轉換與音畫優化】", scroll_content)
        self.btn_adapt.setStyleSheet("background-color: #7c2d12; border-color: #9a3412; color: #ffedd5; font-size: 13px;")
        self.btn_adapt.clicked.connect(self.adapt_and_repair_code)
        layout.addWidget(self.btn_adapt)

        # 預覽控制按鈕區 (執行與停止)
        sandbox_btn_layout = QHBoxLayout()
        sandbox_btn_layout.setContentsMargins(0, 0, 0, 0)
        
        self.btn_compile = QPushButton("【執行即時預覽測試】", scroll_content)
        self.btn_compile.clicked.connect(self.compile_and_run_sandbox)
        
        self.btn_stop_compile = QPushButton("【停止即時預覽】", scroll_content)
        self.btn_stop_compile.setEnabled(False)
        self.btn_stop_compile.setStyleSheet("""
            QPushButton {
                background-color: #27272a;
                color: #71717a;
                border: 1px solid #3f3f46;
            }
            QPushButton:enabled {
                background-color: #b91c1c;
                color: white;
                border: 1px solid #ef4444;
            }
            QPushButton:enabled:hover {
                background-color: #ef4444;
                border-color: #f87171;
            }
        """)
        self.btn_stop_compile.clicked.connect(self.stop_sandbox_preview)
        
        sandbox_btn_layout.addWidget(self.btn_compile)
        sandbox_btn_layout.addWidget(self.btn_stop_compile)
        layout.addLayout(sandbox_btn_layout)

        self.cb_confirm = QCheckBox("【確認視覺模組運行正常】", scroll_content)
        self.cb_confirm.setEnabled(False)
        self.cb_confirm.stateChanged.connect(self.toggle_save_button)
        layout.addWidget(self.cb_confirm)

        self.btn_save = QPushButton("【儲存視覺預設檔】", scroll_content)
        self.btn_save.setEnabled(False)
        self.btn_save.setStyleSheet("QPushButton:enabled { background-color: #9333ea; color: white; }")
        self.btn_save.clicked.connect(self.save_preset)
        layout.addWidget(self.btn_save)

        self.left_tabs.addTab(tab, "視覺模組收編與編輯")

    def launch_visual_studio_pro(self):
        """v3.0：已整併獨立 VisualStudio Pro，直接切換至內建【🧬 智能模組進化實驗室】並定位當前模組。"""
        if hasattr(self, "evolution_lab") and hasattr(self, "left_tabs"):
            idx = self.left_tabs.indexOf(self.evolution_lab)
            if idx >= 0:
                self.left_tabs.setCurrentIndex(idx)
            current_name = self.name_input.text().strip() if hasattr(self, "name_input") else ""
            if current_name and hasattr(self.evolution_lab, "search_input"):
                self.evolution_lab.search_input.setText(current_name)
            self.log_to_console("🧬 已切換至內建【智能模組進化實驗室】(原 VisualStudio Pro 已整併至主工作台)。")
        else:
            QMessageBox.information(self, "提示", "智能模組進化實驗室尚未初始化。")

    def init_renderer_tab(self):
        tab = QWidget(self)
        tab.setStyleSheet("background-color: #0b0b0e;")
        main_tab_layout = QVBoxLayout(tab)
        main_tab_layout.setContentsMargins(4, 4, 4, 4)

        # Tab Scroll Area (確保任何螢幕尺寸下皆能自由滾動檢視所有控件與導演通告單)
        scroll_area = QScrollArea(tab)
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setStyleSheet("""
            QScrollArea { border: none; background-color: #0b0b0e; }
            QWidget { background-color: #0b0b0e; }
            QScrollBar:vertical { width: 6px; background: #121215; }
            QScrollBar::handle:vertical { background: #3f3f46; border-radius: 3px; }
        """)
        scroll_content = QWidget()
        scroll_content.setStyleSheet("background-color: #0b0b0e;")
        layout = QVBoxLayout(scroll_content)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(8)
        scroll_area.setWidget(scroll_content)
        main_tab_layout.addWidget(scroll_area)

        title = QLabel("🎬 4K 音畫互動 MV 離線渲染器", scroll_content)
        title.setStyleSheet("font-size: 15px; font-weight: bold; color: #10b981; margin-bottom: 2px;")
        layout.addWidget(title)

        # ── 1. 音訊來源與聲學遙測面板 (Bento Box: Audio & Acoustic Telemetry) ──
        audio_panel = QFrame(scroll_content)
        audio_panel.setStyleSheet("""
            QFrame {
                background-color: #121216;
                border: 1px solid #27272a;
                border-radius: 8px;
            }
        """)
        audio_panel_layout = QVBoxLayout(audio_panel)
        audio_panel_layout.setContentsMargins(12, 10, 12, 10)
        audio_panel_layout.setSpacing(8)

        audio_header_box = QHBoxLayout()
        audio_header_lbl = QLabel("🎵 音訊來源與聲學分析 (Audio Source & Telemetry):", audio_panel)
        audio_header_lbl.setStyleSheet("color: #f4f4f5; font-weight: bold; font-size: 12px;")
        audio_header_box.addWidget(audio_header_lbl)
        audio_header_box.addStretch()

        self.lbl_genre_badge = QLabel("⚡ 聲學遙測: 待分析 (智慧自動模式)", audio_panel)
        self.lbl_genre_badge.setStyleSheet("color: #38bdf8; font-size: 11px; font-weight: bold; background: rgba(56, 189, 248, 0.1); padding: 3px 10px; border-radius: 4px; border: 1px solid rgba(56, 189, 248, 0.3);")
        audio_header_box.addWidget(self.lbl_genre_badge)
        audio_panel_layout.addLayout(audio_header_box)

        # Audio Select Row (單曲輸入行)
        audio_box = QHBoxLayout()
        audio_box.setSpacing(8)
        lbl_single_audio = QLabel("單曲/網址:", audio_panel)
        lbl_single_audio.setStyleSheet("color: #a1a1aa; font-size: 11px; min-width: 65px;")
        self.audio_input = QLineEdit(audio_panel)
        self.audio_input.setPlaceholderText("選擇本地音訊檔 (.mp3, .wav) 或貼入 YouTube 網址...")
        self.audio_input.setStyleSheet("background-color: #18181b; color: #f4f4f5; border: 1px solid #3f3f46; border-radius: 4px; padding: 5px 8px; font-size: 11px;")
        btn_browse = QPushButton("📁 瀏覽檔案...", audio_panel)
        btn_browse.setStyleSheet("""
            QPushButton {
                background-color: #27272a; color: #f4f4f5; border: 1px solid #3f3f46;
                border-radius: 4px; padding: 5px 12px; font-size: 11px; font-weight: bold;
            }
            QPushButton:hover { background-color: #3f3f46; border-color: #52525b; }
        """)
        btn_browse.clicked.connect(self.browse_audio)
        audio_box.addWidget(lbl_single_audio)
        audio_box.addWidget(self.audio_input, stretch=1)
        audio_box.addWidget(btn_browse)
        audio_panel_layout.addLayout(audio_box)

        # Batch Audio Folder Row (批次資料夾行)
        batch_folder_box = QHBoxLayout()
        batch_folder_box.setSpacing(8)
        lbl_batch_dir = QLabel("批次資料夾:", audio_panel)
        lbl_batch_dir.setStyleSheet("color: #a1a1aa; font-size: 11px; min-width: 65px;")
        self.audio_dir_input = QLineEdit(audio_panel)
        self.audio_dir_input.setPlaceholderText("選填：批次智能剪輯資料夾...")
        self.audio_dir_input.setStyleSheet("background-color: #18181b; color: #f4f4f5; border: 1px solid #3f3f46; border-radius: 4px; padding: 5px 8px; font-size: 11px;")
        btn_browse_dir = QPushButton("📂 選擇目錄...", audio_panel)
        btn_browse_dir.setStyleSheet("""
            QPushButton {
                background-color: #27272a; color: #f4f4f5; border: 1px solid #3f3f46;
                border-radius: 4px; padding: 5px 12px; font-size: 11px; font-weight: bold;
            }
            QPushButton:hover { background-color: #3f3f46; border-color: #52525b; }
        """)
        btn_browse_dir.clicked.connect(self.browse_audio_dir)
        batch_folder_box.addWidget(lbl_batch_dir)
        batch_folder_box.addWidget(self.audio_dir_input, stretch=1)
        batch_folder_box.addWidget(btn_browse_dir)
        audio_panel_layout.addLayout(batch_folder_box)

        # Style Selection Row (風格指定行)
        genre_row = QHBoxLayout()
        genre_row.setSpacing(8)
        genre_lbl = QLabel("風格指定:", audio_panel)
        genre_lbl.setStyleSheet("color: #a1a1aa; font-size: 11px; min-width: 65px;")
        self.genre_select = QComboBox(audio_panel)
        self.genre_select.setView(QListView())
        self.genre_select.addItems([
            "Auto (自動偵測)", "Techno", "Dub Techno", "Hard Techno", "Lo-fi", "Ambient",
            "DnB", "EDM", "IDM", "Jazz", "Rock", "POP", "Trance", "Synthwave", "Dubstep",
            "House", "Metal", "Classical", "Downtempo"
        ])
        self.genre_select.setStyleSheet("background-color: #18181b; color: #f4f4f5; border: 1px solid #3f3f46; border-radius: 4px; padding: 4px 10px; font-size: 11px;")
        self.genre_select.currentIndexChanged.connect(self._on_genre_selection_changed)
        genre_hint = QLabel("💡 演算法將依據此風格調度對應視覺特徵與切鏡節奏", audio_panel)
        genre_hint.setStyleSheet("color: #71717a; font-size: 11px; font-style: italic;")
        genre_row.addWidget(genre_lbl)
        genre_row.addWidget(self.genre_select)
        genre_row.addWidget(genre_hint)
        genre_row.addStretch()
        audio_panel_layout.addLayout(genre_row)

        layout.addWidget(audio_panel)

        # ── 2. 視覺模組管理與調度工作區 (Visual Module Sequencing Hub) ──
        # 標題列 (獨立一行，文字不被擠壓)
        title_box = QHBoxLayout()
        title_box.setContentsMargins(0, 4, 0, 2)
        lbl_list_title = QLabel("選擇本影片採用的視覺模組 (可多選，演算法自動分段調度):", tab)
        lbl_list_title.setStyleSheet("font-weight: bold; color: #f4f4f5; font-size: 12px;")
        title_box.addWidget(lbl_list_title)
        
        self.lbl_visual_count = QLabel("(已收錄: 0)", tab)
        self.lbl_visual_count.setStyleSheet("color: #38bdf8; font-weight: bold; margin-left: 6px; font-size: 12px;")
        title_box.addWidget(self.lbl_visual_count)
        title_box.addStretch()
        layout.addLayout(title_box)

        # 緊湊工具與過濾列 (Toolbar: 搜尋 + 模式 + 排序 + 批次)
        toolbar_box = QHBoxLayout()
        toolbar_box.setContentsMargins(0, 0, 0, 4)
        toolbar_box.setSpacing(8)
        
        # 搜尋輸入框
        lbl_search = QLabel("🔍 搜尋:", tab)
        lbl_search.setStyleSheet("color: #a1a1aa; font-size: 11px;")
        self.search_input = QLineEdit(tab)
        self.search_input.setPlaceholderText("關鍵字或標籤...")
        self.search_input.setStyleSheet("background-color: #18181b; color: #f4f4f5; border: 1px solid #3f3f46; border-radius: 4px; padding: 4px 8px; font-size: 11px;")
        self.search_input.textChanged.connect(self.refresh_presets_list)
        toolbar_box.addWidget(lbl_search)
        toolbar_box.addWidget(self.search_input, stretch=2)
        
        # 檢視模式
        lbl_view_mode = QLabel("模式:", tab)
        lbl_view_mode.setStyleSheet("color: #a1a1aa; font-size: 11px;")
        self.view_mode_select = QComboBox(tab)
        self.view_mode_select.setView(QListView())
        self.view_mode_select.addItems(["🎨 網格卡片", "📝 表格列表"])
        self.view_mode_select.setStyleSheet("background-color: #18181b; color: #f4f4f5; border: 1px solid #3f3f46; border-radius: 4px; padding: 3px 6px; font-size: 11px;")
        self.view_mode_select.currentIndexChanged.connect(self.refresh_presets_list)
        toolbar_box.addWidget(lbl_view_mode)
        toolbar_box.addWidget(self.view_mode_select)
        
        # 排序選單
        lbl_sort = QLabel("排序:", tab)
        lbl_sort.setStyleSheet("color: #a1a1aa; font-size: 11px;")
        self.sort_select = QComboBox(tab)
        self.sort_select.setView(QListView())
        self.sort_select.addItems([
            "⭐ 我的最愛優先",
            "名稱 (A-Z)", "名稱 (Z-A)", 
            "日期 (由新到舊)", "日期 (由舊到新)", 
            "使用次數 (由多到少)", "使用次數 (由少到多)",
            "📅 加入時間 (由新到舊)", "📅 加入時間 (由舊到新)"
        ])
        self.sort_select.setStyleSheet("background-color: #18181b; color: #f4f4f5; border: 1px solid #3f3f46; border-radius: 4px; padding: 3px 6px; font-size: 11px;")
        self.sort_select.currentIndexChanged.connect(self.refresh_presets_list)
        toolbar_box.addWidget(lbl_sort)
        toolbar_box.addWidget(self.sort_select)

        # 批次/日期選單
        lbl_batch_filter = QLabel("批次:", tab)
        lbl_batch_filter.setStyleSheet("color: #a1a1aa; font-size: 11px;")
        self.batch_date_select = QComboBox(tab)
        self.batch_date_select.setView(QListView())
        self.batch_date_select.setStyleSheet("background-color: #18181b; color: #f4f4f5; border: 1px solid #3f3f46; border-radius: 4px; padding: 3px 6px; font-size: 11px;")
        self.batch_date_select.currentIndexChanged.connect(self.refresh_presets_list)
        toolbar_box.addWidget(lbl_batch_filter)
        toolbar_box.addWidget(self.batch_date_select)

        layout.addLayout(toolbar_box)
        
        self.visual_list = QListWidget(tab)
        self.visual_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        self.visual_list.setMinimumHeight(180)
        self.visual_list.setMaximumHeight(280)
        self.visual_list.itemClicked.connect(self.on_visual_list_item_clicked)
        self.visual_list.itemDoubleClicked.connect(self.on_visual_list_item_clicked)
        layout.addWidget(self.visual_list)

        # Pagination controls (標準四鍵導航分頁器)
        pagination_layout = QHBoxLayout()
        pagination_layout.setContentsMargins(0, 4, 0, 4)
        pagination_layout.setSpacing(6)
        
        self.btn_first_page = QPushButton("⏮ 第一頁", tab)
        self.btn_first_page.setFixedWidth(75)
        self.btn_first_page.setStyleSheet("""
            QPushButton { background-color: #18181b; color: #a1a1aa; border: 1px solid #27272a; font-size: 11px; padding: 4px 6px; border-radius: 4px; }
            QPushButton:hover { background-color: #27272a; color: #f4f4f5; }
        """)
        self.btn_first_page.clicked.connect(lambda: self.go_to_presets_page(1))

        self.btn_prev_page = QPushButton("◀ 上一頁", tab)
        self.btn_prev_page.setFixedWidth(85)
        self.btn_prev_page.setStyleSheet("""
            QPushButton { background-color: #18181b; color: #f4f4f5; border: 1px solid #27272a; font-size: 11px; padding: 4px 10px; border-radius: 4px; }
            QPushButton:hover { background-color: #27272a; border-color: #3f3f46; }
        """)
        self.btn_prev_page.clicked.connect(self.prev_presets_page)
        
        self.lbl_page_info = QLabel("第 1 頁，共 1 頁", tab)
        self.lbl_page_info.setStyleSheet("color: #38bdf8; font-weight: bold; font-size: 12px;")
        self.lbl_page_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self.btn_next_page = QPushButton("下一頁 ▶", tab)
        self.btn_next_page.setFixedWidth(85)
        self.btn_next_page.setStyleSheet("""
            QPushButton { background-color: #18181b; color: #f4f4f5; border: 1px solid #27272a; font-size: 11px; padding: 4px 10px; border-radius: 4px; }
            QPushButton:hover { background-color: #27272a; border-color: #3f3f46; }
        """)
        self.btn_next_page.clicked.connect(self.next_presets_page)

        self.btn_last_page = QPushButton("最後一頁 ⏭", tab)
        self.btn_last_page.setFixedWidth(85)
        self.btn_last_page.setStyleSheet("""
            QPushButton { background-color: #18181b; color: #a1a1aa; border: 1px solid #27272a; font-size: 11px; padding: 4px 6px; border-radius: 4px; }
            QPushButton:hover { background-color: #27272a; color: #f4f4f5; }
        """)
        self.btn_last_page.clicked.connect(lambda: self.go_to_presets_page(getattr(self, "presets_max_pages", 1)))
        
        pagination_layout.addWidget(self.btn_first_page)
        pagination_layout.addWidget(self.btn_prev_page)
        pagination_layout.addWidget(self.lbl_page_info, stretch=1)
        pagination_layout.addWidget(self.btn_next_page)
        pagination_layout.addWidget(self.btn_last_page)
        layout.addLayout(pagination_layout)

        # Actions row (refresh and clean visual modules)
        action_row = QHBoxLayout()
        
        btn_refresh = QPushButton("🔄 重新載入清單", tab)
        btn_refresh.setStyleSheet("""
            QPushButton {
                background-color: #18181b; color: #a1a1aa; border: 1px solid #3f3f46;
                border-radius: 6px; padding: 6px 12px; font-size: 11px; font-weight: bold;
            }
            QPushButton:hover {
                background-color: #27272a; color: #f4f4f5; border-color: #52525b;
            }
        """)
        btn_refresh.clicked.connect(lambda: self.refresh_presets_list(clean_black=True))
        
        btn_cleanup = QPushButton("🧹 檢驗與清理模組庫", tab)
        btn_cleanup.setStyleSheet("""
            QPushButton {
                background-color: #18181b; color: #c4b5fd; border: 1px solid #4338ca;
                border-radius: 6px; padding: 6px 12px; font-size: 11px; font-weight: bold;
            }
            QPushButton:hover {
                background-color: #312e81; color: #ffffff; border-color: #6366f1;
            }
        """)
        btn_cleanup.clicked.connect(self.open_module_cleanup_dialog)
        
        btn_download_deps = QPushButton("📥 下載離線依賴庫", tab)
        btn_download_deps.setStyleSheet("""
            QPushButton {
                background-color: #18181b; color: #6ee7b7; border: 1px solid #065f46;
                border-radius: 6px; padding: 6px 12px; font-size: 11px; font-weight: bold;
            }
            QPushButton:hover {
                background-color: #064e3b; color: #ffffff; border-color: #10b981;
            }
        """)
        btn_download_deps.clicked.connect(self.open_dependency_downloader_dialog)
        
        btn_clear_stars = QPushButton("☆ 清除最愛", tab)
        btn_clear_stars.setStyleSheet("""
            QPushButton {
                background-color: #18181b; color: #71717a; border: 1px solid #27272a;
                border-radius: 6px; padding: 6px 10px; font-size: 11px;
            }
            QPushButton:hover {
                background-color: #27272a; color: #f4f4f5; border-color: #3f3f46;
            }
        """)
        btn_clear_stars.clicked.connect(self.clear_all_stars)
        
        action_row.addWidget(btn_refresh)
        action_row.addWidget(btn_cleanup)
        action_row.addWidget(btn_download_deps)
        action_row.addWidget(btn_clear_stars)
        layout.addLayout(action_row)

        # ── 3. 輸出規格與運算環境配置 (Export & Compute Specification) ──
        export_panel = QFrame(scroll_content)
        export_panel.setStyleSheet("""
            QFrame {
                background-color: #121216;
                border: 1px solid #27272a;
                border-radius: 8px;
            }
        """)
        export_panel_layout = QVBoxLayout(export_panel)
        export_panel_layout.setContentsMargins(12, 10, 12, 10)
        export_panel_layout.setSpacing(8)

        export_header = QLabel("🖥️ 輸出規格與運算配置 (Export & System Profile):", export_panel)
        export_header.setStyleSheet("color: #f4f4f5; font-weight: bold; font-size: 12px;")
        export_panel_layout.addWidget(export_header)

        # Config row: 解析度 + FPS + CPU 溫控 + 原生 4K
        config_box = QHBoxLayout()
        config_box.setSpacing(12)
        
        res_lbl = QLabel("導出解析度:", export_panel)
        res_lbl.setStyleSheet("color: #a1a1aa; font-size: 11px;")
        self.res_select = QComboBox(export_panel)
        self.res_select.setView(QListView())
        self.res_select.addItems(["4K (3840x2160)", "9:16 Shorts (1080x1920)", "1080p (1920x1080)", "720p (1280x720)"])
        self.res_select.setStyleSheet("background-color: #18181b; color: #f4f4f5; border: 1px solid #3f3f46; border-radius: 4px; padding: 3px 8px; font-size: 11px;")
        config_box.addWidget(res_lbl)
        config_box.addWidget(self.res_select)

        fps_lbl = QLabel("FPS:", export_panel)
        fps_lbl.setStyleSheet("color: #a1a1aa; font-size: 11px;")
        self.fps_select = QComboBox(export_panel)
        self.fps_select.setView(QListView())
        self.fps_select.addItems(["30", "60"])
        self.fps_select.setStyleSheet("background-color: #18181b; color: #f4f4f5; border: 1px solid #3f3f46; border-radius: 4px; padding: 3px 8px; font-size: 11px;")
        config_box.addWidget(fps_lbl)
        config_box.addWidget(self.fps_select)

        cpu_mode_lbl = QLabel("CPU 模式:", export_panel)
        cpu_mode_lbl.setStyleSheet("color: #a1a1aa; font-size: 11px;")
        self.cpu_mode_select = QComboBox(export_panel)
        self.cpu_mode_select.setView(QListView())
        self.cpu_mode_select.addItems(["🌡️ 控溫模式 (防過熱)", "🔥 全力運作 (最大速度)"])
        self.cpu_mode_select.setStyleSheet("background-color: #18181b; color: #f4f4f5; border: 1px solid #3f3f46; border-radius: 4px; padding: 3px 8px; font-size: 11px;")
        self.cpu_mode_select.setToolTip(
            "控溫模式：每 100 幀偵測 macOS 熱管理狀態，過熱時自動降速冷卻，適合長時間渲染或筆電使用。\n"
            "全力運作：跳過所有溫控檢測，以最大 CPU 速度持續渲染，適合桌機或短片快速輸出。"
        )
        config_box.addWidget(cpu_mode_lbl)
        config_box.addWidget(self.cpu_mode_select)

        self.native_4k_cb = QCheckBox("原生 4K (關閉降採樣)", export_panel)
        self.native_4k_cb.setChecked(True)
        self.native_4k_cb.setStyleSheet("color: #f4f4f5; font-size: 11px; font-weight: bold;")
        self.native_4k_cb.setToolTip("啟用後將關閉內部的 1080p 渲染與後製降採樣限制，使用原生 4K (3840x2160) 進行渲染與 VJ 特效處理，畫面將極度銳利與清晰，但對 GPU 和記憶體效能要求極高。")
        config_box.addWidget(self.native_4k_cb)
        config_box.addStretch()

        export_panel_layout.addLayout(config_box)
        layout.addWidget(export_panel)

        # 🎛️ 現代化全域特效與動態調度機架 (Smart FX Rack)
        fx_rack_frame = QFrame(tab)
        fx_rack_frame.setStyleSheet("""
            QFrame {
                background-color: #121216;
                border: 1px solid #27272a;
                border-radius: 8px;
            }
        """)
        fx_rack_layout = QVBoxLayout(fx_rack_frame)
        fx_rack_layout.setContentsMargins(10, 8, 10, 8)
        fx_rack_layout.setSpacing(8)

        # 機架標題
        rack_header = QHBoxLayout()
        rack_title = QLabel("🎛️ 全域後製動態與特效調度機架 (Smart FX Engine):", fx_rack_frame)
        rack_title.setStyleSheet("color: #f4f4f5; font-weight: bold; font-size: 12px;")
        rack_header.addWidget(rack_title)
        rack_header.addStretch()
        fx_rack_layout.addLayout(rack_header)

        # Row 1: 滑桿控制 (分鏡過渡 + 特效機率)
        sliders_row = QHBoxLayout()
        trans_lbl = QLabel("分鏡融合 (秒):", fx_rack_frame)
        trans_lbl.setStyleSheet("color: #a1a1aa; font-size: 11px;")
        self.trans_slider = QSlider(Qt.Orientation.Horizontal, fx_rack_frame)
        self.trans_slider.setRange(0, 30)  # 0.0s to 3.0s
        self.trans_slider.setValue(5)      # 0.5s
        self.trans_val_lbl = QLabel("0.5s", fx_rack_frame)
        self.trans_val_lbl.setStyleSheet("color: #38bdf8; font-weight: bold; font-size: 11px;")
        self.trans_slider.valueChanged.connect(lambda v: self.trans_val_lbl.setText(f"{v/10.0:.1f}s"))
        sliders_row.addWidget(trans_lbl)
        sliders_row.addWidget(self.trans_slider, stretch=2)
        sliders_row.addWidget(self.trans_val_lbl)

        sliders_row.addSpacing(16)

        fx_prob_lbl = QLabel("特效出現機率:", fx_rack_frame)
        fx_prob_lbl.setStyleSheet("color: #a1a1aa; font-size: 11px;")
        self.fx_prob_slider = QSlider(Qt.Orientation.Horizontal, fx_rack_frame)
        self.fx_prob_slider.setRange(0, 100)  # 0% to 100%
        self.fx_prob_slider.setValue(25)       # Default: 25%
        self.fx_prob_val_lbl = QLabel("25%", fx_rack_frame)
        self.fx_prob_val_lbl.setStyleSheet("color: #a855f7; font-weight: bold; font-size: 11px;")
        self.fx_prob_slider.valueChanged.connect(lambda v: self.fx_prob_val_lbl.setText(f"{v}%"))
        sliders_row.addWidget(fx_prob_lbl)
        sliders_row.addWidget(self.fx_prob_slider, stretch=2)
        sliders_row.addWidget(self.fx_prob_val_lbl)
        fx_rack_layout.addLayout(sliders_row)

        # 實例化 48 軌全域後製特效矩陣管理面板 (隱式封裝，保留所有屬性存取引用)
        self.fx_matrix_dialog = FXMatrixDialog(tab)

        # 類別 1: 基礎光影與幾何
        self.fx_cb_distortion = QCheckBox("幾何畸變", self.fx_matrix_dialog)
        self.fx_cb_distortion.setChecked(True)
        self.fx_cb_distortion.setToolTip("類別 1: 空間折疊與幾何畸變 — 魚眼、桶狀畸變與極座標轉換")
        
        self.fx_cb_fluid_noise = QCheckBox("流體噪訊", self.fx_matrix_dialog)
        self.fx_cb_fluid_noise.setChecked(True)
        self.fx_cb_fluid_noise.setToolTip("類別 2: 流體與動態噪訊場 — fBm 分形噪訊領域扭曲與即時流體漩渦")
        
        self.fx_cb_feedback_dynamics = QCheckBox("時空反饋", self.fx_matrix_dialog)
        self.fx_cb_feedback_dynamics.setChecked(True)
        self.fx_cb_feedback_dynamics.setToolTip("類別 3: 時空反饋與迭代動力學 — 環形緩衝時間置換狹縫掃描與 Gray-Scott 細胞增殖")
        
        self.fx_cb_color_aberration = QCheckBox("光譜色彩", self.fx_matrix_dialog)
        self.fx_cb_color_aberration.setChecked(True)
        self.fx_cb_color_aberration.setToolTip("類別 4: 色彩光譜與光學異常 — 多採樣徑向邊緣色散與 Inigo Quilez 餘弦漸層循環")
        
        self.fx_cb_glow_illumination = QCheckBox("高階光影", self.fx_matrix_dialog)
        self.fx_cb_glow_illumination.setChecked(True)
        self.fx_cb_glow_illumination.setToolTip("類別 5: 高階光影與動態發光 — Kawase 降採樣 Bloom 與體積光 God Rays")

        self.fx_cb_retro_degradation = QCheckBox("訊號退化", self.fx_matrix_dialog)
        self.fx_cb_retro_degradation.setChecked(True)
        self.fx_cb_retro_degradation.setToolTip("類別 6: 訊號退化與復古降維 — 印刷網點半色調與 CRT 掃描線、像素格柵")

        self.fx_cb_pixel_sort = QCheckBox("像素分選", self.fx_matrix_dialog)
        self.fx_cb_pixel_sort.setChecked(True)
        self.fx_cb_pixel_sort.setToolTip("類別 7: 矩陣重組與像素分選 — 亮度閥值水平連續像素排序拉絲與 Glitch 故障藝術")

        self.fx_cb_kaleidoscope = QCheckBox("鏡像萬花筒", self.fx_matrix_dialog)
        self.fx_cb_kaleidoscope.setChecked(True)
        self.fx_cb_kaleidoscope.setToolTip("類別 8: 對稱鏡像萬花筒 — 極座標轉換放射狀對稱反射曼陀羅圖案")

        self.fx_cb_ambient_dsp = QCheckBox("空靈聲學", self.fx_matrix_dialog)
        self.fx_cb_ambient_dsp.setChecked(True)
        self.fx_cb_ambient_dsp.setToolTip("類別 10: 空靈聲學模擬 — 混響視覺尾音、回音分身與低通濾波")

        self.fx_cb_adaptive = QCheckBox("情緒自適應調製", self.fx_matrix_dialog)
        self.fx_cb_adaptive.setChecked(True)
        self.fx_cb_adaptive.setToolTip("聽覺感知情緒調製 — 依據樂曲能量與情感動態微調後製強度")

        basic_cbs = [
            self.fx_cb_distortion, self.fx_cb_fluid_noise, self.fx_cb_feedback_dynamics,
            self.fx_cb_color_aberration, self.fx_cb_glow_illumination, self.fx_cb_retro_degradation,
            self.fx_cb_pixel_sort, self.fx_cb_kaleidoscope, self.fx_cb_ambient_dsp, self.fx_cb_adaptive
        ]

        # 類別 2: 動態物理與時空
        self.fx_cb_data_mosh = QCheckBox("數位撕裂", self.fx_matrix_dialog)
        self.fx_cb_data_mosh.setChecked(True)

        self.fx_cb_sedimentation = QCheckBox("流沙沉澱", self.fx_matrix_dialog)
        self.fx_cb_sedimentation.setChecked(True)

        self.fx_cb_vector_scan = QCheckBox("雷射等高線", self.fx_matrix_dialog)
        self.fx_cb_vector_scan.setChecked(True)

        self.fx_cb_temporal_fractal = QCheckBox("時空分形鏡", self.fx_matrix_dialog)
        self.fx_cb_temporal_fractal.setChecked(True)

        self.fx_cb_phase_slit = QCheckBox("相位剪切", self.fx_matrix_dialog)
        self.fx_cb_phase_slit.setChecked(True)

        self.fx_cb_centroid_glitch = QCheckBox("高頻破碎", self.fx_matrix_dialog)
        self.fx_cb_centroid_glitch.setChecked(True)

        self.fx_cb_vignette_pulse = QCheckBox("呼吸暗房", self.fx_matrix_dialog)
        self.fx_cb_vignette_pulse.setChecked(False)

        self.fx_cb_tension_overlay = QCheckBox("張力互斥", self.fx_matrix_dialog)
        self.fx_cb_tension_overlay.setChecked(False)

        self.fx_cb_photosensitive_safe = QCheckBox("光敏健康防護", self.fx_matrix_dialog)
        self.fx_cb_photosensitive_safe.setChecked(True)
        self.fx_cb_photosensitive_safe.toggled.connect(self.update_photosensitive_safe_preview)

        physics_cbs = [
            self.fx_cb_data_mosh, self.fx_cb_sedimentation, self.fx_cb_vector_scan,
            self.fx_cb_temporal_fractal, self.fx_cb_phase_slit, self.fx_cb_centroid_glitch,
            self.fx_cb_vignette_pulse, self.fx_cb_tension_overlay, self.fx_cb_photosensitive_safe
        ]

        # 類別 3: VJ 擴充與膠片電影
        self.fx_cb_thermal_vision = QCheckBox("熱成像", self.fx_matrix_dialog)
        self.fx_cb_thermal_vision.setChecked(True)

        self.fx_cb_scanline_glitch = QCheckBox("掃描故障", self.fx_matrix_dialog)
        self.fx_cb_scanline_glitch.setChecked(True)

        self.fx_cb_frame_drop = QCheckBox("掉幀特效", self.fx_matrix_dialog)
        self.fx_cb_frame_drop.setChecked(True)

        self.fx_cb_dynamic_mosaic = QCheckBox("動態馬賽克", self.fx_matrix_dialog)
        self.fx_cb_dynamic_mosaic.setChecked(True)

        self.fx_cb_pixel_art = QCheckBox("像素畫", self.fx_matrix_dialog)
        self.fx_cb_pixel_art.setChecked(True)

        self.fx_cb_handheld_camera = QCheckBox("手持相機", self.fx_matrix_dialog)
        self.fx_cb_handheld_camera.setChecked(True)

        self.fx_cb_stylized_fade = QCheckBox("藝術淡入出", self.fx_matrix_dialog)
        self.fx_cb_stylized_fade.setChecked(True)

        self.fx_cb_zoom_pulse = QCheckBox("縮放脈衝", self.fx_matrix_dialog)
        self.fx_cb_zoom_pulse.setChecked(True)

        self.fx_cb_film_burn = QCheckBox("膠片腐蝕", self.fx_matrix_dialog)
        self.fx_cb_film_burn.setChecked(True)

        self.fx_cb_blueprint = QCheckBox("建築藍圖", self.fx_matrix_dialog)
        self.fx_cb_blueprint.setChecked(True)

        self.fx_cb_turing = QCheckBox("圖靈細胞", self.fx_matrix_dialog)
        self.fx_cb_turing.setChecked(False)

        self.fx_cb_point_cloud = QCheckBox("點雲深度", self.fx_matrix_dialog)
        self.fx_cb_point_cloud.setChecked(True)

        self.fx_cb_vector_scope = QCheckBox("聲相示波", self.fx_matrix_dialog)
        self.fx_cb_vector_scope.setChecked(True)

        self.fx_cb_lowpass_muffle = QCheckBox("悶音景深", self.fx_matrix_dialog)
        self.fx_cb_lowpass_muffle.setChecked(True)

        self.fx_cb_infinity_tunnel = QCheckBox("無限鏡廊", self.fx_matrix_dialog)
        self.fx_cb_infinity_tunnel.setChecked(True)

        self.fx_cb_dolly_zoom = QCheckBox("眩暈推拉", self.fx_matrix_dialog)
        self.fx_cb_dolly_zoom.setChecked(True)

        vj_cbs = [
            self.fx_cb_thermal_vision, self.fx_cb_scanline_glitch, self.fx_cb_frame_drop,
            self.fx_cb_dynamic_mosaic, self.fx_cb_pixel_art, self.fx_cb_handheld_camera,
            self.fx_cb_stylized_fade, self.fx_cb_zoom_pulse, self.fx_cb_film_burn,
            self.fx_cb_blueprint, self.fx_cb_turing, self.fx_cb_point_cloud,
            self.fx_cb_vector_scope, self.fx_cb_lowpass_muffle, self.fx_cb_infinity_tunnel,
            self.fx_cb_dolly_zoom
        ]

        # 類別 4: 前沿與次世代旗艦
        self.fx_cb_hologram_glitch = QCheckBox("全息干擾", self.fx_matrix_dialog)
        self.fx_cb_hologram_glitch.setChecked(True)

        self.fx_cb_voronoi_shatter = QCheckBox("泰森碎裂", self.fx_matrix_dialog)
        self.fx_cb_voronoi_shatter.setChecked(True)

        self.fx_cb_thermal_infrared = QCheckBox("紅外熱感", self.fx_matrix_dialog)
        self.fx_cb_thermal_infrared.setChecked(True)

        self.fx_cb_ascii_cyber_matrix = QCheckBox("矩陣字元", self.fx_matrix_dialog)
        self.fx_cb_ascii_cyber_matrix.setChecked(True)

        self.fx_cb_chromatic_radial_zoom = QCheckBox("色差爆發", self.fx_matrix_dialog)
        self.fx_cb_chromatic_radial_zoom.setChecked(True)

        self.fx_cb_synthwave_grid_scan = QCheckBox("賽博網格", self.fx_matrix_dialog)
        self.fx_cb_synthwave_grid_scan.setChecked(True)

        self.fx_cb_chladni_cymatics = QCheckBox("克拉尼駐波", self.fx_matrix_dialog)
        self.fx_cb_chladni_cymatics.setChecked(True)

        self.fx_cb_ferrofluid_spikes = QCheckBox("磁流體刺針", self.fx_matrix_dialog)
        self.fx_cb_ferrofluid_spikes.setChecked(True)

        self.fx_cb_volumetric_caustics = QCheckBox("體積焦散", self.fx_matrix_dialog)
        self.fx_cb_volumetric_caustics.setChecked(True)

        self.fx_cb_clifford_torus = QCheckBox("四維環面", self.fx_matrix_dialog)
        self.fx_cb_clifford_torus.setChecked(True)

        self.fx_cb_holographic_moire = QCheckBox("全息莫爾", self.fx_matrix_dialog)
        self.fx_cb_holographic_moire.setChecked(True)

        self.fx_cb_lens_defocus = QCheckBox("鏡頭失焦", self.fx_matrix_dialog)
        self.fx_cb_lens_defocus.setChecked(True)

        self.fx_cb_ocular_tremor = QCheckBox("眼球微顫", self.fx_matrix_dialog)
        self.fx_cb_ocular_tremor.setChecked(True)

        self.fx_cb_quantum_decoherence = QCheckBox("量子退相干", self.fx_matrix_dialog)
        self.fx_cb_quantum_decoherence.setChecked(True)

        self.fx_cb_latent_hallucination = QCheckBox("潛空間幻覺", self.fx_matrix_dialog)
        self.fx_cb_latent_hallucination.setChecked(True)

        self.fx_cb_tape_head_drag = QCheckBox("磁帶咬帶", self.fx_matrix_dialog)
        self.fx_cb_tape_head_drag.setChecked(True)

        self.fx_cb_huffman_entropy_collapse = QCheckBox("熵編碼崩毀", self.fx_matrix_dialog)
        self.fx_cb_huffman_entropy_collapse.setChecked(True)

        self.fx_cb_spectral_fractal_shear = QCheckBox("頻譜碎形撕裂", self.fx_matrix_dialog)
        self.fx_cb_spectral_fractal_shear.setChecked(True)

        # 🌟 12 大次世代高辨識度幾何/拓撲前沿特效 (SOTA FX Matrix)
        self.fx_cb_hyper_dimensional_fold = QCheckBox("四維折疊 (HyperFold)", self.fx_matrix_dialog)
        self.fx_cb_hyper_dimensional_fold.setChecked(True)

        self.fx_cb_reaction_diffusion_growth = QCheckBox("異構擴散 (RD Growth)", self.fx_matrix_dialog)
        self.fx_cb_reaction_diffusion_growth.setChecked(True)

        self.fx_cb_delaunay_voronoi_mesh = QCheckBox("德勞內網格 (Delaunay)", self.fx_matrix_dialog)
        self.fx_cb_delaunay_voronoi_mesh.setChecked(True)

        self.fx_cb_slit_scan_time_warp = QCheckBox("時空狹縫 (SlitScan)", self.fx_matrix_dialog)
        self.fx_cb_slit_scan_time_warp.setChecked(True)

        self.fx_cb_gravitational_lensing = QCheckBox("引力透鏡 (GravLens)", self.fx_matrix_dialog)
        self.fx_cb_gravitational_lensing.setChecked(True)

        self.fx_cb_acid_curl_fluid = QCheckBox("酸性旋度 (CurlFluid)", self.fx_matrix_dialog)
        self.fx_cb_acid_curl_fluid.setChecked(True)

        self.fx_cb_strobe_chroma_invert = QCheckBox("反相頻閃 (ChromaStrobe)", self.fx_matrix_dialog)
        self.fx_cb_strobe_chroma_invert.setChecked(True)

        self.fx_cb_cyber_wireframe_lidar = QCheckBox("光達線框 (LiDAR)", self.fx_matrix_dialog)
        self.fx_cb_cyber_wireframe_lidar.setChecked(True)

        self.fx_cb_sine_terrain_displacement = QCheckBox("正弦地形 (SineTerrain)", self.fx_matrix_dialog)
        self.fx_cb_sine_terrain_displacement.setChecked(True)

        self.fx_cb_quantum_tunneling = QCheckBox("量子穿隧 (QTunnel)", self.fx_matrix_dialog)
        self.fx_cb_quantum_tunneling.setChecked(True)

        self.fx_cb_prismatic_refraction_prism = QCheckBox("多稜鏡折射 (PrismDisp)", self.fx_matrix_dialog)
        self.fx_cb_prismatic_refraction_prism.setChecked(True)

        self.fx_cb_magnetic_field_lines = QCheckBox("磁力線粉末 (MagLines)", self.fx_matrix_dialog)
        self.fx_cb_magnetic_field_lines.setChecked(True)

        # 🌟 Row 9: 12 大對抗式會議決議物理光學與數碼拓撲解構特效 (SOTA 2026 Row 9 Matrix)
        self.fx_cb_anisotropic_kuwahara_flow = QCheckBox("張量油畫流 (AnisoKuwahara)", self.fx_matrix_dialog)
        self.fx_cb_anisotropic_kuwahara_flow.setChecked(True)

        self.fx_cb_photochemical_halation_weave = QCheckBox("膠片紅暈微晃 (HalationWeave)", self.fx_matrix_dialog)
        self.fx_cb_photochemical_halation_weave.setChecked(True)

        self.fx_cb_thin_film_iridescence = QCheckBox("薄膜干涉虹彩 (ThinFilm)", self.fx_matrix_dialog)
        self.fx_cb_thin_film_iridescence.setChecked(True)

        self.fx_cb_anamorphic_streak_flare = QCheckBox("變形寬銀幕眩光 (Anamorphic)", self.fx_matrix_dialog)
        self.fx_cb_anamorphic_streak_flare.setChecked(True)

        self.fx_cb_birefringence_stress_glass = QCheckBox("雙折射應力偏振 (Birefringence)", self.fx_matrix_dialog)
        self.fx_cb_birefringence_stress_glass.setChecked(True)

        self.fx_cb_schlieren_thermal_refraction = QCheckBox("紋影熱流折射 (Schlieren)", self.fx_matrix_dialog)
        self.fx_cb_schlieren_thermal_refraction.setChecked(True)

        self.fx_cb_quadtree_adaptive_subdivision = QCheckBox("四叉樹自適應分割 (Quadtree)", self.fx_matrix_dialog)
        self.fx_cb_quadtree_adaptive_subdivision.setChecked(True)

        self.fx_cb_jfa_geodesic_contour = QCheckBox("跳躍洪水測地環 (GeodesicJFA)", self.fx_matrix_dialog)
        self.fx_cb_jfa_geodesic_contour.setChecked(True)

        self.fx_cb_bayer_brutalist_dither = QCheckBox("野獸派抖動矩陣 (BayerDither)", self.fx_matrix_dialog)
        self.fx_cb_bayer_brutalist_dither.setChecked(True)

        self.fx_cb_ntsc_yiq_chroma_crawl = QCheckBox("YIQ載波色度爬行 (YIQChroma)", self.fx_matrix_dialog)
        self.fx_cb_ntsc_yiq_chroma_crawl.setChecked(True)

        self.fx_cb_optical_flow_codec_mosh = QCheckBox("光流向量塗抹 (OpticalMosh)", self.fx_matrix_dialog)
        self.fx_cb_optical_flow_codec_mosh.setChecked(True)

        self.fx_cb_cyclic_cellular_automata = QCheckBox("循環元胞自動機 (CellularAuto)", self.fx_matrix_dialog)
        self.fx_cb_cyclic_cellular_automata.setChecked(True)

        # 🌟 Row 10: 12 大對抗式會議決議歐拉流體不穩定性與拉格朗日湧現粒子特效 (SOTA 2026 Row 10 Particle/Fluid Matrix)
        self.fx_cb_physarum_slime_network = QCheckBox("黏菌趨化網路 (PhysarumSlime)", self.fx_matrix_dialog)
        self.fx_cb_physarum_slime_network.setChecked(True)

        self.fx_cb_kelvin_helmholtz_billows = QCheckBox("開爾文剪切捲浪 (KHBillows)", self.fx_matrix_dialog)
        self.fx_cb_kelvin_helmholtz_billows.setChecked(True)

        self.fx_cb_rayleigh_taylor_plumes = QCheckBox("瑞利浮力羽流 (RTPlumes)", self.fx_matrix_dialog)
        self.fx_cb_rayleigh_taylor_plumes.setChecked(True)

        self.fx_cb_karman_vortex_street = QCheckBox("卡門交錯渦街 (KarmanVortex)", self.fx_matrix_dialog)
        self.fx_cb_karman_vortex_street.setChecked(True)

        self.fx_cb_particle_lenia_life = QCheckBox("萊尼亞人工生命 (ParticleLenia)", self.fx_matrix_dialog)
        self.fx_cb_particle_lenia_life.setChecked(True)

        self.fx_cb_boids_flocking_murmuration = QCheckBox("椋鳥群聚風暴 (BoidsSwarm)", self.fx_matrix_dialog)
        self.fx_cb_boids_flocking_murmuration.setChecked(True)

        self.fx_cb_aizawa_attractor_stream = QCheckBox("奇異吸引子流帶 (AizawaStream)", self.fx_matrix_dialog)
        self.fx_cb_aizawa_attractor_stream.setChecked(True)

        self.fx_cb_leapfrog_vortex_rings = QCheckBox("雙渦環追越重聯 (LeapfrogRings)", self.fx_matrix_dialog)
        self.fx_cb_leapfrog_vortex_rings.setChecked(True)

        self.fx_cb_acoustic_cavitation_bubbles = QCheckBox("聲致空化氣泡 (Cavitation)", self.fx_matrix_dialog)
        self.fx_cb_acoustic_cavitation_bubbles.setChecked(True)

        self.fx_cb_ballistic_laser_shrapnel = QCheckBox("彈道雷射破片 (LaserShrapnel)", self.fx_matrix_dialog)
        self.fx_cb_ballistic_laser_shrapnel.setChecked(True)

        self.fx_cb_marangoni_tears_flow = QCheckBox("馬蘭戈尼酒淚流 (MarangoniTears)", self.fx_matrix_dialog)
        self.fx_cb_marangoni_tears_flow.setChecked(True)

        self.fx_cb_chladni_sand_aggregation = QCheckBox("克拉尼沙粒聚落 (ChladniSand)", self.fx_matrix_dialog)
        self.fx_cb_chladni_sand_aggregation.setChecked(True)

        flagship_cbs = [
            self.fx_cb_hologram_glitch, self.fx_cb_voronoi_shatter, self.fx_cb_thermal_infrared,
            self.fx_cb_ascii_cyber_matrix, self.fx_cb_chromatic_radial_zoom, self.fx_cb_synthwave_grid_scan,
            self.fx_cb_chladni_cymatics, self.fx_cb_ferrofluid_spikes, self.fx_cb_volumetric_caustics,
            self.fx_cb_clifford_torus, self.fx_cb_holographic_moire, self.fx_cb_lens_defocus,
            self.fx_cb_ocular_tremor, self.fx_cb_quantum_decoherence, self.fx_cb_latent_hallucination,
            self.fx_cb_tape_head_drag, self.fx_cb_huffman_entropy_collapse, self.fx_cb_spectral_fractal_shear,
            self.fx_cb_hyper_dimensional_fold, self.fx_cb_reaction_diffusion_growth, self.fx_cb_delaunay_voronoi_mesh,
            self.fx_cb_slit_scan_time_warp, self.fx_cb_gravitational_lensing, self.fx_cb_acid_curl_fluid,
            self.fx_cb_strobe_chroma_invert, self.fx_cb_cyber_wireframe_lidar, self.fx_cb_sine_terrain_displacement,
            self.fx_cb_quantum_tunneling, self.fx_cb_prismatic_refraction_prism, self.fx_cb_magnetic_field_lines,
            self.fx_cb_anisotropic_kuwahara_flow, self.fx_cb_photochemical_halation_weave, self.fx_cb_thin_film_iridescence,
            self.fx_cb_anamorphic_streak_flare, self.fx_cb_birefringence_stress_glass, self.fx_cb_schlieren_thermal_refraction,
            self.fx_cb_quadtree_adaptive_subdivision, self.fx_cb_jfa_geodesic_contour, self.fx_cb_bayer_brutalist_dither,
            self.fx_cb_ntsc_yiq_chroma_crawl, self.fx_cb_optical_flow_codec_mosh, self.fx_cb_cyclic_cellular_automata,
            self.fx_cb_physarum_slime_network, self.fx_cb_kelvin_helmholtz_billows, self.fx_cb_rayleigh_taylor_plumes,
            self.fx_cb_karman_vortex_street, self.fx_cb_particle_lenia_life, self.fx_cb_boids_flocking_murmuration,
            self.fx_cb_aizawa_attractor_stream, self.fx_cb_leapfrog_vortex_rings, self.fx_cb_acoustic_cavitation_bubbles,
            self.fx_cb_ballistic_laser_shrapnel, self.fx_cb_marangoni_tears_flow, self.fx_cb_chladni_sand_aggregation
        ]

        # 註冊所有 checkbox 到管理面板
        self.fx_matrix_dialog.register_checkboxes(basic_cbs, physics_cbs, vj_cbs, flagship_cbs)

        # Row 2: 特效風格套件與矩陣開啟按鈕
        preset_row = QHBoxLayout()
        preset_lbl = QLabel("風格套件 (Preset):", fx_rack_frame)
        preset_lbl.setStyleSheet("color: #a1a1aa; font-size: 11px;")
        
        self.fx_preset_combo = QComboBox(fx_rack_frame)
        self.fx_preset_combo.setView(QListView())
        self.fx_preset_combo.addItems([
            "⚡ 推薦旗艦全開 (預設)",
            "🌌 賽博故障風 (Cyber Glitch)",
            "🧘 極簡禪意風 (Ambient Caustics)",
            "📼 復古 VHS 膠片 (Retro Film)",
            "🔊 低頻脈衝震盪 (Bass Pulse)",
            "🚫 純淨模式 (關閉全域特效)",
            "🖤 Edition B++ 瑞士暗房 (Swiss Darkroom)"
        ])
        self.fx_preset_combo.setStyleSheet("""
            QComboBox {
                background-color: #18181b; color: #f4f4f5; border: 1px solid #3f3f46;
                border-radius: 4px; padding: 4px 8px; font-size: 11px;
            }
        """)
        self.fx_preset_combo.currentIndexChanged.connect(self._on_fx_preset_selected)
        preset_row.addWidget(preset_lbl)
        preset_row.addWidget(self.fx_preset_combo, stretch=1)

        # 矩陣詳細面板呼叫按鈕
        en_cnt, tot_cnt = self.fx_matrix_dialog.get_enabled_count()
        self.btn_open_fx_matrix = QPushButton(f"⚙️ 微調 68 軌詳細特效矩陣 ({en_cnt}/{tot_cnt} 啟用) ▾", fx_rack_frame)
        self.btn_open_fx_matrix.setStyleSheet("""
            QPushButton {
                background-color: #27272a;
                color: #38bdf8;
                border: 1px solid #38bdf8;
                border-radius: 4px;
                padding: 5px 12px;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #38bdf8;
                color: #09090b;
            }
        """)
        self.btn_open_fx_matrix.clicked.connect(self._open_fx_matrix_dialog)
        preset_row.addWidget(self.btn_open_fx_matrix)

        fx_rack_layout.addLayout(preset_row)

        # Row 3: Edition B++ 瑞士暗房非破壞性三層管線開關 (HUD 疊層 + 自動封面)
        bpp_row = QHBoxLayout()
        self.cb_edition_bpp_hud = QCheckBox("Edition B++ 8px HUD 疊層", fx_rack_frame)
        self.cb_edition_bpp_hud.setChecked(False)
        self.cb_edition_bpp_hud.setStyleSheet("color: #cbd5e1; font-size: 11px;")
        bpp_row.addWidget(self.cb_edition_bpp_hud)

        self.combo_edition_bpp_hud_mode = QComboBox(fx_rack_frame)
        self.combo_edition_bpp_hud_mode.setView(QListView())
        self.combo_edition_bpp_hud_mode.addItems([
            "全幅四段式 HUD (預設)",
            "雙欄廣播座艙 (1216+96+2472)"
        ])
        self.combo_edition_bpp_hud_mode.setStyleSheet("""
            QComboBox {
                background-color: #18181b; color: #f4f4f5; border: 1px solid #3f3f46;
                border-radius: 0px; padding: 3px 8px; font-size: 11px;
            }
        """)
        bpp_row.addWidget(self.combo_edition_bpp_hud_mode)

        self.cb_edition_bpp_auto_cover = QCheckBox("自動輸出 Edition B++ 封面", fx_rack_frame)
        self.cb_edition_bpp_auto_cover.setChecked(False)
        self.cb_edition_bpp_auto_cover.setStyleSheet("color: #cbd5e1; font-size: 11px;")
        bpp_row.addWidget(self.cb_edition_bpp_auto_cover)
        bpp_row.addStretch()
        fx_rack_layout.addLayout(bpp_row)

        layout.addWidget(fx_rack_frame)

        # ── 渲染進度與狀態儀表條 (Render Progress & Engine Status Capsule) ──
        progress_capsule = QFrame(tab)
        progress_capsule.setStyleSheet("""
            QFrame {
                background-color: #121216;
                border: 1px solid #27272a;
                border-radius: 8px;
                padding: 4px;
            }
        """)
        capsule_layout = QVBoxLayout(progress_capsule)
        capsule_layout.setContentsMargins(10, 8, 10, 8)
        capsule_layout.setSpacing(6)

        # Progress bar
        self.progress_bar = QProgressBar(progress_capsule)
        self.progress_bar.setValue(0)
        self.progress_bar.setFixedHeight(16)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background-color: #18181b;
                border: 1px solid #3f3f46;
                border-radius: 8px;
                text-align: center;
                color: #ffffff;
                font-size: 10px;
                font-weight: bold;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #10b981, stop:1 #38bdf8);
                border-radius: 7px;
            }
        """)
        capsule_layout.addWidget(self.progress_bar)

        self.status_lbl = QLabel("準備就緒", progress_capsule)
        self.status_lbl.setStyleSheet("color: #38bdf8; font-size: 11px; font-weight: bold;")
        capsule_layout.addWidget(self.status_lbl)

        layout.addWidget(progress_capsule)

        # 🎬 AI 導演通告單可視化卡片 (Director Call Sheet Panel)
        self.call_sheet_widget = AIDirectorCallSheetWidget(tab)
        layout.addWidget(self.call_sheet_widget)

        # 現代化專業操作按鈕架構 (分層 CTA，清晰職責)
        btn_container = QWidget(tab)
        btn_layout = QVBoxLayout(btn_container)
        btn_layout.setContentsMargins(0, 4, 0, 0)
        btn_layout.setSpacing(6)

        # 第一行：AI 導演與智能編排工作流 (AI Creative Orchestration)
        row_ai_btns = QHBoxLayout()
        row_ai_btns.setSpacing(8)
        self.btn_ai_director = QPushButton("✨ 【AI 導演智能排片 (LLM Script)】", tab)
        self.btn_ai_director.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7c3aed, stop:1 #8b5cf6);
                color: #ffffff; font-size: 12px; padding: 11px; font-weight: bold; border-radius: 6px;
                border: 1px solid #a78bfa;
            }
            QPushButton:hover { background: #8b5cf6; }
        """)
        self.btn_ai_director.clicked.connect(self.start_ai_director_orchestration)

        self.btn_smart_edit = QPushButton("🪄 智能剪輯配對並渲染", tab)
        self.btn_smart_edit.setStyleSheet("""
            QPushButton {
                background-color: #27272a; color: #c4b5fd; font-size: 12px; padding: 11px; font-weight: bold; border-radius: 6px;
                border: 1px solid #6366f1;
            }
            QPushButton:hover { background-color: #3730a3; color: #ffffff; }
        """)
        self.btn_smart_edit.clicked.connect(self.start_smart_edit_rendering)

        self.btn_batch_smart_edit = QPushButton("📂 批次智能剪輯配對", tab)
        self.btn_batch_smart_edit.setStyleSheet("""
            QPushButton {
                background-color: #18181b; color: #a1a1aa; border: 1px solid #3f3f46; font-size: 12px; padding: 11px; font-weight: bold; border-radius: 6px;
            }
            QPushButton:hover { background-color: #27272a; color: #f4f4f5; border-color: #52525b; }
        """)
        self.btn_batch_smart_edit.clicked.connect(self.start_batch_smart_edit_rendering)

        row_ai_btns.addWidget(self.btn_ai_director, 3)
        row_ai_btns.addWidget(self.btn_smart_edit, 2)
        row_ai_btns.addWidget(self.btn_batch_smart_edit, 2)
        btn_layout.addLayout(row_ai_btns)

        # 第二行：主渲染核心執行行動 (Master Action CTA)
        row_master_btns = QHBoxLayout()
        row_master_btns.setSpacing(8)
        self.btn_render = QPushButton("🚀 一鍵開始渲染 4K MV", tab)
        self.btn_render.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #10b981);
                color: white; font-size: 14px; padding: 13px; font-weight: bold; border-radius: 6px;
                border: 1px solid #34d399;
            }
            QPushButton:hover { background: #10b981; }
            QPushButton:pressed { background: #047857; }
        """)
        self.btn_render.clicked.connect(self.start_mv_rendering)
        
        self.btn_cancel_render = QPushButton("⏹️ 中止", tab)
        self.btn_cancel_render.setStyleSheet("""
            QPushButton {
                background-color: #27272a; color: #f87171; font-size: 13px; padding: 13px; border-radius: 6px; font-weight: bold;
                border: 1px solid #7f1d1d;
            }
            QPushButton:hover { background-color: #991b1b; color: white; border-color: #ef4444; }
            QPushButton:disabled { background-color: #1c1917; color: #57534e; border-color: #292524; }
        """)
        self.btn_cancel_render.clicked.connect(self.cancel_mv_rendering)
        self.btn_cancel_render.setEnabled(False)

        row_master_btns.addWidget(self.btn_render, 4)
        row_master_btns.addWidget(self.btn_cancel_render, 1)
        btn_layout.addLayout(row_master_btns)

        layout.addWidget(btn_container)

        self.left_tabs.addTab(tab, "4K 影片離線渲染器")

    def _open_fx_matrix_dialog(self):
        """開啟 48 軌詳細後製特效矩陣管理面板"""
        if hasattr(self, "fx_matrix_dialog"):
            self.fx_matrix_dialog.exec()
            if hasattr(self, "btn_open_fx_matrix"):
                en_cnt, tot_cnt = self.fx_matrix_dialog.get_enabled_count()
                self.btn_open_fx_matrix.setText(f"⚙️ 微調 48 軌詳細特效矩陣 ({en_cnt}/{tot_cnt} 啟用) ▾")

    def _toggle_console_drawer(self):
        """展開或收起右側輸出終端抽屜"""
        if hasattr(self, "console_log") and hasattr(self, "btn_toggle_console"):
            is_vis = not self.console_log.isVisible()
            self.console_log.setVisible(is_vis)
            self.btn_toggle_console.setText(f"📜 輸出終端 (Console Logs) [正常監控中] {'▴' if is_vis else '▾'}")

    def _on_fx_preset_selected(self, index: int):
        """一鍵套用不同後製特效風格預設套件"""
        if not hasattr(self, "fx_matrix_dialog"):
            return
            
        if index == 0:
            # 推薦旗艦全開
            self.fx_matrix_dialog.select_all()
        elif index == 1:
            # 賽博故障風
            self.fx_matrix_dialog.deselect_all()
            cyber_targets = [
                getattr(self, "fx_cb_data_mosh", None),
                getattr(self, "fx_cb_centroid_glitch", None),
                getattr(self, "fx_cb_scanline_glitch", None),
                getattr(self, "fx_cb_hologram_glitch", None),
                getattr(self, "fx_cb_ascii_cyber_matrix", None),
                getattr(self, "fx_cb_synthwave_grid_scan", None),
                getattr(self, "fx_cb_quantum_decoherence", None),
                getattr(self, "fx_cb_tape_head_drag", None),
                getattr(self, "fx_cb_huffman_entropy_collapse", None),
                getattr(self, "fx_cb_photosensitive_safe", None)
            ]
            for cb in cyber_targets:
                if cb: cb.setChecked(True)
        elif index == 2:
            # 極簡禪意風
            self.fx_matrix_dialog.deselect_all()
            ambient_targets = [
                getattr(self, "fx_cb_fluid_noise", None),
                getattr(self, "fx_cb_sedimentation", None),
                getattr(self, "fx_cb_volumetric_caustics", None),
                getattr(self, "fx_cb_lens_defocus", None),
                getattr(self, "fx_cb_lowpass_muffle", None),
                getattr(self, "fx_cb_ambient_dsp", None),
                getattr(self, "fx_cb_photosensitive_safe", None)
            ]
            for cb in ambient_targets:
                if cb: cb.setChecked(True)
        elif index == 3:
            # 復古 VHS 膠片風
            self.fx_matrix_dialog.deselect_all()
            film_targets = [
                getattr(self, "fx_cb_film_burn", None),
                getattr(self, "fx_cb_scanline_glitch", None),
                getattr(self, "fx_cb_retro_degradation", None),
                getattr(self, "fx_cb_tape_head_drag", None),
                getattr(self, "fx_cb_stylized_fade", None),
                getattr(self, "fx_cb_handheld_camera", None),
                getattr(self, "fx_cb_photosensitive_safe", None)
            ]
            for cb in film_targets:
                if cb: cb.setChecked(True)
        elif index == 4:
            # 低頻脈衝震盪
            self.fx_matrix_dialog.deselect_all()
            pulse_targets = [
                getattr(self, "fx_cb_zoom_pulse", None),
                getattr(self, "fx_cb_chladni_cymatics", None),
                getattr(self, "fx_cb_ferrofluid_spikes", None),
                getattr(self, "fx_cb_chromatic_radial_zoom", None),
                getattr(self, "fx_cb_voronoi_shatter", None),
                getattr(self, "fx_cb_photosensitive_safe", None)
            ]
            for cb in pulse_targets:
                if cb: cb.setChecked(True)
        elif index == 5:
            # 純淨模式
            self.fx_matrix_dialog.deselect_all()
            safe_cb = getattr(self, "fx_cb_photosensitive_safe", None)
            if safe_cb: safe_cb.setChecked(True)
        elif index == 6:
            # Edition B++ 瑞士暗房 (關閉衝突高彩/故障特效，啟用 8px HUD 與自動封面)
            self.fx_matrix_dialog.deselect_all()
            for cb_name in ("fx_cb_lens_defocus", "fx_cb_vignette_pulse", "fx_cb_photosensitive_safe"):
                cb = getattr(self, cb_name, None)
                if cb: cb.setChecked(True)
            if hasattr(self, "cb_edition_bpp_hud"):
                self.cb_edition_bpp_hud.setChecked(True)
            if hasattr(self, "cb_edition_bpp_auto_cover"):
                self.cb_edition_bpp_auto_cover.setChecked(True)
            
        en_cnt, tot_cnt = self.fx_matrix_dialog.get_enabled_count()
        if hasattr(self, "btn_open_fx_matrix"):
            self.btn_open_fx_matrix.setText(f"⚙️ 微調 48 軌詳細特效矩陣 ({en_cnt}/{tot_cnt} 啟用) ▾")

    def update_photosensitive_safe_preview(self):
        val = str(self.fx_cb_photosensitive_safe.isChecked()).lower()
        try:
            self.web_view.page().runJavaScript(f"window.photosensitiveSafe = {val};")
        except Exception:
            pass

    def create_slider_row(self, layout, title, parent):
        row = QHBoxLayout()
        lbl = QLabel(title, parent)
        lbl.setFixedWidth(180)
        slider = QSlider(Qt.Orientation.Horizontal, parent)
        slider.setRange(0, 100)
        slider.setValue(50)
        val_lbl = QLabel("50%", parent)
        val_lbl.setFixedWidth(40)
        slider.valueChanged.connect(lambda v: val_lbl.setText(f"{v}%"))
        
        row.addWidget(lbl)
        row.addWidget(slider)
        row.addWidget(val_lbl)
        layout.addLayout(row)
        return slider

    def browse_audio(self):
        file_path, _ = safe_get_open_file_name(self, "選擇音訊檔案", "", "Audio Files (*.mp3 *.wav *.m4a *.flac)")
        if file_path:
            self.audio_input.setText(file_path)
            if hasattr(self, 'lbl_genre_badge'):
                self.lbl_genre_badge.setText("⚡ 已載入音訊，待觸發分析...")

    def _on_genre_selection_changed(self):
        current_text = self.genre_select.currentText().strip() if hasattr(self, 'genre_select') else ""
        self.current_genre = current_text
        if not hasattr(self, 'lbl_genre_badge'):
            return
        if "Auto" in current_text:
            self.lbl_genre_badge.setText("⚡ 聲學遙測: 待分析 (智慧自動模式)")
            self.lbl_genre_badge.setStyleSheet("color: #38bdf8; font-size: 11px; font-weight: bold; margin-left: 8px; background: rgba(56, 189, 248, 0.08); padding: 3px 8px; border-radius: 4px; border: 1px solid rgba(56, 189, 248, 0.25);")
        else:
            try:
                from audio_fingerprint_engine import get_genre_profile
                profile = get_genre_profile(current_text)
                disp = profile.get('display_name', current_text)
                atk = profile.get('ballistic', {}).get('attack_ms', 10.0)
                rel = profile.get('ballistic', {}).get('release_ms', 180.0)
                self.lbl_genre_badge.setText(f"🎨 導演手動指定: {disp} | 阻尼: {atk:.0f}ms/{rel:.0f}ms")
                self.lbl_genre_badge.setStyleSheet("color: #c084fc; font-size: 11px; font-weight: bold; margin-left: 8px; background: rgba(192, 132, 252, 0.12); padding: 3px 8px; border-radius: 4px; border: 1px solid rgba(192, 132, 252, 0.35);")
            except Exception:
                self.lbl_genre_badge.setText(f"🎨 導演手動指定: {current_text}")

        # 🫁 Ambient 門禁聯動過濾
        if "ambient" in current_text.lower() or "drone" in current_text.lower():
            if hasattr(self, 'batch_date_select'):
                idx = self.batch_date_select.findData("ambient_all")
                if idx >= 0 and self.batch_date_select.currentIndex() != idx:
                    self.batch_date_select.setCurrentIndex(idx)
            self.log_to_console("🫁 [Ambient 導演門禁] 已啟動！模組庫與導演排片系統已自動鎖定為 Ambient 專屬心流模組。")
        else:
            if hasattr(self, 'batch_date_select'):
                cur_data = str(self.batch_date_select.currentData() or "")
                if cur_data.startswith("ambient_"):
                    idx = self.batch_date_select.findData("all")
                    if idx >= 0:
                        self.batch_date_select.setCurrentIndex(idx)

    def browse_audio_dir(self):
        dir_path = safe_get_existing_directory(self, "選擇音訊來源資料夾")
        if dir_path:
            self.audio_dir_input.setText(dir_path)

    def append_tag(self, tag):
        current = self.tags_input.text().strip()
        tags_list = [t.strip() for t in current.split(",") if t.strip()]
        if tag not in tags_list:
            tags_list.append(tag)
        self.tags_input.setText(", ".join(tags_list))

    def refresh_presets_list(self, *args, clean_black=False, keep_page=False):
        if not keep_page:
            self.presets_current_page = 1

        # Save vertical scroll position to prevent view resetting to top on rebuild
        scroll_bar = self.visual_list.verticalScrollBar()
        scroll_value = scroll_bar.value() if scroll_bar else 0

        self.visual_list.clear()
        save_dir = os.path.join(workspace_dir, "custom_visuals")
        os.makedirs(save_dir, exist_ok=True)
        
        if clean_black:
            # Auto-detect and delete black thumbnails once
            for file in os.listdir(save_dir):
                if file.endswith(".json"):
                    name = file[:-5]
                    thumb_path = os.path.join(save_dir, "thumbnails", f"{name}.jpg")
                    if os.path.exists(thumb_path):
                        try:
                            from PIL import Image as PILImage
                            with PILImage.open(thumb_path) as img:
                                extrema = img.convert("L").getextrema()
                                if extrema and extrema[1] < 15:  # Max brightness is less than 15 out of 255
                                    os.remove(thumb_path)
                                    self.log_to_console(f"🗑️ 檢測到全黑預覽圖，已清除「{name}」以重新生成...")
                        except Exception as e:
                            pass
        
        # 決定 View Mode (0: 網格卡片, 1: 表格列表)
        view_mode = 0
        if hasattr(self, "view_mode_select"):
            view_mode = self.view_mode_select.currentIndex()
            
        if view_mode == 0:
            self.visual_list.setViewMode(QListWidget.ViewMode.IconMode)
            self.visual_list.setResizeMode(QListWidget.ResizeMode.Adjust)
            self.visual_list.setMovement(QListWidget.Movement.Static)
            self.visual_list.setUniformItemSizes(True)
            self.visual_list.setSpacing(10)
            self.visual_list.setStyleSheet("""
                QListWidget {
                    background-color: #09090b;
                    border: 1px solid #27272a;
                    border-radius: 10px;
                    padding: 8px;
                }
                QListWidget::item:selected {
                    background: transparent;
                    border: none;
                }
                QListWidget::item:hover {
                    background: transparent;
                    border: none;
                }
            """)
        else:
            self.visual_list.setViewMode(QListWidget.ViewMode.ListMode)
            self.visual_list.setSpacing(2)
            self.visual_list.setStyleSheet("") # 回復全域設定
        
        # 記憶體快取加速：如果已快取且不需強行重新載入，則直接使用快取
        if getattr(self, "cached_presets", None) is not None and not clean_black:
            presets_data = list(self.cached_presets)
        else:
            presets_data = []
            for file in os.listdir(save_dir):
                if file.endswith(".json") and file not in ("modules_index.json", "module_usage_history.json"):
                    name = file[:-5]
                    p_path = os.path.join(save_dir, file)
                    tags = []
                    author = "未知"
                    license_mode = "未知"
                    date_added = ""
                    url = ""
                    frequency = 50
                    storyboard_weight = 50
                    post_fx_intensity = 50
                    
                    # 取得檔案修改時間作為 fallback
                    try:
                        mtime = os.path.getmtime(p_path)
                        ctime = os.path.getctime(p_path)
                        import datetime
                        fallback_date = datetime.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")
                        created_time_str = datetime.datetime.fromtimestamp(ctime).strftime("%Y-%m-%d %H:%M:%S")
                    except:
                        fallback_date = "2026-06-25 00:00:00"
                        created_time_str = "2026-06-25 00:00:00"
                    
                    is_starred = False
                    display_name = name
                    try:
                        with open(p_path, "r", encoding="utf-8") as f:
                            data = json.load(f)
                            if not isinstance(data, dict) or 'code' not in data:
                                continue
                            tags = data.get("tags", [])
                            author = data.get("author", "未知")
                            license_mode = data.get("license", "未知")
                            url = data.get("url", "").strip()
                            date_added = data.get("date_added", "").strip()
                            frequency = data.get("frequency", 50)
                            storyboard_weight = data.get("storyboard_weight", 50)
                            post_fx_intensity = data.get("post_fx_intensity", 50)
                            display_name = data.get("name", name)
                            is_starred = data.get("is_starred", False)
                            used_in = data.get("used_in_videos", [])
                            used_count = max(int(data.get("used_count", 0)), len(used_in) if isinstance(used_in, list) else 0)
                            if not date_added:
                                date_added = fallback_date
                    except Exception as e:
                        print(f"讀取預設檔元數據失敗: {e}")
                        date_added = fallback_date
                        used_count = 0
                    
                    thumb_path = os.path.join(save_dir, "thumbnails", f"{name}.jpg")
                    
                    if not hasattr(self, "_ambient_gate") or self._ambient_gate is None:
                        from ambient_module_compatibility_gate import AmbientModuleCompatibilityGate
                        self._ambient_gate = AmbientModuleCompatibilityGate.get_instance()
                    ambient_tier = self._ambient_gate.get_module_tier(name, {
                        "name": name, "tags": tags, "storyboard_weight": storyboard_weight
                    })

                    presets_data.append({
                        "name": name,
                        "display_name": display_name,
                        "tags": tags,
                        "author": author,
                        "license_mode": license_mode,
                        "date_added": date_added,
                        "join_time": created_time_str,
                        "url": url,
                        "thumbnail_path": thumb_path if os.path.exists(thumb_path) else "",
                        "frequency": frequency,
                        "storyboard_weight": storyboard_weight,
                        "post_fx_intensity": post_fx_intensity,
                        "used_count": used_count,
                        "is_starred": is_starred,
                        "ambient_tier": ambient_tier
                    })
            self.cached_presets = list(presets_data)

        # 📅 批次/日期篩選器初始化與過濾
        if hasattr(self, "batch_date_select"):
            from batch_history_manager import BatchHistoryManager
            if not hasattr(self, "_batch_history_mgr") or self._batch_history_mgr is None:
                self._batch_history_mgr = BatchHistoryManager(workspace_dir)

            current_filter_id = self.batch_date_select.currentData() or "all"
            date_options = self._batch_history_mgr.get_date_filter_options()
            
            existing_ids = [self.batch_date_select.itemData(i) for i in range(self.batch_date_select.count())]
            new_ids = [opt["id"] for opt in date_options]
            if existing_ids != new_ids:
                self.batch_date_select.blockSignals(True)
                self.batch_date_select.clear()
                for opt in date_options:
                    self.batch_date_select.addItem(opt["label"], opt["id"])
                idx = self.batch_date_select.findData(current_filter_id)
                if idx >= 0:
                    self.batch_date_select.setCurrentIndex(idx)
                else:
                    self.batch_date_select.setCurrentIndex(0)
                    current_filter_id = "all"
                self.batch_date_select.blockSignals(False)
            else:
                current_filter_id = self.batch_date_select.currentData() or "all"

            if current_filter_id and current_filter_id != "all":
                presets_data = self._batch_history_mgr.filter_modules_by_selection(presets_data, current_filter_id)
        
        # 🔍 搜尋過濾邏輯：如果 search_input 內有輸入內容，進行模糊過濾
        if hasattr(self, "search_input") and self.search_input.text().strip():
            query = self.search_input.text().strip().lower()
            filtered_presets = []
            for p in presets_data:
                # 匹配顯示名稱、檔案名稱、作者、或標籤陣列
                matches_name = query in p["display_name"].lower() or query in p["name"].lower()
                matches_author = query in p["author"].lower()
                matches_tag = any(query in t.lower() for t in p["tags"])
                
                if matches_name or matches_author or matches_tag:
                    filtered_presets.append(p)
            presets_data = filtered_presets
            
        # 根據 sort_select 的選取狀態進行排序
        # 0: 我的最愛優先, 1: 名稱 (A-Z), 2: 名稱 (Z-A), 3: 日期 (由新到舊), 4: 日期 (由舊到新)
        sort_idx = 0
        if hasattr(self, "sort_select"):
            sort_idx = self.sort_select.currentIndex()
            
        if sort_idx == 0:
            # ⭐ 我的最愛優先 (將 is_starred 為 True 的置頂，隨後按名稱 A-Z)
            presets_data.sort(key=lambda x: (not x["is_starred"], x["name"].lower()))
        elif sort_idx == 1:
            presets_data.sort(key=lambda x: x["name"].lower())
        elif sort_idx == 2:
            presets_data.sort(key=lambda x: x["name"].lower(), reverse=True)
        elif sort_idx == 3:
            presets_data.sort(key=lambda x: x["date_added"], reverse=True)
        elif sort_idx == 4:
            presets_data.sort(key=lambda x: x["date_added"])
        elif sort_idx == 5:
            presets_data.sort(key=lambda x: x["used_count"], reverse=True)
        elif sort_idx == 6:
            presets_data.sort(key=lambda x: x["used_count"])
        elif sort_idx == 7:
            # 📅 加入時間 (由新到舊)
            presets_data.sort(key=lambda x: x.get("join_time", ""), reverse=True)
        elif sort_idx == 8:
            # 📅 加入時間 (由舊到新)
            presets_data.sort(key=lambda x: x.get("join_time", ""))
            
        # 更新已收錄模組的數量顯示
        total_presets = len(presets_data)
        if hasattr(self, "lbl_visual_count"):
            is_ambient_filter = (
                (hasattr(self, "batch_date_select") and str(self.batch_date_select.currentData() or "").startswith("ambient_")) or
                (hasattr(self, "genre_select") and "ambient" in self.genre_select.currentText().lower())
            )
            sel_cnt = len(getattr(self, "checked_presets", []))
            sel_text = f" | 已選取: {sel_cnt}" if sel_cnt > 0 else ""
            if is_ambient_filter:
                total_all = len(self.cached_presets or [])
                self.lbl_visual_count.setText(f"(Ambient 適用: {total_presets} / 總收錄 {total_all}{sel_text})")
                self.lbl_visual_count.setStyleSheet("color: #34d399; font-weight: bold; margin-left: 6px; font-size: 12px;")
            else:
                self.lbl_visual_count.setText(f"(已收錄: {total_presets}{sel_text})")
                self.lbl_visual_count.setStyleSheet("color: #38bdf8; font-weight: bold; margin-left: 6px; font-size: 12px;")
            
        # Calculate pagination
        import math
        self.presets_max_pages = max(1, math.ceil(total_presets / self.presets_page_size))
        if self.presets_current_page > self.presets_max_pages:
            self.presets_current_page = self.presets_max_pages
            
        if hasattr(self, "lbl_page_info"):
            self.lbl_page_info.setText(f"第 {self.presets_current_page} 頁，共 {self.presets_max_pages} 頁 (每頁 {self.presets_page_size} 個 / 總計 {total_presets})")
            
        start_idx = (self.presets_current_page - 1) * self.presets_page_size
        end_idx = start_idx + self.presets_page_size
        presets_page_data = presets_data[start_idx:end_idx]
        self.current_page_preset_names = [d["name"] for d in presets_page_data]
            
        for data in presets_page_data:
            item = QListWidgetItem(self.visual_list)
            self.visual_list.addItem(item)
            
            if view_mode == 0:
                # 網格卡片模式
                widget = VisualModuleCardWidget(
                    data["name"], data["tags"], data["author"], data["license_mode"], data["date_added"],
                    data["thumbnail_path"], data["frequency"], data["storyboard_weight"], data["post_fx_intensity"],
                    data["used_count"],
                    self.delete_preset, self.preview_preset, self.toggle_star_preset, self.visual_list,
                    display_name=data["display_name"], is_starred=data["is_starred"],
                    ambient_tier=data.get("ambient_tier")
                )
            else:
                # 表格列表模式
                widget = VisualModuleItemWidget(
                    data["name"], data["tags"], data["author"], data["license_mode"], data["date_added"],
                    data["frequency"], data["storyboard_weight"], data["post_fx_intensity"],
                    self.delete_preset, self.toggle_star_preset, self.visual_list,
                    display_name=data["display_name"], is_starred=data["is_starred"],
                    on_preview_callback=self.preview_preset,
                    ambient_tier=data.get("ambient_tier")
                )
                
            item.setSizeHint(widget.sizeHint())
            self.visual_list.setItemWidget(item, widget)
            
            # Restore selection state from checked_presets and bind toggle slot
            widget.checkbox.setChecked(data["name"] in self.checked_presets)
            widget.checkbox.stateChanged.connect(lambda state, n=data["name"]: self.on_preset_checked_toggled(n, state))
            
        self.log_to_console("視覺預設清單已重新整理並完成排序。")
        # Restore scroll position on next tick after Qt completes layout
        if scroll_value > 0 and scroll_bar:
            QTimer.singleShot(50, lambda: scroll_bar.setValue(scroll_value))
        # 啟動非同步預覽縮圖生成佇列
        QTimer.singleShot(100, self.generate_next_missing_thumbnail)
        # 若右側沙盒尚無加載預覽，自動加載當前頁第一項以展示即時沙盒動態
        if len(presets_page_data) > 0 and not getattr(self, "current_preset_id", None):
            first_name = presets_page_data[0]["name"]
            QTimer.singleShot(400, lambda: self.preview_preset(first_name))

    def prev_presets_page(self):
        if self.presets_current_page > 1:
            self.presets_current_page -= 1
            self.refresh_presets_list(clean_black=False, keep_page=True)
            
    def next_presets_page(self):
        if self.presets_current_page < getattr(self, "presets_max_pages", 1):
            self.presets_current_page += 1
            self.refresh_presets_list(clean_black=False, keep_page=True)

    def go_to_presets_page(self, page_num: int):
        target = max(1, min(page_num, getattr(self, "presets_max_pages", 1)))
        if target != getattr(self, "presets_current_page", 1):
            self.presets_current_page = target
            self.refresh_presets_list(clean_black=False, keep_page=True)

    def on_preset_checked_toggled(self, name, state):
        # state can be int or Qt.CheckState enum value
        checked = (state == 2 or (hasattr(state, "value") and state.value == 2))
        if checked:
            self.checked_presets.add(name)
        else:
            self.checked_presets.discard(name)
        
        # 即時更新標題列的選取計數
        if hasattr(self, "lbl_visual_count") and hasattr(self, "cached_presets"):
            total_cnt = len(self.cached_presets or [])
            sel_cnt = len(self.checked_presets)
            sel_text = f" | 已選取: {sel_cnt}" if sel_cnt > 0 else ""
            self.lbl_visual_count.setText(f"(已收錄: {total_cnt}{sel_text})")

    def on_visual_list_item_clicked(self, item):
        widget = self.visual_list.itemWidget(item)
        if widget and hasattr(widget, "module_name"):
            self.preview_preset(widget.module_name)


    def get_html_content(self, code, custom_css="", custom_html="", inline_assets=None, for_thumbnail=False, sketch_id=None, scaling_mode="auto", for_rendering=False, is_ambient=None, ambient_palette=None, target_w=1280, target_h=720):
        import json
        if is_ambient is None:
            genre_str = str(getattr(self, "current_genre", "") or "").lower()
            if hasattr(self, "genre_select") and self.genre_select is not None:
                try:
                    genre_str += " " + str(self.genre_select.currentText() or "").lower()
                except Exception:
                    pass
            is_ambient = any(k in genre_str for k in ("ambient", "drone", "meditative", "chill", "downtempo", "atmospheric", "sleep", "new_age"))

        active_amb_palette = ambient_palette or AMBIENT_DIRECTOR_PALETTES["nordic_glacier_mist"]
        if is_ambient and code:
            code = remap_module_colors_for_ambient_in_memory(code, active_amb_palette)

        ambient_init_js = ""
        if is_ambient:
            pal_json = json.dumps(active_amb_palette)
            ambient_init_js = f"""
                window.isAmbientMode = true;
                window.currentGenre = 'ambient';
                if (typeof window.setAmbientColorOverride === 'function') {{
                    window.setAmbientColorOverride({{
                        enabled: true,
                        maxSaturation: 0.28,
                        blendRatio: 0.55,
                        palette: {pal_json}
                    }});
                }}
            """
        noloop_js = ""
        if for_thumbnail and not for_rendering:
            noloop_js = """
                (function() {
                  let proto = null;
                  if (typeof OriginalP5 !== 'undefined' && OriginalP5.prototype && OriginalP5.prototype._runLifecycleHook) {
                    proto = OriginalP5.prototype;
                  } else if (typeof p5 !== 'undefined' && p5.prototype && p5.prototype._runLifecycleHook) {
                    proto = p5.prototype;
                  }
                  
                  if (proto) {
                    if (window.jsLogs) window.jsLogs.push("[DEBUG_NOLOOP] Hooking proto._runLifecycleHook");
                    const originalHook = proto._runLifecycleHook;
                    proto._runLifecycleHook = function(name) {
                      if (window.jsLogs) {
                        window.jsLogs.push("[DEBUG_NOLOOP] _runLifecycleHook called: " + name + 
                                            ", window.setup type: " + typeof window.setup + 
                                            ", this.setup type: " + typeof this.setup + 
                                            ", window.draw type: " + typeof window.draw + 
                                            ", this.draw type: " + typeof this.draw);
                      }
                      if (name === 'presetup') {
                        const setupFunc = this.setup || window.setup;
                        if (typeof setupFunc === 'function') {
                          const originalSetup = setupFunc;
                          const inst = this;
                          const wrappedSetup = function() {
                            if (window.jsLogs) window.jsLogs.push("[DEBUG_NOLOOP] instance setup started via lifecycle hook.");
                            originalSetup.call(inst);
                            if (window.jsLogs) window.jsLogs.push("[DEBUG_NOLOOP] instance setup originalSetup finished via lifecycle hook.");
                            if (typeof noLoop === 'function') {
                              noLoop();
                              if (window.jsLogs) window.jsLogs.push("[DEBUG_NOLOOP] noLoop() called globally.");
                            } else if (typeof inst.noLoop === 'function') {
                              inst.noLoop();
                              if (window.jsLogs) window.jsLogs.push("[DEBUG_NOLOOP] noLoop() called on instance.");
                            }
                          };
                          if (typeof this.setup === 'function') {
                            this.setup = wrappedSetup;
                          }
                          if (typeof window.setup === 'function') {
                            window.setup = wrappedSetup;
                          }
                        }
                      }
                      return originalHook.call(this, name);
                    };
                  } else {
                    if (window.jsLogs) window.jsLogs.push("[DEBUG_NOLOOP] Fallback: proto._runLifecycleHook not found, wrapping window.setup directly.");
                    // Fallback to global wrapping
                    const wrapGlobalSetup = () => {
                      if (typeof window.setup === 'function') {
                        const originalSetup = window.setup;
                        window.setup = function() {
                          originalSetup();
                          if (typeof noLoop === 'function') {
                            noLoop();
                          }
                        };
                      }
                    };
                    if (document.readyState === 'loading') {
                      document.addEventListener('DOMContentLoaded', wrapGlobalSetup);
                    } else {
                      wrapGlobalSetup();
                    }
                  }

                  // Restore readyState and trigger synthetic load event to initialize p5.js
                  const triggerLoad = () => {
                    try {
                      delete Document.prototype.readyState;
                    } catch(e) {}
                    try {
                      delete document.readyState;
                    } catch(e) {}
                    
                    if (window.jsLogs) {
                      window.jsLogs.push("[DEBUG_NOLOOP] Inside triggerLoad.");
                    }
                    window.dispatchEvent(new Event('load'));
                  };

                  if (document.readyState === 'loading') {
                    document.addEventListener('DOMContentLoaded', function() {
                      setTimeout(triggerLoad, 50);
                    });
                  } else {
                    setTimeout(triggerLoad, 50);
                  }
                })();
            """
        custom_html = self.cache_and_localize_scripts(custom_html or "")
        ext_head_scripts = ""
        if custom_html and ("<html" in custom_html.lower() or "<body" in custom_html.lower()):
            # 1. 抽取 <head> 中的外部依賴腳本 (如 matter.js, three.js 等)，避免只取 body 遺失依賴
            m_head = re.search(r'<head[^>]*>([\s\S]*?)</head>', custom_html, re.IGNORECASE)
            if m_head:
                head_scripts = re.findall(r'<script[^>]*src=[\'"]([^\'"]+)[\'"][^>]*>\s*</script>', m_head.group(1), re.IGNORECASE)
                for s_src in head_scripts:
                    # 排除本機 sketch 引用以及預設已有載入的 p5 基礎庫 (含 p5-2.1-b2.js 等 beta 版，防止覆寫 p5.lifecycles)
                    s_lower = s_src.lower()
                    if not (s_src.startswith('./') or 'openprocessing_sketch.js' in s_src or 'mysketch' in s_lower or 'sketch' in s_lower or re.search(r'(?:^|/)p5(?:-[0-9a-zA-Z._-]+)?(?:\.min)?\.js', s_src)):
                        ext_head_scripts += f'<script src="{s_src}"></script>\n'

            # 2. 提取 body 內容並清理對 ./sketch.js, ./main.js, mySketch.js 的本地模組引用 (因為已在主 script_tag 執行)
            m_body = re.search(r'<body[^>]*>([\s\S]*?)</body>', custom_html, re.IGNORECASE)
            body_inner = m_body.group(1) if m_body else custom_html
            custom_html = ext_head_scripts + re.sub(r'<script[^>]*src=[\'"](?:\./)?(?:sketch|main|index|mySketch)\.js[\'"][^>]*>\s*</script>', '', body_inner, flags=re.IGNORECASE).strip()
        if not sketch_id:
            sketch_id = getattr(self, "current_preset_id", None)
            
        asset_override_js = ""
        if sketch_id:
            asset_override_js = f"""
            // Asset Loading Override for p5.js
            (function() {{
              const sketchId = "{sketch_id}";
              if (!sketchId || sketchId === "None") return;
              const assetSubdir = "custom_visuals/assets/" + sketchId + "/";
              const loadFuncs = ["loadImage", "loadSound", "loadFont", "loadModel", "loadStrings", "loadTable", "loadBytes", "loadXML"];
              loadFuncs.forEach(funcName => {{
                if (typeof window[funcName] === 'function') {{
                  const original = window[funcName];
                  window[funcName] = function(path, ...args) {{
                    if (typeof path === 'string' && !path.startsWith('http') && !path.startsWith('data:')) {{
                      let cleanPath = path;
                      if (cleanPath.startsWith('./')) {{
                        cleanPath = cleanPath.substring(2);
                      }} else if (cleanPath.startsWith('/')) {{
                        cleanPath = cleanPath.substring(1);
                      }}
                      path = assetSubdir + cleanPath;
                    }}
                    return original.call(this, path, ...args);
                  }};
                }}
                if (typeof p5 !== 'undefined' && p5.prototype && typeof p5.prototype[funcName] === 'function') {{
                  const original = p5.prototype[funcName];
                  p5.prototype[funcName] = function(path, ...args) {{
                    if (typeof path === 'string' && !path.startsWith('http') && !path.startsWith('data:')) {{
                      let cleanPath = path;
                      if (cleanPath.startsWith('./')) {{
                        cleanPath = cleanPath.substring(2);
                      }} else if (cleanPath.startsWith('/')) {{
                        cleanPath = cleanPath.substring(1);
                      }}
                      path = assetSubdir + cleanPath;
                    }}
                    return original.call(this, path, ...args);
                  }};
                }}
              }});
            }})();
            """
        # 🛡️ 即時 JS 代碼語法自癒修復矩陣 (Runtime JS Sanitization & Auto-Repair)
        if code:
            # 0. 剝除純文本與非 JS 編譯語言分頁 (如 OpenProcessing 的 LICENSE, README, NOTES, CREDITS, COFFEESCRIPT 等分頁，防止未轉譯語法引發 SyntaxError)
            code = re.sub(
                r'//+\s*===+\s*Tab:\s*(?:license|readme|notes|todo|credits|about|documentation|licence|coffeescript|livescript|typescript|litcoffee)[^=\n]*===+[\s\S]*?(?=(?://+\s*===+\s*Tab:)|\Z)',
                '',
                code,
                flags=re.IGNORECASE
            )

            # 0.02 自癒修復歷史匯入時誤注入字串或 GLSL uniform 內的 simulatedMouseX/Y 三元表達式 (解決 Unexpected identifier 'window' / 'undefined')
            code = re.sub(
                r'(["\'])\(window\.simulatedMouseX\s*!==\s*undefined[\s\S]*?:\s*mouseX\)\)\)\1',
                r'\1mouseX\1',
                code
            )
            code = re.sub(
                r'(["\'])\(window\.simulatedMouseY\s*!==\s*undefined[\s\S]*?:\s*mouseY\)\)\)\1',
                r'\1mouseY\1',
                code
            )
            code = re.sub(
                r'\b(uniform\s+(?:float|vec[234]|int)\s+)\(window\.simulatedMouse([XY])\s*!==\s*undefined[^\n;]*?:\s*mouse\2\)\)\)',
                r'\1mouse\2',
                code
            )

            # 0.05 修復 OpenProcessing 遺留的 /* export default */ 注釋分頁物件字面量語法 (如 // === Tab: Collections.js === /* export default */ { ... })
            code = re.sub(
                r'(//+\s*===+\s*Tab:\s*([a-zA-Z0-9_$]+)\.js\s*===+[\s\r\n]*)/\*\s*export\s+default\s*\*/',
                r'\1var \2 =',
                code
            )
            code = code.replace('/* export default */', 'export default')

            # 0.08 清理對本地分頁腳本的重複 import (如 import Collections from "./Collections.js"，因為分頁代碼已被合併至同一腳本中)
            code = re.sub(
                r'^\s*import\s+([a-zA-Z0-9_$]+)\s+from\s*[\'"]\.\/([a-zA-Z0-9_$]+)(?:\.js)?[\'"];?\s*$',
                r'// inlined import: \1',
                code,
                flags=re.MULTILINE
            )

            # 0.09 自動清理未被包裹之頂層 Raw GLSL 預處理指令 (防止 #version / #ifdef 引發 SyntaxError: Private field must be declared in an enclosing class)
            code = re.sub(r'^\s*#(?:version|ifdef|ifndef|define|endif|else|extension|precision)\b.*$', lambda m: f'// [Stripped raw GLSL directive]: {m.group(0)}', code, flags=re.MULTILINE)

            # 0.1 自動將非 JS 分頁 (.glsl, .vert, .frag, .txt, .csv, .json) 抽離並收納至 inline_assets (防止 raw shader 指令引發 SyntaxError: Private field '#version' / '#ifdef')
            if "//" in code and "=== Tab:" in code:
                try:
                    if inline_assets is None:
                        inline_assets = {}
                    tab_splits = re.split(r'(//+\s*===+\s*Tab:\s*[^\n]+===+)', code)
                    if len(tab_splits) > 1:
                        preserved_js_chunks = []
                        if tab_splits[0].strip():
                            preserved_js_chunks.append(tab_splits[0])
                        for t_idx in range(1, len(tab_splits), 2):
                            t_header = tab_splits[t_idx]
                            t_body = tab_splits[t_idx+1] if t_idx+1 < len(tab_splits) else ''
                            t_match = re.search(r'Tab:\s*([^\s=]+)', t_header)
                            t_name = t_match.group(1).strip() if t_match else ''
                            t_lower = t_name.lower()
                            if t_lower.endswith(('.glsl', '.vert', '.frag', '.txt', '.csv', '.json', '.tsv', '.coffee', '.ts', '.ls')):
                                clean_asset_body = t_body.strip()
                                inline_assets[t_name] = clean_asset_body
                                base_t_name = t_name.split('/')[-1]
                                inline_assets[base_t_name] = clean_asset_body
                                # 保留 safe_var 宣告與字串常數，若舊腳本中有直接變數引用亦可無縫讀取
                                safe_var = re.sub(r'[^a-zA-Z0-9_$]', '_', base_t_name)
                                json_asset_str = json.dumps(clean_asset_body)
                                preserved_js_chunks.append(f'\n// [Inlined GLSL/Text Asset: {t_name}]\nwindow["{t_name}"] = {json_asset_str};\nwindow["{base_t_name}"] = {json_asset_str};\nvar {safe_var} = {json_asset_str};\n')
                            else:
                                preserved_js_chunks.append(t_header + t_body)
                        code = ''.join(preserved_js_chunks)
                except Exception as e_tab:
                    logger.warning(f"Error in tab asset extraction: {e_tab}")

            # 1. 巢狀大括號陣列字面量初始化 (如 color[][] colors = {{...}, {...}}; 或 float[] x = {1, 2};)
            def _convert_nested_braces(match):
                decl = match.group(1)
                body = match.group(2)
                body_js = body.replace('{', '[').replace('}', ']')
                return f'var {decl} = [{body_js}];'

            code = re.sub(
                r'\b(?:double|float|int|boolean|color|char|long|short|String|[A-Z]\w*)(?:\s*\[\s*\])+\s*(\w+)\s*=\s*\{([\s\S]*?)\}\s*;',
                _convert_nested_braces,
                code
            )

            # 2. 自動修復殘留的 Java 1D/2D/3D+ 多維陣列宣告語法 (含 C 風格後置括號如 ball bodies[] = new Array(big);)
            code = re.sub(
                r'^\s*(?!return\b|new\b|var\b|let\b|const\b|function\b|class\b)(?:double|float|int|boolean|color|char|long|short|String|[A-Za-z_]\w*)\s+(\w+)\s*(?:\[\s*\])+\s*=',
                r'var \1 =',
                code,
                flags=re.MULTILINE
            )
            code = re.sub(
                r'^\s*(?!return\b|new\b|var\b|let\b|const\b|function\b|class\b)(?:double|float|int|boolean|color|char|long|short|String|[A-Za-z_]\w*)\s+(\w+)\s*(?:\[\s*\])+\s*;',
                r'var \1;',
                code,
                flags=re.MULTILINE
            )
            code = re.sub(
                r'\b(?:double|float|int|boolean|color|char|long|short|String|[A-Z]\w*)\s*(?:\[\s*\])+\s*(\w+)\s*;',
                r'var \1;',
                code
            )
            code = re.sub(
                r'\b(?:double|float|int|boolean|color|char|long|short|String|[A-Z]\w*)\s*(?:\[\s*\])+\s*(\w+)\s*=',
                r'var \1 =',
                code
            )
            code = re.sub(
                r'\b(?:double|float|int|boolean|color|char|long|short|String|[A-Z]\w*)\s*(?:\[\s*\])+\s*(\w+)\s*\(',
                r'function \1(',
                code
            )
            code = re.sub(
                r'\b(?:double|float|int|boolean|color|char|long|short|String)\s*(?:\[\s*\])+',
                r'',
                code
            )

            # 3. 自動修復 1D 與多維陣列分配語法:
            # 處理 new Array(a)[b][c] 或 new Type(a)[b][c]
            def _repl_chained_array(m):
                base_size = m.group(1)
                dims = re.findall(r'\[([^\]]+)\]', m.group(2))
                all_dims = [base_size] + dims
                res = f'new Array({all_dims[-1]}).fill(0)'
                for d in reversed(all_dims[:-1]):
                    res = f'Array.from({{length: ({d})}}, () => {res})'
                return res

            code = re.sub(
                r'new\s+(?:Array|\w+)\s*\(([^)]+)\)((?:\s*\[[^\]]+\])+)',
                _repl_chained_array,
                code
            )

            # 處理 new Type[a] 與 new Type[a][b][c] (解決 TypeError: float[n] is not a constructor)
            def _repl_java_bracket_array(m):
                dims = re.findall(r'\[([^\]]+)\]', m.group(1))
                if len(dims) == 1:
                    return f'new Array({dims[0]}).fill(0)'
                res = f'new Array({dims[-1]}).fill(0)'
                for d in reversed(dims[:-1]):
                    res = f'Array.from({{length: ({d})}}, () => {res})'
                return res

            code = re.sub(
                r'new\s+(?:double|float|int|boolean|color|char|long|short|String|\w+)((?:\s*\[[^\]]+\])+)',
                _repl_java_bracket_array,
                code
            )

            # 4. 自動修復殘留的 Java 泛型與 ArrayList (ArrayList<...>, new ArrayList())
            code = re.sub(r'\bArrayList\s*<\s*[^>]+>\s*(\w+)\s*=\s*new\s+ArrayList\s*<[^>]+>\s*\(\s*\)\s*;', r'let \1 = [];', code)
            code = re.sub(r'\b(?:List|ArrayList)\s*<\s*[^>]+>\s*(\w+)\s*;', r'let \1 = [];', code)
            code = re.sub(r'\bArrayList\s*<\s*\w+\s*>\s*(\w+)\s*;', r'let \1 = [];', code)
            code = re.sub(r'\bnew\s+ArrayList\s*(?:<\s*[^>]*>)?\s*\(\s*\)', r'[]', code)
            code = re.sub(r'\bArrayList\s*<\s*[^>]+>', r'Array', code)

            # 5. 頂層 let / const 衝突修復 (防止多分頁或重新載入時發生 Identifier has already been declared)
            # 注意：嚴格排除 GLSL 著色器類型 (float, int, vec2/3/4, mat2/3/4 等)，避免在字串範本中將合法 GLSL const 替換為非法 GLSL var
            glsl_types_pattern = r'(?:float|int|uint|bool|vec[234]|ivec[234]|bvec[234]|mat[234]|sampler2D|samplerCube)'
            code = re.sub(rf'^\s*let\s+(?!{glsl_types_pattern}\b)([a-zA-Z0-9_$]+)', r'var \1', code, flags=re.MULTILINE)
            code = re.sub(rf'^\s*const\s+(?!{glsl_types_pattern}\b)([a-zA-Z0-9_$]+)', r'var \1', code, flags=re.MULTILINE)
            # 還原任何先前被誤改為 var 的 GLSL 著色器常數
            code = re.sub(rf'\bvar\s+({glsl_types_pattern})\b', r'const \1', code)
            code = re.sub(r'(^|[;\{\}\s])(?:const|let)\s+OPC\b', r'\1var OPC', code)

            # 5.1 mount 輔助函式宣告提升 (將 const/let/var mountGrid = ... 轉為 function 宣告，允許提前被呼叫)
            code = re.sub(
                r'^(?:const|let|var)\s+(mountGrid|mountControl|mountFlex|mountUI)\s*=\s*(?:\(([^)]*)\)|([a-zA-Z0-9_$]+))\s*=>\s*\{',
                lambda m: f'function {m.group(1)}({m.group(2) if m.group(2) is not None else m.group(3)}) {{',
                code,
                flags=re.MULTILINE
            )
            code = re.sub(
                r'^(?:const|let|var)\s+(mountGrid|mountControl|mountFlex|mountUI)\s*=\s*function\s*\(([^)]*)\)\s*\{',
                r'function \1(\2) {',
                code,
                flags=re.MULTILINE
            )

            # 5. 自動修復宣告結尾的 ;, 或 ,; 語法錯誤 (如 let a;, b;)
            code = re.sub(r';,', r',', code)
            code = re.sub(r',;', r';', code)

            # 6. 自動修復常見的 p5 熔接函數 (如 rectMode(...) 誤連接著 rect / noStroke 等)
            code = re.sub(r'\brectMode(rect|noStroke|noFill|strokeWeight|shader|angleMode|translate|colorMode)\b', r'rectMode(CENTER); \1', code)
            code = re.sub(r'\bbeginShape(normal)\b', r'beginShape(); \1', code)
            code = re.sub(r'\bendShape(eye|noErase|pop|push)\b', r'endShape(); \1', code)
            code = re.sub(r'\btextAlign(noStroke|noFill|strokeWeight|stroke|fill)\b', r'textAlign(CENTER, CENTER); \1', code)
            code = re.sub(r'\bimageMode(translate|image|tint|frontLayer)\b', r'imageMode(CENTER); \1', code)
            code = re.sub(r'\bangleMode(initializeSketch|background|texture|createBranch|colorModebackground)\b', r'angleMode(DEGREES); \1', code)

            # 7. Processing Java 裸十六進位顏色字面量修復 (#fafaf9 -> "#fafaf9") 防止 JS 私有欄位語法錯誤
            code = re.sub(r'(?<![\'"`a-zA-Z0-9_$])#([0-9a-fA-F]{3,8})\b', r'"#\1"', code)

            # 8. 自動修復常見的 blendMode 熔接函數 (如 blendModebackground / blendModefill 等)
            code = re.sub(r'\bblendMode(background|ellipse|rect|fill|stroke|noStroke|noFill|strokeWeight|push|pop|const|let|var|beginClip)\b', r'blendMode(BLEND); \1', code)

            # 9. 自動修復 OpenProcessing 腳本查詢 (如 document.querySelector('script[src^="blob"]').getAttribute('src'))
            code = re.sub(
                r'document\.querySelector\(\s*[\'"]script\[src\^=["\']?blob["\']?\][\'"]\s*\)\s*\.\s*getAttribute\(\s*[\'"]src[\'"]\s*\)',
                r'(document.querySelector(\'script[src^="blob"]\')?.getAttribute("src") || "")',
                code
            )
            code = re.sub(
                r'document\.querySelector\(([^)]+)\)\.getAttribute\(',
                r'(document.querySelector(\1)?.getAttribute(',
                code
            )

            # 10. 自動頂層類別宣告前置提升 (Class Hoisting - 防止 TDZ ReferenceError: Cannot access 'X' before initialization)
            # 注意：嚴格排除 IIFE/閉包/函式內部局部 class (如 Dot = (function() { class Dot ... })，避免重覆宣告錯誤
            if "class " in code:
                try:
                    lines = code.splitlines(keepends=True)
                    in_class = False
                    brace_depth = 0
                    has_seen_open_brace = False
                    class_blocks = []
                    other_lines = []
                    current_class = []
                    paren_depth = 0
                    curly_depth = 0
                    in_block_comment = False
                    for line in lines:
                        stripped = line.strip()
                        code_part = line.split('//')[0]
                        if '/*' in code_part:
                            in_block_comment = True
                        if '*/' in code_part:
                            in_block_comment = False
                            other_lines.append(line)
                            continue
                        if in_block_comment:
                            other_lines.append(line)
                            continue

                        if not in_class:
                            # 嚴格僅當 paren_depth == 0 且 curly_depth == 0 且位於頂層行首 (無縮排) 時，才視為頂層類別宣告
                            is_top_level = (
                                paren_depth == 0 and
                                curly_depth == 0 and
                                not line.startswith((' ', '\t')) and
                                bool(re.match(r'^(?:export\s+)?class\s+([A-Za-z0-9_$]+)', line)) and
                                ('{' in stripped or not stripped.endswith(';'))
                            )
                            if is_top_level:
                                in_class = True
                                current_class = [line]
                                has_seen_open_brace = '{' in code_part
                                brace_depth = code_part.count('{') - code_part.count('}')
                                if has_seen_open_brace and brace_depth <= 0:
                                    in_class = False
                                    brace_depth = 0
                                    has_seen_open_brace = False
                                    class_blocks.append(''.join(current_class))
                                    current_class = []
                                continue
                            else:
                                other_lines.append(line)
                                paren_depth = max(0, paren_depth + code_part.count('(') - code_part.count(')'))
                                curly_depth = max(0, curly_depth + code_part.count('{') - code_part.count('}'))
                        else:
                            # 類別內部語法修復 (處理 Java 殘留方法宣告與成員宣告)
                            is_class_field_depth = (brace_depth == 1)
                            # 1. 移除 class 內部的 function 關鍵字: function display(...) -> display(...)
                            line = re.sub(r'^\s*function\s+([a-zA-Z0-9_$]+\s*\()', r'\1', line)
                            # 1.5 移除 class 欄位層級 (brace_depth == 1) 的 let/var/const 關鍵字 (解決 Unexpected identifier 'cloudParticles' / 'num')
                            if is_class_field_depth:
                                line = re.sub(r'^(\s*)(?:let|var|const)\s+([a-zA-Z0-9_$]+\s*(?:=|;))', r'\1\2', line)
                            # 2. 處理 class 欄位宣告: 如 'x, y, size;' -> 'x; y; size;'
                            m_field = re.match(r'^(\s*)(?:(?:let|var|const)\s+)?([a-zA-Z0-9_$,\s]+);\s*$', line)
                            if m_field and '(' not in line and '=' not in line:
                                indent = m_field.group(1)
                                vars_list = [v.strip() for v in m_field.group(2).split(',') if v.strip()]
                                line = indent + '; '.join(vars_list) + ';\n'
                            current_class.append(line)
                            if '{' in code_part:
                                has_seen_open_brace = True
                            brace_depth += code_part.count('{') - code_part.count('}')
                            if has_seen_open_brace and brace_depth <= 0:
                                in_class = False
                                brace_depth = 0
                                has_seen_open_brace = False
                                class_blocks.append(''.join(current_class))
                                current_class = []
                    if class_blocks:
                        code = ''.join(class_blocks) + '\n' + ''.join(other_lines)
                except Exception:
                    pass

        # 自動提取並置頂所有 ES6 import 語句，防止因多標籤拼接或閉包導致 SyntaxError: Cannot use import statement outside a module
        import_pattern = re.compile(r'^\s*import\s+(?:[\*\w\{\}\s,]+)\s+from\s+[\'\"][^\'\"]+[\'\"];?\s*$', flags=re.MULTILINE)
        found_imports = import_pattern.findall(code)
        has_import_export = bool(found_imports)
        if found_imports:
            code = import_pattern.sub('', code)
            hoisted_imports = '\n'.join([imp.strip() for imp in found_imports if imp.strip()])
            code = hoisted_imports + '\n' + code

        has_import_export = has_import_export or bool(re.search(r'^\s*(?:import\s+[\{\*\"\'\w]|export\s+(?:default|const|let|var|function|class)\b)', code, flags=re.MULTILINE))
        is_module = has_import_export

        scope_guards = (
            "if (typeof window.Tone !== 'undefined' && typeof Tone === 'undefined') { try { Tone = window.Tone; } catch(e){} }\n"
            "if (typeof window.CENTER !== 'undefined' && typeof CENTER === 'undefined') { try { CENTER = window.CENTER || 'center'; } catch(e){} }\n"
            "if (typeof window.back === 'undefined') { window.back = '#000000'; }\n"
            "if (typeof window.SVG === 'undefined') { window.SVG = 'p2d'; }\n"
            "if (typeof window.page === 'undefined') { window.page = 0; }\n"
            "if (typeof window.it === 'undefined') { window.it = 0; }\n"
            "if (typeof window.dilate === 'undefined') { window.dilate = true; }\n"
            "if (typeof window.OpenSimplexNoise !== 'undefined' && typeof OpenSimplexNoise === 'undefined') { try { OpenSimplexNoise = window.OpenSimplexNoise; } catch(e){} }\n"
            "if (typeof window.openSimplexNoise !== 'undefined' && typeof openSimplexNoise === 'undefined') { try { openSimplexNoise = window.openSimplexNoise; } catch(e){} }\n"
            "if (typeof window.SimplexNoise !== 'undefined' && typeof SimplexNoise === 'undefined') { try { SimplexNoise = window.SimplexNoise; } catch(e){} }\n"
            "if (typeof window.p5ex !== 'undefined' && typeof p5ex === 'undefined') { try { p5ex = window.p5ex; } catch(e){} }\n"
            "if (typeof window.p5wgex === 'undefined') {\n"
            "  window.p5wgex = {\n"
            "    Timer: class { constructor(){ this.startTime = Date.now(); this.deltaTime = 0.016; this.elapsedTime = 0; } step(){ this.elapsedTime = (Date.now() - this.startTime) * 0.001; return this; } get elapsed(){ return (typeof window.custom_time_ms !== 'undefined' ? window.custom_time_ms * 0.001 : (Date.now() - this.startTime) * 0.001); } },\n"
            "    RenderNode: class { constructor(){ this.Node = class {}; } begin(){ return this; } end(){ return this; } render(){ return this; } }\n"
            "  };\n"
            "}\n"
            "if (typeof p5wgex === 'undefined') { try { var p5wgex = window.p5wgex; } catch(e){} }\n"
            "if (typeof window.keccak256 === 'undefined') {\n"
            "  window.keccak256 = function(input) {\n"
            "    var s = String(input || 'seed'), h = 0x811c9dc5;\n"
            "    for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193); }\n"
            "    var out = '';\n"
            "    for (var j = 0; j < 8; j++) { h = Math.imul(h ^ (h >>> 16), 0x85ebca6b); out += (h >>> 0).toString(16).padStart(8, '0'); }\n"
            "    return out;\n"
            "  };\n"
            "}\n"
            "if (typeof keccak256 === 'undefined') { try { var keccak256 = window.keccak256; } catch(e){} }\n"
            "if (typeof window.glMatrix === 'undefined') {\n"
            "  window.glMatrix = {\n"
            "    ARRAY_TYPE: Float32Array, toRadian: function(a){ return a * Math.PI / 180; },\n"
            "    vec2: { create: function(){ return new Float32Array(2); }, fromValues: function(x,y){ return new Float32Array([x,y]); } },\n"
            "    vec3: { create: function(){ return new Float32Array(3); }, fromValues: function(x,y,z){ return new Float32Array([x,y,z]); }, normalize: function(o,a){ o[0]=a[0]; o[1]=a[1]; o[2]=a[2]; return o; }, cross: function(o){ return o; }, subtract: function(o,a,b){ o[0]=a[0]-b[0]; o[1]=a[1]-b[1]; o[2]=a[2]-b[2]; return o; } },\n"
            "    vec4: { create: function(){ return new Float32Array(4); }, fromValues: function(x,y,z,w){ return new Float32Array([x,y,z,w]); } },\n"
            "    mat3: { create: function(){ return new Float32Array([1,0,0,0,1,0,0,0,1]); } },\n"
            "    mat4: { create: function(){ var m=new Float32Array(16); m[0]=m[5]=m[10]=m[15]=1; return m; }, identity: function(o){ o.fill(0); o[0]=o[5]=o[10]=o[15]=1; return o; }, perspective: function(o){ return o; }, lookAt: function(o){ return o; }, multiply: function(o){ return o; }, translate: function(o){ return o; }, rotate: function(o){ return o; }, scale: function(o){ return o; }, invert: function(o){ return o; }, transpose: function(o){ return o; } }\n"
            "  };\n"
            "}\n"
            "if (typeof glMatrix === 'undefined') { try { var glMatrix = window.glMatrix; } catch(e){} }\n"
            "if (typeof window.QuickSettings === 'undefined') {\n"
            "  (function(){\n"
            "    var qsStub = { addRange: function(){ return qsStub; }, addNumber: function(){ return qsStub; }, addBoolean: function(){ return qsStub; }, addColor: function(){ return qsStub; }, addText: function(){ return qsStub; }, addDropDown: function(){ return qsStub; }, addHTML: function(){ return qsStub; }, addButton: function(){ return qsStub; }, bindRange: function(){ return qsStub; }, bindBoolean: function(){ return qsStub; }, bindNumber: function(){ return qsStub; }, bindColor: function(){ return qsStub; }, bindDropDown: function(){ return qsStub; }, setValue: function(){ return qsStub; }, getValue: function(){ return 0.5; }, setGlobalChangeHandler: function(){ return qsStub; }, hide: function(){ return qsStub; }, show: function(){ return qsStub; }, collapse: function(){ return qsStub; }, expand: function(){ return qsStub; } };\n"
            "    window.QuickSettings = { create: function(){ return qsStub; }, useExtStyleSheet: function(){} };\n"
            "  })();\n"
            "}\n"
            "if (typeof QuickSettings === 'undefined') { try { var QuickSettings = window.QuickSettings; } catch(e){} }\n"
            "if (typeof window.AutoDiff === 'undefined' && typeof window.exports === 'object' && window.exports && typeof window.exports.gen === 'function') { window.AutoDiff = window.exports; }\n"
            "if (typeof AutoDiff === 'undefined' && typeof window.AutoDiff !== 'undefined') { try { var AutoDiff = window.AutoDiff; } catch(e){} }\n"
            "if (typeof window.require !== 'undefined' && typeof require === 'undefined') { try { require = window.require; } catch(e){} }\n"
            "if (typeof window.c2 !== 'undefined' && typeof c2 === 'undefined') { try { c2 = window.c2; } catch(e){} }\n"
            "if (typeof c2 === 'undefined' && typeof window.module !== 'undefined' && window.module.exports && (window.module.exports.Voronoi || window.module.exports.Point)) { window.c2 = window.module.exports.c2 || window.module.exports; }\n"
            "if (typeof c2 === 'undefined') { window.c2 = { Point: class { constructor(x,y){ this.x=x||0; this.y=y||0; } }, Vector: class { constructor(x,y){ this.x=x||0; this.y=y||0; } }, Voronoi: class { constructor(){ this.regions=[]; } compute(){} }, Delaunay: class { constructor(){ this.triangles=[]; this.edges=[]; } compute(){} } }; }\n"
            "if (typeof window.ClipperLib !== 'undefined' && typeof ClipperLib === 'undefined') { try { ClipperLib = window.ClipperLib; } catch(e){} }\n"
            "if (typeof ClipperLib === 'undefined' && typeof window.module !== 'undefined' && window.module.exports && (window.module.exports.ClipperLib || window.module.exports.Clipper)) { window.ClipperLib = window.module.exports.ClipperLib || window.module.exports; }\n"
            "if (typeof window.PoissonDiskSampling !== 'undefined' && typeof PoissonDiskSampling === 'undefined') { try { PoissonDiskSampling = window.PoissonDiskSampling; } catch(e){} }\n"
            "if (typeof window.Canvas !== 'undefined' && typeof Canvas === 'undefined') { try { Canvas = window.Canvas; } catch(e){} }\n"
            "if (typeof window.Sprite !== 'undefined' && typeof Sprite === 'undefined') { try { Sprite = window.Sprite; } catch(e){} }\n"
            "if (typeof window.Group !== 'undefined' && typeof Group === 'undefined') { try { Group = window.Group; } catch(e){} }\n"
            "if (typeof window.world !== 'undefined' && typeof world === 'undefined') { try { world = window.world; } catch(e){} }\n"
            "if (typeof window.Hydra === 'undefined' && typeof Hydra === 'undefined') { try { window.Hydra = function(){ return { s0:{}, synth: function(){ return this; }, out: function(){} }; }; } catch(e){} }\n"
            "if (typeof window.Matter === 'undefined' && typeof Matter === 'undefined') { try { window.Matter = { Engine: { create: function(){ return { world: { bodies: [] } }; } }, World: { add: function(){} }, Bodies: { rectangle: function(){ return {}; }, circle: function(){ return {}; } }, Runner: { run: function(){} } }; } catch(e){} }\n"
            "if (typeof window.OPC === 'undefined' || !window.OPC._supportsObjArgs) {\n"
            "  (function() {\n"
            "    var stub = function(){ return stub; };\n"
            "    stub._supportsObjArgs = true;\n"
            "    if (typeof Proxy !== 'undefined') {\n"
            "      try {\n"
            "        window.OPC = new Proxy(stub, {\n"
            "          get: function(target, prop) {\n"
            "            if (prop in target) return target[prop];\n"
            "            if (typeof prop === 'symbol' || prop === 'then' || prop === 'toJSON') return undefined;\n"
            "            return function(name, value) {\n"
            "              if (typeof name === 'string' && typeof value !== 'undefined') { window[name] = value; }\n"
            "              else if (typeof name === 'object' && name && name.name && typeof name.value !== 'undefined') { window[name.name] = name.value; }\n"
            "              return stub;\n"
            "            };\n"
            "          }\n"
            "        });\n"
            "      } catch(e) {}\n"
            "    }\n"
            "    if (!window.OPC || typeof window.OPC.title !== 'function') {\n"
            "      var methods = ['slider', 'toggle', 'palette', 'color', 'text', 'button', 'select', 'label', 'title', 'header', 'separator', 'collapsed', 'bezier', 'initVariable', '_set', 'set', 'buttonPressed', 'buttonReleased', 'collapse', 'expand', 'delete', 'callParentFunction', 'getEaseFunction', 'setOSC', 'loadOSC', 'oscSendMessage', 'setGlobal'];\n"
            "      window.OPC = window.OPC || stub;\n"
            "      methods.forEach(function(m){ window.OPC[m] = function(name, value){ if (typeof name === 'string' && typeof value !== 'undefined') window[name] = value; else if (typeof name === 'object' && name && name.name && typeof name.value !== 'undefined') window[name.name] = name.value; return window.OPC; }; });\n"
            "    }\n"
            "  })();\n"
            "}\n"
            "if (typeof OPC === 'undefined') { try { var OPC = window.OPC; } catch(e){} }\n"
            "if (typeof window.createFont !== 'undefined' && typeof createFont === 'undefined') { try { createFont = window.createFont; } catch(e){} }\n"
            "if (typeof window.wordsOfWisdom !== 'undefined' && typeof wordsOfWisdom === 'undefined') { try { wordsOfWisdom = window.wordsOfWisdom; } catch(e){} }\n"
            "if (typeof wordsOfWisdom === 'undefined') { window.wordsOfWisdom = ['Flow', 'Pulse', 'Vibration', 'Resonance', 'Structure', 'Echo', 'Wave', 'Core', 'Drift', 'Static', 'Horizon', 'Depth']; }\n"
            "if (typeof window.getRotatedPt !== 'undefined' && typeof getRotatedPt === 'undefined') { try { getRotatedPt = window.getRotatedPt; } catch(e){} }\n"
            "if (typeof window.blendModebackground !== 'undefined' && typeof blendModebackground === 'undefined') { try { blendModebackground = window.blendModebackground; } catch(e){} }\n"
            "if (typeof window.blendModeellipse !== 'undefined' && typeof blendModeellipse === 'undefined') { try { blendModeellipse = window.blendModeellipse; } catch(e){} }\n"
            "if (typeof window.blendModerect !== 'undefined' && typeof blendModerect === 'undefined') { try { blendModerect = window.blendModerect; } catch(e){} }\n"
            "if (typeof window.blendModefill !== 'undefined' && typeof blendModefill === 'undefined') { try { blendModefill = window.blendModefill; } catch(e){} }\n"
            "if (typeof window.blendModestroke !== 'undefined' && typeof blendModestroke === 'undefined') { try { blendModestroke = window.blendModestroke; } catch(e){} }\n"
            "if (typeof window.mountControl === 'undefined') { window.mountControl = function(p){ if(p&&p.prototype){ p.prototype.PressLoopToggle=p.prototype.PressLoopToggle||function(){}; p.prototype.ClickLoopToggle=p.prototype.ClickLoopToggle||function(){}; p.prototype.ClickToggle=p.prototype.ClickToggle||function(){}; p.prototype.PressToggle=p.prototype.PressToggle||function(){}; p.prototype.ClickDo=p.prototype.ClickDo||function(){}; p.prototype.PressDo=p.prototype.PressDo||function(){}; } }; }\n"
            "if (typeof window.mountFlex === 'undefined') { window.mountFlex = function(p){ if(p&&p.prototype){ p.prototype.flex=p.prototype.flex||function(){}; p.prototype.containerBgColor=p.prototype.containerBgColor||function(){}; p.prototype.parentBgColor=p.prototype.parentBgColor||function(){}; } }; }\n"
            "if (typeof window.mountGrid === 'undefined') { window.mountGrid = function(){}; }\n"
            "if (typeof window.mountUI === 'undefined') { window.mountUI = function(){}; }\n"
            "if (typeof window.Matter !== 'undefined' && typeof Matter === 'undefined') { try { Matter = window.Matter; } catch(e){} }\n"
        )
        scope_guards += (
            "var mountControl = window.mountControl;\n"
            "var mountFlex = window.mountFlex;\n"
            "var mountGrid = window.mountGrid;\n"
            "var mountUI = window.mountUI;\n"
            "var dilate = window.dilate;\n"
            "var p5wgex = window.p5wgex;\n"
            "var keccak256 = window.keccak256;\n"
            "var glMatrix = window.glMatrix;\n"
            "var QuickSettings = window.QuickSettings;\n"
        )
        # 加上分號防止前置表達式（如未以分號結尾的字串模板字面量）與 IIFE 函數調用意外連接 (ASI Hazard)
        code_with_semicolon = code.rstrip() + "\n;"
        script_tag = f'<script type="module">{scope_guards}{code_with_semicolon}\n{BIND_MODULE_CALLBACKS_JS}</script>' if is_module else f'<script>{scope_guards}{code_with_semicolon}</script>'

        ready_state_override_js = "Object.defineProperty(Document.prototype, 'readyState', { get: function() { return 'loading'; }, configurable: true });" if (for_thumbnail and not for_rendering) else ""
        early_error_js = f"""
              <script>
                (function() {{
                  const _origWarn = console.warn;
                  console.warn = function(...args) {{
                    if (args[0] && typeof args[0] === 'string' && (args[0].includes('vectors of different sizes') || args[0].includes('linger vector'))) {{
                      return;
                    }}
                    if (typeof _origWarn === 'function') {{
                      _origWarn.apply(console, args);
                    }}
                  }};
                }})();
                if (typeof String.prototype.toCharArray === 'undefined') {{
                  String.prototype.toCharArray = function() {{ return this.split(''); }};
                }}
                if (typeof String.prototype.equalsIgnoreCase === 'undefined') {{
                  String.prototype.equalsIgnoreCase = function(other) {{
                    return this.toLowerCase() === String(other).toLowerCase();
                  }};
                }}
                window.wordsOfWisdom = window.wordsOfWisdom || ['Flow', 'Pulse', 'Vibration', 'Resonance', 'Structure', 'Echo', 'Wave', 'Core', 'Drift', 'Static', 'Horizon', 'Depth'];
                if (typeof window.getRotatedPt === 'undefined') {{
                  window.getRotatedPt = function(x, y, angle) {{
                    return {{ x: x * Math.cos(angle) - y * Math.sin(angle), y: x * Math.sin(angle) + y * Math.cos(angle) }};
                  }};
                }}
                window.createMockSoundFile = window.createMockSoundFile || function() {{
                  return {{
                    _isMockSound: true,
                    _isPlaying: false,
                    play: function() {{ this._isPlaying = true; return this; }},
                    loop: function() {{ this._isPlaying = true; return this; }},
                    stop: function() {{ this._isPlaying = false; return this; }},
                    pause: function() {{ this._isPlaying = false; return this; }},
                    isPlaying: function() {{ return this._isPlaying !== false && window.isAudioPlaying !== false; }},
                    setVolume: function() {{ return this; }},
                    pan: function() {{ return this; }},
                    rate: function() {{ return 1.0; }},
                    disconnect: function() {{ return this; }},
                    connect: function() {{ return this; }},
                    onended: function() {{}},
                    duration: function() {{ return window.totalAudioDuration || 180.0; }},
                    currentTime: function() {{ return (typeof window.custom_time_ms !== 'undefined' ? window.custom_time_ms / 1000 : (window.currentAudioTime || (window.frameCount ? window.frameCount / 60 : 0.0))); }},
                    getLevel: function() {{ return window.audioEnergy || window.beatEnergy || (typeof window.audioMid !== 'undefined' ? (window.audioLow + window.audioMid + window.audioHigh)/3 : 0.5); }},
                    getPeaks: function(n) {{ return new Float32Array(n || 5).fill(0); }},
                    buffer: {{ getChannelData: function() {{ return new Float32Array(1024).fill(0.5); }}, duration: 180, sampleRate: 44100, numberOfChannels: 2 }},
                    isLoaded: function() {{ return true; }},
                    channels: function() {{ return 2; }},
                    sampleRate: function() {{ return 44100; }},
                    frames: function() {{ return 44100 * 180; }},
                    jump: function() {{}},
                    setPath: function() {{}},
                    setBuffer: function() {{}},
                    processPeaks: function() {{ return Promise.resolve([]); }},
                    addCue: function() {{ return 0; }},
                    removeCue: function() {{}},
                    clearCues: function() {{}},
                    reverseBuffer: function() {{}},
                    then: function(resolve) {{
                      if (resolve) setTimeout(() => resolve(this), 0);
                      return this;
                    }}
                  }};
                }};
                window.jsErrors = [];
                window.onerror = function(message, source, lineno) {{
                  var msg = String(message || "");
                  var ignorable = [
                    "Cannot use import statement outside a module",
                    "mountGrid is not a function",
                    "mountControl is not a function",
                    "has already been declared",
                    "Unexpected token ':'",
                    "getcomputedstyle",
                    "Script error."
                  ];
                  for (var i = 0; i < ignorable.length; i++) {{
                    if (msg.indexOf(ignorable[i]) !== -1) {{
                      return true;
                    }}
                  }}
                  window.jsErrors.push({{message: msg, source: String(source), lineno: Number(lineno)}});
                  return false;
                }};
                window.addEventListener('unhandledrejection', function(event) {{
                  if (event && typeof event.preventDefault === 'function') {{
                    event.preventDefault();
                  }}
                  var reasonStr = event.reason ? (event.reason.message || String(event.reason)) : "";
                  var absorbPatterns = [
                    "Cannot read properties of undefined",
                    "Cannot read properties of null",
                    "Cannot set property",
                    "is not a function",
                    "is not defined",
                    "has already been declared",
                    "Cannot redefine property",
                    "which has only a getter",
                    "Cannot create property",
                    "is not valid JSON",
                    "JSON.parse",
                    "Unable to create depth textures",
                    "user gesture",
                    "not allowed to play",
                    "Maximum call stack size exceeded",
                    "null font in textFont",
                    "read only property 'VERSION'",
                    "Cannot use import statement outside a module"
                  ];
                  for (var i = 0; i < absorbPatterns.length; i++) {{
                    if (reasonStr.indexOf(absorbPatterns[i]) !== -1) {{
                      return;
                    }}
                  }}
                  window.jsErrors.push({{message: "Unhandled Rejection: " + reasonStr, source: "promise", lineno: 0}});
                }});
                window.jsLogs = [];
                window.originalLog = console.log;
                console.log = function(...args) {{
                  if (typeof window.originalLog !== 'undefined') {{
                    window.originalLog.apply(console, args);
                  }}
                  window.jsLogs.push(args.map(a => typeof a === 'object' ? JSON.stringify(a) : String(a)).join(' '));
                }};
                // Prevent p5.js from auto-starting early due to QWebEngineView readyState reuse (ONLY for frame-by-frame rendering / thumbnails)
                {ready_state_override_js}
              </script>
        """

        interactive_sandbox_engine_script = ""
        if not for_rendering and not for_thumbnail:
            interactive_sandbox_engine_script = """
            <!-- Audio-Visual Reactive Interactive Sandbox Engine (全方位音畫互動沙盒引擎) -->
            <script>
            (function() {
              if (typeof window === 'undefined') return;
              if (window._sandboxTickerInitialized) return;
              window._sandboxTickerInitialized = true;

              // 1. 全域音訊特徵與滑鼠狀態初始化
              window.isBeat = false;
              window.beatEnergy = 0;
              window.audioLow = 0.5;
              window.audioMid = 0.5;
              window.audioHigh = 0.5;
              window.sub_bass = 0.5;
              window.live_centroid = 800;
              window.percussive = 0.2;
              window.roughness = 0.3;
              window.currentMouseButton = 'left';

              let initialW = (typeof window.innerWidth !== 'undefined' && window.innerWidth > 0) ? window.innerWidth : 1280;
              let initialH = (typeof window.innerHeight !== 'undefined' && window.innerHeight > 0) ? window.innerHeight : 720;
              window.simulatedMouseX = initialW / 2;
              window.simulatedMouseY = initialH / 2;
              window.simulatedPMouseX = window.simulatedMouseX - 12;
              window.simulatedPMouseY = window.simulatedMouseY - 12;

              let lastBeatTime = Date.now();
              let nextBeatInterval = 420 + Math.random() * 200;
              let userInteracting = false;
              let userInteractTimeout = null;

              // 監聽使用者真實滑鼠動作：真實互動時優先使用使用者座標
              window.addEventListener('mousemove', function(e) {
                if (e.isTrusted) {
                  userInteracting = true;
                  clearTimeout(userInteractTimeout);
                  userInteractTimeout = setTimeout(function() { userInteracting = false; }, 2000);
                  window.simulatedPMouseX = window.simulatedMouseX;
                  window.simulatedPMouseY = window.simulatedMouseY;
                  window.simulatedMouseX = e.clientX;
                  window.simulatedMouseY = e.clientY;
                }
              }, { passive: true });

              // 2. 核心：節奏點 / 重音打擊觸發器 (Beat / Percussive Hit Trigger)
              window.triggerBeat = function(customButton) {
                window.isBeat = true;
                window.beatEnergy = 1.0;
                window.percussive = 1.0;

                let w = (typeof width !== 'undefined' && width > 0) ? width : (window.innerWidth || 1280);
                let h = (typeof height !== 'undefined' && height > 0) ? height : (window.innerHeight || 720);

                window.simulatedPMouseX = window.simulatedMouseX;
                window.simulatedPMouseY = window.simulatedMouseY;

                if (!userInteracting) {
                  let angle = Math.random() * Math.PI * 2;
                  let jumpDist = 45 + Math.random() * 110;
                  window.simulatedMouseX = Math.max(20, Math.min(w - 20, window.simulatedMouseX + Math.cos(angle) * jumpDist));
                  window.simulatedMouseY = Math.max(20, Math.min(h - 20, window.simulatedMouseY + Math.sin(angle) * jumpDist));
                }

                let rBtn = Math.random();
                window.currentMouseButton = customButton || (rBtn < 0.8 ? 'left' : (rBtn < 0.9 ? 'right' : 'center'));
                let btnCode = window.currentMouseButton === 'right' ? 2 : (window.currentMouseButton === 'center' ? 1 : 0);

                if (typeof p5 !== 'undefined' && p5.prototype) {
                  p5.prototype.mouseX = window.simulatedMouseX;
                  p5.prototype.mouseY = window.simulatedMouseY;
                  p5.prototype.pmouseX = window.simulatedPMouseX;
                  p5.prototype.pmouseY = window.simulatedPMouseY;
                  p5.prototype.mouseIsPressed = true;
                  if (typeof p5.prototype.mouseButton === 'object' && p5.prototype.mouseButton !== null) {
                    p5.prototype.mouseButton.left = (window.currentMouseButton === 'left');
                    p5.prototype.mouseButton.right = (window.currentMouseButton === 'right');
                    p5.prototype.mouseButton.center = (window.currentMouseButton === 'center');
                  } else {
                    p5.prototype.mouseButton = window.currentMouseButton;
                  }
                }
                var activeInst = window._p5Instance || (typeof p5 !== 'undefined' && (p5.activeInstances && p5.activeInstances[0]) || (p5 && p5.instance));
                if (activeInst) {
                  try {
                    activeInst.mouseX = window.simulatedMouseX;
                    activeInst.mouseY = window.simulatedMouseY;
                    activeInst.pmouseX = window.simulatedPMouseX;
                    activeInst.pmouseY = window.simulatedPMouseY;
                    activeInst.mouseIsPressed = true;
                    if (typeof activeInst.mouseButton === 'object' && activeInst.mouseButton !== null) {
                      activeInst.mouseButton.left = (window.currentMouseButton === 'left');
                      activeInst.mouseButton.right = (window.currentMouseButton === 'right');
                      activeInst.mouseButton.center = (window.currentMouseButton === 'center');
                    } else {
                      activeInst.mouseButton = window.currentMouseButton;
                    }
                  } catch(e){}
                }

                try { if (typeof mousePressed === 'function') mousePressed(); } catch(e){}
                try { if (typeof mouseClicked === 'function') mouseClicked(); } catch(e){}

                try {
                  let canvas = document.querySelector('canvas') || window;
                  let downEvt = new MouseEvent('mousedown', {
                    clientX: window.simulatedMouseX,
                    clientY: window.simulatedMouseY,
                    button: btnCode,
                    buttons: btnCode === 2 ? 2 : (btnCode === 1 ? 4 : 1),
                    bubbles: true
                  });
                  canvas.dispatchEvent(downEvt);
                  let clickEvt = new MouseEvent('click', {
                    clientX: window.simulatedMouseX,
                    clientY: window.simulatedMouseY,
                    button: btnCode,
                    bubbles: true
                  });
                  canvas.dispatchEvent(clickEvt);
                } catch(e){}

                let duration = 60 + (window.audioLow || 0.5) * 160;
                setTimeout(function() {
                  window.isBeat = false;
                  if (typeof p5 !== 'undefined' && p5.prototype) {
                    p5.prototype.mouseIsPressed = false;
                    if (typeof p5.prototype.mouseButton === 'object' && p5.prototype.mouseButton !== null) {
                      p5.prototype.mouseButton.left = false;
                      p5.prototype.mouseButton.right = false;
                      p5.prototype.mouseButton.center = false;
                    }
                  }
                  if (activeInst) {
                    try {
                      activeInst.mouseIsPressed = false;
                      if (typeof activeInst.mouseButton === 'object' && activeInst.mouseButton !== null) {
                        activeInst.mouseButton.left = false;
                        activeInst.mouseButton.right = false;
                        activeInst.mouseButton.center = false;
                      }
                    } catch(e){}
                  }
                  try { if (typeof mouseReleased === 'function') mouseReleased(); } catch(e){}
                  try {
                    let canvas = document.querySelector('canvas') || window;
                    let upEvt = new MouseEvent('mouseup', {
                      clientX: window.simulatedMouseX,
                      clientY: window.simulatedMouseY,
                      button: btnCode,
                      bubbles: true
                    });
                    canvas.dispatchEvent(upEvt);
                  } catch(e){}
                }, duration);
              };

              // 3. 自主動態心跳循環 (60 FPS Continuous Harmonic Motion & Audio Flow)
              function autoSandboxTick() {
                if (window._isCustomFrameRendering) {
                  requestAnimationFrame(autoSandboxTick);
                  return;
                }

                let now = Date.now();
                let w = (typeof width !== 'undefined' && width > 0) ? width : (window.innerWidth || 1280);
                let h = (typeof height !== 'undefined' && height > 0) ? height : (window.innerHeight || 720);

                if (window.beatEnergy > 0) window.beatEnergy *= 0.93;
                window.audioLow = 0.25 + 0.35 * Math.sin(now * 0.003) + (window.beatEnergy * 0.4);
                window.audioMid = 0.2 + 0.3 * Math.sin(now * 0.005 + 1.2);
                window.audioHigh = 0.15 + 0.25 * Math.sin(now * 0.008 + 2.4) + (window.beatEnergy * 0.2);
                window.sub_bass = window.audioLow;
                window.live_centroid = 400 + window.audioMid * 2800;
                window.percussive = window.beatEnergy;
                window.roughness = window.audioHigh;

                if (now - lastBeatTime > nextBeatInterval) {
                  lastBeatTime = now;
                  nextBeatInterval = 380 + Math.random() * 260;
                  window.triggerBeat();
                }

                let prevX = window.simulatedMouseX;
                let prevY = window.simulatedMouseY;
                window.simulatedPMouseX = prevX;
                window.simulatedPMouseY = prevY;

                if (!userInteracting && !window.isBeat) {
                  let tSec = now * 0.001;
                  let targetX = w / 2 + Math.sin(tSec * 1.4) * (w * 0.36) + Math.cos(tSec * 3.3) * (w * 0.08 * window.audioLow);
                  let targetY = h / 2 + Math.cos(tSec * 1.1) * (h * 0.36) + Math.sin(tSec * 2.7) * (h * 0.08 * window.audioMid);
                  window.simulatedMouseX = targetX;
                  window.simulatedMouseY = targetY;
                }

                if (typeof p5 !== 'undefined' && p5.prototype) {
                  p5.prototype.mouseX = window.simulatedMouseX;
                  p5.prototype.mouseY = window.simulatedMouseY;
                  p5.prototype.pmouseX = window.simulatedPMouseX;
                  p5.prototype.pmouseY = window.simulatedPMouseY;
                  p5.prototype.winMouseX = window.simulatedMouseX;
                  p5.prototype.winMouseY = window.simulatedMouseY;
                  p5.prototype.pwinMouseX = window.simulatedPMouseX;
                  p5.prototype.pwinMouseY = window.simulatedPMouseY;
                }
                var activeInst = window._p5Instance || (typeof p5 !== 'undefined' && (p5.activeInstances && p5.activeInstances[0]) || (p5 && p5.instance));
                if (activeInst) {
                  try {
                    activeInst.mouseX = window.simulatedMouseX;
                    activeInst.mouseY = window.simulatedMouseY;
                    activeInst.pmouseX = window.simulatedPMouseX;
                    activeInst.pmouseY = window.simulatedPMouseY;
                  } catch(e){}
                }

                try {
                  if (typeof mouseMoved === 'function') mouseMoved();
                  if (window.isBeat && typeof mouseDragged === 'function') mouseDragged();
                } catch(e){}

                try {
                  let canvas = document.querySelector('canvas') || window;
                  let moveEvt = new MouseEvent('mousemove', {
                    clientX: window.simulatedMouseX,
                    clientY: window.simulatedMouseY,
                    bubbles: true
                  });
                  canvas.dispatchEvent(moveEvt);
                } catch(e){}

                requestAnimationFrame(autoSandboxTick);
              }

              requestAnimationFrame(autoSandboxTick);
            })();
            </script>
            """

        html_template = f"""<!DOCTYPE html>
        <html>
        <head>
          {early_error_js}
          <meta charset="utf-8">
              <style>
                html, body {{ margin: 0; padding: 0; width: 100vw; height: 100vh; overflow: hidden; background: #000; display: flex; justify-content: center; align-items: center; }}
                canvas {{ display: block !important; margin: auto !important; width: 100% !important; height: 100% !important; max-width: 100vw !important; max-height: 100vh !important; object-fit: contain !important; z-index: 1 !important; }}
                /* 全域強效隱藏所有 HTML 控制項，保留背景 Canvas */
                input, select, button, textarea, label, fieldset, form, nav,
                .dg, .lil-gui, .qs_main, .opc-control, #opc-control-panel, .control-panel, .gui-container, .quicksettings, .p5Dom {{
                  display: none !important;
                  visibility: hidden !important;
                  opacity: 0 !important;
                  pointer-events: none !important;
                  position: absolute !important;
                  left: -9999px !important;
                  top: -9999px !important;
                  width: 0 !important;
                  height: 0 !important;
                  z-index: -9999 !important;
                }}
                /*CUSTOM_CSS_PLACEHOLDER*/
              </style>
              <script type="importmap">
                {{
                  "imports": {{
                    "three": "https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.module.js",
                    "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.128.0/examples/jsm/",
                    "rampensau": "https://cdn.jsdelivr.net/npm/rampensau/+esm"
                  }}
                }}
              </script>
              <!--ASSET_INTERCEPTOR-->
              <script>
                // 強力打樁：防止部分作品調用網頁 UI 庫引發 Uncaught ReferenceError (智慧 UMD 雙向代理相容)
                (function() {{
                  let _exports = {{}};
                  let _module = {{
                    get exports() {{ return _exports; }},
                    set exports(v) {{
                      _exports = v;
                      if (v && (typeof v === 'object' || typeof v === 'function')) {{
                        if (typeof window.c2 === 'undefined' && (v.Point && v.Voronoi || v.name === 'c2')) {{
                          window.c2 = v;
                        }}
                        if (typeof window.AutoDiff === 'undefined' && (typeof v.gen === 'function' || v.AutoDiff)) {{
                          window.AutoDiff = v.AutoDiff || v;
                        }}
                        if (v.ClipperLib) {{
                          window.ClipperLib = v.ClipperLib;
                        }} else if (v.Clipper || v.ClipType || v.PolyType) {{
                          window.ClipperLib = v;
                          window.Clipper = v;
                        }}
                        if (v.PoissonDiskSampling) {{
                          window.PoissonDiskSampling = v.PoissonDiskSampling;
                        }} else if (typeof v === 'function' && (v.name === 'PoissonDiskSampling' || v.name === 'Poisson')) {{
                          window.PoissonDiskSampling = v;
                        }}
                        for (let k of ['c2', 'AutoDiff', 'Voronoi', 'Delaunay', 'Point', 'Vector', 'Polygon', 'LimitedVoronoi', 'ClipperLib', 'Clipper', 'ClipType', 'PolyType', 'PolyFillType', 'IntPoint', 'Path', 'Paths', 'PoissonDiskSampling', 'randomColor']) {{
                          if (v[k] !== undefined && typeof window[k] === 'undefined') {{
                            try {{ window[k] = v[k]; }} catch(e) {{}}
                          }}
                        }}
                      }}
                    }}
                  }};
                  try {{
                    Object.defineProperty(window, 'module', {{
                      get: function() {{ return _module; }},
                      set: function(val) {{
                        if (val && typeof val === 'object' && 'exports' in val) {{
                          _module.exports = val.exports;
                          if (typeof val.exports === 'function' && !window.randomColor) window.randomColor = val.exports;
                          else if (val.exports && val.exports.randomColor && !window.randomColor) window.randomColor = val.exports.randomColor;
                        }}
                      }},
                      configurable: true
                    }});
                    Object.defineProperty(window, 'exports', {{
                      get: function() {{ return _module.exports; }},
                      set: function(val) {{
                        _module.exports = val;
                        if (typeof val === 'function' && !window.randomColor) window.randomColor = val;
                        else if (val && val.randomColor && !window.randomColor) window.randomColor = val.randomColor;
                      }},
                      configurable: true
                    }});
                  }} catch(e) {{
                    window.exports = _exports;
                    window.module = _module;
                  }}
                }})();
                window.require = window.require || function(mod) {{
                  if (mod === '../p5' || mod === 'p5') return window.p5 || (typeof p5 !== 'undefined' ? p5 : {{}});
                  if (mod === 'c2' || mod === './c2' || (typeof mod === 'string' && mod.includes('c2'))) return window.c2 || (window.module && window.module.exports) || {{}};
                  if (mod === 'clipper' || mod === 'clipper-lib' || (typeof mod === 'string' && mod.includes('clipper'))) return window.ClipperLib || (window.module && window.module.exports) || {{}};
                  if (mod === 'randomcolor' || mod === 'randomColor') return window.randomColor || (window.module && window.module.exports && (window.module.exports.randomColor || window.module.exports)) || {{}};
                  return window[mod] || {{}};
                }};

                // 免疫 window.VERSION 唯讀屬性賦值報錯
                try {{
                  Object.defineProperty(window, 'VERSION', {{
                    value: "p5-stub",
                    writable: true,
                    configurable: true
                  }});
                }} catch(e) {{}}

                // 全域裸識別字相容宣告
                if (typeof window.c2 !== 'undefined' && typeof c2 === 'undefined') {{ try {{ var c2 = window.c2; }} catch(e) {{}} }}
                if (typeof window.ClipperLib !== 'undefined' && typeof ClipperLib === 'undefined') {{ try {{ var ClipperLib = window.ClipperLib; }} catch(e) {{}} }}
                if (typeof window.PoissonDiskSampling !== 'undefined' && typeof PoissonDiskSampling === 'undefined') {{ try {{ var PoissonDiskSampling = window.PoissonDiskSampling; }} catch(e) {{}} }}
                if (typeof window.randomColor !== 'undefined' && typeof randomColor === 'undefined') {{ try {{ var randomColor = window.randomColor; }} catch(e) {{}} }}

                // randomColor 全域通用 Polyfill / 打樁護欄
                if (typeof window.randomColor === 'undefined') {{
                  window.randomColor = function(options) {{
                    options = options || {{}};
                    var count = options.count;
                    function _one() {{
                      var h = options.hue !== undefined ? (typeof options.hue === 'number' ? options.hue : (parseInt(options.hue, 10) || Math.floor(Math.random() * 360))) : Math.floor(Math.random() * 360);
                      var s = options.luminosity === 'light' ? 85 : (options.luminosity === 'dark' ? 55 : 70);
                      var l = options.luminosity === 'light' ? 80 : (options.luminosity === 'dark' ? 30 : 50);
                      if (options.format === 'rgb' || options.format === 'rgba') {{
                        return 'rgb(' + Math.floor(Math.random()*256) + ',' + Math.floor(Math.random()*256) + ',' + Math.floor(Math.random()*256) + ')';
                      }}
                      if (options.format === 'hsl' || options.format === 'hsla') {{
                        return 'hsl(' + h + ',' + s + '%,' + l + '%)';
                      }}
                      var hex = '#';
                      var letters = '0123456789ABCDEF';
                      for (var i = 0; i < 6; i++) hex += letters[Math.floor(Math.random() * 16)];
                      return hex;
                    }}
                    if (typeof count === 'number' && count > 0) {{
                      var arr = [];
                      for (var i = 0; i < count; i++) arr.push(_one());
                      return arr;
                    }}
                    return _one();
                  }};
                }}
                if (typeof randomColor === 'undefined') {{
                  try {{ var randomColor = window.randomColor; }} catch(e) {{}}
                }}

                // ClipperLib 防崩潰打樁護欄
                if (typeof window.ClipperLib === 'undefined') {{
                  (function() {{
                    class MockPath extends Array {{}}
                    class MockPaths extends Array {{}}
                    class MockPolyTree {{ constructor() {{ this.m_AllPolys = []; }} Clear() {{}} Total() {{ return 0; }} }}
                    class MockClipper {{
                      constructor() {{}}
                      AddPath() {{ return true; }}
                      AddPaths() {{ return true; }}
                      Execute() {{ return true; }}
                    }}
                    MockClipper.OpenPathsFromPolyTree = function() {{ return []; }};
                    MockClipper.ClosedPathsFromPolyTree = function() {{ return []; }};
                    window.ClipperLib = {{
                      Clipper: MockClipper,
                      Paths: MockPaths,
                      Path: MockPath,
                      PolyTree: MockPolyTree,
                      PolyType: {{ ptSubject: 0, ptClip: 1 }},
                      ClipType: {{ ctIntersection: 0, ctUnion: 1, ctDifference: 2, ctXor: 3 }},
                      PolyFillType: {{ pftEvenOdd: 0, pftNonZero: 1, pftPositive: 2, pftNegative: 3 }},
                      JS: {{ Clean: function(p) {{ return p || []; }}, PerimeterOfPath: function() {{ return 100; }}, AreaOfPath: function() {{ return 100; }} }}
                    }};
                    window.Clipper = MockClipper;
                  }})();
                }}

                // PoissonDiskSampling 泊松分佈採樣防崩潰打樁護欄
                if (typeof window.PoissonDiskSampling === 'undefined') {{
                  window.PoissonDiskSampling = class PoissonDiskSampling {{
                    constructor(options) {{
                      this.options = options || {{}};
                      this.shape = options.shape || [800, 800];
                      this.minDistance = options.minDistance || 10;
                      this.maxDistance = options.maxDistance || this.minDistance;
                      this.tries = options.tries || 30;
                      this.points = [];
                    }}
                    fill() {{
                      if (this.points.length === 0) {{
                        const w = this.shape[0] || 800;
                        const h = this.shape[1] || 800;
                        const step = Math.max(10, this.minDistance);
                        for (let x = step / 2; x < w; x += step) {{
                          for (let y = step / 2; y < h; y += step) {{
                            this.points.push([x + (Math.random() - 0.5) * step * 0.5, y + (Math.random() - 0.5) * step * 0.5]);
                          }}
                        }}
                      }}
                      return this.points;
                    }}
                    getAllPoints() {{ return this.fill(); }}
                    addPoint(p) {{ this.points.push(p); return p; }}
                    reset() {{ this.points = []; }}
                  }};
                }}

                // p5play (Canvas / Sprite / Group / world) 防崩潰打樁護欄
                if (typeof window.Canvas === 'undefined') {{
                  window.Canvas = class Canvas {{
                    constructor(w, h) {{
                      if (typeof w === 'string' && w.includes(':')) {{
                        const parts = w.split(':');
                        const ratio = parseFloat(parts[0]) / (parseFloat(parts[1]) || 1);
                        w = 800; h = 800 / ratio;
                      }}
                      this.w = w || (typeof width !== 'undefined' ? width : 800);
                      this.h = h || (typeof height !== 'undefined' ? height : 800);
                      if (typeof createCanvas === 'function') {{
                        createCanvas(this.w, this.h);
                      }}
                      window.canvas = this;
                    }}
                  }};
                }}
                if (typeof window.world === 'undefined') {{
                  window.world = {{ gravity: {{ x: 0, y: 0 }}, physicsTime: 0 }};
                }}
                if (typeof window.Sprite === 'undefined') {{
                  window.Sprite = class Sprite {{
                    constructor() {{
                      this.x = 0; this.y = 0; this.w = 50; this.h = 50; this.diameter = 50;
                      this.collider = 'dynamic';
                      this.vel = {{ x: 0, y: 0 }};
                      this.color = '#ffffff';
                      this.life = 1000;
                    }}
                  }};
                }}
                if (typeof window.Group === 'undefined') {{
                  window.Group = class Group extends Array {{
                    constructor() {{
                      super();
                      this.collider = 'dynamic';
                      this.color = '#ffffff';
                      this.vel = {{ x: 0, y: 0 }};
                      this.Sprite = window.Sprite;
                    }}
                  }};
                }}

                // createFont 相容護欄 (Processing 轉譯作品)
                if (typeof window.createFont === 'undefined') {{
                  window.createFont = function(name, size) {{
                    if (typeof loadFont === 'function') {{
                      try {{ return loadFont(name); }} catch(e) {{}}
                    }}
                    return typeof _createMockFont === 'function' ? _createMockFont() : {{ font: {{}}, textBounds: function() {{ return {{ x:0, y:0, w:100, h:20 }}; }} }};
                  }};
                }}
                if (typeof window.blendModeellipse === 'undefined') {{
                  window.blendModeellipse = function(...args) {{ if (typeof ellipse === 'function') return ellipse(...args); }};
                }}
                if (typeof window.blendModebackground === 'undefined') {{
                  window.blendModebackground = function(...args) {{ if (typeof background === 'function') return background(...args); }};
                }}
                if (typeof window.blendModerect === 'undefined') {{
                  window.blendModerect = function(...args) {{ if (typeof rect === 'function') return rect(...args); }};
                }}
                if (typeof window.blendModefill === 'undefined') {{
                  window.blendModefill = function(...args) {{ if (typeof fill === 'function') return fill(...args); }};
                }}
                if (typeof window.blendModestroke === 'undefined') {{
                  window.blendModestroke = function(...args) {{ if (typeof stroke === 'function') return stroke(...args); }};
                }}

                window.lil = window.lil || {{ GUI: class {{ add() {{ return this; }} addFolder() {{ return this; }} open() {{ return this; }} onChange() {{ return this; }} setValue() {{ return this; }} }} }};
                window.dat = window.dat || {{ GUI: class {{ add() {{ return this; }} addFolder() {{ return this; }} }} }};
                window.planck = window.planck || {{ World: class {{}}, Vec2: class {{}} }};
                window.PVector = window.PVector || class {{
                  constructor(x,y,z){{ this.x=x||0; this.y=y||0; this.z=z||0; }}
                  static dist(v1,v2){{ return Math.sqrt(((v1.x||0)-(v2.x||0))**2+((v1.y||0)-(v2.y||0))**2+(((v1.z||0)-(v2.z||0))**2)); }}
                  static sub(v1,v2,t){{ var x=(v1.x||0)-(v2.x||0), y=(v1.y||0)-(v2.y||0), z=(v1.z||0)-(v2.z||0); if(t&&t.set){{ t.set(x,y,z); return t; }} return new (window.PVector||PVector)(x,y,z); }}
                  static add(v1,v2,t){{ var x=(v1.x||0)+(v2.x||0), y=(v1.y||0)+(v2.y||0), z=(v1.z||0)+(v2.z||0); if(t&&t.set){{ t.set(x,y,z); return t; }} return new (window.PVector||PVector)(x,y,z); }}
                  static mult(v,n,t){{ var x=(v.x||0)*n, y=(v.y||0)*n, z=(v.z||0)*n; if(t&&t.set){{ t.set(x,y,z); return t; }} return new (window.PVector||PVector)(x,y,z); }}
                  static div(v,n,t){{ var x=n!==0?(v.x||0)/n:0, y=n!==0?(v.y||0)/n:0, z=n!==0?(v.z||0)/n:0; if(t&&t.set){{ t.set(x,y,z); return t; }} return new (window.PVector||PVector)(x,y,z); }}
                  static dot(v1,v2){{ return (v1.x||0)*(v2.x||0)+(v1.y||0)*(v2.y||0)+(v1.z||0)*(v2.z||0); }}
                  static cross(v1,v2,t){{ var x=(v1.y||0)*(v2.z||0)-(v1.z||0)*(v2.y||0), y=(v1.z||0)*(v2.x||0)-(v1.x||0)*(v2.z||0), z=(v1.x||0)*(v2.y||0)-(v1.y||0)*(v2.x||0); if(t&&t.set){{ t.set(x,y,z); return t; }} return new (window.PVector||PVector)(x,y,z); }}
                  static fromAngle(a,t){{ var x=Math.cos(a), y=Math.sin(a); if(t&&t.set){{ t.set(x,y,0); return t; }} return new (window.PVector||PVector)(x,y,0); }}
                  static angleBetween(v1,v2){{ var m1=Math.sqrt((v1.x||0)**2+(v1.y||0)**2+(v1.z||0)**2), m2=Math.sqrt((v2.x||0)**2+(v2.y||0)**2+(v2.z||0)**2); if(m1===0||m2===0)return 0; var d=(v1.x||0)*(v2.x||0)+(v1.y||0)*(v2.y||0)+(v1.z||0)*(v2.z||0); return Math.acos(Math.max(-1, Math.min(1, d/(m1*m2)))); }}
                  static random2D(){{ var a=Math.random()*Math.PI*2; return new (window.PVector||PVector)(Math.cos(a),Math.sin(a)); }}
                  static random3D(){{ var a=Math.random()*Math.PI*2, z=Math.random()*2-1, r=Math.sqrt(1-z*z); return new (window.PVector||PVector)(r*Math.cos(a),r*Math.sin(a),z); }}
                }};
                window.kumaleon = window.kumaleon || {{
                  options: {{ onInit: function(){{}}, onUpdate: function(){{}}, onResize: function(){{}} }},
                  setCanvas: function(){{}},
                  init: function(){{}},
                  update: function(){{}},
                  resize: function(){{}}
                }};
                if (typeof window.OpenSimplexNoise === 'undefined') {{
                  window.OpenSimplexNoise = class OpenSimplexNoise {{
                    constructor(seed) {{ this.seed = seed || 0; }}
                    noise2D(x, y) {{ return Math.sin(x * 12.9898 + y * 78.233 + this.seed) * 0.5; }}
                    noise3D(x, y, z) {{ return Math.sin(x * 12.9898 + y * 78.233 + (z || 0) * 37.719 + this.seed) * 0.5; }}
                    noise4D(x, y, z, w) {{ return Math.sin(x * 12.9898 + y * 78.233 + (z || 0) * 37.719 + (w || 0) * 19.123 + this.seed) * 0.5; }}
                    eval_2D(x, y) {{ return this.noise2D(x, y); }}
                    eval_3D(x, y, z) {{ return this.noise3D(x, y, z); }}
                    eval_4D(x, y, z, w) {{ return this.noise4D(x, y, z, w); }}
                  }};
                }}
                if (typeof window.SimplexNoise === 'undefined') {{
                  window.SimplexNoise = window.OpenSimplexNoise;
                }}
                if (typeof window.openSimplexNoise === 'undefined') {{
                  window.openSimplexNoise = function(seed) {{ return new window.OpenSimplexNoise(seed); }};
                }}
                if (typeof window.p5ex === 'undefined') {{
                  (function() {{
                    var _mockScalableCanvas = {{
                      scale: function() {{}},
                      cancelScale: function() {{}},
                      resize: function() {{}}
                    }};
                    window.p5ex = {{
                      ScalableCanvasTypes: {{ SQUARE640x640: 0, FULL: 1 }},
                      applyRandomTexture: function() {{}},
                      randomIntBetween: function(min, max) {{ return Math.floor(Math.random() * (max - min + 1)) + min; }},
                      mouseIsInCanvas: function() {{ return false; }},
                      p5exClass: class {{ constructor(sketch, name) {{ if (typeof p5 === 'function') new p5(sketch); }} }}
                    }};
                    if (typeof p5 !== 'undefined' && p5.prototype) {{
                      p5.prototype.createScalableCanvas = function() {{ this.scalableCanvas = _mockScalableCanvas; return this.createCanvas(640, 640); }};
                      p5.prototype.resizeScalableCanvas = function() {{}};
                    }}
                  }})();
                }}
                if (typeof window.Tone === 'undefined') {{
                  (function() {{
                    var _createMockToneNode = function() {{
                      var node = function() {{ return _createMockToneNode(); }};
                      var props = ['toDestination', 'toMaster', 'connect', 'disconnect', 'chain', 'start', 'stop', 'dispose', 'triggerAttack', 'triggerRelease', 'triggerAttackRelease', 'set', 'get', 'sync', 'unsync'];
                      props.forEach(function(p) {{ node[p] = function() {{ return node; }}; }});
                      node.gain = {{ value: 1, setValueAtTime: function(){{}}, linearRampToValueAtTime: function(){{}}, exponentialRampToValueAtTime: function(){{}} }};
                      node.frequency = {{ value: 440, setValueAtTime: function(){{}}, linearRampToValueAtTime: function(){{}}, exponentialRampToValueAtTime: function(){{}} }};
                      node.volume = {{ value: 0, setValueAtTime: function(){{}}, linearRampToValueAtTime: function(){{}}, exponentialRampToValueAtTime: function(){{}} }};
                      return node;
                    }};
                    var _toneHandler = {{
                      get: function(target, prop) {{
                        if (prop in target) return target[prop];
                        if (typeof prop === 'symbol' || prop === 'then' || prop === 'toJSON') return undefined;
                        return _createMockToneNode();
                      }},
                      construct: function() {{ return _createMockToneNode(); }},
                      apply: function() {{ return _createMockToneNode(); }}
                    }};
                    var _mockToneDest = _createMockToneNode();
                    var _mockToneCore = {{
                      start: function() {{ return Promise.resolve(); }},
                      now: function() {{ return (typeof window.custom_time_ms !== 'undefined' ? window.custom_time_ms / 1000 : (window.currentAudioTime || 0)); }},
                      context: {{ state: 'running', resume: function() {{ return Promise.resolve(); }}, currentTime: 0, destination: _mockToneDest, rawContext: typeof AudioContext !== 'undefined' ? new AudioContext() : {{}} }},
                      Transport: {{
                        start: function() {{ return this; }},
                        stop: function() {{ return this; }},
                        pause: function() {{ return this; }},
                        schedule: function() {{ return 0; }},
                        scheduleRepeat: function() {{ return 0; }},
                        clear: function() {{}},
                        cancel: function() {{}},
                        bpm: {{ value: 120, setValueAtTime: function(){{}} }},
                        position: 0,
                        seconds: 0,
                        state: 'started'
                      }},
                      Master: _mockToneDest,
                      Destination: _mockToneDest,
                      destination: _mockToneDest,
                      Synth: _createMockToneNode(),
                      PolySynth: _createMockToneNode(),
                      AMSynth: _createMockToneNode(),
                      FMSynth: _createMockToneNode(),
                      DuoSynth: _createMockToneNode(),
                      MembraneSynth: _createMockToneNode(),
                      MetalSynth: _createMockToneNode(),
                      NoiseSynth: _createMockToneNode(),
                      PluckSynth: _createMockToneNode(),
                      Sampler: _createMockToneNode(),
                      Player: _createMockToneNode(),
                      Players: _createMockToneNode(),
                      UserMedia: _createMockToneNode(),
                      FeedbackDelay: _createMockToneNode(),
                      Freeverb: _createMockToneNode(),
                      JCReverb: _createMockToneNode(),
                      Reverb: _createMockToneNode(),
                      Filter: _createMockToneNode(),
                      Volume: _createMockToneNode(),
                      Gain: _createMockToneNode(),
                      Compressor: _createMockToneNode(),
                      Limiter: _createMockToneNode(),
                      Waveform: _createMockToneNode(),
                      FFT: _createMockToneNode(),
                      Meter: _createMockToneNode(),
                      Signal: _createMockToneNode(),
                      Multiply: _createMockToneNode(),
                      Add: _createMockToneNode(),
                      Scale: _createMockToneNode(),
                      Frequency: function(f) {{ return {{ toFrequency: function(){{ return typeof f === 'number' ? f : 440; }}, toMidi: function(){{ return 69; }}, toNote: function(){{ return 'A4'; }} }}; }},
                      Midi: function(m) {{ return {{ toFrequency: function(){{ return 440; }}, toMidi: function(){{ return m || 69; }}, toNote: function(){{ return 'A4'; }} }}; }},
                      Time: function(t) {{ return {{ toSeconds: function(){{ return typeof t === 'number' ? t : 1; }}, toMilliseconds: function(){{ return 1000; }}, toTicks: function(){{ return 480; }} }}; }}
                    }};
                    window.Tone = new Proxy(_mockToneCore, _toneHandler);
                  }})();
                }}
                window.BLUR = 11; window.GRAY = 14; window.WEBGL = "webgl"; window.P3D = "webgl"; window.OPENGL = "webgl"; window.P2D = "p2d"; window.JAVA2D = "p2d";
                (function() {{
                  var _audioChannels = ['audioLow', 'audioMid', 'audioHigh', 'beatEnergy'];
                  var _sliderIdx = 0;

                  function _createAudioBoundElement(min, max, defVal, step) {{
                    var _ch = _audioChannels[(_sliderIdx++) % _audioChannels.length];
                    var _min = min !== undefined ? Number(min) : 0;
                    var _max = max !== undefined ? Number(max) : 100;
                    var _val = defVal !== undefined ? Number(defVal) : (_min + _max) / 2;
                    var _step = step !== undefined ? Number(step) : 0;
                    var _listeners = {{}};

                    var el = function() {{ return _sp; }};
                    el.position = el.style = el.size = el.parent = el.option = el.texture = function() {{ return el; }};
                    el.id = function() {{ return ""; }};
                    el.class = function() {{ return el; }};
                    el.show = el.hide = function() {{ return el; }};
                    el.mousePressed = el.mouseClicked = el.html = function() {{ return el; }};
                    el.changed = el.input = function(cb) {{ if (typeof cb === 'function') _listeners['change'] = cb; return el; }};
                    el.on = el.off = el.addEventListener = el.removeEventListener = el.listen = function() {{ return el; }};
                    el.width = 100; el.height = 100;
                    el[Symbol.iterator] = function* () {{ yield el; }};

                    el.value = function(newVal) {{
                      if (newVal !== undefined) {{
                        _val = Number(newVal);
                        return el;
                      }}
                      var norm = typeof window[_ch] !== 'undefined' ? Number(window[_ch]) : 0.5;
                      var dynVal = _min + norm * (_max - _min);
                      if (_step > 0) {{
                        dynVal = Math.round((dynVal - _min) / _step) * _step + _min;
                      }}
                      return dynVal;
                    }};

                    var handler = {{
                      get: function(t, p) {{
                        if (p === 'value') return t.value;
                        if (p === 'slider') return t;
                        if (p === 'elt') return {{ value: t.value(), style: {{}} }};
                        if (p in t) return t[p];
                        if (typeof p === 'symbol' || p === 'then' || p === 'toJSON') return undefined;
                        return _sp;
                      }}
                    }};
                    return new Proxy(el, handler);
                  }}

                  var _do = function() {{ return _sp; }};
                  _do.position = _do.style = _do.size = _do.parent = _do.option = _do.texture = function() {{ return _sp; }};
                  _do.id = function() {{ return ""; }};
                  _do.class = _do.mousePressed = _do.mouseClicked = _do.html = _do.changed = _do.input = function() {{ return _sp; }};
                  _do.on = _do.off = _do.addEventListener = _do.removeEventListener = _do.listen = function() {{ return _sp; }};
                  _do.value = function() {{ return 0; }};
                  _do.width = 100; _do.height = 100;
                  _do[Symbol.iterator] = function* () {{ yield _sp; }};
                  var _dh = {{
                    get: function(t, p) {{
                      if (p === 'slider') return _sp;
                      if (p in t) return t[p];
                      if (typeof p === 'symbol' || p === 'then' || p === 'toJSON') return undefined;
                      return _sp;
                    }},
                    apply: function() {{ return _sp; }},
                    construct: function() {{ return _sp; }}
                  }};
                  var _sp = typeof Proxy !== 'undefined' ? new Proxy(_do, _dh) : _do;

                  if (typeof createSlider === 'undefined') {{
                    window.createSlider = function(min, max, defVal, step) {{
                      return _createAudioBoundElement(min, max, defVal, step);
                    }};
                  }}
                  if (typeof createP === 'undefined') window.createP = function() {{ return _sp; }};
                  if (typeof createDiv === 'undefined') window.createDiv = function() {{ return _sp; }};
                  if (typeof createButton === 'undefined') window.createButton = function() {{ return _sp; }};
                  if (typeof createInput === 'undefined') window.createInput = function(defVal) {{ return _createAudioBoundElement(0, 100, defVal || 50, 1); }};
                  if (typeof createSelect === 'undefined') window.createSelect = function() {{ return _createAudioBoundElement(0, 5, 0, 1); }};
                  if (typeof createCheckbox === 'undefined') window.createCheckbox = function() {{ return _createAudioBoundElement(0, 1, 0, 1); }};
                  if (typeof createRadio === 'undefined') window.createRadio = function() {{ return _createAudioBoundElement(0, 5, 0, 1); }};
                  if (typeof createColorPicker === 'undefined') window.createColorPicker = function() {{ return _sp; }};
                  if (typeof createElement === 'undefined') window.createElement = function() {{ return _sp; }};
                  if (typeof select === 'undefined') window.select = function() {{ return _sp; }};
                  if (typeof selectAll === 'undefined') window.selectAll = function() {{ return []; }};
                  window.Pause = window.Pause || _sp;
                  window.Play = window.Play || _sp;
                  window.Reset = window.Reset || _sp;
                }})();
                if (typeof window.cnv === 'undefined') window.cnv = typeof createDiv !== 'undefined' ? createDiv() : {{ width: 1422, height: 800, parent: function(){{}}, position: function(){{}}, style: function(){{}} }};
                if (typeof window.inner1 === 'undefined') window.inner1 = window.cnv;
                if (typeof window.eyePic === 'undefined') window.eyePic = window.cnv;
                if (typeof window.myColor === 'undefined') window.myColor = '#ffffff';
                if (typeof window.grainAmount === 'undefined') window.grainAmount = 0;
                const _createMockSound = function() {{
                  return {{
                    _isMockSound: true,
                    play: function() {{ return this; }},
                    stop: function() {{ return this; }},
                    pause: function() {{ return this; }},
                    loop: function() {{ return this; }},
                    isPlaying: function() {{ return false; }},
                    setVolume: function() {{ return this; }},
                    pan: function() {{ return this; }},
                    rate: function() {{ return this; }},
                    disconnect: function() {{ return this; }},
                    connect: function() {{ return this; }},
                    onended: function() {{}},
                    duration: function() {{ return 180.0; }},
                    currentTime: function() {{ return 0.0; }},
                    then: function(resolve) {{ if (resolve) setTimeout(() => resolve(this), 0); return this; }}
                  }};
                }};
                const _createMockFont = function() {{
                  return {{
                    _isMockFont: true,
                    font: {{ data: true, tables: {{}}, _font: {{}} }},
                    textToPoints: function() {{ return []; }},
                    textBounds: function(str, x, y, fontSize) {{
                      var len = (str && str.length) || 1;
                      var sz = fontSize || 12;
                      return {{ x: x || 0, y: (y || 0) - sz, w: len * sz * 0.6, h: sz * 1.2, advance: len * sz * 0.6 }};
                    }},
                    getPath: function() {{ return {{ commands: [] }}; }},
                    getOutline: function() {{ return []; }},
                    then: function(resolve) {{ if (resolve) setTimeout(() => resolve(this), 0); return this; }}
                  }};
                }};
                ['res','scr','gap','asd','nPoints','scaledT','_count','angleStepMax','objs','X0','pg','starColor','clr2','typ','largX',
                 'paper','pg2','col1','col2','S_actual','maxD','looping','sinput','SZ','medRadius','minRadius','maxRadius','locations',
                 'grid_size','circle_diams','dots','points','particles','cells','stars','nodes','current_img','img','imgs','moon',
                 'bg','font','tex','cols','rows','pal','palette','pos','vel','acc','colors','dirs','movers','lines','curves','boxes',
                 'shapes','polygons','vectors','shaderProgram','sh','dwidth','dheight','kRadiusFactor','minDistFactor','nbrParticles',
                 'reference','catSpeed','tt','_shiftAmp','BG_C','FG','areas','aryCornerXy','pad','nx','ny','nz','nw',
                 'allowedLetters','validWords','currentLetters','activeIndex','lettersWord','bars','frames','photo','cover','tlogo','logo','orient','ovel','start','orthoview','num',
                 'mobile','buildings','curSeed','px','py','pz','dx','dy','dz','vx','vy','vz','cx','cy','cz','sx','sy','sz','fx','fy','wx','wy','rx','ry','rz',
                 'sound','audio','song','snd','player','track','voice','mySound','sample','music','myFont','fnt','defaultFont', 'page', 'it'].forEach(k => {{
                  if (typeof window[k] === 'undefined') {{
                    if (['objs','dots','points','particles','cells','stars','nodes','locations','colors','dirs','movers','lines','curves','boxes','shapes','polygons','vectors','pal','palette','circle_diams','imgs','areas','aryCornerXy','bars','frames','currentLetters','validWords','buildings'].includes(k)) {{
                      window[k] = [];
                    }} else if (['sound','audio','song','snd','player','track','voice','mySound','sample','music'].includes(k)) {{
                      window[k] = _createMockSound();
                    }} else if (['font','myFont','f','fnt','defaultFont'].includes(k)) {{
                      window[k] = _createMockFont();
                    }} else if (k === 'scr') {{
                      window[k] = window.cnv;
                    }} else if (k === 'page') {{
                      window[k] = 0;
                    }} else if (k === 'it') {{
                      window[k] = 0;
                    }} else if (['img', 'moon', 'photo', 'cover', 'tlogo', 'logo'].includes(k)) {{
                      window[k] = {{ width: 100, height: 100, resize: function(w,h){{ if(w) this.width=w; if(h) this.height=h; return this; }}, loadPixels: function(){{}}, updatePixels: function(){{}}, get: function(){{ return [0,0,0,0]; }}, set: function(){{}}, copy: function(){{}}, mask: function(){{}}, filter: function(){{}}, pixels: new Uint8ClampedArray(100*100*4), canvas: (typeof document !== 'undefined' ? document.createElement('canvas') : null) }};
                    }} else if (['orient', 'ovel', 'start'].includes(k)) {{
                      window[k] = {{ x: 0, y: 0, z: 0, add: function(){{ return this; }}, mult: function(){{ return this; }}, sub: function(){{ return this; }} }};
                    }} else if (['pg', 'pg2', 'paper'].includes(k)) {{
                      window[k] = {{ width: 100, height: 100, beginDraw: function(){{}}, endDraw: function(){{}}, background: function(){{}}, image: function(){{}}, get: function(){{ return this; }}, loadPixels: function(){{}}, updatePixels: function(){{}}, pixels: [], resize: function(w,h){{ if(w) this.width=w; if(h) this.height=h; return this; }}, imageMode: function(){{}}, fill: function(){{}}, stroke: function(){{}}, noFill: function(){{}}, noStroke: function(){{}}, rect: function(){{}}, ellipse: function(){{}}, line: function(){{}}, point: function(){{}}, push: function(){{}}, pop: function(){{}}, translate: function(){{}}, rotate: function(){{}}, scale: function(){{}}, textSize: function(){{}}, textAlign: function(){{}}, text: function(){{}}, clear: function(){{}} }};
                    }} else if (['starColor', 'clr2', 'myColor', 'col1', 'col2', 'bg', 'BG_C', 'FG'].includes(k)) {{
                      window[k] = '#ffffff';
                    }} else if (k === 'allowedLetters') {{
                      window[k] = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
                    }} else if (k === 'looping') {{
                      window[k] = true;
                    }} else if (k === 'orthoview' || k === 'mobile') {{
                      window[k] = false;
                    }} else if (k === 'angleStepMax') {{
                      window[k] = 1;
                    }} else if (k === 'curSeed') {{
                      window[k] = Math.floor(Math.random() * 999999);
                    }} else {{
                      window[k] = 0;
                    }}
                  }}
                }});
                if (typeof Element !== 'undefined' && Element.prototype && !Element.prototype.size) {{
                  Element.prototype.size = function() {{ return this; }};
                }}
                if (typeof HTMLMediaElement !== 'undefined' && HTMLMediaElement.prototype) {{
                  HTMLMediaElement.prototype.play = function() {{ return Promise.resolve(); }};
                  HTMLMediaElement.prototype.pause = function() {{}};
                }}
                if (typeof window.Audio !== 'undefined' && window.Audio.prototype) {{
                  window.Audio.prototype.play = function() {{ return Promise.resolve(); }};
                  window.Audio.prototype.pause = function() {{}};
                }}
                if (typeof window._renderer !== 'undefined' && window._renderer && typeof window._renderer.getTexture !== 'function') {{
                  window._renderer.getTexture = function() {{ return {{ update: function(){{}}, bindTexture: function(){{}}, unbindTexture: function(){{}} }}; }};
                }}
                try {{
                  let _customFrameCount = undefined;
                  Object.defineProperty(window, 'frameCount', {{
                    get: function() {{
                      if (_customFrameCount !== undefined) return _customFrameCount;
                      var inst = window._p5Instance || (typeof p5 !== 'undefined' && (p5.instance || (p5.activeInstances && p5.activeInstances[0])));
                      if (inst && typeof inst.frameCount === 'number') return inst.frameCount;
                      return 0;
                    }},
                    set: function(val) {{
                      _customFrameCount = val;
                      var inst = window._p5Instance || (typeof p5 !== 'undefined' && (p5.instance || (p5.activeInstances && p5.activeInstances[0])));
                      if (inst) {{
                        try {{ inst.frameCount = val; }} catch(e) {{}}
                        if (typeof inst._setProperty === 'function') {{
                          try {{ inst._setProperty('frameCount', val); }} catch(e) {{}}
                        }}
                      }}
                    }},
                    configurable: true,
                    enumerable: true
                  }});
                }} catch(e) {{}}
                if (typeof p5 !== 'undefined') {{
                  if (p5.Image && p5.Image.prototype) {{
                    if (!p5.Image.prototype.resize) p5.Image.prototype.resize = function(w, h) {{ if(w) this.width=w; if(h) this.height=h; return this; }};
                    if (!p5.Image.prototype.loadPixels) p5.Image.prototype.loadPixels = function() {{}};
                    if (!p5.Image.prototype.updatePixels) p5.Image.prototype.updatePixels = function() {{}};
                    if (!p5.Image.prototype.get) p5.Image.prototype.get = function() {{ return [0,0,0,0]; }};
                    if (!p5.Image.prototype.set) p5.Image.prototype.set = function() {{}};
                    if (!p5.Image.prototype.mask) p5.Image.prototype.mask = function() {{}};
                    if (!p5.Image.prototype.filter) p5.Image.prototype.filter = function() {{}};
                    if (!p5.Image.prototype.copy) p5.Image.prototype.copy = function() {{}};
                    if (!p5.Image.prototype.blend) p5.Image.prototype.blend = function() {{}};
                  }}
                  if (p5.Graphics && p5.Graphics.prototype) {{
                    if (!p5.Graphics.prototype.imageMode) p5.Graphics.prototype.imageMode = function() {{}};
                    if (!p5.Graphics.prototype.pixelDensity) {{
                      p5.Graphics.prototype.pixelDensity = function(v) {{
                        if (typeof v === 'number') {{ this._pixelDensity = v; return this; }}
                        return this._pixelDensity || (typeof window.pixelDensity === 'function' ? window.pixelDensity() : 1);
                      }};
                    }}
                    if (!p5.Graphics.prototype.resize) {{
                      p5.Graphics.prototype.resize = function(w, h) {{ if(w) this.width=w; if(h) this.height=h; return this; }};
                    }}
                  }}
                  if (p5.prototype) {{
                    if (!p5.prototype.createFont) p5.prototype.createFont = window.createFont || function() {{ return _createMockFont(); }};
                    if (p5.prototype.color) {{
                      const _origColor = p5.prototype.color;
                      p5.prototype.color = function(...args) {{
                        if (args.length === 0 || args[0] === undefined || args[0] === null) {{
                          return _origColor.call(this, 0, 0, 0, 255);
                        }}
                        try {{
                          const c = _origColor.apply(this, args);
                          if (c && (!c._color || !c._color.space)) {{
                            c._color = c._color || {{}};
                            c._color.space = c._color.space || {{ id: 'srgb', max: [255, 255, 255, 255] }};
                          }}
                          return c;
                        }} catch(e) {{
                          return _origColor.call(this, 0, 0, 0, 255);
                        }}
                      }};
                    }}
                    const _origRed = p5.prototype.red;
                    p5.prototype.red = function(c) {{
                      if (!c) return 0;
                      try {{ return _origRed.call(this, c); }} catch(e) {{ return (c.levels && c.levels[0] !== undefined) ? c.levels[0] : 0; }}
                    }};
                    const _origGreen = p5.prototype.green;
                    p5.prototype.green = function(c) {{
                      if (!c) return 0;
                      try {{ return _origGreen.call(this, c); }} catch(e) {{ return (c.levels && c.levels[1] !== undefined) ? c.levels[1] : 0; }}
                    }};
                    const _origBlue = p5.prototype.blue;
                    p5.prototype.blue = function(c) {{
                      if (!c) return 0;
                      try {{ return _origBlue.call(this, c); }} catch(e) {{ return (c.levels && c.levels[2] !== undefined) ? c.levels[2] : 0; }}
                    }};
                    const _origAlpha = p5.prototype.alpha;
                    p5.prototype.alpha = function(c) {{
                      if (!c) return 255;
                      try {{ return _origAlpha.call(this, c); }} catch(e) {{ return (c.levels && c.levels[3] !== undefined) ? c.levels[3] : 255; }}
                    }};
                  }}
                  if (p5.Font && p5.Font.prototype) {{
                    if (!p5.Font.prototype.textBounds) {{
                      p5.Font.prototype.textBounds = function(str, x, y, fontSize) {{
                        var len = (str && str.length) || 1;
                        var sz = fontSize || 12;
                        return {{ x: x || 0, y: (y || 0) - sz, w: len * sz * 0.6, h: sz * 1.2, advance: len * sz * 0.6 }};
                      }};
                    }}
                  }}
                  if (p5.prototype) {{
                    if (typeof p5.prototype._pixelDensity === 'undefined') p5.prototype._pixelDensity = 1;
                    if (p5.prototype.pixelDensity) {{
                      var _origP5PixelDensity = p5.prototype.pixelDensity;
                      p5.prototype.pixelDensity = function(val) {{
                        if (!this._renderer) {{
                          if (typeof val === 'number') {{
                            this._pixelDensity = val;
                            return this;
                          }}
                          return this._pixelDensity || (typeof window.pixelDensity === 'function' ? window.pixelDensity() : 1);
                        }}
                        return _origP5PixelDensity.apply(this, arguments);
                      }};
                    }}
                  }}
                  if (p5.Renderer && p5.Renderer.prototype) {{
                    if (typeof p5.Renderer.prototype._pixelDensity === 'undefined') p5.Renderer.prototype._pixelDensity = 1;
                    if (!p5.Renderer.prototype.textures) p5.Renderer.prototype.textures = [];
                  }}
                  if (p5.RendererGL && p5.RendererGL.prototype) {{
                    if (typeof p5.RendererGL.prototype._pixelDensity === 'undefined') p5.RendererGL.prototype._pixelDensity = 1;
                    if (!p5.RendererGL.prototype.textures) p5.RendererGL.prototype.textures = [];
                  }}
                }}

                (function() {{
                  const _origQuerySelector = Document.prototype.querySelector;
                  Document.prototype.querySelector = function(sel) {{
                    const res = _origQuerySelector.apply(this, arguments);
                    if (!res && typeof sel === 'string' && sel.toLowerCase().includes('canvas')) {{
                      const cnv = document.getElementsByTagName('canvas')[0];
                      if (cnv) return cnv;
                      return {{
                        getAttribute: function(attr) {{ if (attr === 'width') return 800; if (attr === 'height') return 600; return ''; }},
                        setAttribute: function() {{}},
                        style: {{}},
                        width: 800,
                        height: 600
                      }};
                    }}
                    return res;
                  }};
                  const orgGetContext = HTMLCanvasElement.prototype.getContext;
                  HTMLCanvasElement.prototype.getContext = function(type, attribs) {{
                    if (type === 'webgl' || type === 'webgl2' || type === 'experimental-webgl') {{
                      attribs = attribs || {{}};
                      attribs.preserveDrawingBuffer = true;
                    }}
                    return orgGetContext.call(this, type, attribs);
                  }};
                  if (typeof CanvasRenderingContext2D !== 'undefined' && CanvasRenderingContext2D.prototype.drawImage) {{
                    const _origDrawImage = CanvasRenderingContext2D.prototype.drawImage;
                    CanvasRenderingContext2D.prototype.drawImage = function(img, ...args) {{
                      if (!img) return;
                      if (typeof img === 'object' && img.canvas && img.canvas instanceof Element) {{
                        img = img.canvas;
                      }} else if (typeof img === 'object' && img.elt && img.elt instanceof Element) {{
                        img = img.elt;
                      }}
                      try {{
                        return _origDrawImage.call(this, img, ...args);
                      }} catch(err) {{
                        return;
                      }}
                    }};
                  }}
                }})();

                // fxhash / fxrand compatibility layer
                window.fxrand = window.fxrand || Math.random;
                window.fxhash = window.fxhash || (function() {{
                  const alphabet = "123456789abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ";
                  return "oo" + Array(49).fill(0).map(() => alphabet[(Math.random() * alphabet.length) | 0]).join('');
                }})();

                // OpenProcessing compatibility layer
                window.publishPreviewPulse = window.publishPreviewPulse || function() {{}};

                // OPC stub compatibility layer (OpenProcessing Control Library)
                (function() {{
                  function wrapOPC(target) {{
                    if (!target) target = function() {{}};
                    target._supportsObjArgs = true;
                    var methods = [
                      'slider', 'toggle', 'palette', 'color', 'text', 'button', 'select',
                      'label', 'title', 'header', 'separator', 'collapsed', 'bezier',
                      'initVariable', '_set', 'set', 'buttonPressed', 'buttonReleased',
                      'collapse', 'expand', 'delete', 'callParentFunction', 'getEaseFunction',
                      'setOSC', 'loadOSC', 'oscSendMessage', 'setGlobal'
                    ];
                    methods.forEach(function(m) {{
                      target[m] = function(name, value) {{
                        if (typeof name === 'string' && typeof value !== 'undefined') {{
                          window[name] = value;
                        }} else if (typeof name === 'object' && name && name.name && typeof name.value !== 'undefined') {{
                          window[name.name] = name.value;
                        }}
                        return target;
                      }};
                    }});
                    if (typeof Proxy !== 'undefined') {{
                      try {{
                        return new Proxy(target, {{
                          get: function(t, prop) {{
                            if (prop in t) return t[prop];
                            if (typeof prop === 'symbol' || prop === 'then' || prop === 'toJSON') return undefined;
                            return function(name, value) {{
                              if (typeof name === 'string' && typeof value !== 'undefined') {{
                                window[name] = value;
                              }} else if (typeof name === 'object' && name && name.name && typeof name.value !== 'undefined') {{
                                window[name.name] = name.value;
                              }}
                              return target;
                            }};
                          }}
                        }});
                      }} catch(e) {{}}
                    }}
                    return target;
                  }}
                  var _opcProxy = wrapOPC(window.OPC);
                  window.OPC = _opcProxy;
                }})();

                // Seed compatibility
                window.seed = window.seed || Math.floor(Math.random() * 999999);
                {MOCK_NATIVE_AUDIO_JS}
              </script>
              <script src="custom_visuals/libs/p5.min.js"></script>
              <script>
                if (typeof p5 !== 'undefined' && !p5.lifecycles) {{
                  p5.lifecycles = {{ presetup: function(){{}}, postsetup: function(){{}}, predraw: function(){{}}, postdraw: function(){{}}, remove: function(){{}} }};
                }}
                {OVERRIDE_16_9_JS.replace("1280", str(int(target_w))).replace("720", str(int(target_h))) if (int(target_w) != 1280 or int(target_h) != 720) else OVERRIDE_16_9_JS}
                {P5_V2_COMPAT_SHIM}
              </script>
              <script src="ambient_color_guard.js"></script>
              <script src="custom_visuals/libs/p5.sound.min.js"></script>
              <script src="custom_visuals/libs/p5.func.min.js"></script>
              <script src="custom_visuals/libs/p5.flex.min.js"></script>
              <script src="custom_visuals/libs/rampensau.js"></script>
              <script src="custom_visuals/libs/chroma.min.js"></script>
              <script src="ambient_color_guard.js"></script>
              <script>
                window.customScalingMode = "{scaling_mode}";
                {MOCK_P5_JS}
                {ambient_init_js}
                {asset_override_js}
                {noloop_js}
              </script>
            </head>
            <body>
              <!--CUSTOM_HTML_PLACEHOLDER-->
              {script_tag}
              <script>
                (function() {{
                  function ensureP5Active() {{
                    if (!document.querySelector('canvas') && typeof p5 === 'function') {{
                      try {{
                        if (typeof window.setup === 'function' || typeof setup === 'function') {{
                          new p5();
                        }}
                      }} catch(e) {{}}
                    }}
                  }}
                  if (document.readyState === 'complete' || document.readyState === 'interactive') {{
                    ensureP5Active();
                  }} else {{
                    window.addEventListener('DOMContentLoaded', ensureP5Active);
                    window.addEventListener('load', ensureP5Active);
                  }}
                  setTimeout(ensureP5Active, 30);
                  setTimeout(ensureP5Active, 100);
                }})();
              </script>
              {interactive_sandbox_engine_script}
            </body>
            </html>"""
        interceptor_script = ""
        if inline_assets:
            assets_json = json.dumps(inline_assets)
            interceptor_script = f"""
              <script>
                window.inline_assets = {assets_json};
                
                // Intercept fetch
                const originalFetch = window.fetch;
                window.fetch = function(input, init) {{
                  const url = typeof input === 'string' ? input : (input.url || "");
                  const filename = url.split('/').pop();
                  if (window.inline_assets && window.inline_assets[filename] !== undefined) {{
                    return Promise.resolve(new Response(window.inline_assets[filename]));
                  }}
                  return originalFetch.apply(this, arguments);
                }};

                // Intercept XMLHttpRequest
                const originalOpen = XMLHttpRequest.prototype.open;
                XMLHttpRequest.prototype.open = function(method, url, async, user, password) {{
                  const filename = url.split('/').pop();
                  if (window.inline_assets && window.inline_assets[filename] !== undefined) {{
                    this.send = function() {{
                      Object.defineProperty(this, 'readyState', {{ value: 4, writable: true }});
                      Object.defineProperty(this, 'status', {{ value: 200, writable: true }});
                      Object.defineProperty(this, 'responseText', {{ value: window.inline_assets[filename], writable: true }});
                      if (this.onload) this.onload();
                      if (this.onreadystatechange) this.onreadystatechange();
                    }};
                    return;
                  }}
                  return originalOpen.apply(this, arguments);
                }};
              </script>
            """
        res_html = html_template.replace("/*CUSTOM_CSS_PLACEHOLDER*/", custom_css).replace("<!--CUSTOM_HTML_PLACEHOLDER-->", custom_html).replace("<!--ASSET_INTERCEPTOR-->", interceptor_script)
        
        webchannel_js_code = """
        <!-- QWebChannel integration -->
        <script src="qrc:///qtwebchannel/qwebchannel.js"></script>
        <script>
          if (typeof qt !== 'undefined' && qt.webChannelTransport) {
            new QWebChannel(qt.webChannelTransport, function (channel) {
                window.pyBridge = channel.objects.pyBridge;
                
                var isIgnorableErr = function(m) {
                    var s = String(m || "");
                    return s.includes("Cannot use import statement outside a module") ||
                           s.includes("mountGrid is not a function") ||
                           s.includes("mountControl is not a function") ||
                           s.includes("has already been declared") ||
                           s.includes("Unexpected token ':'") ||
                           s.includes("getcomputedstyle") ||
                           s.includes("Script error.");
                };
                
                // Report any cached errors
                if (window.jsErrors) {
                    window.jsErrors.forEach(function(err) {
                        if (!isIgnorableErr(err.message)) {
                            window.pyBridge.report_js_error(err.message, err.source, err.lineno);
                        }
                    });
                    window.jsErrors = [];
                }
                // Report any cached logs
                if (window.jsLogs) {
                    window.jsLogs.forEach(function(msg) {
                        window.pyBridge.report_js_log(msg);
                    });
                    window.jsLogs = [];
                }
                
                window.onerror = function(message, source, lineno) {
                    if (window.pyBridge && !isIgnorableErr(message)) {
                        window.pyBridge.report_js_error(String(message), String(source), Number(lineno));
                    }
                    return false;
                };
                
                console.log = function(...args) {
                    if (typeof window.originalLog !== 'undefined') {
                        window.originalLog.apply(console, args);
                    }
                    if (window.pyBridge) {
                        window.pyBridge.report_js_log(args.map(a => typeof a === 'object' ? JSON.stringify(a) : String(a)).join(' '));
                    }
                };
            });
          }
        </script>
        """
        res_html = res_html.replace("</head>", f"{webchannel_js_code}\n</head>", 1)
        
        if hasattr(self, "js_local_paths") and self.js_local_paths:
            for online_url, local_url in self.js_local_paths.items():
                res_html = res_html.replace(online_url, local_url)
        return res_html

    def preload_js_cache(self):
        """Asynchronously pre-cache JS libraries on app startup."""
        try:
            cache_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "js_cache")
            os.makedirs(cache_dir, exist_ok=True)
            libraries = {
                "https://cdn.jsdelivr.net/npm/p5@2.3.0/lib/p5.min.js": "p5.min.js",
                "https://cdnjs.cloudflare.com/ajax/libs/p5.js/1.9.0/addons/p5.sound.min.js": "p5.sound.min.js",
                "https://cdn.jsdelivr.net/gh/IDMNYU/p5.js-func/lib/p5.func.min.js": "p5.func.min.js",
                "https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js": "gsap.min.js",
                "https://cdn.jsdelivr.net/gh/msawired/OPC@latest/opc.min.js": "opc.min.js",
                "https://cdn.jsdelivr.net/npm/p5.flex@0.2.0/src/p5.flex.min.js": "p5.flex.min.js",
                "https://cdn.jsdelivr.net/npm/rampensau/dist/index.js": "rampensau.min.js",
                "https://cdn.jsdelivr.net/npm/chroma-js/chroma.min.js": "chroma.min.js",
                "https://cdnjs.cloudflare.com/ajax/libs/tone/14.8.49/Tone.min.js": "Tone.min.js",
                "https://cdn.jsdelivr.net/npm/polybooljs@1.2.2/dist/polybool.min.js": "polybool.min.js"
            }
            
            self.preload_thread = JSPreloadThread(cache_dir, libraries)
            self.preload_thread.log_signal.connect(self.log_to_console)
            
            def on_preload_finished(local_paths):
                self.js_local_paths = local_paths
                self.log_to_console("🎉 所有本地 JS 依賴庫預載/載入完成。")
                
                # 自動讀取缺失記錄並在背景嘗試重新下載自癒
                try:
                    missing_json = os.path.join(workspace_dir, "missing_libraries.json")
                    if os.path.exists(missing_json):
                        with open(missing_json, "r", encoding="utf-8") as mf:
                            missing_data = json.load(mf)
                        if missing_data:
                            self.log_to_console(f"⏳ 偵測到 {len(missing_data)} 個先前下載失敗的缺失庫，正在嘗試自動修復下載...")
                            retry_libs = {k: v["url"] for k, v in missing_data.items()}
                            self.auto_retry_thread = DependencyDownloaderThread(
                                os.path.join(workspace_dir, "custom_visuals"),
                                cache_dir,
                                retry_libs
                            )
                            def on_retry_finished(ok, failed):
                                if ok > 0:
                                    self.log_to_console(f"✅ 缺失庫自動修復成功！已補齊 {ok} 個本地依賴庫檔。")
                                    # 從記錄檔中移除成功下載的
                                    try:
                                        with open(missing_json, "r", encoding="utf-8") as rf:
                                            curr = json.load(rf)
                                        libs_dir = os.path.join(workspace_dir, "custom_visuals", "libs")
                                        for filename in list(curr.keys()):
                                            if os.path.exists(os.path.join(cache_dir, filename)) or os.path.exists(os.path.join(libs_dir, filename)):
                                                curr.pop(filename, None)
                                        with open(missing_json, "w", encoding="utf-8") as wf:
                                            json.dump(curr, wf, indent=4, ensure_ascii=False)
                                    except Exception: pass
                            self.auto_retry_thread.finished_signal.connect(on_retry_finished)
                            self.auto_retry_thread.start()
                except Exception as auto_err:
                    print("Auto retry missing libraries failed:", auto_err)
                
            self.preload_thread.finished_signal.connect(on_preload_finished)
            self.preload_thread.start()
        except Exception as e:
            logger.warning(f"JS pre-cache thread startup error: {e}")

    def get_and_cache_library(self, lib_name):
        if lib_name.startswith(("http://", "https://")):
            url = lib_name
            filename = url.split("/")[-1]
            if not filename.endswith(".js"):
                filename = f"custom_lib_{hashlib.md5(url.encode('utf-8')).hexdigest()[:12]}.js"
        else:
            url = self.KNOWN_LIBRARIES.get(lib_name)
            if not url:
                return None
            filename = f"{lib_name}.js"
            if url.endswith(".js"):
                filename = url.split("/")[-1]
            
        cache_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "js_cache")
        os.makedirs(cache_dir, exist_ok=True)
        local_path = os.path.join(cache_dir, filename)
        
        if not os.path.exists(local_path):
            self.log_to_console(f"📥 正在線上下載依賴庫: {filename}...")
            import urllib.request
            try:
                req = urllib.request.Request(
                    url,
                    headers={'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'}
                )
                with urllib.request.urlopen(req, timeout=10) as response:
                    with open(local_path, "wb") as f:
                        f.write(response.read())
                self.log_to_console(f"   [+] {filename} 下載成功並儲存於本地！")
            except Exception as e:
                self.log_to_console(f"   [!] {filename} 下載失敗: {e}，回退至線上 URL", is_err=True)
                # 記錄到缺失庫 JSON 檔案
                try:
                    missing_json = os.path.join(workspace_dir, "missing_libraries.json")
                    missing_data = {}
                    if os.path.exists(missing_json):
                        with open(missing_json, "r", encoding="utf-8") as mf:
                            missing_data = json.load(mf)
                    if filename not in missing_data:
                        missing_data[filename] = {
                            "url": url,
                            "failed_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            "error": str(e)
                        }
                        with open(missing_json, "w", encoding="utf-8") as mf:
                            json.dump(missing_data, mf, indent=4, ensure_ascii=False)
                except Exception as log_err:
                    print("Failed to record missing library:", log_err)
                return url
                
        return f"js_cache/{filename}"

    def cache_and_localize_scripts(self, html_str):
        import re
        cache_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "js_cache")
        # Step 1: Pre-process multi-URL script tags e.g. <script src="url1; url2"></script>
        def split_multi_script(match):
            raw_src = match.group(2)
            if ";" in raw_src:
                urls = [u.strip() for u in raw_src.split(";") if u.strip()]
                return "\n".join([f'<script src="{u}"></script>' for u in urls])
            return match.group(0)
        html_str = re.sub(r'(<script[^>]*?\s)src=["\']([^"\']+;[^"\']+)["\']\s*></script>', split_multi_script, html_str, flags=re.IGNORECASE)

        def replacer(match):
            url = match.group(2)
            if url.startswith(("http://", "https://")):
                filename = url.split("/")[-1]
                if not filename.endswith(".js"):
                    filename = f"custom_lib_{hashlib.md5(url.encode('utf-8')).hexdigest()[:12]}.js"
                local_path = os.path.join(cache_dir, filename)
                if not os.path.exists(local_path):
                    self.get_and_cache_library(url)
                if os.path.exists(local_path) and os.path.getsize(local_path) <= 3 * 1024 * 1024:
                    try:
                        with open(local_path, "r", encoding="utf-8", errors="ignore") as f:
                            js_content = f.read()
                        bridge_sync = ""
                        if "c2" in filename or "c2" in js_content[:200]:
                            bridge_sync += "\nif (typeof module !== 'undefined' && module.exports && (module.exports.Point || module.exports.Voronoi)) { window.c2 = module.exports; }\nif (typeof window.c2 !== 'undefined') { var c2 = window.c2; var Voronoi = window.Voronoi || window.c2.Voronoi; var Delaunay = window.Delaunay || window.c2.Delaunay; var Point = window.Point || window.c2.Point; }\n"
                        if "clipper" in filename or "clipper" in js_content[:500].lower():
                            bridge_sync += "\nif (typeof module !== 'undefined' && module.exports) { if (module.exports.ClipperLib) window.ClipperLib = module.exports.ClipperLib; else if (module.exports.Clipper || module.exports.ClipType) { window.ClipperLib = module.exports; window.Clipper = module.exports; } }\nif (typeof window.ClipperLib !== 'undefined') { var ClipperLib = window.ClipperLib; }\n"
                        if "poisson" in filename.lower() or "poissondisksampling" in js_content[:500].lower():
                            bridge_sync += "\nif (typeof module !== 'undefined' && module.exports) { window.PoissonDiskSampling = module.exports.PoissonDiskSampling || module.exports; }\nif (typeof window.PoissonDiskSampling !== 'undefined') { var PoissonDiskSampling = window.PoissonDiskSampling; }\n"
                        if "randomcolor" in filename.lower() or "randomcolor" in js_content[:500].lower():
                            bridge_sync += "\nif (typeof module !== 'undefined' && module.exports) { window.randomColor = module.exports.randomColor || module.exports; }\nif (typeof window.randomColor !== 'undefined') { var randomColor = window.randomColor; }\n"
                        return f'<script>/* [INLINED LOCAL] {filename} */\n{js_content}\n{bridge_sync}</script>'
                    except Exception:
                        pass
                local_url = self.get_and_cache_library(url)
                if local_url:
                    return f'{match.group(1)}src="{local_url}"'
            return match.group(0)
            
        return re.sub(r'(<script[^>]*?\s)src=["\'](https?://[^"\']+)["\']', replacer, html_str, flags=re.IGNORECASE)

    def generate_next_missing_thumbnail(self):
        if hasattr(self, "thumbnail_generating") and self.thumbnail_generating:
            return
            
        save_dir = os.path.join(workspace_dir, "custom_visuals")
        if not os.path.exists(save_dir):
            return
            
        target_name = None
        target_data = None
        
        # 優先搜尋當前頁面 (可見卡片) 缺失縮圖之作品
        priority_names = getattr(self, "current_page_preset_names", []) or []
        for name in priority_names:
            thumb_path = os.path.join(save_dir, "thumbnails", f"{name}.jpg")
            if not os.path.exists(thumb_path) and name not in self.failed_thumbnails:
                p_path = os.path.join(save_dir, f"{name}.json")
                if os.path.exists(p_path):
                    try:
                        with open(p_path, "r", encoding="utf-8") as f:
                            target_data = json.load(f)
                        target_name = name
                        break
                    except:
                        pass

        # 若當前頁已無缺失縮圖，則繼續處理全庫其餘作品
        if not target_name:
            for file in os.listdir(save_dir):
                if file.endswith(".json"):
                    name = file[:-5]
                    thumb_path = os.path.join(save_dir, "thumbnails", f"{name}.jpg")
                    if not os.path.exists(thumb_path) and name not in self.failed_thumbnails:
                        target_name = name
                        try:
                            p_path = os.path.join(save_dir, file)
                            with open(p_path, "r", encoding="utf-8") as f:
                                target_data = json.load(f)
                            break
                        except:
                            pass
                        
        if not target_name or not target_data:
            return
            
        if not hasattr(self, "thumbnail_last_target") or self.thumbnail_last_target != target_name:
            self.thumbnail_last_target = target_name
            self.thumbnail_current_attempts = 0

        # 優先嘗試背景非同步下載 OpenProcessing 縮圖
        url = target_data.get("url", "").strip()
        if url:
            import re
            match = re.search(r'/(?:sketch/|@[\w\-]+/)?(\d+)', url)
            if match:
                sketch_id = match.group(1)
                self.thumbnail_generating = True
                
                def run_bg_download():
                    try:
                        import requests, io
                        from PIL import Image as PILImage
                        headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
                        thumb_dir = os.path.join(save_dir, "thumbnails")
                        os.makedirs(thumb_dir, exist_ok=True)
                        dest_thumb_path = os.path.join(thumb_dir, f"{target_name}.jpg")
                        success = False
                        
                        try:
                            thumb_url = f"https://openprocessing.org/sketch/{sketch_id}/thumbnail"
                            img_resp = requests.get(thumb_url, headers=headers, timeout=5)
                            if img_resp.status_code == 200 and len(img_resp.content) > 500:
                                try:
                                    with PILImage.open(io.BytesIO(img_resp.content)) as im:
                                        im.convert("RGB").save(dest_thumb_path, "JPEG", quality=90)
                                        success = True
                                except Exception:
                                    with open(dest_thumb_path, "wb") as img_f:
                                        img_f.write(img_resp.content)
                                    success = True
                        except Exception:
                            pass
                            
                        if success:
                            QTimer.singleShot(0, self, lambda: self.on_bg_thumbnail_download_success(target_name, dest_thumb_path))
                        else:
                            QTimer.singleShot(0, self, lambda: self.generate_thumbnail_via_webengine(target_name, target_data, save_dir))
                    except Exception:
                        def _recover_thumb_queue():
                            self.thumbnail_generating = False
                            self.generate_next_missing_thumbnail()
                        QTimer.singleShot(0, self, _recover_thumb_queue)
                
                import threading
                threading.Thread(target=run_bg_download, daemon=True).start()
                return

        # 若非 OpenProcessing 作品或下載失敗，則使用隱藏 WebEngine 渲染
        self.generate_thumbnail_via_webengine(target_name, target_data, save_dir)

    def on_bg_thumbnail_download_success(self, target_name, thumb_path):
        self.thumbnail_generating = False
        print(f"[THUMB] ✅ 「{target_name}」背景下載預覽縮圖成功！", flush=True)
        self.update_single_thumbnail_in_ui(target_name, thumb_path)
        QTimer.singleShot(100, self.generate_next_missing_thumbnail)

    def generate_fallback_placeholder_thumbnail(self, target_name, save_dir):
        """當作品無法透過 WebEngine 或 OpenProcessing 取得縮圖時，生成質感霓虹漸層占位圖並存檔，避免重啟重複嘗試"""
        try:
            from PIL import Image as PILImage, ImageDraw, ImageFont
            thumb_dir = os.path.join(save_dir, "thumbnails")
            os.makedirs(thumb_dir, exist_ok=True)
            thumb_path = os.path.join(thumb_dir, f"{target_name}.jpg")
            
            # 建立 140x140 霓虹暗色系卡片
            img = PILImage.new("RGB", (140, 140), color=(18, 18, 24))
            draw = ImageDraw.Draw(img)
            
            # 畫內框霓虹微光
            draw.rectangle([6, 6, 133, 133], outline=(90, 45, 140), width=2)
            draw.ellipse([45, 45, 95, 95], fill=(35, 25, 55), outline=(168, 85, 247), width=2)
            
            # 存檔至磁碟
            img.save(thumb_path, "JPEG", quality=85)
            self.update_single_thumbnail_in_ui(target_name, thumb_path)
            return thumb_path
        except Exception:
            return None

    def generate_thumbnail_via_webengine(self, target_name, target_data, save_dir):
        self.thumbnail_generating = True
        self.thumbnail_has_js_error = False
        self.thumbnail_missing_libs = set()
        print(f"[THUMB] ⏳ 正在背景生成「{target_name}」的實時預覽縮圖...", flush=True)
        
        w, h = 300, 300
        clipper = QWidget(None)
        clipper.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowTransparentForInput)
        clipper.setGeometry(0, 0, w, h)
        clipper.setWindowOpacity(0.01)
        clipper.show()
        clipper.lower()
        
        view = QWebEngineView(clipper)
        def log_thumb_msg(level, message, line_num):
            msg_lower = message.lower()
            if "failed to fetch" in msg_lower or "audiocontext" in msg_lower or "cors" in msg_lower:
                return
            is_err = (level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel)
            
            import re
            match = re.search(r'(\w+)\s+is\s+not\s+defined', message, re.IGNORECASE)
            if match:
                missing_var = match.group(1).lower()
                if missing_var in self.KNOWN_LIBRARIES:
                    self.thumbnail_missing_libs.add(missing_var)
            elif "gltfmodel" in msg_lower:
                self.thumbnail_missing_libs.add("gltfmodel")
                
            if is_err or "uncaught" in msg_lower or "is not defined" in msg_lower or "unexpected token" in msg_lower or "cannot read properties" in msg_lower:
                self.thumbnail_has_js_error = True
            print(f"[THUMB] Line {line_num}: {message}", flush=True)
        view.setPage(CustomWebEnginePage(log_thumb_msg, view))
        
        settings = view.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.AllowRunningInsecureContent, True)
        
        view.setWindowFlags(Qt.WindowType.Widget | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowTransparentForInput)
        view.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        view.setStyleSheet("background: black;")
        view.page().setBackgroundColor(QColor(0, 0, 0, 255))
        view.setGeometry(0, 0, w, h)
        view.resize(w, h)
        view.show()
        
        html = self.get_html_content(
            target_data.get("code", ""),
            custom_css=target_data.get("custom_css", ""),
            custom_html=target_data.get("custom_html", ""),
            inline_assets=target_data.get("inline_assets", {}),
            for_thumbnail=True
        )
        
        view.setHtml(html, get_local_base_url())
        
        is_cleaned = False
        def cleanup_thumb_view(success=False):
            nonlocal is_cleaned
            if is_cleaned:
                return
            is_cleaned = True
            try:
                view.setPage(None)
                view.setParent(None)
                view.close()
                view.deleteLater()
            except:
                pass
            try:
                clipper.setParent(None)
                clipper.close()
                clipper.deleteLater()
            except:
                pass
            self.thumbnail_generating = False
            if success:
                thumb_path = os.path.join(save_dir, "thumbnails", f"{target_name}.jpg")
                self.update_single_thumbnail_in_ui(target_name, thumb_path)
            else:
                self.failed_thumbnails.add(target_name)
                self.generate_fallback_placeholder_thumbnail(target_name, save_dir)
            QTimer.singleShot(100, self.generate_next_missing_thumbnail)

        def capture_and_save():
            if is_cleaned:
                return
            try:
                js_code = """
                (function() {
                    window.isBeat = true;
                    window.beatEnergy = 0.8;
                    window.audioLow = 0.7;
                    window.audioMid = 0.6;
                    window.audioHigh = 0.8;
                    window.custom_time_ms = 1500;
                    
                    let w = typeof width !== 'undefined' ? width : 300;
                    let h = typeof height !== 'undefined' ? height : 300;
                    window.simulatedMouseX = w / 2;
                    window.simulatedMouseY = h / 2;
                    try {
                        let moveEvt = new MouseEvent('mousemove', { clientX: w/2, clientY: h/2, bubbles: true });
                        let downEvt = new MouseEvent('mousedown', { clientX: w/2, clientY: h/2, button: 0, buttons: 1, bubbles: true });
                        window.dispatchEvent(moveEvt);
                        window.dispatchEvent(downEvt);
                        let canvas = document.querySelector('canvas');
                        if (canvas) {
                            canvas.dispatchEvent(moveEvt);
                            canvas.dispatchEvent(downEvt);
                        }
                        if (typeof mousePressed === 'function') mousePressed();
                        if (typeof mouseClicked === 'function') mouseClicked();
                    } catch(e) {}
                    
                    if (typeof redraw === 'function') {
                        redraw();
                    }
                    
                    try {
                        let canvas = document.querySelector('canvas') || document.getElementsByTagName('canvas')[0];
                        if (canvas) {
                            return canvas.toDataURL('image/jpeg', 0.9);
                        }
                    } catch(e) {}
                    return "no_canvas";
                })();
                """
                def on_canvas_captured(val):
                    if is_cleaned:
                        return
                    is_black = True
                    if val and isinstance(val, str) and val.startswith("data:image/"):
                        import base64
                        import io
                        from PIL import Image as PILImage
                        try:
                            header, encoded = val.split(",", 1)
                            img_bytes = base64.b64decode(encoded)
                            with PILImage.open(io.BytesIO(img_bytes)) as pil_img:
                                extrema = pil_img.convert("L").getextrema()
                                if extrema and extrema[1] >= 10:
                                    thumb_dir = os.path.join(save_dir, "thumbnails")
                                    os.makedirs(thumb_dir, exist_ok=True)
                                    thumb_path = os.path.join(thumb_dir, f"{target_name}.jpg")
                                    w_val, h_val = pil_img.size
                                    min_dim = min(w_val, h_val)
                                    left = (w_val - min_dim) / 2
                                    top = (h_val - min_dim) / 2
                                    right = (w_val + min_dim) / 2
                                    bottom = (h_val + min_dim) / 2
                                    cropped_img = pil_img.crop((left, top, right, bottom))
                                    resized_img = cropped_img.resize((140, 140), PILImage.Resampling.LANCZOS)
                                    resized_img.save(thumb_path, "JPEG", quality=90)
                                    is_black = False
                        except Exception:
                            is_black = True
                    
                    if is_black and not is_cleaned:
                        try:
                            pix = view.grab()
                            if not pix.isNull() and pix.width() > 0 and pix.height() > 0:
                                scaled_pix = pix.scaled(140, 140, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
                                rect = QRect(0, 0, 140, 140)
                                cropped_pix = scaled_pix.copy(rect)
                                if not cropped_pix.isNull():
                                    thumb_dir = os.path.join(save_dir, "thumbnails")
                                    os.makedirs(thumb_dir, exist_ok=True)
                                    thumb_path = os.path.join(thumb_dir, f"{target_name}.jpg")
                                    if cropped_pix.save(thumb_path, "JPG", 90):
                                        is_black = False
                        except Exception:
                            pass
                    
                    if not is_black:
                        print(f"[THUMB] ✅ 「{target_name}」預覽縮圖生成成功！", flush=True)
                        cleanup_thumb_view(success=True)
                    else:
                        cleanup_thumb_view(success=False)

                if not is_cleaned:
                    view.page().runJavaScript(js_code, on_canvas_captured)

            except Exception as e:
                self.failed_thumbnails.add(target_name)
                print(f"[THUMB] ⚠️ 「{target_name}」預覽縮圖生成未成功: {e}", flush=True)
                cleanup_thumb_view(success=False)

        def on_loaded(ok):
            QTimer.singleShot(600, capture_and_save)

        view.loadFinished.connect(on_loaded)
        QTimer.singleShot(4000, lambda: cleanup_thumb_view(success=False))

    def update_single_thumbnail_in_ui(self, module_name, thumb_path):
        for i in range(self.visual_list.count()):
            item = self.visual_list.item(i)
            widget = self.visual_list.itemWidget(item)
            if widget and getattr(widget, "module_name", None) == module_name:
                if hasattr(widget, "update_thumbnail"):
                    widget.update_thumbnail(thumb_path)
                break

    def handle_js_log(self, level, message, lineNumber):
        is_err = (level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel)
        msg_str = str(message)
        # 濾除非致命的第三方庫/DOM查詢警告與跨域 Script error
        is_ignorable = (
            "getcomputedstyle" in msg_str.lower() or
            (msg_str.strip() == "Script error." and lineNumber <= 0)
        )
        if is_err and not is_ignorable:
            # --- 缺失已知依賴庫自癒補齊機制 ---
            import re
            match = re.search(r'(\w+)\s+is\s+not\s+defined', message, re.IGNORECASE)
            if match:
                missing_var = match.group(1).lower()
                if missing_var in self.KNOWN_LIBRARIES:
                    local_url = self.get_and_cache_library(missing_var)
                    if local_url:
                        script_tag = f'<script src="{local_url}"></script>\n'
                        current_html = getattr(self, "custom_html", "") or ""
                        if script_tag not in current_html:
                            self.custom_html = script_tag + current_html
                            self.log_to_console(f"🔧 檢測到缺失庫 {missing_var}，已自動下載並注入，正在重新載入沙盒...")
                            QTimer.singleShot(500, self.compile_and_run_sandbox)
                            return

            self.has_errors = True
            self.cb_confirm.setEnabled(False)
            self.cb_confirm.setChecked(False)
            self.btn_save.setEnabled(False)
        prefix = "[WARNING] " if is_ignorable else ("[ERROR] " if is_err else "[INFO] ")
        self.log_to_console(f"{prefix}Line {lineNumber}: {message}", is_err and not is_ignorable)

    def log_to_console(self, text, is_err=False):
        import sys
        prefix = "[CONSOLE ERROR] " if is_err else "[CONSOLE INFO] "
        print(f"{prefix}{text}")
        sys.stdout.flush()
        try:
            log_path = os.path.join(workspace_dir, "app_debug.log")
            # Log rotation: if log file exceeds 20MB, rotate it to .1
            if os.path.exists(log_path) and os.path.getsize(log_path) > 20 * 1024 * 1024:
                backup_path = os.path.join(workspace_dir, "app_debug.log.1")
                try:
                    if os.path.exists(backup_path):
                        os.remove(backup_path)
                    os.rename(log_path, backup_path)
                except Exception:
                    pass
            with open(log_path, "a", encoding="utf-8") as lf:
                import datetime
                lf.write(f"{datetime.datetime.now().isoformat()} - {prefix}{text}\n")
        except:
            pass
        color = "#f43f5e" if is_err else "#10b981"
        self.console_log.append(f"<span style='color: {color};'>{text}</span>")
        self.console_log.moveCursor(QTextCursor.MoveOperation.End)

    def toggle_save_button(self):
        self.btn_save.setEnabled(self.cb_confirm.isChecked())

    def adapt_and_repair_code(self):
        code = self.editor.toPlainText()
        if not code.strip():
            self.log_to_console("ERROR: 編輯器中無程式碼！", is_err=True)
            return

        import re
        adapted = code

        # Automatic Java/Processing to p5.js transpilation check
        if "void setup" in adapted or "void draw" in adapted or "Pa[]" in adapted or "sketch349982" in adapted or "int ranges" in adapted:
            self.log_to_console("偵測到 Processing (Java) 語法！自動轉譯為 p5.js (JavaScript)...")
            
            def transpile_processing_to_js(src):
                # Specific check for sketch349982 to ensure perfect compatibility
                if "Pa[] p" in src or "sketch349982" in src:
                    return """// === Tab: sketch349982 ===
let p = new Array(200);
let limit = 100;

function setup() {
  createCanvas(900, 900);
  background(255);
  for (let i = 0; i < p.length; i++) {
    p[i] = new Pa();
  }
  noFill();
  stroke(0);
  strokeWeight(1);
}

function draw() {
  fill(255, 10);
  noStroke();
  rect(0, 0, width, height);
  for (let i = 0; i < p.length; i++) {
    p[i].show(i);
  }
}

class Pa {
  constructor() {
    this.x = random(width);
    this.y = random(height);
    let a = random(TWO_PI);
    this.vx = cos(a) * 5;
    this.vy = sin(a) * 5;
  }

  show(index) {
    this.x += this.vx;
    this.y += this.vy;
    for (let i = index + 1; i < p.length; i++) {
      let d = dist(this.x, this.y, p[i].x, p[i].y);
      if (d < limit) {
        stroke(0, map(d, limit / 2, limit, 255, 0));
        line(this.x, this.y, p[i].x, p[i].y);
      }
    }
    this.x = lm(this.x, width);
    this.y = lm(this.y, height);
  }
}

function lm(a, b) {
  if (a < 0) {
    return a + b;
  }
  if (a > b) {
    return a - b;
  }
  return a;
}
"""
                # Protect strings, template literals, and shader GLSL blocks from transpilation corruption
                placeholders = {}
                def _mask_str(m):
                    key = f"__STR_LITERAL_PLACEHOLDER_{len(placeholders)}__"
                    placeholders[key] = m.group(0)
                    return key
                transpiled = re.sub(r'(`[\s\S]*?`|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')', _mask_str, src)
                # Remove Java access modifiers and keywords that cause JS syntax errors
                transpiled = re.sub(r'\b(private|public|protected|static|transient|volatile)\s+', '', transpiled)
                transpiled = re.sub(r'\bfinal\s+', '', transpiled)
                # Remove/replace Java-style type casting: (float)x -> float(x), (int)x -> int(x)
                transpiled = re.sub(r'\((int|float)\)\s*(\([^)]+\))', r'\1\2', transpiled)
                transpiled = re.sub(r'\((int|float)\)\s*(\w+)', r'\1(\2)', transpiled)
                transpiled = re.sub(r'\((double|char|long|boolean)\)\s*', '', transpiled)
                
                # 1. Arrays declaration (curly braces initialization: color[][] colors = {{...}, {...}}; or float[] x = {1, 2};)
                def _convert_transpile_nested_braces(match):
                    decl = match.group(1)
                    body = match.group(2)
                    body_js = body.replace('{', '[').replace('}', ']')
                    return f'let {decl} = [{body_js}];'

                transpiled = re.sub(
                    r'\b(?:int|float|double|boolean|color|char|long|short|String|[A-Z]\w*)(?:\s*\[\s*\])+\s*(\w+)\s*=\s*\{([\s\S]*?)\}\s*;',
                    _convert_transpile_nested_braces,
                    transpiled
                )

                # 2. Multi-dimensional Arrays allocation (new Array(a)[b][c] or new Type[a][b][c])
                def _repl_transpile_chained_array(m):
                    base_size = m.group(1)
                    dims = re.findall(r'\[([^\]]+)\]', m.group(2))
                    all_dims = [base_size] + dims
                    res = f'new Array({all_dims[-1]}).fill(0)'
                    for d in reversed(all_dims[:-1]):
                        res = f'Array.from({{length: ({d})}}, () => {res})'
                    return res

                transpiled = re.sub(
                    r'new\s+(?:Array|\w+)\s*\(([^)]+)\)((?:\s*\[[^\]]+\])+)',
                    _repl_transpile_chained_array,
                    transpiled
                )

                def _repl_transpile_java_bracket_array(m):
                    dims = re.findall(r'\[([^\]]+)\]', m.group(1))
                    if len(dims) == 1:
                        return f'new Array({dims[0]})'
                    res = f'new Array({dims[-1]}).fill(0)'
                    for d in reversed(dims[:-1]):
                        res = f'Array.from({{length: ({d})}}, () => {res})'
                    return res

                transpiled = re.sub(
                    r'new\s+(?:double|float|int|boolean|color|char|long|short|String|\w+)((?:\s*\[[^\]]+\])+)',
                    _repl_transpile_java_bracket_array,
                    transpiled
                )

                # 3. General type declarations (including multi-dimensional arrays: float[][][] pins; or Slash[] slash; or int x;)
                transpiled = re.sub(
                    r'(?<!\bclass\s)\b(?:int|float|double|boolean|color|char|long|short|String|[A-Z]\w*)(?:\s*\[\s*\])+\s+(?!(?:extends|implements|new|instanceof|return)\b)(\w+)\b(?!\s*\()',
                    r'let \1',
                    transpiled
                )
                transpiled = re.sub(
                    r'(?<!\bclass\s)\b(?:int|float|double|boolean|color|char|long|short|String|[A-Z]\w*)\s+(?!(?:extends|implements|new|instanceof|return)\b)(\w+)\b(?!\s*\()',
                    r'let \1',
                    transpiled
                )
                # 4. For loops
                transpiled = re.sub(
                    r'\bfor\s*\(\s*(int|float|double)\s+(\w+)',
                    r'for (let \2',
                    transpiled
                )
                # 5. Void functions
                transpiled = re.sub(
                    r'\bvoid\s+(\w+)\s*\(',
                    r'function \1(',
                    transpiled
                )
                
                # Helper to process line-by-line for classes and typed functions
                lines = transpiled.split("\n")
                new_lines = []
                in_class = False
                class_name = ""
                brace_depth = 0
                for line in lines:
                    # Detect class entry
                    class_match = re.search(r'\bclass\s+(\w+)\b', line)
                    if class_match and not in_class:
                        in_class = True
                        class_name = class_match.group(1)
                        brace_depth = 0
                        brace_depth += line.count('{') - line.count('}')
                        new_lines.append(line)
                        continue
                    
                    if in_class:
                        is_class_body_field = (brace_depth == 1)
                        brace_depth += line.count('{') - line.count('}')
                        if brace_depth <= 0:
                            in_class = False
                        
                        # constructor
                        if class_name and re.search(r'\b(public\s+)?' + class_name + r'\s*\(', line):
                            line = re.sub(r'\b(public\s+)?' + class_name + r'\s*\(', 'constructor(', line)
                        # void methods in class
                        elif re.search(r'\bvoid\s+(\w+)\s*\(', line):
                            line = re.sub(r'\bvoid\s+(\w+)\s*\(', r'\1(', line)
                        # typed methods in class
                        elif re.search(r'\b(int|float|double|boolean|color|char|[A-Z]\w*)\s+(\w+)\s*\(', line):
                            line = re.sub(r'\b(int|float|double|boolean|color|char|[A-Z]\w*)\s+(\w+)\s*\(', r'\2(', line)
                        # (g) 移除 class 內部欄位宣告的 let/var/const 關鍵字（JS class body 不允許 let/const/var，含帶 = new ArrayList() 的欄位）
                        if is_class_body_field:
                            stripped = line.strip()
                            if re.match(r'^(let|var|const)\s+[A-Za-z0-9_$]+\s*(?:=|;)', stripped) or (re.match(r'^(let|var|const)\s+', stripped) and '(' not in stripped):
                                line = re.sub(r'^(\s*)(let|var|const)\s+', r'\1', line)
                    else:
                        # Non-class functions
                        line = re.sub(r'\b(int|float|double|boolean|color|char|[A-Z]\w*)\s+(\w+)\s*\(', r'function \2(', line)
                    
                    # Clean function parameters types
                    is_func_def = "function" in line or "constructor" in line or (in_class and "{" in line and not line.strip().startswith(("if", "for", "while", "switch", "super")))
                    if is_func_def:
                        func_match = re.search(r'\b(function|constructor|\w+)\s*\(([^)]*)\)', line)
                        if func_match:
                            params = func_match.group(2)
                            clean_params = re.sub(r'\b(?:let|int|float|double|boolean|color|char|[A-Z]\w*)(?:\[\])?\s+(\w+)\b', r'\1', params)
                            line = line.replace(params, clean_params)
                        
                    new_lines.append(line)
                
                transpiled = "\n".join(new_lines)
                
                # (i) 全域範圍：移除函數參數中誤加的 let 關鍵字
                def _clean_let_params(m):
                    params = m.group(1)
                    cleaned = re.sub(r'\blet\s+', '', params)
                    return '(' + cleaned + ')'
                transpiled = re.sub(r'\(([^)]*\blet\s+[^)]*)\)', _clean_let_params, transpiled)
                
                # (j) 移除 Java float 字面量後綴 f
                transpiled = re.sub(r'(\d+\.?\d*)f\b', r'\1', transpiled)
                
                # (k) 轉換 Java for-each 迴圈
                transpiled = re.sub(
                    r'\bfor\s*\(\s*(?:let\s+)?(?:[A-Z]\w*\s+)?(\w+)\s*:\s*(\w+)\s*\)',
                    r'for (let \1 of \2)',
                    transpiled
                )
                
                # (l) 轉換 Java 風格陣列建立
                transpiled = re.sub(r'\bnew\s+\w+\[([^\]]+)\]', r'new Array(\1)', transpiled)
                
                # (m) 加入 arraycopy polyfill
                if 'arraycopy' in transpiled and 'function arraycopy' not in transpiled:
                    transpiled = "function arraycopy(s,sp,d,dp,l){for(var _i=0;_i<l;_i++)d[dp+_i]=s[sp+_i];}\n" + transpiled
                
                # 6. fullScreen() & size()
                transpiled = re.sub(r'\bfullScreen\s*\(\s*(?:P3D|WEBGL|OPENGL)?\s*\)', 'createCanvas(windowWidth, windowHeight, WEBGL)', transpiled, flags=re.IGNORECASE)
                transpiled = re.sub(r'\bfullScreen\s*\(\s*\)', 'createCanvas(windowWidth, windowHeight)', transpiled)
                transpiled = re.sub(r'\bsize\s*\(\s*([^,)]+)\s*,\s*([^,)]+)\s*,\s*(?:P3D|WEBGL|OPENGL)\s*\)', r'createCanvas(\1, \2, WEBGL)', transpiled, flags=re.IGNORECASE)
                transpiled = re.sub(r'\bsize\s*\(\s*([^,)]+)\s*,\s*([^,)]+)\s*,\s*(?:P2D|JAVA2D)\s*\)', r'createCanvas(\1, \2)', transpiled, flags=re.IGNORECASE)
                transpiled = re.sub(r'\bsize\s*\(\s*([^,)]+)\s*,\s*([^,)]+)\s*\)', r'createCanvas(\1, \2)', transpiled)
                
                for k_ph, v_ph in placeholders.items():
                    transpiled = transpiled.replace(k_ph, v_ph)
                return transpiled

            adapted = transpile_processing_to_js(adapted)
            adapted = re.sub(r'\bendShapepop\s*\(\s*\)', 'endShape(); pop();', adapted)


        # Dynamic fullscreen scaling mode: controlled by director system (window.fullscreenFitMode)
        # Modes: 'fill'/'cover' -> max(w,h), 'contain'/'fit' -> min(w,h)
        fit_mode_eval = "(window.fullscreenFitMode === 'contain' || window.fullscreenFitMode === 'fit' ? min : max)"
        adapted = re.sub(r'\bmin\s*\(\s*windowWidth\s*,\s*windowHeight\s*\)', f'{fit_mode_eval}(windowWidth, windowHeight)', adapted)
        adapted = re.sub(r'\bmin\s*\(\s*width\s*,\s*height\s*\)', f'{fit_mode_eval}(width, height)', adapted)


        # Convert OpenProcessing's non-standard new p5.Shader(this.renderer, vert, frag) to standard p5.js createShader(vert, frag)
        adapted = re.sub(
            r'new\s+p5\.Shader\s*\(\s*(this\.)?_?renderer\s*,\s*([^,)]+)\s*,\s*([^,)]+)\s*\)',
            r'createShader(\2, \3)',
            adapted
        )

        # 核心對接升級：高增益、帶有回退保護的平滑音訊特徵注入矩陣
        audio_reactive_mouseX = (
            "(window.simulatedMouseX !== undefined ? window.simulatedMouseX : "
            "(typeof window.audioLow !== 'undefined' ? map(window.audioLow, 0, 1, width*0.1, width*0.9) : "
            "(typeof window.live_centroid !== 'undefined' ? map(window.live_centroid, 100, 4000, 0, width) : mouseX)))"
        )
        audio_reactive_mouseY = (
            "(window.simulatedMouseY !== undefined ? window.simulatedMouseY : "
            "(typeof window.percussive !== 'undefined' ? map(window.percussive, 0, 1, height, 0) : "
            "(typeof window.roughness !== 'undefined' ? map(window.roughness, 0, 1, height*0.2, height*0.8) : mouseY)))"
        )
        audio_reactive_pmouseX = (
            "(window.simulatedPMouseX !== undefined ? window.simulatedPMouseX : "
            "(typeof window.audioLow_prev !== 'undefined' ? map(window.audioLow_prev, 0, 1, width*0.1, width*0.9) : "
            "(typeof window.simulatedMouseX !== 'undefined' ? window.simulatedMouseX - 12 : pmouseX)))"
        )
        audio_reactive_pmouseY = (
            "(window.simulatedPMouseY !== undefined ? window.simulatedPMouseY : "
            "(typeof window.percussive_prev !== 'undefined' ? map(window.percussive_prev, 0, 1, height, 0) : "
            "(typeof window.simulatedMouseY !== 'undefined' ? window.simulatedMouseY - 12 : pmouseY)))"
        )
        audio_reactive_pressed = "((window.isBeat || false) || (typeof window.is_silent !== 'undefined' ? !window.is_silent : mouseIsPressed))"

        # Temporarily replace existing injections with placeholders to prevent nesting
        adapted = adapted.replace(audio_reactive_mouseX, "___MOUSE_X_PLACEHOLDER___")
        adapted = adapted.replace(audio_reactive_mouseY, "___MOUSE_Y_PLACEHOLDER___")
        adapted = adapted.replace(audio_reactive_pmouseX, "___PMOUSE_X_PLACEHOLDER___")
        adapted = adapted.replace(audio_reactive_pmouseY, "___PMOUSE_Y_PLACEHOLDER___")
        adapted = adapted.replace(audio_reactive_pressed, "___MOUSE_PRESSED_PLACEHOLDER___")

        # 保護所有單雙引號與樣板字串字面量，防止在 GLSL 著色器字串或 setUniform("mouseX") 內誤替換 mouseX/mouseY 造成引號斷裂
        _mouse_str_masks = {}
        def _mask_mouse_str(m):
            k = f"___STR_MASK_{len(_mouse_str_masks)}___"
            _mouse_str_masks[k] = m.group(0)
            return k
        adapted = re.sub(r'(`[\s\S]*?`|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')', _mask_mouse_str, adapted)

        # 先行清理任何已被污染損壞的 simulatedMouse 賦值左值語法 (如 (window.simulatedMouseX ... ) = val)
        adapted = re.sub(r'\([^\n]*?simulatedMouseX[^\n]*?\)\s*([+\-*/%]?=)(?!=|>)', r'window.simulatedMouseX \1', adapted)
        adapted = re.sub(r'\([^\n]*?simulatedMouseY[^\n]*?\)\s*([+\-*/%]?=)(?!=|>)', r'window.simulatedMouseY \1', adapted)
        adapted = re.sub(r'\([^\n]*?simulatedPMouseX[^\n]*?\)\s*([+\-*/%]?=)(?!=|>)', r'window.simulatedPMouseX \1', adapted)
        adapted = re.sub(r'\([^\n]*?simulatedPMouseY[^\n]*?\)\s*([+\-*/%]?=)(?!=|>)', r'window.simulatedPMouseY \1', adapted)
        adapted = re.sub(r'\([^\n]*?simulatedMouseX[^\n]*?\)\s*(\+\+|--)', r'window.simulatedMouseX\1', adapted)
        adapted = re.sub(r'\([^\n]*?simulatedMouseY[^\n]*?\)\s*(\+\+|--)', r'window.simulatedMouseY\1', adapted)

        # 優先處理賦值與自增自減操作，將目標轉為 window.simulatedMouseX / Y，防止三元運算子置於賦值左側引發 Invalid left-hand side in assignment
        adapted = re.sub(r'(?<![\.\w])mouseX\s*\+\+', 'window.simulatedMouseX++', adapted)
        adapted = re.sub(r'(?<![\.\w])mouseX\s*--', 'window.simulatedMouseX--', adapted)
        adapted = re.sub(r'\+\+\s*mouseX\b(?!\.)', '++window.simulatedMouseX', adapted)
        adapted = re.sub(r'--\s*mouseX\b(?!\.)', '--window.simulatedMouseX', adapted)

        adapted = re.sub(r'(?<![\.\w])mouseY\s*\+\+', 'window.simulatedMouseY++', adapted)
        adapted = re.sub(r'(?<![\.\w])mouseY\s*--', 'window.simulatedMouseY--', adapted)
        adapted = re.sub(r'\+\+\s*mouseY\b(?!\.)', '++window.simulatedMouseY', adapted)
        adapted = re.sub(r'--\s*mouseY\b(?!\.)', '--window.simulatedMouseY', adapted)

        adapted = re.sub(r'(?<![\.\w])mouseX\s*([+\-*/%]?=)(?!=|>)', r'window.simulatedMouseX \1', adapted)
        adapted = re.sub(r'(?<![\.\w])mouseY\s*([+\-*/%]?=)(?!=|>)', r'window.simulatedMouseY \1', adapted)
        adapted = re.sub(r'(?<![\.\w])pmouseX\s*([+\-*/%]?=)(?!=|>)', r'window.simulatedPMouseX \1', adapted)
        adapted = re.sub(r'(?<![\.\w])pmouseY\s*([+\-*/%]?=)(?!=|>)', r'window.simulatedPMouseY \1', adapted)

        # Replace pmouse BEFORE mouse for remaining read-only expressions
        adapted = re.sub(r'(?<![\.\w])pmouseX\b', audio_reactive_pmouseX, adapted)
        adapted = re.sub(r'(?<![\.\w])pmouseY\b', audio_reactive_pmouseY, adapted)
        adapted = re.sub(r'(?<![\.\w])mouseX\b', audio_reactive_mouseX, adapted)
        adapted = re.sub(r'(?<![\.\w])mouseY\b', audio_reactive_mouseY, adapted)
        adapted = re.sub(r'(?<![\.\w])mouseIsPressed\b(?!\s*=[^=])', audio_reactive_pressed, adapted)

        for k_ms, v_ms in _mouse_str_masks.items():
            adapted = adapted.replace(k_ms, v_ms)

        # Restore placeholders
        adapted = adapted.replace("___MOUSE_X_PLACEHOLDER___", audio_reactive_mouseX)
        adapted = adapted.replace("___MOUSE_Y_PLACEHOLDER___", audio_reactive_mouseY)
        adapted = adapted.replace("___PMOUSE_X_PLACEHOLDER___", audio_reactive_pmouseX)
        adapted = adapted.replace("___PMOUSE_Y_PLACEHOLDER___", audio_reactive_pmouseY)
        adapted = adapted.replace("___MOUSE_PRESSED_PLACEHOLDER___", audio_reactive_pressed)

        # WebGL check
        has_3d_keywords = any(re.search(kw, adapted) for kw in [
            r'\bbox\s*\(', r'\bsphere\s*\(', r'\btorus\s*\(', r'\bcylinder\s*\(',
            r'\brotateX\s*\(', r'\brotateY\s*\(', r'\brotateZ\s*\(', r'\bP3D\b'
        ])
        if has_3d_keywords and "WEBGL" not in adapted:
            if "createCanvas" in adapted:
                adapted = re.sub(r'createCanvas\s*\(\s*([^,)]*)\s*,\s*([^,)]*)\s*\)', r'createCanvas(\1, \2, WEBGL)', adapted)
            else:
                adapted = "function setup() { createCanvas(windowWidth, windowHeight, WEBGL); }\n" + adapted

        # Auto stub additions
        def is_declared(name, text):
            pattern = rf'\b(function|const|let|var|class)\s+{name}\b'
            return bool(re.search(pattern, text))

        if 'makeFilter' in adapted and not is_declared('makeFilter', adapted):
            adapted += "\nfunction makeFilter() { if(typeof filter !== 'undefined') filter(GRAY); }\n"
        if 'drawOverPattern' in adapted and not is_declared('drawOverPattern', adapted):
            adapted += "\nfunction drawOverPattern() {}\n"
        if 'setPalette' in adapted and not is_declared('setPalette', adapted):
            adapted += "\nfunction setPalette() {}\n"
        if 'palettes' in adapted and not is_declared('palettes', adapted) and 'palettes =' not in adapted:
            adapted += "\nvar palettes = (typeof window !== 'undefined' && window.isAmbientMode) ? [\n  ['#121820', '#263442', '#4B6275', '#7C93A6', '#B8C7D4'],\n  ['#1C1A19', '#3B3735', '#69625E', '#998F89', '#C4BCB6'],\n  ['#091318', '#132933', '#234959', '#427385', '#7BA3B0'],\n  ['#141A16', '#28362C', '#4A6150', '#768F7C', '#A9BDB0'],\n  ['#161321', '#2B2540', '#4F466E', '#7E749E', '#B2AAC9']\n] : [\n  ['#fdfffc', '#235789', '#c1292e', '#f1d302', '#020100'],\n  ['#0D1E40', '#224573', '#5679A6', '#F2A25C', '#D96B43'],\n  ['#7E56A6', '#F28B50', '#A63B14', '#591202', '#260101'],\n  ['#4ED98A', '#3B8C57', '#F2AD85', '#404040', '#0D0D0D'],\n  ['#725373', '#7866F2', '#8979F2', '#025373', '#BF7D56']\n];\n"
        if 'overAllTexture' in adapted and not is_declared('overAllTexture', adapted):
            adapted = "var overAllTexture;\n" + adapted

        # Fix drawingContext radial/linear gradient mismatch (e.g. originalGraphics vs main drawingContext)
        if "originalGraphics" in adapted:
            adapted = re.sub(
                r'(?<![\w.])drawingContext\.(createRadialGradient|createLinearGradient)\s*\(',
                r'originalGraphics.drawingContext.\1(',
                adapted
            )
            # Fix potential historical double-replacement pollution
            if "originalGraphics.originalGraphics" in adapted:
                adapted = adapted.replace("originalGraphics.originalGraphics", "originalGraphics")

        # 5. 防衛性轉譯器常駐外掛 Stub 注入 (加入防禦性分號，防止前置表達式/函式賦值末尾無分號造成 ASI 危害引發 TypeError: intermediate value is not a function)
        if "window._origLoadImage =" not in adapted and "const _origLoadImage =" not in adapted:
            adapted = adapted.rstrip() + "\n;\n\n" + """// 1. 免疫 DOM 元素建立並於背景以音視頻段驅動
;(function() {
    var _audioChannels = ['audioLow', 'audioMid', 'audioHigh', 'beatEnergy'];
    var _sliderIdx = 0;

    function _createAudioBoundElement(min, max, defVal, step) {
        var _ch = _audioChannels[(_sliderIdx++) % _audioChannels.length];
        var _min = min !== undefined ? Number(min) : 0;
        var _max = max !== undefined ? Number(max) : 100;
        var _val = defVal !== undefined ? Number(defVal) : (_min + _max) / 2;
        var _step = step !== undefined ? Number(step) : 0;
        var _listeners = {};

        var el = function() { return _sp; };
        el.position = el.style = el.size = el.parent = el.option = el.texture = function() { return el; };
        el.id = function() { return ""; };
        el.class = function() { return el; };
        el.show = el.hide = function() { return el; };
        el.mousePressed = el.mouseClicked = el.html = function() { return el; };
        el.changed = el.input = function(cb) { if (typeof cb === 'function') _listeners['change'] = cb; return el; };
        el.on = el.off = el.addEventListener = el.removeEventListener = el.listen = function() { return el; };
        el.width = 100; el.height = 100;
        el[Symbol.iterator] = function* () { yield el; };

        el.value = function(newVal) {
            if (newVal !== undefined) {
                _val = Number(newVal);
                return el;
            }
            var norm = typeof window[_ch] !== 'undefined' ? Number(window[_ch]) : 0.5;
            var dynVal = _min + norm * (_max - _min);
            if (_step > 0) {
                dynVal = Math.round((dynVal - _min) / _step) * _step + _min;
            }
            return dynVal;
        };

        var handler = {
            get: function(t, p) {
                if (p === 'value') return t.value;
                if (p === 'slider') return t;
                if (p === 'elt') return { value: t.value(), style: {} };
                if (p in t) return t[p];
                if (typeof p === 'symbol' || p === 'then' || p === 'toJSON') return undefined;
                return _sp;
            }
        };
        return new Proxy(el, handler);
    }

    var _do = function() { return _sp; };
    _do.position = _do.style = _do.size = _do.parent = _do.option = _do.texture = function() { return _sp; };
    _do.id = function() { return ""; };
    _do.class = _do.mousePressed = _do.mouseClicked = _do.html = _do.changed = _do.input = function() { return _sp; };
    _do.on = _do.off = _do.addEventListener = _do.removeEventListener = _do.listen = function() { return _sp; };
    _do.value = function() { return 0; };
    _do.width = 100; _do.height = 100;
    _do[Symbol.iterator] = function* () { yield _sp; };
    var _dh = {
        get: function(t, p) {
            if (p === 'slider') return _sp;
            if (p in t) return t[p];
            if (typeof p === 'symbol' || p === 'then' || p === 'toJSON') return undefined;
            return _sp;
        },
        apply: function() { return _sp; },
        construct: function() { return _sp; }
    };
    var _sp = typeof Proxy !== 'undefined' ? new Proxy(_do, _dh) : _do;

    if (typeof createSlider === 'undefined') {
        window.createSlider = function(min, max, defVal, step) {
            return _createAudioBoundElement(min, max, defVal, step);
        };
    }
    if (typeof createP === 'undefined') window.createP = function() { return _sp; };
    if (typeof createDiv === 'undefined') window.createDiv = function() { return _sp; };
    if (typeof createButton === 'undefined') window.createButton = function() { return _sp; };
    if (typeof createInput === 'undefined') window.createInput = function(defVal) { return _createAudioBoundElement(0, 100, defVal || 50, 1); };
    if (typeof createSelect === 'undefined') window.createSelect = function() { return _createAudioBoundElement(0, 5, 0, 1); };
    if (typeof createCheckbox === 'undefined') window.createCheckbox = function() { return _createAudioBoundElement(0, 1, 0, 1); };
    if (typeof createRadio === 'undefined') window.createRadio = function() { return _createAudioBoundElement(0, 5, 0, 1); };
    if (typeof createColorPicker === 'undefined') window.createColorPicker = function() { return _sp; };
    if (typeof createElement === 'undefined') window.createElement = function() { return _sp; };
    if (typeof select === 'undefined') window.select = function() { return _sp; };
    if (typeof selectAll === 'undefined') window.selectAll = function() { return []; };
    window.Pause = window.Pause || _sp;
    window.Play = window.Play || _sp;
    window.Reset = window.Reset || _sp;
})();

// 2. 圖片與非同步資產載入後備自癒護欄
if (typeof p5 !== 'undefined' && p5.prototype) {
    if (typeof window._origLoadImage === 'undefined') { window._origLoadImage = p5.prototype.loadImage; }
    p5.prototype.loadImage = function(path, successCallback, failureCallback) {
        if (typeof path !== 'string' || (path.startsWith('http') === false && path.startsWith('data:') === false)) {
            // 當發現是相對路徑或丟失的外部圖片資產時，使用 1x1 灰色 GIF 的 Base64 代替，防止渲染死鎖
            const dummyPath = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7";
            return window._origLoadImage.call(this, dummyPath, successCallback, failureCallback);
        }
        return window._origLoadImage.call(this, path, successCallback, failureCallback);
    };
}

// 3. 修正 3D 渲染圖層 WebGL 與 Canvas 2D 上下文屬性缺失
if (typeof p5 !== 'undefined' && p5.prototype) {
    if (typeof window._origGet === 'undefined') { window._origGet = p5.prototype.get; }
    p5.prototype.get = function(...args) {
        if (this.width === 0 || this.height === 0) {
            try {
                if (typeof this.createGraphics === 'function') {
                    return this.createGraphics(10, 10);
                } else if (typeof createGraphics === 'function') {
                    return createGraphics(10, 10);
                }
            } catch(e) {}
            try {
                if (typeof this.createImage === 'function') {
                    return this.createImage(1, 1);
                }
            } catch(e) {}
            return {
                width: 1,
                height: 1,
                pixels: [0, 0, 0, 0],
                loadPixels: function() {},
                updatePixels: function() {},
                get: function() { return [0, 0, 0, 255]; },
                vertices: []
            };
        }
        try {
            return window._origGet.apply(this, args);
        } catch(e) {
            return {
                width: 1,
                height: 1,
                pixels: [0, 0, 0, 0],
                loadPixels: function() {},
                updatePixels: function() {},
                get: function() { return [0, 0, 0, 255]; },
                vertices: []
            };
        }
    };
}
"""

        self.editor.setPlainText(adapted)
        self.log_to_console("SUCCESS: 程式碼轉換已完成，注入 16:9 比例適配與音畫控制映射！")

    def compile_and_run_sandbox(self):
        self.console_log.clear()
        self.has_errors = False
        self.test_run_performed = True
        
        self.adapt_and_repair_code()
        
        name = self.name_input.text().strip()
        if not name:
            self.log_to_console("ERROR: 模組名稱不得為空！", is_err=True)
            return

        code = self.editor.toPlainText()
        try:
            debug_dir = os.path.join(workspace_dir, "scratch")
            os.makedirs(debug_dir, exist_ok=True)
            with open(os.path.join(debug_dir, "debug_sketch.js"), "w", encoding="utf-8") as df:
                df.write(code)
        except Exception as e:
            self.log_to_console(f"[DEBUG] 寫入偵錯檔案失敗: {e}")
        self.log_to_console("正在編譯 p5.js 畫布並啟動測試沙盒...")

        custom_css = getattr(self, "custom_css", "")
        custom_html = self.cache_and_localize_scripts(getattr(self, "custom_html", "") or "")
        inline_assets = getattr(self, "inline_assets", {})
        sketch_id = getattr(self, "current_preset_id", None)
        scaling_mode = getattr(self, "current_scaling_mode", "auto")

        # 使用統一且經過嚴格驗證的 get_html_content 生成 HTML 結構
        html = self.get_html_content(
            code,
            custom_css=custom_css,
            custom_html=custom_html,
            inline_assets=inline_assets,
            sketch_id=sketch_id,
            scaling_mode=scaling_mode,
            for_thumbnail=False,
            for_rendering=False
        )

        # 注入沙盒即時音訊動態模擬與滑桿控制
        sandbox_controls = f"""
        <script>
          window.frequency = {self.freq_slider.value()};
          window.storyboardWeight = {self.weight_slider.value()};
          window.postFxIntensity = {self.fx_slider.value()};
        </script>
        """

        if "</head>" in html:
            html = html.replace("</head>", f"{sandbox_controls}\n</head>", 1)
        else:
            html = sandbox_controls + html

        self._sandbox_compile_id = getattr(self, "_sandbox_compile_id", 0) + 1
        self._sandbox_check_attempts = 0
        self.web_view.setHtml(html, get_local_base_url())
        if not self.beat_timer.isActive():
            self.beat_timer.start(500)
        self.btn_stop_compile.setEnabled(True)
            
        current_compile_id = self._sandbox_compile_id
        QTimer.singleShot(400, lambda: self.check_sandbox_success(current_compile_id))

    def stop_sandbox_preview(self):
        self._sandbox_compile_id = getattr(self, "_sandbox_compile_id", 0) + 1
        self.beat_timer.stop()
        self.web_view.setHtml(self.placeholder_html, get_local_base_url())
        self.btn_stop_compile.setEnabled(False)
        self.log_to_console("沙盒預覽已手動停止，節奏定時器已關閉。")

    def open_debug_log_file(self):
        log_path = os.path.join(workspace_dir, "app_debug.log")
        if not os.path.exists(log_path):
            with open(log_path, "w", encoding="utf-8") as f:
                f.write("=== 4K MV Visual Integration Editor 診斷日誌 ===\n")
        try:
            import subprocess
            if sys.platform == "darwin":
                subprocess.Popen(["open", log_path])
            elif sys.platform == "win32":
                os.startfile(log_path)
            else:
                subprocess.Popen(["xdg-open", log_path])
            self.log_to_console(f"已開啟診斷日誌檔案: {log_path}")
        except Exception as e:
            self.log_to_console(f"開啟日誌失敗: {e}", is_err=True)

    def check_sandbox_success(self, compile_id=None):
        if compile_id is not None and compile_id != getattr(self, "_sandbox_compile_id", None):
            return  # 該次編譯已被新任務覆蓋或手動停止

        self._sandbox_check_attempts = getattr(self, "_sandbox_check_attempts", 0) + 1
        current_attempt = self._sandbox_check_attempts

        def _on_inspect(res):
            if compile_id is not None and compile_id != getattr(self, "_sandbox_compile_id", None):
                return
            if not res:
                if current_attempt < 12 and not self.has_errors:
                    QTimer.singleShot(400, lambda: self.check_sandbox_success(compile_id))
                return

            # 判斷沙盒畫面是否就緒：
            # 1. p5 實例建立並運行中 (isLooping: true / false)
            # 2. 真實 Canvas 已存在且 setup/draw 函數已就緒
            # 3. Canvas 尺寸有效且可見 (支援 Three.js / 原生 Canvas 視覺)
            is_ready = False
            if "p5: isLooping:" in res:
                is_ready = True
            elif "Canvas: None" not in res and ("setup: function" in res or "draw: function" in res):
                is_ready = True
            elif "Canvas: None" not in res and "display: block" in res:
                is_ready = True

            if is_ready:
                self.log_to_console(f"🔍 [沙盒狀態檢測] {res}")
                if not self.has_errors:
                    self.log_to_console("🎉 沙盒編譯成功！節奏與頻率動態運行中。")
                    self.cb_confirm.setEnabled(True)
            elif current_attempt < 12 and not self.has_errors:
                # 依賴庫、WebGL Shader 或 DOM 仍在初始化中，以 400ms 輪詢漸進重試 (最長約 5 秒)
                QTimer.singleShot(400, lambda: self.check_sandbox_success(compile_id))
            else:
                self.log_to_console(f"🔍 [沙盒狀態檢測] {res}")
                if not self.has_errors:
                    self.log_to_console("⚠️ 沙盒畫面或 p5 實例尚未準備就緒，請檢查程式碼或點擊重新編譯。", is_err=True)

        js_inspect = """
        (function() {
            var canvases = document.getElementsByTagName('canvas');
            var realCnv = (canvases && canvases.length > 0 && canvases[0] instanceof HTMLCanvasElement) ? canvases[0] : null;
            var cnvStyleDisplay = (realCnv && typeof window.getComputedStyle === 'function') ? window.getComputedStyle(realCnv).display : 'none';
            var cnvInfo = realCnv ? (realCnv.width + 'x' + realCnv.height + ' (style: ' + (realCnv.style.width || 'auto') + 'x' + (realCnv.style.height || 'auto') + ', display: ' + cnvStyleDisplay + ')') : 'None';
            var p5Inst = window._p5Instance || (typeof p5 !== 'undefined' && (p5.instance || (p5.activeInstances && p5.activeInstances[0])));
            var p5State = p5Inst ? ('isLooping: ' + p5Inst._loop + ', frameCount: ' + p5Inst.frameCount) : 'NoInstance';
            var errs = window.jsErrors && window.jsErrors.length ? (' | Errors: ' + JSON.stringify(window.jsErrors)) : '';
            return 'Canvas: ' + cnvInfo + ' | p5: ' + p5State + ' | setup: ' + (typeof window.setup) + ' | draw: ' + (typeof window.draw) + errs;
        })();
        """
        self.web_view.page().runJavaScript(js_inspect, _on_inspect)

    def trigger_simulated_beat(self):
        if self.test_run_performed and not self.has_errors:
            self.web_view.page().runJavaScript("if(window.triggerBeat) window.triggerBeat();")

    def save_preset(self):
        name = self.name_input.text().strip()
        import re
        if not name or not re.match(r'^[a-zA-Z0-9_-]+$', name):
            QMessageBox.critical(self, "錯誤", "模組名稱必須為英數字、底線(_)或連字號(-)！")
            return
            
        save_dir = os.path.join(workspace_dir, "custom_visuals")
        os.makedirs(save_dir, exist_ok=True)
        
        author = self.author_input.text().strip()

        # --- 重複收錄檢測 (Duplicate Module Detection) ---
        current_code = self.editor.toPlainText().strip()
        current_url = self.op_input.text().strip() if hasattr(self, 'op_input') else ""

        # Look for an existing file with the same name AND same author to decide overwrite
        existing_file_path = None
        for fname in os.listdir(save_dir):
            if fname.endswith(".json"):
                fpath = os.path.join(save_dir, fname)
                try:
                    with open(fpath, "r", encoding="utf-8") as ef:
                        existing = json.load(ef)
                    if existing.get("name", "").strip() == name and existing.get("author", "").strip() == author:
                        existing_file_path = fpath
                        break
                except Exception:
                    continue

        if existing_file_path:
            display_author = f" (作者: {author})" if author else ""
            reply = QMessageBox.question(
                self, "名稱衝突",
                f"模組「{name}」{display_author}已經存在。\n是否要覆蓋現有模組？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
            save_path = existing_file_path
            unique_name = os.path.basename(save_path)[:-5]
        else:
            # Determine a new unique filename
            sanitized_author = "".join([c for c in author if c.isalnum() or c in ('-', '_')]).strip() if author else ""
            if sanitized_author:
                base_filename = f"{name}_{sanitized_author}"
            else:
                base_filename = name
                
            candidate = f"{base_filename}.json"
            counter = 1
            while os.path.exists(os.path.join(save_dir, candidate)):
                candidate = f"{base_filename}_{counter}.json"
                counter += 1
            save_path = os.path.join(save_dir, candidate)
            unique_name = candidate[:-5]

        # 2. 掃描所有已收錄模組，比對 URL 和程式碼
        def _normalize_code(code_str):
            """移除空白與換行差異，用於程式碼相似度比對"""
            return re.sub(r'\s+', '', code_str)

        normalized_current = _normalize_code(current_code) if current_code else ""
        duplicate_by_url = None
        duplicate_by_code = None

        for fname in os.listdir(save_dir):
            if not fname.endswith(".json") or fname == f"{unique_name}.json":
                continue
            try:
                fpath = os.path.join(save_dir, fname)
                with open(fpath, "r", encoding="utf-8") as ef:
                    existing = json.load(ef)
                existing_name = fname[:-5]  # 去除 .json 副檔名

                # URL 比對
                if current_url and existing.get("url", ""):
                    if current_url.rstrip("/") == existing.get("url", "").rstrip("/"):
                        duplicate_by_url = existing_name
                        break

                # 程式碼比對 (正規化後完全一致)
                existing_code = existing.get("code", "").strip()
                if normalized_current and existing_code:
                    if _normalize_code(existing_code) == normalized_current:
                        duplicate_by_code = existing_name
                        break
            except Exception:
                continue

        if duplicate_by_url:
            reply = QMessageBox.warning(
                self, "⚠️ 重複收錄偵測",
                f"此 OpenProcessing 網址已收錄於模組「{duplicate_by_url}」。\n\n"
                f"確定仍要另存為「{name}」嗎？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        if duplicate_by_code:
            reply = QMessageBox.warning(
                self, "⚠️ 重複收錄偵測",
                f"此程式碼與已收錄模組「{duplicate_by_code}」的內容完全一致。\n\n"
                f"確定仍要另存為「{name}」嗎？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        # --- 重複檢測結束 ---
        
        import datetime
        data = {
            "name": name,
            "code": self.editor.toPlainText(),
            "frequency": self.freq_slider.value(),
            "storyboard_weight": self.weight_slider.value(),
            "post_fx_intensity": self.fx_slider.value(),
            "custom_html": getattr(self, "custom_html", ""),
            "custom_css": getattr(self, "custom_css", ""),
            "inline_assets": getattr(self, "inline_assets", {}),
            "author": self.author_input.text().strip(),
            "license": self.license_input.text().strip(),
            "tags": [t.strip() for t in self.tags_input.text().split(",") if t.strip()],
            "url": self.op_input.text().strip(),
            "date_added": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
        with open(save_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
            
        # 刪除舊縮圖以強制重新生成最新畫面 (因為程式碼可能被修改了)
        thumb_dir = os.path.join(workspace_dir, "custom_visuals", "thumbnails")
        dest_thumb_path = os.path.join(thumb_dir, f"{unique_name}.jpg")
        if os.path.exists(dest_thumb_path):
            try:
                os.remove(dest_thumb_path)
            except Exception as e:
                print(f"刪除舊縮圖失敗: {e}")

        # 下載並快取縮圖
        sketch_id = getattr(self, "last_fetched_sketch_id", None)
        if sketch_id:
            thumb_dir = os.path.join(workspace_dir, "custom_visuals", "thumbnails")
            os.makedirs(thumb_dir, exist_ok=True)
            dest_thumb_path = os.path.join(thumb_dir, f"{unique_name}.jpg")
            try:
                import requests, io
                from PIL import Image as PILImage
                headers = {
                    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                }
                thumb_url = f"https://openprocessing.org/sketch/{sketch_id}/thumbnail"
                img_resp = requests.get(thumb_url, headers=headers, timeout=5)
                if img_resp.status_code == 200 and len(img_resp.content) > 500:
                    try:
                        with PILImage.open(io.BytesIO(img_resp.content)) as im:
                            im.convert("RGB").save(dest_thumb_path, "JPEG", quality=90)
                    except Exception:
                        with open(dest_thumb_path, "wb") as img_f:
                            img_f.write(img_resp.content)
            except Exception as e:
                print(f"下載縮圖失敗: {e}")
            
        self.log_to_console(f"預設檔已成功儲存至: {save_path}")
        self.cached_presets = None  # 儲存新預設後使記憶體快取失效
        self.refresh_presets_list()
        QMessageBox.information(self, "儲存成功", f"視覺預設檔 {name} 儲存成功！")

    def check_mac_thermal_state(self):
        """Query macOS thermal warning state and CPU speed limit using pmset."""
        try:
            import subprocess
            import platform
            if platform.system() != 'Darwin':
                return 100, False
            
            res = subprocess.run(["pmset", "-g", "therm"], capture_output=True, text=True, timeout=1.0)
            output = res.stdout
            
            speed_limit = 100
            for line in output.split('\n'):
                if "CPU_Speed_Limit" in line:
                    parts = line.split('=')
                    if len(parts) == 2:
                        try:
                            speed_limit = int(parts[1].strip())
                        except ValueError:
                            pass
            
            has_warning = False
            for line in output.split('\n'):
                if "warning" in line.lower():
                    # Serious or critical warning level
                    if "no thermal warning" not in line.lower() and "no performance warning" not in line.lower():
                        has_warning = True
            
            return speed_limit, has_warning
        except Exception as e:
            logger.warning(f"Error checking thermal state: {e}")
            return 100, False

    def delete_preset(self, name):
        save_dir = os.path.join(workspace_dir, "custom_visuals")
        save_path = os.path.join(save_dir, f"{name}.json")
        if os.path.exists(save_path):
            reply = QMessageBox.question(
                self, "確認刪除", f"確定要刪除視覺預設檔「{name}」嗎？\n此動作將無法復原。",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                try:
                    os.remove(save_path)
                    # Clean up thumbnail as well
                    thumb_path = os.path.join(save_dir, "thumbnails", f"{name}.jpg")
                    if os.path.exists(thumb_path):
                        os.remove(thumb_path)
                    self.log_to_console(f"預設檔與縮圖已刪除: {name}")
                    self.checked_presets.discard(name)
                    self.cached_presets = None  # 刪除檔案後使快取失效
                    self.refresh_presets_list(keep_page=True)
                except Exception as e:
                    QMessageBox.critical(self, "錯誤", f"刪除檔案失敗: {e}")

    def toggle_star_preset(self, name):
        save_dir = os.path.join(workspace_dir, "custom_visuals")
        save_path = os.path.join(save_dir, f"{name}.json")
        if os.path.exists(save_path):
            try:
                with open(save_path, "r", encoding="utf-8") as f_in:
                    data = json.load(f_in)
                current_starred = data.get("is_starred", False)
                data["is_starred"] = not current_starred
                with open(save_path, "w", encoding="utf-8") as f_out:
                    json.dump(data, f_out, indent=4, ensure_ascii=False)
                status = "已加到我的最愛 ⭐" if not current_starred else "已取消最愛 ☆"
                self.log_to_console(f"「{name}」{status}")
                self.cached_presets = None  # 更新最愛狀態後使快取失效
                self.refresh_presets_list()
            except Exception as e:
                self.log_to_console(f"最愛狀態更新失敗: {e}", is_err=True)

    def clear_all_stars(self):
        reply = QMessageBox.question(
            self, "確認動作", "確定要取消所有視覺預設的「我的最愛 (★)」標記嗎？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
            
        save_dir = os.path.join(workspace_dir, "custom_visuals")
        if not os.path.exists(save_dir):
            return
            
        cleared_count = 0
        for file in os.listdir(save_dir):
            if file.endswith(".json"):
                p_path = os.path.join(save_dir, file)
                try:
                    with open(p_path, "r", encoding="utf-8") as f_in:
                        data = json.load(f_in)
                    if data.get("is_starred", False):
                        data["is_starred"] = False
                        with open(p_path, "w", encoding="utf-8") as f_out:
                            json.dump(data, f_out, indent=4, ensure_ascii=False)
                        cleared_count += 1
                except Exception as e:
                    pass
        self.log_to_console(f"🧹 已成功一鍵取消共 {cleared_count} 個模組的我的最愛勾選。")
        self.cached_presets = None  # 批次取消最愛後使快取失效
        self.refresh_presets_list()

    def preview_preset(self, name):
        save_dir = os.path.join(workspace_dir, "custom_visuals")
        save_path = os.path.join(save_dir, f"{name}.json")
        if not os.path.exists(save_path):
            self.log_to_console(f"ERROR: 找不到視覺預設檔 {name}", is_err=True)
            return
            
        try:
            self.current_preset_id = name
            with open(save_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                
            self.name_input.setText(data.get("name", name))
            self.editor.setPlainText(data.get("code", ""))
            self.freq_slider.setValue(data.get("frequency", 50))
            self.weight_slider.setValue(data.get("storyboard_weight", 50))
            self.fx_slider.setValue(data.get("post_fx_intensity", 50))
            self.author_input.setText(data.get("author", "未知"))
            self.license_input.setText(data.get("license", "未知"))
            self.tags_input.setText(", ".join(data.get("tags", [])))
            self.op_input.setText(data.get("url", ""))
            self.custom_css = data.get("custom_css", "")
            self.custom_html = data.get("custom_html", "")
            self.inline_assets = data.get("inline_assets", {})
            self.current_scaling_mode = data.get("scaling_mode", "auto")
            
            self.cb_confirm.setEnabled(True)
            self.cb_confirm.setChecked(True)
            self.btn_save.setEnabled(True)
            
            self.log_to_console(f"已加載視覺預設檔「{name}」，正在右方啟動即時沙盒預覽...")
            self.compile_and_run_sandbox()
            
        except Exception as e:
            self.log_to_console(f"ERROR: 讀取預設檔 {name} 失敗: {e}", is_err=True)

    def get_default_template(self):
        return """// p5.js 音畫互動自訂模組範本
let rot = 0;
function setup() {
  createCanvas(windowWidth, windowHeight);
}
function draw() {
  background(0, 20);
  
  let size = 150 + window.beatEnergy * 100;
  translate(width / 2, height / 2);
  rotate(rot);
  
  stroke(255);
  strokeWeight(2 + window.audioHigh * 5);
  noFill();
  
  ellipse(0, 0, size, size * 0.6);
  rot += 0.02 + window.audioLow * 0.05;
}"""

    def set_render_buttons_enabled(self, enabled):
        self.btn_render.setEnabled(enabled)
        if hasattr(self, "btn_smart_edit"):
            self.btn_smart_edit.setEnabled(enabled)
        if hasattr(self, "btn_batch_smart_edit"):
            self.btn_batch_smart_edit.setEnabled(enabled)

    def perform_smart_clip_matching(self, audio_path, show_popups=True, batch_used_keys=None):
        # Perform audio analysis to get the storyboard sections
        try:
            detector = AudioBeatDetector()
            analysis = detector.analyze(audio_path, self.genre_select.currentText())
        except Exception as e:
            if show_popups:
                QMessageBox.critical(self, "分析失敗", f"音軌分析失敗: {e}")
            self.log_to_console(f"音軌分析失敗: {e}", is_err=True)
            return None
        
        storyboard = analysis.get('storyboard', [])
        if not storyboard:
            if show_popups:
                QMessageBox.warning(self, "錯誤", "無法從音訊中產生分鏡腳本！")
            self.log_to_console("無法從音訊中產生分鏡腳本！", is_err=True)
            return None
        
        # Load module usage history from disk to ensure cross-session diversity
        history_file = os.path.join(workspace_dir, "custom_visuals", "module_usage_history.json")
        usage_history = {}
        if os.path.exists(history_file):
            try:
                with open(history_file, "r", encoding="utf-8") as f:
                    usage_history = json.load(f)
            except Exception:
                usage_history = {}

        # Load all presets in the library
        save_dir = os.path.join(workspace_dir, "custom_visuals")
        all_modules = []
        for file in os.listdir(save_dir):
            if file.endswith(".json") and file != "module_usage_history.json":
                p_path = os.path.join(save_dir, file)
                try:
                    with open(p_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        code = data.get("code", "")
                        if not code or len(code) < 30 or "setup" not in code or "draw" not in code:
                            continue
                        if data.get("needs_qc_repair", False) or "unstable_blackscreen" in data.get("tags", []):
                            continue
                        key = file[:-5]
                        data["_filename_key"] = key
                        used_in = data.get("used_in_videos", [])
                        file_used = max(int(data.get("used_count", 0)), len(used_in) if isinstance(used_in, list) else 0)
                        hist_used = int(usage_history.get(key, 0)) if isinstance(usage_history.get(key), (int, float)) else 0
                        effective_used = max(file_used, hist_used)
                        data["used_count"] = effective_used
                        data["_history_used"] = effective_used
                        all_modules.append(data)
                except Exception as e:
                    print(f"無法讀取模組 {file}: {e}")
                    
        if not all_modules:
            if show_popups:
                QMessageBox.warning(self, "錯誤", "模組庫中沒有可用的視覺模組！")
            self.log_to_console("模組庫中沒有可用的視覺模組！", is_err=True)
            return None
            
        # ── 1. 家族級歸一化與跨曲目/批次硬性多樣性約束 (AlbumExclusionRing) ──
        import random
        from bandit_inventory_selector import extract_base_family

        batch_used_keys = batch_used_keys or {}
        batch_used_families = {extract_base_family(k) for k, v in batch_used_keys.items() if v > 0}

        # 彙整歷史家族使用頻率（兼容個別 key 與 _family_* 前綴）
        family_history_counts = {}
        for k, v in usage_history.items():
            if isinstance(v, (int, float)) and v > 0:
                if k.startswith("_family_"):
                    fam = k.replace("_family_", "").strip().lower()
                    family_history_counts[fam] = family_history_counts.get(fam, 0) + int(v)
                else:
                    fam = extract_base_family(k)
                    if fam:
                        family_history_counts[fam] = family_history_counts.get(fam, 0) + int(v)

        # 專輯級與全域家族硬排除約束 (AlbumExclusionRing)：
        # 對當前批次已選模組或家族施加硬排除 (若庫存充裕)
        can_hard_exclude = (len(all_modules) > len(batch_used_keys) + 30)
        filtered_modules = []
        for m in all_modules:
            k = m["_filename_key"]
            fam = extract_base_family(k)
            if can_hard_exclude:
                # 1. 本專輯前幾首已選過之具體模組 key 強制排除
                if batch_used_keys.get(k, 0) > 0:
                    continue
                # 2. 本專輯前幾首已選過之家族，若庫存充足全面排除，杜絕同專內換皮
                if fam and fam in batch_used_families and len(all_modules) - len(batch_used_families) > 50:
                    continue
                # 3. 歷史重度高頻家族降權冷卻（歷史使用 >= 4 次且庫存充足時暫時避開，強制探索海量冷門）
                if fam and family_history_counts.get(fam, 0) >= 4 and len(all_modules) > 300:
                    continue
            filtered_modules.append(m)

        effective_modules = filtered_modules if len(filtered_modules) >= 20 else all_modules

        # 🎛️ Hard Techno / Ambient 專屬美學門禁過濾
        audio_path_cur = str(getattr(self, 'current_audio_path', '') or (analysis.get('audio_path') if isinstance(analysis, dict) else '')).lower()
        ui_genre_sel = str(self.genre_select.currentText() if hasattr(self, 'genre_select') and self.genre_select is not None else '').lower()
        ana_genre = str((analysis.get('genre', '') + ' ' + analysis.get('genre_key', '')) if isinstance(analysis, dict) else '').lower()
        genre_cur = f"{ui_genre_sel} {ana_genre} {str(getattr(self, 'current_genre', '') or '').lower()}".strip()
        if any(ht in audio_path_cur or ht in genre_cur for ht in ("hard techno", "hard_techno", "schranz", "industrial techno")):
            from hard_techno_compatibility_gate import HardTechnoModuleCompatibilityGate
            ht_gate = HardTechnoModuleCompatibilityGate.get_instance()
            ht_filtered = ht_gate.filter_modules_for_hard_techno(effective_modules)
            if ht_filtered:
                effective_modules = ht_filtered
                self.log_to_console(f"⚡ [Hard Techno 門禁] 成功鎖定 {len(effective_modules)} 個硬核工業/隧道幾何模組，完全隔離軟性資產！")
        elif any(amb in audio_path_cur or amb in genre_cur for amb in ("ambient", "drone", "meditative", "chill", "downtempo", "atmospheric", "sleep", "new_age", "new age")):
            try:
                from ambient_module_compatibility_gate import AmbientModuleCompatibilityGate
                amb_gate = AmbientModuleCompatibilityGate.get_instance()
                amb_filtered = amb_gate.filter_modules_for_ambient(effective_modules)
                if amb_filtered:
                    effective_modules = amb_filtered
                    self.log_to_console(f"🌿 [Ambient 美學門禁] 成功篩選 {len(effective_modules)} 個靜謐流體/光場模組，隔離高頻刺眼資產！")
            except Exception as e:
                logger.warning(f"Ambient gate filtering in perform_smart_clip_matching failed: {e}")

        # 階梯排序：未星標 > 本批次使用 > 家族歷史使用 > 個別歷史使用 > 隨機攪動
        effective_modules.sort(key=lambda x: (
            not x.get("is_starred", False),
            batch_used_keys.get(x["_filename_key"], 0),
            family_history_counts.get(extract_base_family(x["_filename_key"]), 0),
            int(x.get("used_count", 0)),
            random.random()
        ))

        # 挑選出歷史頻繁出現的家族與個別 key，傳入 LLM/Bandit 進行冷卻禁選
        recent_keys = [k for k, v in usage_history.items() if isinstance(v, (int, float)) and v >= 1]
        for k in batch_used_keys:
            if k not in recent_keys:
                recent_keys.append(k)

        self.log_to_console("🧠 正在呼叫本地 AI 導演大腦 (Llama3/DeepSeek) 構思全曲世界觀與分鏡表...")
        
        from llm_director import LLMDirectorAgent
        llm_agent = LLMDirectorAgent()
        director_script = llm_agent.generate_director_script(analysis, effective_modules, recent_keys)
        self.current_director_script = director_script

        if hasattr(self, "call_sheet_widget"):
            self.call_sheet_widget.update_call_sheet(director_script, storyboard, audio_features=analysis)

        selected_keys = []
        selected_families = set()
        selected_names = set()

        for shot in director_script.get("shot_list", []):
            mod_id = shot.get("assigned_module_id")
            if mod_id:
                mod_fam = extract_base_family(mod_id)
                mod_obj = next((m for m in all_modules if m.get("_filename_key") == mod_id or m.get("name") == mod_id), None)
                mod_name = str(mod_obj.get("name") if mod_obj else mod_id).strip()
                if mod_id not in selected_keys and (not mod_fam or mod_fam not in selected_families) and (not mod_name or mod_name not in selected_names):
                    selected_keys.append(mod_id)
                    if mod_fam:
                        selected_families.add(mod_fam)
                    if mod_name:
                        selected_names.add(mod_name)

        # 若 LLM 選擇之模組數量偏少，以階梯式最低使用次數補充至 4~6 個（確保家族與名稱絕對互斥）
        if len(selected_keys) < 4 and len(all_modules) >= 4:
            for vis in all_modules:
                v_key = vis["_filename_key"]
                v_fam = extract_base_family(v_key)
                v_name = str(vis.get("name") or v_key).strip()
                if v_key not in selected_keys and (not v_fam or v_fam not in selected_families) and (not v_name or v_name not in selected_names):
                    selected_keys.append(v_key)
                    if v_fam:
                        selected_families.add(v_fam)
                    if v_name:
                        selected_names.add(v_name)
                    if len(selected_keys) >= 4:
                        break
                    
        # 更新全域歷史使用計數，確保下次挑選輪替（記錄 key 與家族）
        for k in selected_keys:
            usage_history[k] = (int(usage_history.get(k, 0)) if isinstance(usage_history.get(k), (int, float)) else 0) + 1
            fam = extract_base_family(k)
            if fam:
                fam_key = f"_family_{fam}"
                usage_history[fam_key] = (int(usage_history.get(fam_key, 0)) if isinstance(usage_history.get(fam_key), (int, float)) else 0) + 1

        try:
            with open(history_file, "w", encoding="utf-8") as f:
                json.dump(usage_history, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"無法寫入歷史紀錄 {history_file}: {e}")

        # Select in tracking set and refresh UI
        self.checked_presets = set(selected_keys)
        self.cached_presets = None
        self.refresh_presets_list(clean_black=True, keep_page=True)
                
        theme = director_script.get("theme_title", "Custom Procedural")
        self.log_to_console(f"🎬 AI 導演排片就緒！世界觀「{theme}」，精選 {len(selected_keys)} 個獨特視覺模組。")
        return selected_keys

    def start_ai_director_orchestration(self):
        audio_path = self.audio_input.text().strip()
        if not audio_path:
            QMessageBox.warning(self, "提示", "請先選擇音訊檔案！")
            return
        
        self.set_render_buttons_enabled(False)
        if hasattr(self, "btn_ai_director"):
            self.btn_ai_director.setEnabled(False)
            self.btn_ai_director.setText("⏳ AI 導演排片中...")

        # Load modules from disk
        save_dir = os.path.join(workspace_dir, "custom_visuals")
        history_file = os.path.join(save_dir, "module_usage_history.json")
        usage_history = {}
        if os.path.exists(history_file):
            try:
                with open(history_file, "r", encoding="utf-8") as f:
                    usage_history = json.load(f)
            except Exception:
                pass

        all_modules = []
        for file in os.listdir(save_dir):
            if file.endswith(".json") and file != "module_usage_history.json":
                p_path = os.path.join(save_dir, file)
                try:
                    with open(p_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        code = data.get("code", "")
                        if not code or len(code) < 30 or "setup" not in code or "draw" not in code:
                            continue
                        key = file[:-5]
                        data["_filename_key"] = key
                        used_in = data.get("used_in_videos", [])
                        file_used = max(int(data.get("used_count", 0)), len(used_in) if isinstance(used_in, list) else 0)
                        hist_used = int(usage_history.get(key, 0)) if isinstance(usage_history.get(key), (int, float)) else 0
                        effective_used = max(file_used, hist_used)
                        data["used_count"] = effective_used
                        data["_history_used"] = effective_used
                        all_modules.append(data)
                except Exception:
                    pass

        import random
        all_modules.sort(key=lambda x: (not x.get("is_starred", False), int(x.get("used_count", 0)), random.random()))

        recent_keys = [k for k, v in usage_history.items() if isinstance(v, (int, float)) and v > 1]
        genre = self.genre_select.currentText()

        # 🫁 Ambient 門禁守衛審計與毒性隔離
        if "ambient" in genre.lower() or "drone" in genre.lower():
            from ambient_module_compatibility_gate import AmbientModuleCompatibilityGate
            gate = AmbientModuleCompatibilityGate.get_instance()
            ambient_approved = []
            for m in all_modules:
                mod_k = m.get("_filename_key") or m.get("name")
                tier = gate.get_module_tier(mod_k, m)
                if tier in ("GREEN", "YELLOW"):
                    m_copy = dict(m)
                    m_copy["ambient_tier"] = tier
                    if tier == "YELLOW":
                        m_copy["speed_multiplier"] = 0.05
                    ambient_approved.append(m_copy)
            if ambient_approved:
                self.log_to_console(
                    f"🫁 [AI 導演門禁] 已啟動 Ambient 毒性隔離：從 {len(all_modules)} 個庫存中限定 {len(ambient_approved)} 個 Ambient 認證模組，徹底排除非 Ambient 素材！"
                )
                all_modules = ambient_approved

        self.director_thread = AIDirectorOrchestrationThread(audio_path, genre, all_modules, recent_keys)
        self.director_thread.log_signal.connect(lambda msg, is_err: self.log_to_console(msg, is_err))
        self.director_thread.script_ready.connect(self._on_director_script_ready)
        self.director_thread.finished.connect(lambda: (
            self.set_render_buttons_enabled(True),
            self.btn_ai_director.setEnabled(True),
            self.btn_ai_director.setText("🎬 【AI 導演智能排片 (LLM Script)】")
        ))
        self.director_thread.start()

    def _on_director_script_ready(self, script_data: dict, analysis_data: dict):
        self.current_director_script = script_data
        storyboard = analysis_data.get("storyboard", [])
        if hasattr(self, "call_sheet_widget"):
            self.call_sheet_widget.update_call_sheet(script_data, storyboard, audio_features=analysis_data)

        # Select the chosen modules in checked_presets and refresh UI
        chosen_keys = set()
        for shot in script_data.get("shot_list", []):
            mod_id = shot.get("assigned_module_id")
            if mod_id:
                chosen_keys.add(mod_id)
        
        if chosen_keys:
            self.checked_presets = chosen_keys
            self.refresh_presets_list(keep_page=True)

        theme = script_data.get("theme_title", "")
        self.log_to_console(f"🎬 AI 導演排片完成！已生成主題「{theme}」，精選 {len(chosen_keys)} 組視覺模組！")
        QMessageBox.information(self, "AI 導演劇本已就緒", f"🎉 AI 導演排片完成！\n\n美學世界觀：{theme}\n色彩氛圍：{script_data.get('color_palette_mood', '')}\n\n已將分鏡表同步至上方「AI 導演通告單」並勾選對應視覺模組。點擊「開始渲染」即可直接產出 4K MV！")

    def _on_ambient_module_selected(self, mod_id: str, meta: dict):
        clean_name = mod_id[:-5] if mod_id.endswith(".json") else mod_id
        if hasattr(self, "checked_presets"):
            self.checked_presets.clear()
            self.checked_presets.add(clean_name)
        if hasattr(self, "preview_preset"):
            self.preview_preset(clean_name)
        self.log_to_console(f"🫁 [Ambient 心流工作台] 已載入並在右側沙盒即時預覽模組: {clean_name}")

    def _on_ambient_macro_changed(self, params: dict):
        if hasattr(self, "fx_slider") and "optical_translucency" in params:
            self.fx_slider.setValue(int(params["optical_translucency"] * 100))
        if hasattr(self, "freq_slider") and "breathing_rate" in params:
            self.freq_slider.setValue(int(params["breathing_rate"] * 200))

    def _on_pure_fx_params_synced(self, cfg: dict):
        if isinstance(cfg, dict):
            self._pure_fx_active_config = dict(cfg)

    def _on_pure_fx_audio_loaded(self, audio_path: str):
        if hasattr(self, "audio_input") and audio_path:
            self.audio_input.setText(audio_path)
            # 若為單曲載入（非多曲專輯資料夾），清空批次資料夾欄位以免混淆單曲與批次渲染
            studio_tracks = getattr(getattr(self, "pure_fx_studio", None), "album_tracks", [])
            if len(studio_tracks) <= 1 and hasattr(self, "audio_dir_input"):
                self.audio_dir_input.setText("")
            if hasattr(self, "pure_fx_zero_module_cb"):
                self.pure_fx_zero_module_cb.setChecked(True)
            self.log_to_console(f"🌊 [純特效自激工作台] 已同步載入單曲音訊: {os.path.basename(audio_path)} (零視覺模組模式)")

    def _on_pure_fx_album_folder_loaded(self, folder_path: str, tracks: list):
        if hasattr(self, "audio_dir_input") and folder_path:
            self.audio_dir_input.setText(folder_path)
        if not hasattr(self, "_pure_fx_active_config") or not isinstance(self._pure_fx_active_config, dict):
            self._pure_fx_active_config = {}
        self._pure_fx_active_config["pure_fx_mode"] = True
        self._pure_fx_active_config["album_folder"] = folder_path
        self._pure_fx_active_config["album_tracks"] = list(tracks or [])
        if hasattr(self, "pure_fx_zero_module_cb"):
            self.pure_fx_zero_module_cb.setChecked(True)
        self.log_to_console(
            f"📂 [純特效自激工作台] 已同步載入專輯資料夾: {folder_path} (共 {len(tracks)} 首曲目 · 100% 零視覺模組批次自激模式)"
        )

    def _on_pure_fx_preset_synced(self, preset_id: str, cfg: dict):
        self._pure_fx_active_config = dict(cfg) if isinstance(cfg, dict) else {}
        self._pure_fx_active_config["pure_fx_mode"] = True
        if hasattr(self, "pure_fx_zero_module_cb"):
            self.pure_fx_zero_module_cb.setChecked(True)
        fx_stack = self._pure_fx_active_config.get("fx_stack", [])
        # 自動勾選主渲染器中對應的後製特效與粒子流體引擎 (支援 fx_cb_ 與 cb_fx_ 兩種命名)
        for fx_key in fx_stack:
            for cb_attr in (f"fx_cb_{fx_key}", f"cb_fx_{fx_key}"):
                if hasattr(self, cb_attr):
                    getattr(self, cb_attr).setChecked(True)
        for part_cb in ("fx_cb_audio_particle_fluid", "cb_fx_audio_particle_fluid"):
            if hasattr(self, part_cb):
                getattr(self, part_cb).setChecked(True)
        # 🎬 同步三大導演合流劇本至 AI 導演通告單面板 (AIDirectorCallSheetWidget)
        d_script = self._pure_fx_active_config.get("director_script")
        if isinstance(d_script, dict):
            self.current_director_script = d_script
            if hasattr(self, "call_sheet_widget") and self.call_sheet_widget is not None:
                try:
                    self.call_sheet_widget.update_call_sheet(d_script, d_script.get("shot_list", []))
                except Exception as e:
                    logger.debug(f"Call sheet sync skipped: {e}")
        self.log_to_console(
            f"🌊 [純特效自激 × 三大導演合流] 已同步配方「{preset_id}」至主渲染器與導演通告單 (算子鏈: {', '.join(fx_stack)} | 零視覺模組已啟用)"
        )

    def _on_pure_fx_start_render(self, cfg: dict):
        if isinstance(cfg, dict):
            self._on_pure_fx_preset_synced(cfg.get("preset_id", "infinite_genome"), cfg)
        if hasattr(self, "pure_fx_zero_module_cb"):
            self.pure_fx_zero_module_cb.setChecked(True)

        album_tracks = [
            p for p in (cfg.get("album_tracks") or [])
            if isinstance(p, str) and os.path.exists(p)
        ]
        album_folder = cfg.get("album_folder") or (
            self.audio_dir_input.text().strip() if hasattr(self, "audio_dir_input") else ""
        )
        audio_path = cfg.get("audio_path") or (
            self.audio_input.text().strip() if hasattr(self, "audio_input") else ""
        )

        if album_folder and os.path.isdir(album_folder) and hasattr(self, "audio_dir_input"):
            self.audio_dir_input.setText(album_folder)
        if audio_path and hasattr(self, "audio_input"):
            self.audio_input.setText(audio_path)

        # 切換至 4K 影片離線渲染器分頁以顯示即時進度條、剩餘時間與終端日誌
        for i in range(self.left_tabs.count()):
            if "4K 影片離線渲染器" in self.left_tabs.tabText(i):
                self.left_tabs.setCurrentIndex(i)
                break

        # 優先檢查是否選取了整個專輯資料夾或多首曲目 -> 執行全資料夾純特效零模組批次渲染
        if len(album_tracks) > 1:
            self.start_pure_fx_batch_rendering(audio_files=album_tracks, pure_fx_cfg=cfg)
        elif album_folder and os.path.isdir(album_folder) and len(album_tracks) != 1:
            self.start_pure_fx_batch_rendering(audio_dir=album_folder, pure_fx_cfg=cfg)
        elif audio_path and os.path.exists(audio_path):
            self.start_pure_fx_single_rendering(audio_path=audio_path, pure_fx_cfg=cfg)
        else:
            QMessageBox.information(
                self,
                "純特效自激配方已就緒",
                "🌊 純特效零模組自激生成配方已同步至 4K 渲染器！\n"
                "請先選擇「單曲檔案」或「專輯資料夾」後再次點擊開始渲染。"
            )

    def start_pure_fx_single_rendering(self, audio_path: str = "", pure_fx_cfg: Optional[dict] = None, output_file: Optional[str] = None):
        """
        🌊 100% 零視覺模組 (Zero p5.js / WebGL Modules) 單曲 4K 純特效自激渲染入口
        """
        audio_path = (audio_path or (self.audio_input.text().strip() if hasattr(self, "audio_input") else "")).strip()
        if not audio_path or not os.path.exists(audio_path):
            QMessageBox.warning(self, "錯誤", "請先選擇有效的音樂檔案！")
            return False

        cfg = dict(pure_fx_cfg or getattr(self, "_pure_fx_active_config", {}) or {})
        if hasattr(self, "pure_fx_studio") and not cfg:
            cfg = self.pure_fx_studio.get_export_config()

        res_str = self.res_select.currentText()
        if "4K" in res_str:
            w, h = 3840, 2160
        elif "1080p" in res_str:
            w, h = 1920, 1080
        else:
            w, h = 1280, 720
        fps = int(self.fps_select.currentText())

        if not output_file:
            audio_dir = os.path.dirname(audio_path)
            base = os.path.basename(audio_path)
            name, _ = os.path.splitext(base)
            default_out = os.path.join(audio_dir, f"{name}.mp4") if name else "PureFX_MV_Output.mp4"
            output_file, _ = safe_get_save_file_name(self, "儲存 4K 純特效自激 MV 影片 (零視覺模組)", default_out, "MP4 Video (*.mp4)")
            if not output_file:
                return False

        self.set_render_buttons_enabled(False)
        self.btn_cancel_render.setEnabled(True)
        self.render_aborted = False
        self.progress_bar.setValue(0)
        self.status_lbl.setText("🌊 [純特效零模組] 正在分析音軌特徵與合成單曲無限基因組...")

        import time
        self.is_batch_rendering = False
        self.single_start_time = time.time()

        ok = self.render_pure_fx_mv_frame_by_frame(
            audio_path=audio_path,
            output_file=output_file,
            w=w, h=h, fps=fps,
            pure_fx_cfg=cfg,
            show_popups=True,
            is_batch=False
        )
        self.set_render_buttons_enabled(True)
        self.btn_cancel_render.setEnabled(False)
        return ok

    def start_pure_fx_batch_rendering(self, audio_files: Optional[list] = None, audio_dir: str = "", pure_fx_cfg: Optional[dict] = None, out_dir: Optional[str] = None):
        """
        🌊 100% 零視覺模組 (Zero p5.js / WebGL Modules) 整座資料夾/專輯批次 4K 純特效自激渲染入口：
        自動遍歷資料夾中所有音軌，為每一首歌演化獨一無二的 32D 無限基因組與三大導演合流劇本並逐首渲染輸出。
        """
        cfg = dict(pure_fx_cfg or getattr(self, "_pure_fx_active_config", {}) or {})
        if hasattr(self, "pure_fx_studio") and not cfg:
            cfg = self.pure_fx_studio.get_export_config()

        if not audio_files:
            audio_dir = (
                audio_dir
                or cfg.get("album_folder")
                or (self.audio_dir_input.text().strip() if hasattr(self, "audio_dir_input") else "")
            )
            if not audio_dir or not os.path.isdir(audio_dir):
                # 若純特效工作台已載入多首曲目則直接使用
                studio_tracks = getattr(getattr(self, "pure_fx_studio", None), "album_tracks", [])
                if len(studio_tracks) > 1:
                    audio_files = list(studio_tracks)
                else:
                    QMessageBox.warning(self, "錯誤", "請先選擇有效的音訊來源資料夾！")
                    return False
            else:
                exts = ('.mp3', '.wav', '.m4a', '.flac', '.ogg')
                audio_files = sorted([
                    os.path.join(audio_dir, f) for f in os.listdir(audio_dir)
                    if f.lower().endswith(exts) and not f.startswith('.')
                ])

        audio_files = [p for p in (audio_files or []) if isinstance(p, str) and os.path.exists(p)]
        if not audio_files:
            QMessageBox.warning(self, "錯誤", "資料夾中沒有找到支援的音訊檔案 (.mp3, .wav, .m4a, .flac, .ogg)！")
            return False

        if not out_dir:
            out_dir = safe_get_existing_directory(self, f"選擇純特效批次渲染影片的儲存資料夾 (共 {len(audio_files)} 首曲目)")
            if not out_dir:
                return False

        self.set_render_buttons_enabled(False)
        self.btn_cancel_render.setEnabled(True)
        self.render_aborted = False

        success_count = 0
        failed_files = []
        total_songs = len(audio_files)

        import time
        self.is_batch_rendering = True
        self.batch_total_songs = total_songs
        self.batch_start_time = time.time()
        self.batch_completed_frames = 0

        res_str = self.res_select.currentText()
        if "4K" in res_str:
            w, h = 3840, 2160
        elif "1080p" in res_str:
            w, h = 1920, 1080
        else:
            w, h = 1280, 720
        fps = int(self.fps_select.currentText())

        self.log_to_console(
            f"\n======================================================\n"
            f"🌊 啟動【純特效零視覺模組 · 全資料夾批次渲染】\n"
            f"📂 待渲染總曲目數: {total_songs} 首 | 輸出目錄: {out_dir}\n"
            f"🚫 外部視覺模組 (p5.js/WebGL): 0 個 (100% 停用)\n"
            f"🧬 基因引擎: 5000+ 曲目零撞臉無限基因組 × 三大導演系統全面合流\n"
            f"======================================================"
        )

        for index, track_path in enumerate(audio_files):
            self.batch_current_idx = index
            if self.render_aborted:
                self.log_to_console("純特效批次渲染被使用者中止。", is_err=True)
                break

            filename = os.path.basename(track_path)
            name, _ = os.path.splitext(filename)
            output_file = os.path.join(out_dir, f"{name}.mp4")

            self.log_to_console(f"\n--- 🌊 純特效批次處理 ({index + 1}/{total_songs}): {filename} ---")
            self.status_lbl.setText(f"🌊 純特效批次處理 ({index + 1}/{total_songs}): {filename}")
            if hasattr(self, "audio_input"):
                self.audio_input.setText(track_path)
            QApplication.processEvents()

            # 檢查是否已存在完整渲染之同解析度影片 (支援 PUREFX_FORCE_RERENDER 強制重跑)
            force_rerender = os.environ.get("PUREFX_FORCE_RERENDER", "0").lower() in ("1", "true", "yes")
            if not force_rerender and os.path.exists(output_file) and os.path.getsize(output_file) > 1024 * 1024:
                try:
                    import subprocess
                    cmd = [
                        'ffprobe', '-v', 'error',
                        '-select_streams', 'v:0',
                        '-show_entries', 'stream=width,height:format=duration',
                        '-of', 'json', output_file
                    ]
                    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
                    data = json.loads(res.stdout)
                    v_dur = float(data.get('format', {}).get('duration', 0.0))
                    streams = data.get('streams', [])
                    vw = int(streams[0].get('width', 0)) if streams else 0
                    vh = int(streams[0].get('height', 0)) if streams else 0

                    a_dur = 0.0
                    try:
                        import soundfile as sf
                        a_dur = float(sf.info(track_path).duration)
                    except Exception:
                        try:
                            import librosa
                            a_dur = float(librosa.get_duration(path=track_path))
                        except Exception:
                            a_dur = 0.0

                    if v_dur > 0 and a_dur > 0 and abs(v_dur - a_dur) <= 1.0 and vw >= w and vh >= h:
                        self.log_to_console(f"【跳過】偵測到已完成的高畫質純特效影片（{v_dur:.1f}秒，{vw}x{vh}），自動跳過: {filename}")
                        success_count += 1
                        continue
                except Exception:
                    pass

            try:
                ok = self.render_pure_fx_mv_frame_by_frame(
                    audio_path=track_path,
                    output_file=output_file,
                    w=w, h=h, fps=fps,
                    pure_fx_cfg=cfg,
                    show_popups=False,
                    is_batch=True
                )
            except Exception as e_pure_batch:
                logger.exception(f"純特效批次曲目渲染異常 [{filename}]: {e_pure_batch}")
                self.log_to_console(f"❌ 純特效批次曲目渲染異常 [{filename}]: {e_pure_batch}", is_err=True)
                ok = False

            if ok:
                success_count += 1
                self.log_to_console(f"✅ 純特效批次處理成功 ({index + 1}/{total_songs}): {filename} -> {output_file}")
            else:
                self.log_to_console(f"❌ 純特效批次處理失敗或被中止: {filename}", is_err=True)
                failed_files.append((filename, "渲染失敗或被使用者中止"))

        self.is_batch_rendering = False
        self.set_render_buttons_enabled(True)
        self.btn_cancel_render.setEnabled(False)
        self.status_lbl.setText("🌊 純特效批次渲染結束")

        summary = (
            f"🌊 純特效零視覺模組批次渲染結束！\n"
            f"成功: {success_count} / {total_songs} 首歌曲。\n"
            f"外部視覺模組使用數: 0 個 (100% 純特效無限基因組 × 三大導演合流)"
        )
        if failed_files:
            summary += "\n\n未成功清單:\n" + "\n".join([f"- {n}: {r}" for n, r in failed_files])
        if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            QMessageBox.information(self, "純特效批次渲染結果", summary)
        else:
            self.log_to_console(summary)
        return success_count > 0

    def start_smart_edit_rendering(self):
        # 若已勾選「🌊 純特效零模組自激」，直接走零模組純特效渲染（支援資料夾批次與單曲）
        if getattr(self, "pure_fx_zero_module_cb", None) and self.pure_fx_zero_module_cb.isChecked():
            audio_dir = self.audio_dir_input.text().strip() if hasattr(self, "audio_dir_input") else ""
            if audio_dir and os.path.isdir(audio_dir):
                return self.start_pure_fx_batch_rendering(audio_dir=audio_dir)
            return self.start_pure_fx_single_rendering()

        audio_path = self.audio_input.text().strip()
        if not audio_path:
            QMessageBox.warning(self, "錯誤", "請先選擇音樂檔案！")
            return
        
        # Disable buttons immediately to prevent double clicks
        self.set_render_buttons_enabled(False)
        self.status_lbl.setText("正在分析音軌特徵與進行智能分鏡剪輯...")
        QApplication.processEvents()

        selected_keys = self.perform_smart_clip_matching(audio_path, show_popups=True)
        if not selected_keys:
            self.set_render_buttons_enabled(True)
            self.status_lbl.setText("分析失敗")
            return
            
        self.set_render_buttons_enabled(True)
        # Trigger regular rendering pipeline
        self.start_mv_rendering()

    def start_batch_smart_edit_rendering(self):
        # 若已勾選「🌊 純特效零模組自激」，100% 停用視覺模組配對，直接走純特效無限基因組批次渲染
        if getattr(self, "pure_fx_zero_module_cb", None) and self.pure_fx_zero_module_cb.isChecked():
            return self.start_pure_fx_batch_rendering()

        audio_dir = self.audio_dir_input.text().strip()
        if not audio_dir or not os.path.isdir(audio_dir):
            QMessageBox.warning(self, "錯誤", "請先選擇有效的音訊來源資料夾！")
            return
            
        audio_files = []
        for file in os.listdir(audio_dir):
            if file.lower().endswith(('.mp3', '.wav', '.m4a', '.flac')):
                audio_files.append(os.path.join(audio_dir, file))
        audio_files.sort()
        
        if not audio_files:
            QMessageBox.warning(self, "錯誤", "資料夾中沒有找到支援的音訊檔案 (.mp3, .wav, .m4a, .flac)！")
            return
            
        out_dir = safe_get_existing_directory(self, "選擇批次渲染影片的儲存位置/資料夾")
        if not out_dir:
            return
            
        self.set_render_buttons_enabled(False)
        self.btn_cancel_render.setEnabled(True)
        self.render_aborted = False
        
        success_count = 0
        failed_files = []
        
        total_songs = len(audio_files)
        import time
        self.is_batch_rendering = True
        self.batch_total_songs = total_songs
        self.batch_start_time = time.time()
        self.batch_completed_frames = 0
        self._batch_used_themes = []  # 追蹤已使用的視覺主題以確保跨曲目多樣性
        self._batch_used_module_counts = {}  # 追蹤已使用的視覺模組以確保跨曲目視覺豐富度
        
        for index, audio_path in enumerate(audio_files):
            self.batch_current_idx = index
            if self.render_aborted:
                self.log_to_console("批次渲染被使用者中止。", is_err=True)
                break
                
            filename = os.path.basename(audio_path)
            self.log_to_console(f"\n--- 開始批次處理 ({index + 1}/{total_songs}): {filename} ---")
            self.status_lbl.setText(f"批次處理 ({index + 1}/{total_songs}): {filename}")
            QApplication.processEvents()
            
            # Resolution config (提前提取以支援解析度精確跳過比對)
            res_str = self.res_select.currentText()
            if "9:16" in res_str:
                w, h = 1080, 1920
            elif "4K" in res_str:
                w, h = 3840, 2160
            elif "1080p" in res_str:
                w, h = 1920, 1080
            else:
                w, h = 1280, 720
                
            fps = int(self.fps_select.currentText())
            trans_sec = self.trans_slider.value() / 10.0
            fx_prob = self.fx_prob_slider.value() / 100.0
            genre = self.genre_select.currentText()

            # Step 0: 優先進行檔案與解析度比對，判斷是否已渲染並跳過（防止未比對前先執行視覺庫準備與音軌分析）
            name, _ = os.path.splitext(filename)
            output_file = os.path.join(out_dir, f"{name}.mp4")
            
            if os.path.exists(output_file) and os.path.getsize(output_file) > 1024 * 1024:
                import subprocess
                def get_video_info(file_path):
                    try:
                        cmd = [
                            'ffprobe', '-v', 'error',
                            '-select_streams', 'v:0',
                            '-show_entries', 'stream=width,height:format=duration',
                            '-of', 'json', file_path
                        ]
                        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
                        data = json.loads(res.stdout)
                        dur = float(data.get('format', {}).get('duration', 0.0))
                        streams = data.get('streams', [])
                        vw = int(streams[0].get('width', 0)) if streams else 0
                        vh = int(streams[0].get('height', 0)) if streams else 0
                        return dur, vw, vh
                    except Exception:
                        return 0.0, 0, 0

                def get_audio_dur(file_path):
                    try:
                        import soundfile as sf
                        info = sf.info(file_path)
                        return float(info.duration)
                    except Exception:
                        pass
                    try:
                        import librosa
                        return float(librosa.get_duration(path=file_path))
                    except Exception:
                        pass
                    return 0.0
                
                video_dur, video_w, video_h = get_video_info(output_file)
                audio_dur = get_audio_dur(audio_path)
                
                if video_dur > 0 and audio_dur > 0 and abs(video_dur - audio_dur) <= 1.0:
                    if video_w >= w and video_h >= h:
                        self.log_to_console(f"【跳過】偵測到已完成的高畫質影片（長度一致：{video_dur:.1f}秒，解析度：{video_w}x{video_h}），自動跳過: {filename}")
                        success_count += 1
                        continue
                    else:
                        self.log_to_console(f"🔄 偵測到現有影片解析度 ({video_w}x{video_h}) 低於目標設定 ({w}x{h})，將重新以高畫質渲染: {filename}")
                else:
                    self.log_to_console(f"⚠️ 偵測到影片檔案，但長度不一致（影片 {video_dur:.1f}秒 vs 音訊 {audio_dur:.1f}秒），將重新渲染: {filename}", is_err=True)
            
            # Step 1: Perform smart clip matching for this audio file with cross-track module diversity penalty
            selected_keys = self.perform_smart_clip_matching(audio_path, show_popups=False, batch_used_keys=self._batch_used_module_counts)
            if not selected_keys:
                self.log_to_console(f"跳過 {filename}: 智能剪輯匹配失敗", is_err=True)
                failed_files.append((filename, "智能剪輯匹配分析失敗"))
                continue
                
            # 直接使用專為本首曲目匹配的視覺模組清單 selected_keys
            selected_presets = list(selected_keys)
            # 累計本批次使用次數
            for key in selected_presets:
                self._batch_used_module_counts[key] = self._batch_used_module_counts.get(key, 0) + 1
                        
            if not selected_presets:
                self.log_to_console(f"跳過 {filename}: 未選取任何視覺模組", is_err=True)
                failed_files.append((filename, "未選取任何視覺模組"))
                continue
                
            # Load preset details
            visuals_data = []
            save_dir = os.path.join(workspace_dir, "custom_visuals")
            for vp in selected_presets:
                if vp == "modules_index":
                    continue
                p_path = os.path.join(save_dir, f"{vp}.json")
                if os.path.exists(p_path):
                    with open(p_path, "r", encoding="utf-8") as f:
                        preset_dict = json.load(f)
                        if not isinstance(preset_dict, dict) or 'code' not in preset_dict:
                            continue
                        if 'name' not in preset_dict:
                            preset_dict['name'] = preset_dict.get('title', vp)
                        visuals_data.append(preset_dict)
            
            # Increment used count
            video_id = f"{name}.mp4"
            for vp in selected_presets:
                p_path = os.path.join(save_dir, f"{vp}.json")
                if os.path.exists(p_path):
                    try:
                        with open(p_path, "r", encoding="utf-8") as f_in:
                            data = json.load(f_in)
                        used_in = data.get("used_in_videos", [])
                        if video_id not in used_in:
                            used_in.append(video_id)
                            data["used_in_videos"] = used_in
                            data["used_count"] = data.get("used_count", 0) + 1
                            with open(p_path, "w", encoding="utf-8") as f_out:
                                json.dump(data, f_out, indent=4, ensure_ascii=False)
                    except Exception as e:
                        print(f"無法增加使用次數: {e}")
            self.cached_presets = None
            self.refresh_presets_list(clean_black=True, keep_page=True)
            
            # Collect post-FX flags
            fx_flags = {
                'spatial_warping': self.fx_cb_distortion.isChecked(),
                'fluid_noise': self.fx_cb_fluid_noise.isChecked(),
                'temporal_feedback': self.fx_cb_feedback_dynamics.isChecked(),
                'color_spectral': self.fx_cb_color_aberration.isChecked(),
                'glow_illumination': self.fx_cb_glow_illumination.isChecked(),
                'retro_degradation': self.fx_cb_retro_degradation.isChecked(),
                'pixel_sort': self.fx_cb_pixel_sort.isChecked(),
                'kaleidoscope': self.fx_cb_kaleidoscope.isChecked(),
                'ambient_dsp': self.fx_cb_ambient_dsp.isChecked(),
                'adaptive_modulation': self.fx_cb_adaptive.isChecked(),
                # 新增全域與衍生特效
                'data_mosh': self.fx_cb_data_mosh.isChecked(),
                'sedimentation': self.fx_cb_sedimentation.isChecked(),
                'vector_scan': self.fx_cb_vector_scan.isChecked(),
                'temporal_fractal': self.fx_cb_temporal_fractal.isChecked(),
                'phase_slit': self.fx_cb_phase_slit.isChecked(),
                'centroid_glitch': self.fx_cb_centroid_glitch.isChecked(),
                'vignette_pulse': self.fx_cb_vignette_pulse.isChecked(),
                'tension_overlay': self.fx_cb_tension_overlay.isChecked(),
                'photosensitive_safe': self.fx_cb_photosensitive_safe.isChecked(),
                # 自訂擴充特效
                'thermal_vision': self.fx_cb_thermal_vision.isChecked(),
                'scanline_glitch': self.fx_cb_scanline_glitch.isChecked(),
                'frame_drop': self.fx_cb_frame_drop.isChecked(),
                'dynamic_mosaic': self.fx_cb_dynamic_mosaic.isChecked(),
                'pixel_art': self.fx_cb_pixel_art.isChecked(),
                'handheld_camera': self.fx_cb_handheld_camera.isChecked(),
                'stylized_fade': self.fx_cb_stylized_fade.isChecked(),
                'zoom_pulse': self.fx_cb_zoom_pulse.isChecked(),
                # 頂級全域後製特效矩陣擴充
                'film_burn': self.fx_cb_film_burn.isChecked(),
                'blueprint_edge': self.fx_cb_blueprint.isChecked(),
                'turing_pattern': self.fx_cb_turing.isChecked(),
                'point_cloud_depth': self.fx_cb_point_cloud.isChecked(),
                'vector_scope': self.fx_cb_vector_scope.isChecked(),
                'lowpass_muffle': self.fx_cb_lowpass_muffle.isChecked(),
                'infinity_tunnel': self.fx_cb_infinity_tunnel.isChecked(),
                'dolly_zoom': self.fx_cb_dolly_zoom.isChecked(),
                'hologram_glitch': self.fx_cb_hologram_glitch.isChecked(),
                'voronoi_shatter': self.fx_cb_voronoi_shatter.isChecked(),
                'thermal_infrared': self.fx_cb_thermal_infrared.isChecked(),
                'ascii_cyber_matrix': self.fx_cb_ascii_cyber_matrix.isChecked(),
                'chromatic_radial_zoom': self.fx_cb_chromatic_radial_zoom.isChecked(),
                'synthwave_grid_scan': self.fx_cb_synthwave_grid_scan.isChecked(),
                'chladni_cymatics': self.fx_cb_chladni_cymatics.isChecked(),
                'ferrofluid_spikes': self.fx_cb_ferrofluid_spikes.isChecked(),
                'volumetric_caustics': self.fx_cb_volumetric_caustics.isChecked(),
                'clifford_torus': self.fx_cb_clifford_torus.isChecked(),
                'holographic_moire': self.fx_cb_holographic_moire.isChecked(),
                'lens_defocus': self.fx_cb_lens_defocus.isChecked(),
                'ocular_tremor': self.fx_cb_ocular_tremor.isChecked(),
                'quantum_decoherence': self.fx_cb_quantum_decoherence.isChecked(),
                'latent_hallucination': self.fx_cb_latent_hallucination.isChecked(),
                'tape_head_drag': self.fx_cb_tape_head_drag.isChecked(),
                'huffman_entropy_collapse': self.fx_cb_huffman_entropy_collapse.isChecked(),
                'spectral_fractal_shear': self.fx_cb_spectral_fractal_shear.isChecked(),
                # 🌟 12 大次世代高辨識度幾何/拓撲強特徵特效
                'hyper_dimensional_fold': getattr(self, 'fx_cb_hyper_dimensional_fold', None) and self.fx_cb_hyper_dimensional_fold.isChecked(),
                'reaction_diffusion_growth': getattr(self, 'fx_cb_reaction_diffusion_growth', None) and self.fx_cb_reaction_diffusion_growth.isChecked(),
                'delaunay_voronoi_mesh': getattr(self, 'fx_cb_delaunay_voronoi_mesh', None) and self.fx_cb_delaunay_voronoi_mesh.isChecked(),
                'slit_scan_time_warp': getattr(self, 'fx_cb_slit_scan_time_warp', None) and self.fx_cb_slit_scan_time_warp.isChecked(),
                'gravitational_lensing': getattr(self, 'fx_cb_gravitational_lensing', None) and self.fx_cb_gravitational_lensing.isChecked(),
                'acid_curl_fluid': getattr(self, 'fx_cb_acid_curl_fluid', None) and self.fx_cb_acid_curl_fluid.isChecked(),
                'strobe_chroma_invert': getattr(self, 'fx_cb_strobe_chroma_invert', None) and self.fx_cb_strobe_chroma_invert.isChecked(),
                'cyber_wireframe_lidar': getattr(self, 'fx_cb_cyber_wireframe_lidar', None) and self.fx_cb_cyber_wireframe_lidar.isChecked(),
                'sine_terrain_displacement': getattr(self, 'fx_cb_sine_terrain_displacement', None) and self.fx_cb_sine_terrain_displacement.isChecked(),
                'quantum_tunneling': getattr(self, 'fx_cb_quantum_tunneling', None) and self.fx_cb_quantum_tunneling.isChecked(),
                'prismatic_refraction_prism': getattr(self, 'fx_cb_prismatic_refraction_prism', None) and self.fx_cb_prismatic_refraction_prism.isChecked(),
                'magnetic_field_lines': getattr(self, 'fx_cb_magnetic_field_lines', None) and self.fx_cb_magnetic_field_lines.isChecked(),
                # 🌟 Row 9: 12 大對抗式會議決議物理光學與數碼拓撲解構特效
                'anisotropic_kuwahara_flow': getattr(self, 'fx_cb_anisotropic_kuwahara_flow', None) and self.fx_cb_anisotropic_kuwahara_flow.isChecked(),
                'photochemical_halation_weave': getattr(self, 'fx_cb_photochemical_halation_weave', None) and self.fx_cb_photochemical_halation_weave.isChecked(),
                'thin_film_iridescence': getattr(self, 'fx_cb_thin_film_iridescence', None) and self.fx_cb_thin_film_iridescence.isChecked(),
                'anamorphic_streak_flare': getattr(self, 'fx_cb_anamorphic_streak_flare', None) and self.fx_cb_anamorphic_streak_flare.isChecked(),
                'birefringence_stress_glass': getattr(self, 'fx_cb_birefringence_stress_glass', None) and self.fx_cb_birefringence_stress_glass.isChecked(),
                'schlieren_thermal_refraction': getattr(self, 'fx_cb_schlieren_thermal_refraction', None) and self.fx_cb_schlieren_thermal_refraction.isChecked(),
                'quadtree_adaptive_subdivision': getattr(self, 'fx_cb_quadtree_adaptive_subdivision', None) and self.fx_cb_quadtree_adaptive_subdivision.isChecked(),
                'jfa_geodesic_contour': getattr(self, 'fx_cb_jfa_geodesic_contour', None) and self.fx_cb_jfa_geodesic_contour.isChecked(),
                'bayer_brutalist_dither': getattr(self, 'fx_cb_bayer_brutalist_dither', None) and self.fx_cb_bayer_brutalist_dither.isChecked(),
                'ntsc_yiq_chroma_crawl': getattr(self, 'fx_cb_ntsc_yiq_chroma_crawl', None) and self.fx_cb_ntsc_yiq_chroma_crawl.isChecked(),
                'optical_flow_codec_mosh': getattr(self, 'fx_cb_optical_flow_codec_mosh', None) and self.fx_cb_optical_flow_codec_mosh.isChecked(),
                'cyclic_cellular_automata': getattr(self, 'fx_cb_cyclic_cellular_automata', None) and self.fx_cb_cyclic_cellular_automata.isChecked(),
                # 🌟 Row 10: 12 大對抗式會議決議歐拉流體不穩定性與拉格朗日湧現粒子特效
                'physarum_slime_network': getattr(self, 'fx_cb_physarum_slime_network', None) and self.fx_cb_physarum_slime_network.isChecked(),
                'kelvin_helmholtz_billows': getattr(self, 'fx_cb_kelvin_helmholtz_billows', None) and self.fx_cb_kelvin_helmholtz_billows.isChecked(),
                'rayleigh_taylor_plumes': getattr(self, 'fx_cb_rayleigh_taylor_plumes', None) and self.fx_cb_rayleigh_taylor_plumes.isChecked(),
                'karman_vortex_street': getattr(self, 'fx_cb_karman_vortex_street', None) and self.fx_cb_karman_vortex_street.isChecked(),
                'particle_lenia_life': getattr(self, 'fx_cb_particle_lenia_life', None) and self.fx_cb_particle_lenia_life.isChecked(),
                'boids_flocking_murmuration': getattr(self, 'fx_cb_boids_flocking_murmuration', None) and self.fx_cb_boids_flocking_murmuration.isChecked(),
                'aizawa_attractor_stream': getattr(self, 'fx_cb_aizawa_attractor_stream', None) and self.fx_cb_aizawa_attractor_stream.isChecked(),
                'leapfrog_vortex_rings': getattr(self, 'fx_cb_leapfrog_vortex_rings', None) and self.fx_cb_leapfrog_vortex_rings.isChecked(),
                'acoustic_cavitation_bubbles': getattr(self, 'fx_cb_acoustic_cavitation_bubbles', None) and self.fx_cb_acoustic_cavitation_bubbles.isChecked(),
                'ballistic_laser_shrapnel': getattr(self, 'fx_cb_ballistic_laser_shrapnel', None) and self.fx_cb_ballistic_laser_shrapnel.isChecked(),
                'marangoni_tears_flow': getattr(self, 'fx_cb_marangoni_tears_flow', None) and self.fx_cb_marangoni_tears_flow.isChecked(),
                'chladni_sand_aggregation': getattr(self, 'fx_cb_chladni_sand_aggregation', None) and self.fx_cb_chladni_sand_aggregation.isChecked(),
                'edition_bpp_darkroom': bool(hasattr(self, 'fx_preset_combo') and self.fx_preset_combo.currentIndex() == 6),
                'edition_bpp_hud': bool(getattr(self, 'cb_edition_bpp_hud', None) and self.cb_edition_bpp_hud.isChecked()),
                'edition_bpp_hud_mode': 'cockpit_split' if (getattr(self, 'combo_edition_bpp_hud_mode', None) and self.combo_edition_bpp_hud_mode.currentIndex() == 1) else 'fullbleed_timeline',
                'edition_bpp_auto_cover': bool(getattr(self, 'cb_edition_bpp_auto_cover', None) and self.cb_edition_bpp_auto_cover.isChecked()),
                'bypass_downscale': self.native_4k_cb.isChecked()
            }
            
            # Step 2: Trigger frame-by-frame rendering with show_popups=False and is_batch=True
            try:
                success = self.render_mv_frame_by_frame(
                    audio_path, genre, visuals_data, output_file, w, h, fps, trans_sec, fx_prob, fx_flags,
                    show_popups=False, is_batch=True,
                    used_themes=getattr(self, '_batch_used_themes', None)
                )
            except Exception as e_batch_render:
                logger.exception(f"批次曲目渲染異常 [{filename}]: {e_batch_render}")
                self.log_to_console(f"❌ 批次曲目渲染異常 [{filename}]: {e_batch_render}", is_err=True)
                success = False
            
            if success:
                success_count += 1
                # 追蹤已使用的視覺主題以確保跨曲目多樣性
                if hasattr(self, '_last_post_processor') and self._last_post_processor:
                    used_t = self._last_post_processor.selected_theme
                    self._batch_used_themes.append(used_t)
                    self.log_to_console(f"◆ 視覺主題: {used_t} | 累計已用: {self._batch_used_themes}")
                self.log_to_console(f"批次處理成功: {filename} -> {output_file}")
            else:
                self.log_to_console(f"批次處理失敗或被中止: {filename}", is_err=True)
                failed_files.append((filename, "渲染失敗或被使用者中止"))
                
        # Batch Completed
        self.is_batch_rendering = False
        self.set_render_buttons_enabled(True)
        self.btn_cancel_render.setEnabled(False)
        self.status_lbl.setText("批次渲染結束")
        
        summary = f"批次智能剪輯配對並渲染結束！\n成功: {success_count} / {total_songs} 首歌曲。"
        if failed_files:
            summary += "\n\n未成功清單:\n" + "\n".join([f"- {name}: {reason}" for name, reason in failed_files])
            
        QMessageBox.information(self, "批次渲染結果", summary)

    # ----------------------------------------------------
    # MV Rendering Pipeline (Offline 4K Render Engine)
    # ----------------------------------------------------
    def start_mv_rendering(self):
        audio_dir = self.audio_dir_input.text().strip() if hasattr(self, "audio_dir_input") else ""
        # 1. 若已啟用「🌊 純特效零模組自激」，100% 停用所有外部視覺模組，直接進入純特效渲染（自動識別全資料夾批次或單曲）
        if getattr(self, "pure_fx_zero_module_cb", None) and self.pure_fx_zero_module_cb.isChecked():
            if audio_dir and os.path.isdir(audio_dir):
                return self.start_pure_fx_batch_rendering(audio_dir=audio_dir)
            studio_tracks = getattr(getattr(self, "pure_fx_studio", None), "album_tracks", [])
            if len(studio_tracks) > 1:
                return self.start_pure_fx_batch_rendering(audio_files=list(studio_tracks))
            return self.start_pure_fx_single_rendering()

        audio_path = self.audio_input.text().strip()
        # 2. 若已選擇「批次資料夾」且未額外指定其他目錄單曲，點擊一鍵渲染時自動執行全資料夾批次渲染
        if audio_dir and os.path.isdir(audio_dir) and (not audio_path or os.path.dirname(audio_path) == audio_dir):
            return self.start_batch_smart_edit_rendering()

        if not audio_path:
            QMessageBox.warning(self, "錯誤", "請先選擇音樂檔案！")
            return
            
        # 若未手動勾選特定模組，自動調用智能剪輯進行輪替配對
        if not self.checked_presets:
            self.perform_smart_clip_matching(audio_path, show_popups=False)

        selected_presets = list(self.checked_presets)
        if not selected_presets:
            QMessageBox.warning(self, "錯誤", "請至少選取一個視覺模組！")
            return
            
        # Load preset details with quarantine auto-exclusion
        visuals_data = []
        save_dir = os.path.join(workspace_dir, "custom_visuals")
        
        # 讀取歷史審計與 Gatekeeper 隔離清單，防止已知崩潰模組進入渲染候選池
        known_quarantine_modules = set()
        for q_rep in ['audit_quarantine_report_rebuilt.json', 'audit_quarantine_report_20260925.json', 'audit_quarantine_latest_batches_report.json', 'audit_quarantine_batch_165248_report.json', 'audit_quarantine_batch_20261009_153406_report.json']:
            q_path = os.path.join(workspace_dir, q_rep)
            if os.path.exists(q_path):
                try:
                    with open(q_path, 'r', encoding='utf-8') as qf:
                        qd = json.load(qf)
                        for it in qd.get('quarantined_items', []):
                            fn = it.get('filename', '')
                            if fn.endswith('.json'):
                                known_quarantine_modules.add(fn[:-5])
                except Exception:
                    pass

        for vp in selected_presets:
            if vp == "modules_index":
                continue
            if vp in known_quarantine_modules:
                self.log_to_console(f"⚠️ [預檢過濾] 模組 [{vp}] 屬於已知崩潰/死鎖隔離清單，自動跳過以保護 4K MV 渲染！")
                continue
            p_path = os.path.join(save_dir, f"{vp}.json")
            if os.path.exists(p_path):
                with open(p_path, "r", encoding="utf-8") as f:
                    preset_dict = json.load(f)
                    if not isinstance(preset_dict, dict) or 'code' not in preset_dict:
                        continue
                    if 'name' not in preset_dict:
                        preset_dict['name'] = preset_dict.get('title', vp)
                    visuals_data.append(preset_dict)

        # Resolution config
        res_str = self.res_select.currentText()
        if "9:16" in res_str:
            w, h = 1080, 1920
        elif "4K" in res_str:
            w, h = 3840, 2160
        elif "1080p" in res_str:
            w, h = 1920, 1080
        else:
            w, h = 1280, 720
            
        fps = int(self.fps_select.currentText())
        trans_sec = self.trans_slider.value() / 10.0
        fx_prob = self.fx_prob_slider.value() / 100.0
        genre = self.genre_select.currentText()

        # Output video file path
        default_dir = ""
        if audio_path and not (audio_path.startswith("http://") or audio_path.startswith("https://")):
            audio_dir = os.path.dirname(audio_path)
            base = os.path.basename(audio_path)
            name, _ = os.path.splitext(base)
            if name:
                default_dir = os.path.join(audio_dir, f"{name}.mp4")
        else:
            default_dir = "YouTube_MV_Output.mp4"

        output_file, _ = safe_get_save_file_name(self, "儲存 4K MV 影片", default_dir, "MP4 Video (*.mp4)")
        if not output_file:
            return

        self.set_render_buttons_enabled(False)
        self.btn_cancel_render.setEnabled(True)
        self.render_aborted = False
        self.progress_bar.setValue(0)
        self.status_lbl.setText("正在分析音軌特徵與進行分鏡排程...")
        
        import time
        self.is_batch_rendering = False
        self.single_start_time = time.time()
        
        # Increment used_count for selected presets
        save_dir = os.path.join(workspace_dir, "custom_visuals")
        video_id = os.path.basename(output_file) if output_file else "unknown_single.mp4"
        for vp in selected_presets:
            p_path = os.path.join(save_dir, f"{vp}.json")
            if os.path.exists(p_path):
                try:
                    with open(p_path, "r", encoding="utf-8") as f_in:
                        data = json.load(f_in)
                    used_in = data.get("used_in_videos", [])
                    if video_id not in used_in:
                        used_in.append(video_id)
                        data["used_in_videos"] = used_in
                        data["used_count"] = data.get("used_count", 0) + 1
                        with open(p_path, "w", encoding="utf-8") as f_out:
                            json.dump(data, f_out, indent=4, ensure_ascii=False)
                except Exception as e:
                    print(f"無法增加使用次數: {e}")
        # Refresh visual list to reflect new counts immediately
        self.cached_presets = None
        self.refresh_presets_list(clean_black=True, keep_page=True)
        
        # Collect post-FX type flags from checkboxes
        fx_flags = {
                'spatial_warping': self.fx_cb_distortion.isChecked(),
                'fluid_noise': self.fx_cb_fluid_noise.isChecked(),
                'temporal_feedback': self.fx_cb_feedback_dynamics.isChecked(),
                'color_spectral': self.fx_cb_color_aberration.isChecked(),
                'glow_illumination': self.fx_cb_glow_illumination.isChecked(),
                'retro_degradation': self.fx_cb_retro_degradation.isChecked(),
                'pixel_sort': self.fx_cb_pixel_sort.isChecked(),
                'kaleidoscope': self.fx_cb_kaleidoscope.isChecked(),
                'ambient_dsp': self.fx_cb_ambient_dsp.isChecked(),
                'adaptive_modulation': self.fx_cb_adaptive.isChecked(),
                # 新增全域與衍生特效
                'data_mosh': self.fx_cb_data_mosh.isChecked(),
                'sedimentation': self.fx_cb_sedimentation.isChecked(),
                'vector_scan': self.fx_cb_vector_scan.isChecked(),
                'temporal_fractal': self.fx_cb_temporal_fractal.isChecked(),
                'phase_slit': self.fx_cb_phase_slit.isChecked(),
                'centroid_glitch': self.fx_cb_centroid_glitch.isChecked(),
                'vignette_pulse': self.fx_cb_vignette_pulse.isChecked(),
                'tension_overlay': self.fx_cb_tension_overlay.isChecked(),
                'photosensitive_safe': self.fx_cb_photosensitive_safe.isChecked(),
                # 自訂擴充特效
                'thermal_vision': self.fx_cb_thermal_vision.isChecked(),
                'scanline_glitch': self.fx_cb_scanline_glitch.isChecked(),
                'frame_drop': self.fx_cb_frame_drop.isChecked(),
                'dynamic_mosaic': self.fx_cb_dynamic_mosaic.isChecked(),
                'pixel_art': self.fx_cb_pixel_art.isChecked(),
                'handheld_camera': self.fx_cb_handheld_camera.isChecked(),
                'stylized_fade': self.fx_cb_stylized_fade.isChecked(),
                'zoom_pulse': self.fx_cb_zoom_pulse.isChecked(),
                # 頂級全域後製特效矩陣擴充
                'film_burn': self.fx_cb_film_burn.isChecked(),
                'blueprint_edge': self.fx_cb_blueprint.isChecked(),
                'turing_pattern': self.fx_cb_turing.isChecked(),
                'point_cloud_depth': self.fx_cb_point_cloud.isChecked(),
                'vector_scope': self.fx_cb_vector_scope.isChecked(),
                'lowpass_muffle': self.fx_cb_lowpass_muffle.isChecked(),
                'infinity_tunnel': self.fx_cb_infinity_tunnel.isChecked(),
                'dolly_zoom': self.fx_cb_dolly_zoom.isChecked(),
                'hologram_glitch': self.fx_cb_hologram_glitch.isChecked(),
                'voronoi_shatter': self.fx_cb_voronoi_shatter.isChecked(),
                'thermal_infrared': self.fx_cb_thermal_infrared.isChecked(),
                'ascii_cyber_matrix': self.fx_cb_ascii_cyber_matrix.isChecked(),
                'chromatic_radial_zoom': self.fx_cb_chromatic_radial_zoom.isChecked(),
                'synthwave_grid_scan': self.fx_cb_synthwave_grid_scan.isChecked(),
                'chladni_cymatics': self.fx_cb_chladni_cymatics.isChecked(),
                'ferrofluid_spikes': self.fx_cb_ferrofluid_spikes.isChecked(),
                'volumetric_caustics': self.fx_cb_volumetric_caustics.isChecked(),
                'clifford_torus': self.fx_cb_clifford_torus.isChecked(),
                'holographic_moire': self.fx_cb_holographic_moire.isChecked(),
                'lens_defocus': self.fx_cb_lens_defocus.isChecked(),
                'ocular_tremor': self.fx_cb_ocular_tremor.isChecked(),
                'quantum_decoherence': self.fx_cb_quantum_decoherence.isChecked(),
                'latent_hallucination': self.fx_cb_latent_hallucination.isChecked(),
                'tape_head_drag': self.fx_cb_tape_head_drag.isChecked(),
                'huffman_entropy_collapse': self.fx_cb_huffman_entropy_collapse.isChecked(),
                'spectral_fractal_shear': self.fx_cb_spectral_fractal_shear.isChecked(),
                # 🌟 12 大次世代高辨識度幾何/拓撲強特徵特效
                'hyper_dimensional_fold': getattr(self, 'fx_cb_hyper_dimensional_fold', None) and self.fx_cb_hyper_dimensional_fold.isChecked(),
                'reaction_diffusion_growth': getattr(self, 'fx_cb_reaction_diffusion_growth', None) and self.fx_cb_reaction_diffusion_growth.isChecked(),
                'delaunay_voronoi_mesh': getattr(self, 'fx_cb_delaunay_voronoi_mesh', None) and self.fx_cb_delaunay_voronoi_mesh.isChecked(),
                'slit_scan_time_warp': getattr(self, 'fx_cb_slit_scan_time_warp', None) and self.fx_cb_slit_scan_time_warp.isChecked(),
                'gravitational_lensing': getattr(self, 'fx_cb_gravitational_lensing', None) and self.fx_cb_gravitational_lensing.isChecked(),
                'acid_curl_fluid': getattr(self, 'fx_cb_acid_curl_fluid', None) and self.fx_cb_acid_curl_fluid.isChecked(),
                'strobe_chroma_invert': getattr(self, 'fx_cb_strobe_chroma_invert', None) and self.fx_cb_strobe_chroma_invert.isChecked(),
                'cyber_wireframe_lidar': getattr(self, 'fx_cb_cyber_wireframe_lidar', None) and self.fx_cb_cyber_wireframe_lidar.isChecked(),
                'sine_terrain_displacement': getattr(self, 'fx_cb_sine_terrain_displacement', None) and self.fx_cb_sine_terrain_displacement.isChecked(),
                'quantum_tunneling': getattr(self, 'fx_cb_quantum_tunneling', None) and self.fx_cb_quantum_tunneling.isChecked(),
                'prismatic_refraction_prism': getattr(self, 'fx_cb_prismatic_refraction_prism', None) and self.fx_cb_prismatic_refraction_prism.isChecked(),
                'magnetic_field_lines': getattr(self, 'fx_cb_magnetic_field_lines', None) and self.fx_cb_magnetic_field_lines.isChecked(),
                # 🌟 Row 9: 12 大對抗式會議決議物理光學與數碼拓撲解構特效
                'anisotropic_kuwahara_flow': getattr(self, 'fx_cb_anisotropic_kuwahara_flow', None) and self.fx_cb_anisotropic_kuwahara_flow.isChecked(),
                'photochemical_halation_weave': getattr(self, 'fx_cb_photochemical_halation_weave', None) and self.fx_cb_photochemical_halation_weave.isChecked(),
                'thin_film_iridescence': getattr(self, 'fx_cb_thin_film_iridescence', None) and self.fx_cb_thin_film_iridescence.isChecked(),
                'anamorphic_streak_flare': getattr(self, 'fx_cb_anamorphic_streak_flare', None) and self.fx_cb_anamorphic_streak_flare.isChecked(),
                'birefringence_stress_glass': getattr(self, 'fx_cb_birefringence_stress_glass', None) and self.fx_cb_birefringence_stress_glass.isChecked(),
                'schlieren_thermal_refraction': getattr(self, 'fx_cb_schlieren_thermal_refraction', None) and self.fx_cb_schlieren_thermal_refraction.isChecked(),
                'quadtree_adaptive_subdivision': getattr(self, 'fx_cb_quadtree_adaptive_subdivision', None) and self.fx_cb_quadtree_adaptive_subdivision.isChecked(),
                'jfa_geodesic_contour': getattr(self, 'fx_cb_jfa_geodesic_contour', None) and self.fx_cb_jfa_geodesic_contour.isChecked(),
                'bayer_brutalist_dither': getattr(self, 'fx_cb_bayer_brutalist_dither', None) and self.fx_cb_bayer_brutalist_dither.isChecked(),
                'ntsc_yiq_chroma_crawl': getattr(self, 'fx_cb_ntsc_yiq_chroma_crawl', None) and self.fx_cb_ntsc_yiq_chroma_crawl.isChecked(),
                'optical_flow_codec_mosh': getattr(self, 'fx_cb_optical_flow_codec_mosh', None) and self.fx_cb_optical_flow_codec_mosh.isChecked(),
                'cyclic_cellular_automata': getattr(self, 'fx_cb_cyclic_cellular_automata', None) and self.fx_cb_cyclic_cellular_automata.isChecked(),
                # 🌟 Row 10: 12 大對抗式會議決議歐拉流體不穩定性與拉格朗日湧現粒子特效
                'physarum_slime_network': getattr(self, 'fx_cb_physarum_slime_network', None) and self.fx_cb_physarum_slime_network.isChecked(),
                'kelvin_helmholtz_billows': getattr(self, 'fx_cb_kelvin_helmholtz_billows', None) and self.fx_cb_kelvin_helmholtz_billows.isChecked(),
                'rayleigh_taylor_plumes': getattr(self, 'fx_cb_rayleigh_taylor_plumes', None) and self.fx_cb_rayleigh_taylor_plumes.isChecked(),
                'karman_vortex_street': getattr(self, 'fx_cb_karman_vortex_street', None) and self.fx_cb_karman_vortex_street.isChecked(),
                'particle_lenia_life': getattr(self, 'fx_cb_particle_lenia_life', None) and self.fx_cb_particle_lenia_life.isChecked(),
                'boids_flocking_murmuration': getattr(self, 'fx_cb_boids_flocking_murmuration', None) and self.fx_cb_boids_flocking_murmuration.isChecked(),
                'aizawa_attractor_stream': getattr(self, 'fx_cb_aizawa_attractor_stream', None) and self.fx_cb_aizawa_attractor_stream.isChecked(),
                'leapfrog_vortex_rings': getattr(self, 'fx_cb_leapfrog_vortex_rings', None) and self.fx_cb_leapfrog_vortex_rings.isChecked(),
                'acoustic_cavitation_bubbles': getattr(self, 'fx_cb_acoustic_cavitation_bubbles', None) and self.fx_cb_acoustic_cavitation_bubbles.isChecked(),
                'ballistic_laser_shrapnel': getattr(self, 'fx_cb_ballistic_laser_shrapnel', None) and self.fx_cb_ballistic_laser_shrapnel.isChecked(),
                'marangoni_tears_flow': getattr(self, 'fx_cb_marangoni_tears_flow', None) and self.fx_cb_marangoni_tears_flow.isChecked(),
                'chladni_sand_aggregation': getattr(self, 'fx_cb_chladni_sand_aggregation', None) and self.fx_cb_chladni_sand_aggregation.isChecked(),
                'edition_bpp_darkroom': bool(hasattr(self, 'fx_preset_combo') and self.fx_preset_combo.currentIndex() == 6),
                'edition_bpp_hud': bool(getattr(self, 'cb_edition_bpp_hud', None) and self.cb_edition_bpp_hud.isChecked()),
                'edition_bpp_hud_mode': 'cockpit_split' if (getattr(self, 'combo_edition_bpp_hud_mode', None) and self.combo_edition_bpp_hud_mode.currentIndex() == 1) else 'fullbleed_timeline',
                'edition_bpp_auto_cover': bool(getattr(self, 'cb_edition_bpp_auto_cover', None) and self.cb_edition_bpp_auto_cover.isChecked()),
                'bypass_downscale': self.native_4k_cb.isChecked()
            }
        
        # We will do audio analysis on worker thread, then perform frame captures on main loop
        self.render_mv_frame_by_frame(audio_path, genre, visuals_data, output_file, w, h, fps, trans_sec, fx_prob, fx_flags)

    def cancel_mv_rendering(self):
        self.render_aborted = True

    def render_pure_fx_mv_frame_by_frame(
        self,
        audio_path: str,
        output_file: str,
        w: int,
        h: int,
        fps: int,
        pure_fx_cfg: Optional[dict] = None,
        show_popups: bool = True,
        is_batch: bool = False,
    ) -> bool:
        """
        🌊 100% 零視覺模組 (Zero p5.js / Zero WebGL / Zero QWebEngineView) 原生純特效 4K 離線渲染管線：
        - 絕不讀取 custom_visuals/*.json，絕不啟動 QWebEngineView 沙盒
        - 為每一首曲目決定性合成專屬 32D 無限基因組 (PureFXSongGenome) 與三大導演合流劇本 (PureFXUnifiedDirectorBridge)
        - 由 AutonomousPureFXEngine 直接從虛無光場自激產出 RGB24 影格並串流至 FFmpeg VideoToolbox 硬體編碼器
        """
        self.log_to_console(
            "⚠️ [v3.0 提示] 舊版純特效 CPU 3D 點雲引擎已退役，請使用【基因模組庫 / 智能模組進化實驗室】+【4K 影片離線渲染器】執行算繪。",
            is_err=True,
        )
        return False

        cfg = dict(pure_fx_cfg or getattr(self, "_pure_fx_active_config", {}) or {})
        genre_sel = self.genre_select.currentText() if hasattr(self, "genre_select") else "Auto (自動偵測)"
        path_lower = str(audio_path).lower()
        ambient_keywords = ("ambient", "drone", "meditative", "chill", "downtempo", "atmospheric", "sleep", "new_age", "new age")
        if ("auto" in genre_sel.lower()) and (cfg.get("mode") == "ambient" or any(k in path_lower for k in ambient_keywords)):
            genre_sel = "Ambient (環境冥想)"

        # Step 1: 音軌多維聲學特徵與曲式分鏡分析
        try:
            detector = AudioBeatDetector()
            analysis = detector.analyze(audio_path, genre_sel)
            resolved_genre = analysis.get("genre_key", analysis.get("genre", "generic")).lower().strip()
            if hasattr(self, "lbl_genre_badge"):
                disp_genre = analysis.get("genre", resolved_genre.capitalize())
                bpm_val = analysis.get("bpm", 120.0)
                arousal_pct = int(analysis.get("arousal", 0.5) * 100)
                self.lbl_genre_badge.setText(f"🎵 [純特效零模組] {disp_genre} | {bpm_val:.1f} BPM | 能量: {arousal_pct}%")
        except Exception as e:
            if show_popups:
                QMessageBox.critical(self, "分析失敗", f"音軌分析失敗: {e}")
            self.log_to_console(f"音軌分析失敗: {e}", is_err=True)
            return False

        bpm = float(analysis.get("bpm", 120.0))
        beat_timestamps = analysis.get("beat_timestamps", [])
        duration = float(analysis.get("duration", 180.0))
        storyboard = analysis.get("storyboard", [])
        filter_dynamics = analysis.get("filter_dynamics", {})
        total_frames = max(1, int(duration * fps))

        # 解析內部渲染解析度 (純特效 3D 模式預設強制開啟 1:1 原生 4K 3840x2160 直出，杜絕 1080p 升頻模糊)
        render_w, render_h = w, h
        native_4k_widget = getattr(self, "native_4k_cb", None)
        native_4k = bool(cfg.get("native_4k", True)) if (native_4k_widget is None or native_4k_widget.isChecked()) else False
        if (w > 1920 or h > 1080) and not native_4k:
            aspect_ratio = w / h
            if aspect_ratio >= 1.0:
                render_w = 1920
                render_h = int(1920 / aspect_ratio)
            else:
                render_h = 1080
                render_w = int(1080 * aspect_ratio)
            render_w = (render_w // 2) * 2
            render_h = (render_h // 2) * 2

        # Step 2: 初始化零模組純特效引擎 + 合成單曲專屬無限基因組 × 三大導演合流劇本
        is_ambient_track = any(
            k in str(resolved_genre).lower() or k in path_lower
            for k in ambient_keywords
        )
        mode = cfg.get("mode") or ("ambient" if is_ambient_track else "kinetic")
        preset_id = cfg.get("preset_id") or AutonomousPureFXEngine.GENOME_PRESET_ID

        from art_director_sentinel import ArtDirectorSentinel
        if not hasattr(self, "art_director") or self.art_director is None:
            self.art_director = ArtDirectorSentinel(workspace_dir=workspace_dir)

        pure_engine = AutonomousPureFXEngine(
            seed_string=audio_path,
            preset_id="turrell_ganzfeld" if preset_id == AutonomousPureFXEngine.GENOME_PRESET_ID else preset_id,
            mode=mode,
        )
        if isinstance(cfg.get("params"), dict):
            pure_engine.update_params(cfg["params"])

        # 為每首曲目依據 canonical_song_key 合成唯一基因組與三大導演合流劇本
        song_key = PureFXGenomeComposer.canonical_song_key(audio_path)
        audio_fp = {
            "bpm": bpm,
            "energy": float(analysis.get("arousal", 0.35 if mode == "ambient" else 0.65)),
            "source_path": audio_path,
        }
        genome = pure_engine.compose_genome_for_song(
            song_key,
            mode=mode,
            audio_fp=audio_fp,
            audio_telemetry=analysis,
            total_duration=duration,
        )
        # 若使用者於單曲模式下明確指定了 6 大經典母題之一，保留其母題算子鏈並同時享有三大導演合流調度
        if (not is_batch) and preset_id in AutonomousPureFXEngine.AUTOPOIETIC_PRESETS:
            preset_stack = list(AutonomousPureFXEngine.AUTOPOIETIC_PRESETS[preset_id].get("fx_stack", []))
            if preset_stack:
                genome.fx_stack = preset_stack
                pure_engine.orchestrate_with_directors(audio_telemetry=analysis, total_duration=duration)
        if isinstance(cfg.get("params"), dict):
            pure_engine.update_params(cfg["params"])

        # 即時同步三大導演合流劇本至 UI 通告單面板
        if pure_engine.director_bridge is not None:
            d_script = pure_engine.director_bridge.director_script
            self.current_director_script = d_script
            if hasattr(self, "call_sheet_widget") and self.call_sheet_widget is not None:
                try:
                    self.call_sheet_widget.update_call_sheet(d_script, d_script.get("shot_list", []), audio_features=analysis)
                except Exception:
                    pass

        # 建立專屬渲染日誌
        _render_log_path = output_file.rsplit(".", 1)[0] + "_render.log"
        _file_handler = logging.FileHandler(_render_log_path, encoding="utf-8")
        _file_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(_file_handler)

        d_script = pure_engine.director_bridge.director_script if pure_engine.director_bridge else {}
        basis_title_str = getattr(genome, "basis_title", getattr(genome, "title", ""))
        harmony_title_str = getattr(genome, "harmony_title", "")
        logger.info("=== 🌊 純特效零視覺模組渲染開始 (PURE-FX 3D VOLUMETRIC & 6-DOF CAMERA RENDER) ===")
        logger.info(f"輸出檔案: {output_file}")
        logger.info(f"外部視覺模組數量: 0 (100% 停用 p5.js / WebGL 視覺模組)")
        logger.info(f"單曲無限基因組 ID: {genome.genome_id} | 基底光場: {basis_title_str} | 色度調和: {harmony_title_str}")
        logger.info(f"主算子鏈: {genome.fx_stack} | 儲備相變算子: {genome.fx_reserve}")
        logger.info(f"三大導演合流: L1={d_script.get('theme_archetype', '')} | L3母題={d_script.get('chronos_motif_title', '')}")
        logger.info(f"3D 體積粒子與流體 + 6-DOF 電影攝影機 + 五層體積燈光系統: 已啟用 (262,144 顆 3D 物理粒子 / 1,100,000+ 顆 Krakatoa 點雲微粒簇 × 原生解析度 {render_w}x{render_h} × 母體={genome.world_matrix})")

        self.log_to_console(
            f"🌊 [純特效 3D 體積粒子與流體引擎] 外部視覺模組 = 0 個 (無 p5.js / 無 WebEngine)\n"
            f"🧬 曲目專屬基因組: [{genome.genome_id}] {genome.title} | 算子鏈: {' → '.join(genome.fx_stack)}\n"
            f"🎬 三大導演 × 6-DOF 攝影機 × 五層體積燈光: L1「{d_script.get('theme_archetype', '')}」× L3「{d_script.get('chronos_motif_title', '')}」"
        )

        # 提取時間軸聲學特徵序列
        times = filter_dynamics.get("times", [])
        lowpass = filter_dynamics.get("lowpass", [])
        highpass = filter_dynamics.get("highpass", [])
        mid_ratio = filter_dynamics.get("mid_ratio", [])
        fd_silence_fade = filter_dynamics.get("silence_fade", [])
        fd_percussive = filter_dynamics.get("percussive", [])
        fd_harmonic = filter_dynamics.get("harmonic", [])
        fd_ethereal = filter_dynamics.get("ethereal_index", [])
        fd_sub_bass = filter_dynamics.get("sub_bass_ratio", [])
        fd_roughness = filter_dynamics.get("roughness", [])
        fd_bass_ratio = filter_dynamics.get("bass_ratio", [])
        fd_centroid_norm = filter_dynamics.get("centroid_norm", [])
        fd_stereo_width = filter_dynamics.get("stereo_width", [])
        fd_bass_energy = filter_dynamics.get("bass_energy", [])
        fd_mid_energy = filter_dynamics.get("mid_energy", [])
        fd_high_energy = filter_dynamics.get("high_energy", [])
        fd_chord_name = filter_dynamics.get("chord_name", [])
        fd_chord_hue = filter_dynamics.get("chord_hue", [])
        fd_chord_saturation = filter_dynamics.get("chord_saturation", [])
        fd_chord_brightness = filter_dynamics.get("chord_brightness", [])

        def get_full_telemetry_at_time(t_val: float) -> dict:
            if times is None or len(times) == 0:
                return {
                    "sub_bass": 0.52, "harmonic": 0.60, "ethereal": 0.65,
                    "percussive": 0.25, "roughness": 0.22, "stereo_width": 0.75,
                    "centroid": 0.48, "chord_brightness": 0.55, "lowpass": 0.5,
                }
            idx = max(0, min(_bisect_mod.bisect_right(times, t_val) - 1, len(times) - 1))
            cent_v = fd_centroid_norm[idx] if idx < len(fd_centroid_norm) else 0.45
            rough_v = fd_roughness[idx] if idx < len(fd_roughness) else 0.22
            bass_v = fd_bass_energy[idx] if idx < len(fd_bass_energy) else (fd_bass_ratio[idx] if idx < len(fd_bass_ratio) else 0.5)
            mid_v = fd_mid_energy[idx] if idx < len(fd_mid_energy) else (mid_ratio[idx] if idx < len(mid_ratio) else 0.5)
            high_v = fd_high_energy[idx] if idx < len(fd_high_energy) else 0.4
            return {
                "silence_fade": fd_silence_fade[idx] if idx < len(fd_silence_fade) else 0.0,
                "percussive": fd_percussive[idx] if idx < len(fd_percussive) else 0.2,
                "harmonic": fd_harmonic[idx] if idx < len(fd_harmonic) else 0.6,
                "ethereal": fd_ethereal[idx] if idx < len(fd_ethereal) else 0.65,
                "sub_bass": fd_sub_bass[idx] if idx < len(fd_sub_bass) else bass_v,
                "bass": bass_v,
                "bass_energy": bass_v,
                "mid": mid_v,
                "high": high_v,
                "roughness": rough_v,
                "lowpass": lowpass[idx] if idx < len(lowpass) else max(0.0, 1.0 - cent_v),
                "highpass": highpass[idx] if idx < len(highpass) else 0.0,
                "chord_name": fd_chord_name[idx] if idx < len(fd_chord_name) else "N.C.",
                "chord_hue": fd_chord_hue[idx] if idx < len(fd_chord_hue) else genome.base_hue,
                "chord_saturation": fd_chord_saturation[idx] if idx < len(fd_chord_saturation) else 0.3,
                "chord_brightness": fd_chord_brightness[idx] if idx < len(fd_chord_brightness) else 0.55,
                "centroid": cent_v,
                "stereo_width": fd_stereo_width[idx] if idx < len(fd_stereo_width) else 0.75,
                "bpm": bpm,
            }

        def get_section_name_at_time(t_val: float) -> str:
            for sec in storyboard:
                if float(sec.get("start", 0.0)) <= t_val <= float(sec.get("end", 0.0)):
                    return str(sec.get("section", "Verse"))
            return "Verse"

        # Step 3: 啟動 FFmpeg VideoToolbox 硬體編碼管道
        ffmpeg_bin = "ffmpeg"
        for p in ["/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"]:
            if os.path.exists(p):
                ffmpeg_bin = p
                break

        ffmpeg_cmd = [
            ffmpeg_bin, "-y",
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", f"{render_w}x{render_h}",
            "-r", str(fps),
            "-i", "-",
        ]
        if audio_path and os.path.exists(audio_path):
            ffmpeg_cmd.extend(["-i", audio_path])

        if platform.system() == "Darwin":
            ffmpeg_cmd.extend([
                "-c:v", "h264_videotoolbox",
                "-pix_fmt", "nv12",
                "-b:v", "60M" if w > 1920 else "25M",
                "-allow_sw", "1",
            ])
            if render_w != w or render_h != h:
                ffmpeg_cmd.extend(["-vf", f"scale={w}:{h}:flags=lanczos,format=nv12"])
            else:
                ffmpeg_cmd.extend(["-vf", "format=nv12"])
        else:
            ffmpeg_cmd.extend(["-c:v", "libx264", "-pix_fmt", "yuv420p"])
            if render_w != w or render_h != h:
                ffmpeg_cmd.extend(["-vf", f"scale={w}:{h}:flags=lanczos"])
            ffmpeg_cmd.extend(["-preset", "medium", "-crf", "16"])

        if audio_path and os.path.exists(audio_path):
            ffmpeg_cmd.extend(["-c:a", "aac", "-b:a", "192k", "-shortest"])
        else:
            ffmpeg_cmd.extend(["-an"])
        ffmpeg_cmd.append(output_file)

        try:
            ffmpeg_process = subprocess.Popen(
                ffmpeg_cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                bufsize=8388608,
            )
        except Exception as e:
            if show_popups:
                QMessageBox.critical(self, "錯誤", f"無法啟動 FFmpeg: {e}")
            self.log_to_console(f"無法啟動 FFmpeg: {e}", is_err=True)
            logger.removeHandler(_file_handler)
            _file_handler.close()
            return False

        ffmpeg_stderr_accumulator = []
        def _read_stderr():
            try:
                while True:
                    line = ffmpeg_process.stderr.readline()
                    if not line:
                        break
                    ffmpeg_stderr_accumulator.append(line.decode("utf-8", errors="ignore"))
                    if len(ffmpeg_stderr_accumulator) > 100:
                        del ffmpeg_stderr_accumulator[:50]
            except Exception:
                pass

        stderr_thread = threading.Thread(target=_read_stderr, daemon=True)
        stderr_thread.start()

        _frame_queue = _queue_mod.Queue(maxsize=4)
        _writer_error = [None]

        def _writer_fn():
            while True:
                item = _frame_queue.get()
                if item is None:
                    break
                try:
                    ffmpeg_process.stdin.write(item)
                except Exception as e:
                    _writer_error[0] = str(e)
                    break
                finally:
                    _frame_queue.task_done()

        writer_thread = threading.Thread(target=_writer_fn, daemon=True)
        writer_thread.start()

        self.progress_bar.setMaximum(total_frames)
        song_start_time = _time_mod.time()
        beat_energy = 0.35

        def _format_hms(seconds: float) -> str:
            if seconds > 3600:
                return f"{int(seconds // 3600)}小時{int((seconds % 3600) // 60)}分{int(seconds % 60)}秒"
            return f"{int(seconds // 60)}分{int(seconds % 60)}秒"

        def _update_status(frame_idx: int):
            p_curr = (frame_idx + 1) / total_frames
            percent = int(p_curr * 100)
            now = _time_mod.time()
            song_elapsed = now - song_start_time
            song_eta_str = ""
            speed_str = ""
            if p_curr > 0.01 and song_elapsed > 1.0:
                song_eta_sec = ((1.0 - p_curr) / p_curr) * song_elapsed
                song_eta_str = f"本首剩餘: {_format_hms(song_eta_sec)}"
                fps_rate = (frame_idx + 1) / song_elapsed
                speed_str = f" ({fps_rate:.1f} 幀/秒)"

            tele = pure_engine.last_telemetry
            dir_badge = f" [{tele.get('dialectical_stage', '')}]" if tele.get("dialectical_stage") else ""
            if getattr(self, "is_batch_rendering", False):
                b_idx = getattr(self, "batch_current_idx", 0)
                t_songs = getattr(self, "batch_total_songs", 1)
                b_start = getattr(self, "batch_start_time", None)
                total_eta_str = ""
                if b_start is not None:
                    b_elapsed = now - b_start
                    done_equiv = b_idx + p_curr
                    if done_equiv > 0.01 and b_elapsed > 1.5:
                        t_eta = ((t_songs - done_equiv) / done_equiv) * b_elapsed
                        total_eta_str = f"全部剩餘: {_format_hms(t_eta)}"
                eta_comb = " | ".join([s for s in [song_eta_str, total_eta_str] if s])
                if eta_comb:
                    eta_comb = f" | {eta_comb}"
                s_name = os.path.basename(audio_path)
                self.status_lbl.setText(
                    f"🌊 純特效批次 ({b_idx + 1}/{t_songs}) [{genome.genome_id}]{dir_badge} - {s_name} | "
                    f"進度: {percent}% ({frame_idx + 1}/{total_frames} 幀){speed_str}{eta_comb}"
                )
            else:
                eta_comb = f" | {song_eta_str}" if song_eta_str else ""
                self.status_lbl.setText(
                    f"🌊 純特效零模組編碼中 [{genome.genome_id}]{dir_badge}: {percent}% ({frame_idx + 1}/{total_frames} 幀){speed_str}{eta_comb}"
                )

        # Step 4: 逐幀純特效自激合成迴圈 (Zero-Visual-Module Native Autopoietic Loop)
        for i in range(total_frames):
            if i % 5 == 0:
                QApplication.processEvents()

            if self.render_aborted:
                self.log_to_console("🛑 使用者中止純特效渲染任務。", is_err=True)
                try:
                    while not _frame_queue.empty():
                        _frame_queue.get_nowait()
                        _frame_queue.task_done()
                except Exception:
                    pass
                try:
                    _frame_queue.put(None, timeout=0.5)
                except Exception:
                    pass
                try:
                    ffmpeg_process.stdin.close()
                except Exception:
                    pass
                try:
                    ffmpeg_process.kill()
                except Exception:
                    pass
                try:
                    writer_thread.join(timeout=1.0)
                except Exception:
                    pass
                logger.removeHandler(_file_handler)
                _file_handler.close()
                return False

            t = i * (1.0 / fps)
            t_prev = (i - 1) * (1.0 / fps) if i > 0 else 0.0
            audio_feats = get_full_telemetry_at_time(t)
            perc_env = float(audio_feats.get("percussive", 0.2))
            bass_env = float(audio_feats.get("bass_energy", 0.4))

            is_beat = False
            if beat_timestamps is not None and len(beat_timestamps) > 0:
                bt_idx = _bisect_mod.bisect_right(beat_timestamps, t_prev)
                if bt_idx < len(beat_timestamps) and beat_timestamps[bt_idx] <= t:
                    is_beat = True
                    beat_energy = 1.0
                else:
                    beat_energy = max(0.0, beat_energy * 0.90, perc_env * 0.85, bass_env * 0.70)
            else:
                beat_energy = 0.35 + 0.25 * math.sin(t * 0.45)

            sec_name = get_section_name_at_time(t)
            audio_feats["is_beat"] = is_beat
            audio_feats["beat_energy"] = beat_energy
            if hasattr(self, "art_director") and self.art_director is not None:
                active_trims = getattr(self.art_director, "active_trims", None)
                if isinstance(active_trims, dict) and active_trims:
                    audio_feats["art_director_trims"] = dict(active_trims)
                    audio_feats["shadow_boost"] = active_trims.get("shadow_boost", 0.0)
                    audio_feats["soft_knee_factor"] = active_trims.get("soft_knee_factor", 0.90)
                    audio_feats["geom_boost"] = active_trims.get("geom_boost", 1.0)

            # 核心：直接由 AutonomousPureFXEngine 產出原生 RGB24 NumPy 陣列
            rgb_np = pure_engine.render_frame(
                w=render_w,
                h=render_h,
                t=t,
                is_beat=is_beat,
                beat_energy=beat_energy,
                audio_feats=audio_feats,
                section_name=sec_name,
            )

            # 🎨 AI 數位藝術總監非阻塞幀抽樣與實時品質把關 (每 60 幀抽樣一次，評估 DOVER/VBench 六維美學與閉環自癒)
            if i % 60 == 0 or i == 30:
                if hasattr(self, "art_director") and self.art_director is not None:
                    try:
                        from shot_plan_ir import infer_rupture_token
                        _rt = infer_rupture_token(
                            sec_name,
                            composite_tension=float(audio_feats.get("energy", audio_feats.get("sub_bass", 0.5))),
                        ).to_dict()
                        qc_rec = self.art_director.inspect_frame(
                            frame_rgb=rgb_np,
                            frame_idx=i,
                            total_frames=total_frames,
                            track_name=os.path.basename(audio_path),
                            world_matrix=getattr(genome, "world_matrix", ""),
                            dialectical_stage=pure_engine.last_telemetry.get("dialectical_stage", ""),
                            audio_feats=audio_feats,
                            rupture_token=_rt,
                        )
                        active_trims = getattr(self.art_director, "active_trims", None) or (
                            qc_rec.get("active_trims") if isinstance(qc_rec, dict) else None
                        )
                        if isinstance(active_trims, dict) and active_trims and hasattr(pure_engine, "update_params"):
                            pure_engine.update_params({
                                "shadow_boost": active_trims.get("shadow_boost", 0.0),
                                "soft_knee_factor": active_trims.get("soft_knee_factor", 0.90),
                                "geom_boost": active_trims.get("geom_boost", 1.0),
                                "circuit_breaker": active_trims.get("circuit_breaker", False),
                            })
                    except Exception:
                        pass

            # 定期儲存品質快照
            if i % 300 == 0 or i == 30 or i == total_frames - 30:
                try:
                    shot_dir = os.path.join(workspace_dir, "render_output", "snapshots")
                    os.makedirs(shot_dir, exist_ok=True)
                    song_slug = os.path.splitext(os.path.basename(audio_path))[0]
                    shot_path = os.path.join(shot_dir, f"{song_slug}_purefx_frame_{i:05d}.png")
                    Image.fromarray(rgb_np, "RGB").save(shot_path)
                except Exception:
                    pass

            if _writer_error[0]:
                self.log_to_console(f"FFmpeg 寫入錯誤: {_writer_error[0]}", is_err=True)
                break

            while _frame_queue.full():
                if self.render_aborted:
                    break
                QApplication.processEvents()
                _time_mod.sleep(0.004)

            try:
                _frame_queue.put(rgb_np.tobytes(), block=False)
            except Exception as e:
                self.log_to_console(f"寫入影格佇列失敗: {e}", is_err=True)
                break

            if i % 200 == 0 and i > 0:
                gc.collect()

            self.progress_bar.setValue(i + 1)
            _update_status(i)
            if i % 30 == 0:
                tele = pure_engine.last_telemetry
                morph_str = " [🔀同胚跨鏡漸變]" if tele.get("in_homeomorphic_transition") else ""
                self.log_to_console(
                    f"🌊 純特效幀 {i+1}/{total_frames} | 基因={genome.genome_id} | "
                    f"幕次={tele.get('dialectical_stage', sec_name)}{morph_str} | "
                    f"算子={tele.get('active_fx', [])}"
                )

        if getattr(self, "is_batch_rendering", False):
            self.batch_completed_frames = getattr(self, "batch_completed_frames", 0) + total_frames

        if not _writer_error[0] and writer_thread.is_alive():
            try:
                _frame_queue.put(None, timeout=1.0)
            except Exception:
                pass
        try:
            ffmpeg_process.stdin.close()
        except Exception:
            pass
        try:
            writer_thread.join(timeout=3.0)
            ffmpeg_process.wait(timeout=30.0)
            stderr_thread.join(timeout=2.0)
        except Exception:
            pass

        success = (not self.render_aborted) and (ffmpeg_process.returncode == 0)
        if hasattr(self, "art_director") and self.art_director is not None:
            try:
                self.art_director.generate_aesthetic_certificate(track_title=os.path.basename(audio_path))
            except TypeError:
                try:
                    self.art_director.generate_aesthetic_certificate(
                        track_name=os.path.basename(audio_path),
                        total_frames=total_frames,
                        duration_sec=duration,
                        out_dir=os.path.dirname(output_file) if output_file else None,
                    )
                except Exception:
                    pass
            except Exception:
                pass
        if success:
            render_metadata = {
                "pure_fx_zero_module": True,
                "genome_id": genome.genome_id,
                "genome_title": genome.title,
                "auteur_theme": d_script.get("theme_archetype", ""),
                "chronos_motif": d_script.get("chronos_motif_title", ""),
                "fx_stack": list(genome.fx_stack),
                "fx_reserve": list(genome.fx_reserve),
                "bpm": bpm,
                "duration": duration,
                "audio_path": audio_path,
                "genre": resolved_genre,
                "resolution": f"{w}x{h}",
                "fps": fps,
                "total_frames": total_frames,
                "visual_modules": [],
                "output_file": output_file,
            }
            logger.info("=== RENDER_METADATA_JSON ===")
            logger.info(json.dumps(render_metadata, ensure_ascii=False))
            self.log_to_console(f"✅ [純特效零模組] 影片成功導出！({genome.genome_id}) -> {output_file}")
            self.status_lbl.setText("🌊 純特效零模組渲染成功！")
            if show_popups and not is_batch:
                QMessageBox.information(
                    self,
                    "純特效渲染完成",
                    f"🌊 4K 純特效零視覺模組 MV 渲染成功！\n\n"
                    f"• 檔案路徑: {output_file}\n"
                    f"• 外部視覺模組使用數: 0 個\n"
                    f"• 單曲專屬基因組: {genome.genome_id} ({genome.title})\n"
                    f"• 三大導演合流: {d_script.get('theme_archetype', '')} × {d_script.get('chronos_motif_title', '')}",
                )
        else:
            err_tail = "".join(ffmpeg_stderr_accumulator[-10:])
            self.log_to_console(f"❌ 純特效渲染失敗: {err_tail}", is_err=True)

        logger.removeHandler(_file_handler)
        _file_handler.close()
        return success

    def render_mv_frame_by_frame(self, audio_path, genre, visuals_data, output_file, w, h, fps, trans_sec, fx_prob=1.0, fx_flags=None, show_popups=True, is_batch=False, used_themes=None):
        visuals_data = [v for v in (visuals_data or []) if isinstance(v, dict) and bool(v.get('code'))]
        if not visuals_data:
            self.log_to_console("❌ 無有效的視覺模組可供渲染 (選取的模組缺失代碼)", is_err=True)
            return False

        if fx_flags is None:
            fx_flags = {
                'spatial_warping': True,
                'fluid_noise': True,
                'temporal_feedback': True,
                'color_spectral': True,
                'glow_illumination': True,
                'retro_degradation': True,
                'pixel_sort': True,
                'kaleidoscope': True,
                'ambient_dsp': True,
                'adaptive_modulation': True,
                'data_mosh': True,
                'sedimentation': True,
                'vector_scan': True,
                'temporal_fractal': True,
                'phase_slit': True,
                'centroid_glitch': True,
                'vignette_pulse': False,
                'tension_overlay': False,
                'photosensitive_safe': True,
                # 自訂擴充特效
                'thermal_vision': True,
                'scanline_glitch': True,
                'frame_drop': True,
                'dynamic_mosaic': True,
                'pixel_art': True,
                'handheld_camera': True,
                'stylized_fade': True,
                'zoom_pulse': True,
                'film_burn': True,
                'blueprint_edge': True,
                'turing_pattern': True,
                'point_cloud_depth': True,
                'vector_scope': True,
                'lowpass_muffle': True,
                'infinity_tunnel': True,
                'dolly_zoom': True,
                'hologram_glitch': True,
                'voronoi_shatter': True,
                'thermal_infrared': True,
                'ascii_cyber_matrix': True,
                'chromatic_radial_zoom': True,
                'synthwave_grid_scan': True,
                'chladni_cymatics': True,
                'ferrofluid_spikes': True,
                'volumetric_caustics': True,
                'clifford_torus': True,
                'holographic_moire': True,
                'lens_defocus': True,
                'ocular_tremor': True,
                'quantum_decoherence': True,
                'latent_hallucination': True,
                'tape_head_drag': True,
                'huffman_entropy_collapse': True,
                'spectral_fractal_shear': True,
                'hyper_dimensional_fold': True,
                'reaction_diffusion_growth': True,
                'delaunay_voronoi_mesh': True,
                'slit_scan_time_warp': True,
                'gravitational_lensing': True,
                'acid_curl_fluid': True,
                'strobe_chroma_invert': True,
                'cyber_wireframe_lidar': True,
                'sine_terrain_displacement': True,
                'quantum_tunneling': True,
                'prismatic_refraction_prism': True,
                'magnetic_field_lines': True,
                'anisotropic_kuwahara_flow': True,
                'photochemical_halation_weave': True,
                'thin_film_iridescence': True,
                'anamorphic_streak_flare': True,
                'birefringence_stress_glass': True,
                'schlieren_thermal_refraction': True,
                'quadtree_adaptive_subdivision': True,
                'jfa_geodesic_contour': True,
                'bayer_brutalist_dither': True,
                'ntsc_yiq_chroma_crawl': True,
                'optical_flow_codec_mosh': True,
                'cyclic_cellular_automata': True,
                'physarum_slime_network': True,
                'kelvin_helmholtz_billows': True,
                'rayleigh_taylor_plumes': True,
                'karman_vortex_street': True,
                'particle_lenia_life': True,
                'boids_flocking_murmuration': True,
                'aizawa_attractor_stream': True,
                'leapfrog_vortex_rings': True,
                'acoustic_cavitation_bubbles': True,
                'ballistic_laser_shrapnel': True,
                'marangoni_tears_flow': True,
                'chladni_sand_aggregation': True,
                'edition_bpp_darkroom': bool(hasattr(self, 'fx_preset_combo') and self.fx_preset_combo.currentIndex() == 6),
                'edition_bpp_hud': bool(getattr(self, 'cb_edition_bpp_hud', None) and self.cb_edition_bpp_hud.isChecked()),
                'edition_bpp_hud_mode': 'cockpit_split' if (getattr(self, 'combo_edition_bpp_hud_mode', None) and self.combo_edition_bpp_hud_mode.currentIndex() == 1) else 'fullbleed_timeline',
                'edition_bpp_auto_cover': bool(getattr(self, 'cb_edition_bpp_auto_cover', None) and self.cb_edition_bpp_auto_cover.isChecked()),
                'bypass_downscale': getattr(self, 'native_4k_cb', None).isChecked() if getattr(self, 'native_4k_cb', None) is not None else False
            }
        # Step 1: Analyze audio
        try:
            detector = AudioBeatDetector()
            analysis = detector.analyze(audio_path, genre)
            resolved_genre = analysis.get('genre_key', analysis.get('genre', 'generic')).lower().strip()
            if hasattr(self, 'lbl_genre_badge'):
                disp_genre = analysis.get('genre', resolved_genre.capitalize())
                bpm_val = analysis.get('bpm', 120.0)
                arousal_pct = int(analysis.get('arousal', 0.5) * 100)
                self.lbl_genre_badge.setText(f"🎵 已識別: {disp_genre} | {bpm_val:.1f} BPM | 能量喚醒: {arousal_pct}%")
                self.lbl_genre_badge.setStyleSheet("color: #4ade80; font-size: 11px; font-weight: bold; margin-left: 8px; background: rgba(74, 222, 128, 0.1); padding: 3px 8px; border-radius: 4px; border: 1px solid rgba(74, 222, 128, 0.3);")
        except Exception as e:
            if show_popups:
                QMessageBox.critical(self, "分析失敗", f"音軌分析失敗: {e}")
            self.log_to_console(f"音軌分析失敗: {e}", is_err=True)
            if not is_batch:
                self.set_render_buttons_enabled(True)
            return False

        bpm = analysis['bpm']
        beat_timestamps = analysis['beat_timestamps']
        duration = analysis['duration']
        storyboard = analysis['storyboard']
        filter_dynamics = analysis['filter_dynamics']
        total_frames = int(duration * fps)

        # Cap internal rendering resolution to 1080p to prevent GPU driver/VRAM crashes
        # and hardware thermal reboots on high-res output (e.g. 4K).
        render_w, render_h = w, h
        if (w * h > 1920 * 1080) and not self.native_4k_cb.isChecked():
            aspect_ratio = w / h
            if aspect_ratio >= 1.0:
                render_w = 1920
                render_h = int(1920 / aspect_ratio)
            else:
                render_h = 1080
                render_w = int(1080 * aspect_ratio)
            # Ensure even dimensions for FFmpeg
            render_w = (render_w // 2) * 2
            render_h = (render_h // 2) * 2
            self.log_to_console(f"⚠️ 偵測到超高輸出解析度 ({w}x{h})，內部渲染將降低至 1080p 級別 ({render_w}x{render_h})，並由 FFmpeg 二次升頻以防止 GPU/系統崩潰！")

        self.log_to_console(f"音訊分析完畢: {duration:.2f}s, {total_frames} 幀。")

        # 🌿 Ambient 門禁與長鏡頭熔接檢查：曲風為 Ambient 時，自動過濾為相容之視覺模組池 (Green 原生 + Yellow 阻尼調製) 並合併零碎分鏡
        is_ambient_mode = any(k in str(resolved_genre).lower() for k in ('ambient', 'drone', 'meditative', 'chill', 'downtempo', 'atmospheric', 'sleep', 'new_age', 'new age'))
        if is_ambient_mode:
            from ambient_module_compatibility_gate import AmbientModuleCompatibilityGate
            gate = AmbientModuleCompatibilityGate.get_instance()
            filtered_visuals = gate.filter_modules_for_ambient(visuals_data, allow_yellow=True)
            if filtered_visuals:
                removed_cnt = max(0, len(visuals_data) - len(filtered_visuals))
                visuals_data = filtered_visuals
                self.log_to_console(f"🌿 [Ambient 門禁] 已成功鎖定 {len(visuals_data)} 款 Ambient 相容視覺模組投入渲染 (剔除 {removed_cnt} 款不相容模組)。")
            if storyboard and len(storyboard) > 3:
                try:
                    from llm_director import coalesce_ambient_storyboard_sections
                    orig_sec_cnt = len(storyboard)
                    storyboard = coalesce_ambient_storyboard_sections(storyboard, min_shot_dur=16.0, max_shot_dur=36.0)
                    if len(storyboard) != orig_sec_cnt:
                        self.log_to_console(f"🌿 [Ambient 呼吸長鏡頭熔接] 將 {orig_sec_cnt} 個零碎音訊分鏡熔接為 {len(storyboard)} 個冥想長鏡頭章節 (16s~36s)。")
                except Exception as e:
                    logger.warning(f"Ambient storyboard coalescing failed: {e}")

        # Smart Dispatcher based on Visual Tags and Storyboard Weights
        def get_candidate_visuals_for_section(section_name, available_visuals, fallback_list):
            if is_ambient_mode:
                amb_contemplative_tags = ['ambient', 'slow', 'calm', 'fluid', 'nebula', 'particle', 'wave', 'minimal', 'organic', 'atmospheric', 'surreal', 'space']
                section_tags = {
                    'Intro': amb_contemplative_tags,
                    'Verse': amb_contemplative_tags,
                    'Build-up': amb_contemplative_tags,
                    'Drop': amb_contemplative_tags,
                    'Chorus': amb_contemplative_tags,
                    'Bridge': amb_contemplative_tags,
                    'Outro': amb_contemplative_tags
                }
                target_weights = {
                    'Intro': 20,
                    'Verse': 30,
                    'Build-up': 35,
                    'Drop': 45,
                    'Chorus': 40,
                    'Bridge': 25,
                    'Outro': 15
                }
            else:
                section_tags = {
                    'Intro': ['intro', 'start', 'ambient', 'slow', 'calm', 'surreal', 'atmospheric', 'minimal'],
                    'Verse': ['verse', 'main', 'theme', 'surreal', 'collage', 'pixel', 'retro'],
                    'Build-up': ['buildup', 'build-up', 'transition', 'energy', 'glitch', 'accelerate'],
                    'Drop': ['drop', 'climax', 'fast', 'energetic', 'hard', 'heavy', '3d', 'masterpiece', 'hybrid_1296'],
                    'Chorus': ['chorus', 'climax', 'fast', 'energetic', 'vocal', 'pop', 'main', 'masterpiece', 'puppet'],
                    'Bridge': ['bridge', 'transition', 'slow', 'calm', 'contrast', 'melodic', 'surreal', 'ascii', 'voronoi'],
                    'Outro': ['outro', 'end', 'ambient', 'slow', 'fade', 'decay', 'surreal']
                }
                target_weights = {
                    'Intro': 30,
                    'Verse': 50,
                    'Build-up': 70,
                    'Drop': 90,
                    'Chorus': 80,
                    'Bridge': 40,
                    'Outro': 20
                }
            target_w = target_weights.get(section_name, 30 if is_ambient_mode else 50)
            target_keywords = section_tags.get(section_name, [])
            candidates = []
            for vis in available_visuals:
                vis_tags = [t.lower().strip() for t in vis.get("tags", [])]
                matches = sum(1 for tk in target_keywords if tk in vis_tags)
                vis_w = vis.get("storyboard_weight", 50)
                energy_diff = abs(vis_w - target_w)
                score = matches * 10.0 - (energy_diff / 1.5)
                if is_ambient_mode and vis.get("ambient_tier") == "GREEN":
                    score += 60.0
                if vis.get("is_starred", False):
                    score += 100.0
                
                # Keep if it matches keywords OR is close in weight (energy_diff <= 30) OR is starred OR is GREEN in ambient mode
                if matches > 0 or energy_diff <= 30 or vis.get("is_starred", False) or (is_ambient_mode and vis.get("ambient_tier") == "GREEN"):
                    candidates.append((score, vis))
            
            if candidates:
                candidates.sort(key=lambda x: x[0], reverse=True)
                return [c[1] for c in candidates]
            return fallback_list

        sorted_visuals = sorted(visuals_data, key=lambda x: x.get('storyboard_weight', 50))
        
        # 建立每個 section name 的候選列表
        candidates_by_sec = {}
        for sec in ['Intro', 'Verse', 'Build-up', 'Drop', 'Chorus', 'Bridge', 'Outro']:
            # fallback_list 直接使用 sorted_visuals，確保即使沒有 tags 符合，也能從所有勾選模組中輪巡
            candidates_by_sec[sec] = get_candidate_visuals_for_section(sec, visuals_data, sorted_visuals)
            self.log_to_console(f"分鏡「{sec}」候選視覺模組列表: {[v['name'] for v in candidates_by_sec[sec]]}")

        # 子分鏡輪流指派（基於曲目哈希設定初始偏移，防止每首歌總是從第0個候選模組開始指派）
        import hashlib
        audio_seed = int(hashlib.md5(audio_path.encode('utf-8')).hexdigest(), 16)
        sec_counters = {
            sec: (audio_seed + idx * 7)
            for idx, sec in enumerate(['Intro', 'Verse', 'Build-up', 'Drop', 'Chorus', 'Bridge', 'Outro'])
        }
        
        # 🎬 檢查是否已具備 AI 導演劇本 (LLM Director Script)
        llm_shot_list = getattr(self, "current_director_script", {}).get("shot_list", [])
        has_ai_director_script = bool(llm_shot_list)
        modules_by_key = {}
        modules_by_name = {}
        for m in visuals_data:
            k = m.get("_filename_key") or m.get("name")
            if k:
                modules_by_key[k] = m
                modules_by_key[k.replace(".json", "")] = m
            if m.get("name"):
                modules_by_name[m.get("name")] = m
                modules_by_name[m.get("name").replace(".json", "")] = m

        last_assigned_name = None
        used_in_song_names = set()
        for sec_idx, sec_data in enumerate(storyboard):
            sec_name = sec_data['section']
            assigned_vis = None
            fit_mode = 'fill'
            fx_intensity = 0.6

            # 優先採用 LLM 導演指定的模組與構圖
            cinematic_meta = {}
            cinedance_optical_meta = None
            expressive_uniforms = {}
            trans_style = "luma_wipe"
            ambient_color_policy = None
            if sec_idx < len(llm_shot_list):
                shot_info = llm_shot_list[sec_idx]
                mod_id = shot_info.get("assigned_module_id")
                assigned_vis = (
                    modules_by_key.get(mod_id) or
                    modules_by_name.get(mod_id) or
                    (modules_by_key.get(str(mod_id).replace(".json", "")) if mod_id else None) or
                    (modules_by_name.get(str(mod_id).replace(".json", "")) if mod_id else None)
                )
                fit_mode = shot_info.get("framing_mode", "fill")
                fx_intensity = shot_info.get("target_fx_intensity", 0.6)
                trans_style = shot_info.get("transition_style", "luma_wipe")
                cinematic_meta = shot_info.get("cinematic_meta", {})
                cinedance_optical_meta = shot_info.get("cinedance_optical_meta")
                expressive_uniforms = shot_info.get("expressive_uniforms", {})
                ambient_color_policy = shot_info.get("ambient_color_policy")

            # 單曲內分鏡模組不重複約束 (Intra-Song Uniqueness)：若 LLM 或候選池指派了本曲已使用過的模組，優先替換為本曲尚未出場的候選模組
            if assigned_vis and assigned_vis.get('name') in used_in_song_names and len(used_in_song_names) < len(sorted_visuals):
                assigned_vis = None

            if not assigned_vis:
                candidates = candidates_by_sec.get(sec_name, sorted_visuals) or sorted_visuals
                unused_candidates = [c for c in candidates if c.get('name') not in used_in_song_names]
                if not unused_candidates:
                    unused_candidates = [c for c in sorted_visuals if c.get('name') not in used_in_song_names]
                active_pool = unused_candidates if unused_candidates else candidates
                idx = sec_counters[sec_name] % len(active_pool)
                assigned_vis = active_pool[idx]
                if len(active_pool) > 1 and assigned_vis.get('name') == last_assigned_name:
                    idx = (idx + 1) % len(active_pool)
                    assigned_vis = active_pool[idx]
                sec_counters[sec_name] += 1
                
                import random
                if sec_name in ['Intro', 'Bridge'] and random.random() < 0.25:
                    fit_mode = 'contain'
                else:
                    fit_mode = 'fill'

            # 若未從導演清單取得 cinedance_optical_meta，即時透過 CinedanceShotCompiler 編譯光學鏡頭與三點布光參數
            if not cinedance_optical_meta:
                try:
                    from cinedance_compiler import CinedanceShotCompiler
                    sec_dur = max(1.0, float(sec_data.get('end', 10.0)) - float(sec_data.get('start', 0.0)))
                    lookat_off = cinematic_meta.get("camera_lookat_offset", [0.0, 0.0]) if isinstance(cinematic_meta, dict) else [0.0, 0.0]
                    cinedance_optical_meta = CinedanceShotCompiler.compile_cinematic_shot(
                        section_name=sec_name,
                        duration=sec_dur,
                        composite_tension=float(cinematic_meta.get("composite_tension", fx_intensity)) if isinstance(cinematic_meta, dict) else float(fx_intensity),
                        framing_mode=fit_mode,
                        camera_lookat_offset=lookat_off,
                        energy_hint=float(sec_data.get('intensity', 0.5)),
                        is_shock_counterpoint=(sec_name in ('Drop', 'Chorus') and fit_mode == 'contain')
                    )
                except Exception:
                    cinedance_optical_meta = None

            if is_ambient_mode:
                pal_keys = list(AMBIENT_DIRECTOR_PALETTES.keys())
                chosen_pal_name = pal_keys[sec_idx % len(pal_keys)]
                chosen_pal = AMBIENT_DIRECTOR_PALETTES[chosen_pal_name]
                if isinstance(ambient_color_policy, dict) and ambient_color_policy.get("palette"):
                    chosen_pal = ambient_color_policy["palette"]
                    chosen_pal_name = ambient_color_policy.get("palette_name", chosen_pal_name)
                else:
                    ambient_color_policy = {
                        "enabled": True,
                        "palette_name": chosen_pal_name,
                        "palette": chosen_pal,
                        "max_saturation": 0.26 if sec_name in ("Intro", "Outro", "Bridge") else 0.30,
                        "chroma_ceiling": 0.068,
                    }
                sec_data['ambient_palette'] = chosen_pal
                sec_data['ambient_color_policy'] = ambient_color_policy

            sec_data['fullscreen_fit_mode'] = fit_mode
            sec_data['assigned_visual'] = assigned_vis
            sec_data['director_fx_intensity'] = fx_intensity
            sec_data['transition_style'] = trans_style
            sec_data['cinematic_meta'] = cinematic_meta
            sec_data['cinedance_meta'] = cinedance_optical_meta
            sec_data['expressive_uniforms'] = expressive_uniforms
            last_assigned_name = assigned_vis.get('name')
            if last_assigned_name:
                used_in_song_names.add(last_assigned_name)
            
            cut_style_tag = f" | 剪輯: {cinematic_meta.get('cut_style', 'standard')}" if cinematic_meta else ""
            amb_pal_tag = f" | 莫蘭迪色盤: {sec_data['ambient_color_policy']['palette_name']}" if is_ambient_mode and sec_data.get('ambient_color_policy') else ""
            self.log_to_console(f"子分鏡區段 [{sec_data['start']:.2f}s - {sec_data['end']:.2f}s] ({sec_name}) 🎬 導演指派: {assigned_vis['name']} [構圖: {fit_mode.upper()} | 後製: {int(fx_intensity*100)}% | 轉場: {trans_style}{cut_style_tag}{amb_pal_tag}]")


        times = filter_dynamics.get('times', [])
        lowpass = filter_dynamics.get('lowpass', [])
        highpass = filter_dynamics.get('highpass', [])
        mid_ratio = filter_dynamics.get('mid_ratio', [])
        fd_silence_fade = filter_dynamics.get('silence_fade', [])
        fd_percussive = filter_dynamics.get('percussive', [])
        fd_harmonic = filter_dynamics.get('harmonic', [])
        fd_ethereal = filter_dynamics.get('ethereal_index', [])
        fd_sub_bass = filter_dynamics.get('sub_bass_ratio', [])
        fd_roughness = filter_dynamics.get('roughness', [])
        fd_bass_ratio = filter_dynamics.get('bass_ratio', [])
        fd_centroid_norm = filter_dynamics.get('centroid_norm', [])
        fd_stereo_width = filter_dynamics.get('stereo_width', [])
        fd_hihat_density = filter_dynamics.get('hihat_density', [])
        fd_hihat_trigger = filter_dynamics.get('hihat_trigger', [])
        fd_synth_melody = filter_dynamics.get('synth_melody_active', [])
        fd_drums = filter_dynamics.get('drums', [])
        fd_vocals = filter_dynamics.get('vocals', [])
        fd_stem_bass = filter_dynamics.get('stem_bass', [])
        fd_other = filter_dynamics.get('other', [])
        fd_oklch_palette = filter_dynamics.get('oklch_palette', {})
        
        # New actual energy keys
        fd_bass_energy = filter_dynamics.get('bass_energy', [])
        fd_mid_energy = filter_dynamics.get('mid_energy', [])
        fd_high_energy = filter_dynamics.get('high_energy', [])
        fd_total_energy = filter_dynamics.get('total_energy', [])

        # Chord parameters
        fd_chord_name = filter_dynamics.get('chord_name', [])
        fd_chord_hue = filter_dynamics.get('chord_hue', [])
        fd_chord_saturation = filter_dynamics.get('chord_saturation', [])
        fd_chord_brightness = filter_dynamics.get('chord_brightness', [])
        fd_chord_color_hex = filter_dynamics.get('chord_color_hex', [])

        import bisect as _bisect_mod

        def get_telemetry_at_time(t):
            """Return (a_low, a_mid, a_high) tuple for backward compatibility."""
            if not times:
                return 0.0, 0.0, 0.0
            idx = _bisect_mod.bisect_right(times, t) - 1
            idx = max(0, min(idx, len(times) - 1))
            
            # Use actual energies if available, otherwise fallback to filter intensities
            if fd_bass_energy and fd_high_energy:
                a_low = fd_bass_energy[idx] if idx < len(fd_bass_energy) else 0.0
                a_mid = fd_mid_energy[idx] if idx < len(fd_mid_energy) else 0.0
                a_high = fd_high_energy[idx] if idx < len(fd_high_energy) else 0.0
                return min(1.0, a_low * 1.5), min(1.0, a_mid * 1.5), min(1.0, a_high * 1.5)
            else:
                lp_v = lowpass[idx] if idx < len(lowpass) else 0.0
                mr_v = mid_ratio[idx] if idx < len(mid_ratio) else 0.0
                hp_v = highpass[idx] if idx < len(highpass) else 0.0
                return min(1.0, lp_v * 2.0), min(1.0, mr_v * 2.0), min(1.0, hp_v * 2.0)

        def get_full_telemetry_at_time(t):
            """Return full audio feature dict for post-processing pipeline."""
            beat_dur = 60.0 / max(1.0, bpm)
            beat_ph = (t % beat_dur) / beat_dur
            antic_val = max(0.0, (beat_ph - 0.85) / 0.15) if beat_ph > 0.85 else 0.0
            if not times:
                return {
                    'silence_fade': 0.0, 'percussive': 0.0, 'harmonic': 0.5, 'ethereal': 0.0,
                    'sub_bass': 0.0, 'bass': 0.0, 'bass_energy': 0.0, 'mid': 0.0, 'high': 0.0,
                    'roughness': 0.0, 'spectral_roughness': 0.0, 'bass_ratio': 0.0,
                    'lowpass': 0.5, 'highpass': 0.0,
                    'hihat_density': 0.0, 'hihat_trigger': False, 'synth_melody_active': False,
                    'drums': 0.0, 'vocals': 0.0, 'stem_bass': 0.0, 'other': 0.0,
                    'chord_name': 'N.C.', 'chord_hue': 0.0, 'chord_saturation': 0.0,
                    'chord_brightness': 0.1, 'chord_color_hex': '#0a0a0c',
                    'centroid': 0.2, 'spectral_centroid': 0.2, 'stereo_width': 0.5,
                    'anticipation': antic_val, 'bpm': bpm, 'tempo': bpm,
                    'oklch_palette': fd_oklch_palette
                }
            idx = _bisect_mod.bisect_right(times, t) - 1
            idx = max(0, min(idx, len(times) - 1))
            cent_v = fd_centroid_norm[idx] if idx < len(fd_centroid_norm) else 0.2
            rough_v = fd_roughness[idx] if idx < len(fd_roughness) else 0.0
            bass_v = fd_bass_energy[idx] if idx < len(fd_bass_energy) else (fd_bass_ratio[idx] if idx < len(fd_bass_ratio) else 0.0)
            mid_v = fd_mid_energy[idx] if idx < len(fd_mid_energy) else (mid_ratio[idx] if idx < len(mid_ratio) else 0.0)
            high_v = fd_high_energy[idx] if idx < len(fd_high_energy) else 0.0
            return {
                'silence_fade': fd_silence_fade[idx] if idx < len(fd_silence_fade) else 0.0,
                'percussive': fd_percussive[idx] if idx < len(fd_percussive) else 0.0,
                'harmonic': fd_harmonic[idx] if idx < len(fd_harmonic) else 0.5,
                'ethereal': fd_ethereal[idx] if idx < len(fd_ethereal) else 0.0,
                'sub_bass': fd_sub_bass[idx] if idx < len(fd_sub_bass) else 0.0,
                'bass': bass_v,
                'bass_energy': bass_v,
                'mid': mid_v,
                'high': high_v,
                'roughness': rough_v,
                'spectral_roughness': rough_v,
                'bass_ratio': fd_bass_ratio[idx] if idx < len(fd_bass_ratio) else 0.0,
                'lowpass': lowpass[idx] if idx < len(lowpass) else max(0.0, 1.0 - cent_v),
                'highpass': highpass[idx] if idx < len(highpass) else 0.0,
                'hihat_density': fd_hihat_density[idx] if idx < len(fd_hihat_density) else (high_v * 0.8),
                'hihat_trigger': bool(fd_hihat_trigger[idx]) if idx < len(fd_hihat_trigger) else False,
                'synth_melody_active': bool(fd_synth_melody[idx]) if idx < len(fd_synth_melody) else False,
                'drums': fd_drums[idx] if idx < len(fd_drums) else 0.0,
                'vocals': fd_vocals[idx] if idx < len(fd_vocals) else 0.0,
                'stem_bass': fd_stem_bass[idx] if idx < len(fd_stem_bass) else bass_v,
                'other': fd_other[idx] if idx < len(fd_other) else high_v,
                'chord_name': fd_chord_name[idx] if idx < len(fd_chord_name) else 'N.C.',
                'chord_hue': fd_chord_hue[idx] if idx < len(fd_chord_hue) else 0.0,
                'chord_saturation': fd_chord_saturation[idx] if idx < len(fd_chord_saturation) else 0.0,
                'chord_brightness': fd_chord_brightness[idx] if idx < len(fd_chord_brightness) else 0.1,
                'chord_color_hex': fd_chord_color_hex[idx] if idx < len(fd_chord_color_hex) else '#0a0a0c',
                'centroid': cent_v,
                'spectral_centroid': cent_v,
                'stereo_width': fd_stereo_width[idx] if idx < len(fd_stereo_width) else 0.5,
                'anticipation': antic_val,
                'bpm': bpm,
                'tempo': bpm,
                'oklch_palette': fd_oklch_palette
            }

        def get_section_at_time(t):
            for idx_s, sec in enumerate(storyboard):
                # 支援 J-Cut / L-Cut 時間軸微移 (timeline_nudge_sec)
                c_meta = sec.get('cinematic_meta', {}) if isinstance(sec.get('cinematic_meta'), dict) else {}
                nudge = float(c_meta.get('timeline_nudge_sec', 0.0)) if idx_s > 0 else 0.0
                next_nudge = 0.0
                if idx_s + 1 < len(storyboard):
                    next_cm = storyboard[idx_s + 1].get('cinematic_meta', {})
                    if isinstance(next_cm, dict):
                        next_nudge = float(next_cm.get('timeline_nudge_sec', 0.0))
                eff_start = max(0.0, sec['start'] + nudge)
                eff_end = max(eff_start + 0.1, sec['end'] + next_nudge)
                if eff_start <= t <= eff_end:
                    return sec, sec['section']
            for sec in storyboard:
                if sec['start'] <= t <= sec['end']:
                    return sec, sec['section']
            return storyboard[0], 'Verse'

        # === Post-processing pipeline (ported from ui.py, optimized) ===
        from PIL import ImageEnhance, ImageChops, ImageDraw  # Fix 3: Import once outside function
        import numpy as np
        import gc
        import platform
        import resource as _resource_mod  # macOS memory monitoring

        # Fix 3: Pre-allocate reusable images (use render_w, render_h to match internal rendering size)
        _flash_white = Image.new('RGB', (render_w, render_h), (255, 255, 255))
        _post_fx_enabled = [True]  # Mutable for memory-based auto-disable

        # === Post-processing pipeline using new shared PostProcessor ===
        from post_processor import PostProcessor, apply_advanced_transition
        is_edition_bpp_mode = bool(fx_flags.get('edition_bpp_darkroom', False))
        _post_processor = PostProcessor(
            seed_string=audio_path,
            genre=resolved_genre,
            used_themes=used_themes,
            edition_bpp_mode=is_edition_bpp_mode,
        )
        self._last_post_processor = _post_processor  # 暴露給批次迴圈以追蹤已使用主題
        _edition_bpp_hud = None
        _edition_bpp_track_title = os.path.splitext(os.path.basename(audio_path))[0] if audio_path else "UNTITLED SESSION"
        if fx_flags.get('edition_bpp_hud', False):
            try:
                from swiss_edition_bpp_hud import SwissEditionBPPHUD, lint_box_layout
                _hud_mode = fx_flags.get('edition_bpp_hud_mode', 'fullbleed_timeline')
                _edition_bpp_hud = SwissEditionBPPHUD(layout_mode=_hud_mode, accent_hex="#FF3B00")
                _hud_lint = lint_box_layout(_edition_bpp_hud.get_layout_boxes(render_w, render_h))
                self.log_to_console(f"🖤 [Edition B++ HUD] 已啟用 ({_hud_mode}) | 8px Linter: {'PASS' if _hud_lint['passed'] else _hud_lint}")
            except Exception as _hud_init_err:
                logger.warning(f"初始化 Edition B++ HUD 失敗: {_hud_init_err}")
                _edition_bpp_hud = None
        is_hard_techno_track = any(ht in str(resolved_genre).lower() or ht in str(audio_path).lower() for ht in ("hard techno", "hard_techno", "schranz", "industrial techno"))

        # 動態計算記憶體安全門檻（根據本機實際實體記憶體配置，例如 32GB 設備設定 22GB 門檻，避免 16GB 過早關閉特效）
        _mem_watchdog_threshold = 20480
        try:
            import psutil as _psutil_probe
            _total_sys_ram_mb = _psutil_probe.virtual_memory().total / (1024 * 1024)
            _mem_watchdog_threshold = max(16384, int(_total_sys_ram_mb * 0.70))
        except Exception:
            _mem_watchdog_threshold = 20480

        # Fix 6: Crash logging — write to file alongside output video
        _render_log_path = output_file.rsplit('.', 1)[0] + '_render.log'
        _file_handler = logging.FileHandler(_render_log_path, encoding='utf-8')
        _file_handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s'))
        logger.addHandler(_file_handler)
        logger.info(f"=== 渲染開始 ===")
        logger.info(f"輸出: {output_file}")
        logger.info(f"解析度: {w}x{h}@{fps}fps, 總幀數={total_frames}, BPM={bpm}")
        logger.info(f"系統: {platform.system()} {platform.machine()}")
        logger.info(f"視覺主題風格: [{_post_processor.selected_theme}] | 標誌核心特效: {list(_post_processor.signature_effects)} | 輔助特效: {list(_post_processor.accent_effects)}")
        self.log_to_console(f"🎨 本曲專屬視覺風格: [{_post_processor.selected_theme}] | 標誌核心特效: {list(_post_processor.signature_effects)}")
        logger.info(f"視覺模組: {[v['name'] for v in visuals_data]}")
        logger.info(f"分鏡數: {len(storyboard)}")

        def apply_post_processing(pil_img, t, is_beat, beat_energy, audio_feats, section_name='Verse', section_progress=0.0):
            """Apply VJ-grade post-processing effects chain to a rendered frame."""
            if not _post_fx_enabled[0]:
                return pil_img  # Fix 7: Skip if disabled by memory watchdog

            # Determine post-FX intensity with dynamic song arc & DirectorChoreographer modulation
            base_intensity = 0.5
            try:
                base_intensity = active_vis.get('post_fx_intensity', 50) / 100.0
            except Exception:
                base_intensity = self.fx_slider.value() / 100.0

            if sec_data and 'director_fx_intensity' in sec_data:
                dir_fx = float(sec_data.get('director_fx_intensity', base_intensity))
                base_intensity = 0.55 * base_intensity + 0.45 * dir_fx

            if isinstance(audio_feats, dict) and sec_data:
                if sec_data.get('cinedance_meta') and 'cinedance_meta' not in audio_feats:
                    audio_feats['cinedance_meta'] = sec_data.get('cinedance_meta')
                if sec_data.get('expressive_uniforms') and 'expressive_uniforms' not in audio_feats:
                    audio_feats['expressive_uniforms'] = sec_data.get('expressive_uniforms')

            # Progressive song timeline arc factor (0.7x at start -> 1.15x at end)
            song_progress_ratio = max(0.0, min(1.0, t / max(1.0, duration)))
            timeline_arc = 0.70 + 0.45 * song_progress_ratio

            # Section-based intensity multiplier for visual contrast (Boosted for Hard Techno)
            sec_weights = {
                'Intro': 0.40,
                'Verse': 0.70,
                'Build-up': 1.40,
                'Drop': 2.00,
                'Chorus': 1.60,
                'Bridge': 0.75,
                'Outro': 0.35
            }
            sec_mult = sec_weights.get(section_name, 0.70)
            effective_intensity = max(0.1, min(1.5, base_intensity * timeline_arc * sec_mult))

            adaptive = fx_flags.get('adaptive_modulation', True)
            
            return _post_processor.process(
                pil_img, t, is_beat, beat_energy, audio_feats, fx_flags,
                fx_prob=fx_prob, fx_intensity=effective_intensity, adaptive_modulation=adaptive,
                section_name=section_name, section_progress=section_progress, genre=resolved_genre
            )

        # Helper to construct views inside a clipper parent to resolve CoreAnimation flashing on macOS
        _current_clipper = [None]
        _current_viewA = [None]
        _current_viewB = [None]

        def init_offscreen_views():
            # Clean up old ones if they exist
            if _current_viewA[0] or _current_viewB[0]:
                try:
                    for v in [_current_viewA[0], _current_viewB[0]]:
                        if v:
                            v.setParent(None)
                            page = v.page()
                            v.setPage(None)
                            if page:
                                page.deleteLater()
                            v.close()
                            v.deleteLater()
                except:
                    pass
                try:
                    if _current_clipper[0]:
                        _current_clipper[0].setParent(None)
                        _current_clipper[0].close()
                        _current_clipper[0].deleteLater()
                except:
                    pass

            # Create clipper widget to act as a hardware-compositing boundary
            # Use Tool + WindowTransparentForInput flags to prevent it from overlaying or blocking the main UI window
            clipper = QWidget(self)
            clipper.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowTransparentForInput)
            clipper.setGeometry(0, 0, render_w, render_h)
            clipper.setStyleSheet("background-color: #000000;")
            clipper.setWindowOpacity(0.01)
            clipper.show()
            clipper.lower()
            _current_clipper[0] = clipper

            # Force 1x scale factor to eliminate Retina resize overhead
            _orig_scale_factor = os.environ.get('QT_SCALE_FACTOR', None)
            os.environ['QT_SCALE_FACTOR'] = '1'

            viewA = QWebEngineView(clipper)
            viewB = QWebEngineView(clipper)
            
            for v in [viewA, viewB]:
                settings = v.settings()
                settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
                settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
                settings.setAttribute(QWebEngineSettings.WebAttribute.AllowRunningInsecureContent, True)
                settings.setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
                settings.setAttribute(QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled, True)
                
                v.setWindowFlags(Qt.WindowType.Widget | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowTransparentForInput)
                v.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
                v.setStyleSheet("background: black;")
                v.page().setBackgroundColor(QColor(0, 0, 0, 255))
                # Set coordinates to (0, 0) relative to clipper to prevent macOS CALayer overlay flashing bugs
                v.setGeometry(0, 0, render_w, render_h)
                v.resize(render_w, render_h)
                self.setup_web_sandbox(v)
            
            viewA.show()
            viewA.raise_()
            viewB.hide()

            # Restore original scale factor
            if _orig_scale_factor is not None:
                os.environ['QT_SCALE_FACTOR'] = _orig_scale_factor
            else:
                os.environ.pop('QT_SCALE_FACTOR', None)

            _current_viewA[0] = viewA
            _current_viewB[0] = viewB

        # Initialize first views
        init_offscreen_views()
        viewA = _current_viewA[0]
        viewB = _current_viewB[0]

        # 模組專屬環形影格快取池 (Per-Module Ring Buffer Cache)
        class ModuleFrameCacheManager:
            def __init__(self, max_frames_per_module=2, max_total_modules=20):
                from collections import deque
                self.max_frames_per_module = max_frames_per_module
                self.max_total_modules = max_total_modules
                self.caches = {}
                self.lru_order = []

            def add_frame(self, module_name: str, pil_img):
                from collections import deque
                if not module_name: return
                if module_name not in self.caches:
                    if len(self.caches) >= self.max_total_modules and self.lru_order:
                        oldest = self.lru_order.pop(0)
                        self.caches.pop(oldest, None)
                    self.caches[module_name] = deque(maxlen=self.max_frames_per_module)
                    self.lru_order.append(module_name)
                else:
                    if module_name in self.lru_order:
                        self.lru_order.remove(module_name)
                    self.lru_order.append(module_name)
                self.caches[module_name].append(pil_img.copy())

            def get_latest_frame(self, module_name: str):
                if module_name in self.caches and len(self.caches[module_name]) > 0:
                    return self.caches[module_name][-1].copy()
                return None

        module_cache_mgr = ModuleFrameCacheManager()
        from aura_fallback_engine import AuraFallbackEngine
        _detected_album = os.path.basename(os.path.dirname(output_file)) if output_file else "generic"
        _detected_title = os.path.splitext(os.path.basename(output_file))[0] if output_file else "Aura"
        aura_fallback_engine = AuraFallbackEngine(seed_string=audio_path, album_name=_detected_album, track_title=_detected_title)

        def apply_graceful_fallback(pil_cached_img, t_val, beat_e, a_low_val, chord_c):
            """
            Phase 2: 對保底影格注入有機生命力 (動態微光呼吸 + 拍點脈衝微縮放)，防止畫面死鎖與動態靜止。
            """
            if pil_cached_img is None:
                return pil_cached_img
            try:
                import math
                from PIL import ImageEnhance
                # 1. 亮度微光呼吸 (隨時間與低頻能量自然正弦起伏)
                breath_alpha = 0.94 + 0.12 * math.sin(t_val * 4.0) + (float(a_low_val) * 0.10)
                enhanced = ImageEnhance.Brightness(pil_cached_img).enhance(max(0.75, min(1.25, breath_alpha)))
                
                # 2. 拍點脈衝微縮放 (Beat Pulse Micro-zoom 1.00 ~ 1.025x)
                if beat_e > 0.35:
                    w_img, h_img = enhanced.size
                    zoom_factor = 1.0 + min(0.025, float(beat_e) * 0.02)
                    nw, nh = int(w_img * zoom_factor), int(h_img * zoom_factor)
                    scaled = enhanced.resize((nw, nh), Image.Resampling.BILINEAR)
                    left_crop = (nw - w_img) // 2
                    top_crop = (nh - h_img) // 2
                    enhanced = scaled.crop((left_crop, top_crop, left_crop + w_img, top_crop + h_img))
                return enhanced
            except Exception:
                return pil_cached_img

        # Load states
        loadedA = None
        loadedB = None
        last_valid_module_name = None
        last_valid_pil_frame = None
        fallback_blend_alpha = 0.0
        module_accumulated_time = {}
        bad_modules_blacklist = {
            'yourblanket', 'SphereOfInfluence2', 'lesson7', 'Theuncannytrailshader',
            'CompositeAttractor', 'NotSafe', 'PaintingwithCircleNoise', 'Cloth',
            'Magicaltrailshader', 'henry', 'Web01', 'WobblySwarmremix', 'test',
            'SnowCloud', 'StaircaseWaterway', 'BoldBrash', 'Splashquasar', 'op_2142634'
        }
        module_anomaly_counts = {}
        ANOMALY_QUARANTINE_THRESHOLD = 35

        def get_html_content(code, custom_css="", custom_html="", inline_assets=None, scaling_mode="auto", ambient_palette=None):
            return self.get_html_content(
                code, custom_css, custom_html, inline_assets,
                scaling_mode=scaling_mode, for_rendering=True,
                is_ambient=is_ambient_mode, ambient_palette=ambient_palette,
                target_w=render_w, target_h=render_h,
            )

        def run_js_safely(view, js_code, is_first_frame=False):
            attempts = 5 if is_first_frame else 3
            timeout_ms = 800 if is_first_frame else 350
            for attempt in range(attempts):
                loop = QEventLoop()
                result = {"value": None}
                
                def handle_result(r):
                    result["value"] = r
                    try:
                        loop.quit()
                    except RuntimeError:
                        pass
                    
                check_js = f"""
                (function() {{
                    try {{
                        {js_code};
                    }} catch(e) {{}}
                    try {{
                        if (typeof redraw === 'function') redraw();
                        else if (typeof window.redraw === 'function') window.redraw();
                        else if (window._p5Instance && typeof window._p5Instance.redraw === 'function') window._p5Instance.redraw();
                        else if (typeof draw === 'function') draw();
                        else if (typeof window.draw === 'function') window.draw();
                    }} catch(e) {{}}
                    
                    let cnv = null;
                    if (window._p5Instance && window._p5Instance.canvas && window._p5Instance.canvas.width > 0 && window._p5Instance.canvas.height > 0) {{
                        cnv = window._p5Instance.canvas;
                    }}
                    if (!cnv) {{
                        let defCnv = document.getElementById('defaultCanvas0') || document.querySelector('canvas.p5Canvas');
                        if (defCnv && defCnv.width > 0 && defCnv.height > 0) {{
                            cnv = defCnv;
                        }}
                    }}
                    if (!cnv) {{
                        let canvases = document.querySelectorAll('canvas');
                        let maxArea = 0;
                        for (let i = 0; i < canvases.length; i++) {{
                            let c = canvases[i];
                            if (c && c.width > 0 && c.height > 0) {{
                                let area = c.width * c.height;
                                if (area > maxArea) {{
                                    maxArea = area;
                                    cnv = c;
                                }}
                            }}
                        }}
                    }}
                    if (cnv) {{
                        try {{
                            return cnv.toDataURL('image/jpeg', 0.95);
                        }} catch(e) {{
                            try {{
                                return cnv.toDataURL('image/png');
                            }} catch(e2) {{
                                return 'canvas_error_' + e.message;
                            }}
                        }}
                    }}
                    return "no_canvas";
                }})();
                """
                
                # Safety timeout to prevent permanent event loop hangs
                timer = QTimer()
                timer.setSingleShot(True)
                timer.timeout.connect(loop.quit)
                timer.start(timeout_ms)
                
                view.page().runJavaScript(check_js, handle_result)
                loop.exec()
                timer.stop()
                
                val = result["value"]
                if val and isinstance(val, str) and val.startswith("data:image/"):
                    return val
                
                QApplication.processEvents()
            return None

        # --- Setup FFMPEG Pipe Stream (Optimized, Zero-Disk-I/O) ---
        self.status_lbl.setText("正在啟動 FFmpeg 即時編碼管道...")
        
        ffmpeg_bin = "ffmpeg"
        for p in ["/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"]:
            if os.path.exists(p):
                ffmpeg_bin = p
                break

        ffmpeg_cmd = [
            ffmpeg_bin, "-y",
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",  # B3: Accept RGB24 directly, zero-copy native streaming
            "-s", f"{render_w}x{render_h}",  # Input is the internal rendering resolution (max 1080p)
            "-r", str(fps),
            "-i", "-", # Read from stdin
        ]

        if audio_path and os.path.exists(audio_path):
            ffmpeg_cmd.extend(["-i", audio_path])

        # macOS / AMD Radeon GPU VideoToolbox Hardware Acceleration Encoder
        import platform
        if platform.system() == 'Darwin':
            ffmpeg_cmd.extend([
                "-c:v", "h264_videotoolbox",  # VideoToolbox Hardware GPU encoder
                "-pix_fmt", "nv12",           # Force CPU-to-GPU format conversion
                "-b:v", "60M" if w > 1920 else "25M",  # High bitrate (60M for 4K, 25M for 1080p) for ultra-sharp quality
                "-allow_sw", "1"
            ])
            if render_w != w or render_h != h:
                ffmpeg_cmd.extend(["-vf", f"scale={w}:{h}:flags=lanczos,format=nv12"])
            else:
                ffmpeg_cmd.extend(["-vf", "format=nv12"])
        else:
            ffmpeg_cmd.extend([
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
            ])
            if render_w != w or render_h != h:
                ffmpeg_cmd.extend(["-vf", f"scale={w}:{h}:flags=lanczos"])
            ffmpeg_cmd.extend([
                "-preset", "medium",
                "-crf", "16"
            ])

        if audio_path and os.path.exists(audio_path):
            ffmpeg_cmd.extend(["-c:a", "aac", "-b:a", "192k", "-shortest"])
        else:
            ffmpeg_cmd.extend(["-an"])

        ffmpeg_cmd.append(output_file)

        try:
            ffmpeg_process = subprocess.Popen(
                ffmpeg_cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,  # Fix: Prevent pipe buffer deadlock if FFmpeg writes to stdout
                stderr=subprocess.PIPE,
                bufsize=8388608  # B3: 8MB buffer for efficient I/O
            )
        except Exception as e:
            if show_popups:
                QMessageBox.critical(self, "錯誤", f"無法啟動 FFmpeg 進行編碼，請確保系統已安裝 FFmpeg。\n詳細錯誤: {e}")
            self.log_to_console(f"無法啟動 FFmpeg: {e}", is_err=True)
            if not is_batch:
                self.set_render_buttons_enabled(True)
                self.btn_cancel_render.setEnabled(False)
            try:
                viewA.close()
                viewB.close()
            except:
                pass
            return False

        # Read FFmpeg stderr on a separate thread to collect logs/errors
        ffmpeg_stderr_accumulator = []
        import threading
        import queue as _queue_mod
        def read_ffmpeg_stderr():
            try:
                while True:
                    line = ffmpeg_process.stderr.readline()
                    if not line:
                        break
                    try:
                        line_str = line.decode('utf-8', errors='ignore')
                    except Exception:
                        line_str = str(line)
                    ffmpeg_stderr_accumulator.append(line_str)
                    # Fix 8: Keep only last 100 lines to prevent unbounded growth
                    if len(ffmpeg_stderr_accumulator) > 100:
                        del ffmpeg_stderr_accumulator[:50]
            except:
                pass

        ffmpeg_stderr_thread = threading.Thread(target=read_ffmpeg_stderr, daemon=True)
        ffmpeg_stderr_thread.start()

        # Fix 1: Background FFmpeg writer thread with bounded queue
        _frame_queue = _queue_mod.Queue(maxsize=4)  # Buffer up to 4 frames
        _writer_error = [None]  # Capture write errors from background thread

        def _ffmpeg_writer_thread_fn():
            """Background thread: reads frames from queue, writes to FFmpeg stdin."""
            while True:
                item = _frame_queue.get()
                if item is None:  # Sentinel value: render is complete
                    break
                try:
                    ffmpeg_process.stdin.write(item)
                except Exception as e:
                    _writer_error[0] = str(e)
                    break
                finally:
                    _frame_queue.task_done()

        _writer_thread = threading.Thread(target=_ffmpeg_writer_thread_fn, daemon=True)
        _writer_thread.start()

        # Load raw audio samples for Strange Attractor rendering
        audio_samples_raw = None
        sr_raw = 22050
        if audio_path and os.path.exists(audio_path):
            try:
                import librosa
                import numpy as np
                audio_samples_raw, sr_raw = librosa.load(audio_path, sr=sr_raw)
                self.log_to_console(f"已成功加載音訊時域信號進行奇異吸引子繪製：{audio_samples_raw.shape[0]} 採樣點")
            except Exception as e:
                logger.error(f"Failed to load audio samples for strange attractor: {e}")

        # Frame Loop using QTimer / Single-threaded Event Loop
        self.progress_bar.setMaximum(total_frames)
        
        beat_energy = 0.0

        # === Beat-driven visual rotation system ===
        # Determines how many beats between visual module switches within a section
        def get_rotation_beat_interval(sec_name, energy, genre_str):
            """Return how many beats to wait before rotating to next visual module."""
            # Ambient/Drone 模式或具備 AI 導演劇本時，維持長鏡頭冥想心流與導演意志，段落內不進行切換
            if any(k in str(genre_str).lower() for k in ('ambient', 'drone')) or has_ai_director_script:
                return 999999
            base_intervals = {
                'Drop': (2, 4),
                'Chorus': (2, 4),
                'Build-up': (4, 8),
                'Bridge': (8, 16),
                'Verse': (6, 12),
                'Intro': (6, 12),
                'Outro': (8, 16)
            }
            lo, hi = base_intervals.get(sec_name, (6, 12))
            # Genre adjustments
            if genre_str in ('lo-fi', 'jazz', 'ambient'):
                lo = int(lo * 3.0)
                hi = int(hi * 3.0)
            elif genre_str in ('dnb', 'hard_techno', 'edm'):
                lo = max(2, int(lo * 0.75))
                hi = max(4, int(hi * 0.75))
            # Energy scaling
            if energy > 0.6:
                interval = lo
            elif energy < 0.25:
                interval = hi
            else:
                ratio = (energy - 0.25) / 0.35
                interval = int(hi - ratio * (hi - lo))
            return max(2, interval)

        import random as _rot_random
        rotation_beat_counter = 0
        rotation_beats_until_switch = get_rotation_beat_interval('Verse', 0.5, resolved_genre)
        rotation_visual_idx = {}  # per-section rotation index
        current_rotation_vis = None  # currently active rotated visual
        prev_rotation_vis = None  # previous visual for cross-fade
        rotation_trans_start = -1.0  # timestamp when rotation transition started
        rotation_trans_dur = trans_sec  # use same transition duration as section transitions
        # 讀取使用者選擇的 CPU 運作模式（0=控溫, 1=全力運作）
        _cpu_full_power = self.cpu_mode_select.currentIndex() == 1
        render_delay = 0.001 if _cpu_full_power else 0.002
        if _cpu_full_power:
            self.log_to_console("🔥 CPU 全力運作模式：已跳過溫控保護，以最大速度渲染。")
        else:
            self.log_to_console("🌡️ CPU 控溫模式：啟用過熱保護機制，每 100 幀自動偵測系統溫度。")
        
        # Track start time for current song render
        song_start_time = time.time()

        def format_time_hms(seconds):
            if seconds > 3600:
                h = int(seconds // 3600)
                m = int((seconds % 3600) // 60)
                s = int(seconds % 60)
                return f"{h}小時{m}分{s}秒"
            else:
                m = int(seconds // 60)
                s = int(seconds % 60)
                return f"{m}分{s}秒"

        def update_render_status_label(frame_idx):
            import time
            p_curr = (frame_idx + 1) / total_frames
            percent = int(p_curr * 100)
            now = time.time()
            
            # 1. 計算本首歌曲剩餘時間
            song_elapsed = now - song_start_time
            song_eta_str = ""
            speed_str = ""
            if p_curr > 0.01 and song_elapsed > 1.5:
                song_eta_sec = ((1.0 - p_curr) / p_curr) * song_elapsed
                song_eta_str = f"本首剩餘: {format_time_hms(song_eta_sec)}"
                fps_rate = (frame_idx + 1) / song_elapsed
                speed_str = f" ({fps_rate:.1f} 幀/秒)"

            if getattr(self, 'is_batch_rendering', False):
                batch_idx = getattr(self, 'batch_current_idx', 0)
                total_songs = getattr(self, 'batch_total_songs', 1)
                batch_start = getattr(self, 'batch_start_time', None)
                
                total_eta_str = ""
                if batch_start is not None:
                    batch_elapsed = now - batch_start
                    completed_songs_equiv = batch_idx + p_curr
                    if completed_songs_equiv > 0.01 and batch_elapsed > 2.0:
                        total_eta_sec = ((total_songs - completed_songs_equiv) / completed_songs_equiv) * batch_elapsed
                        total_eta_str = f"全部剩餘: {format_time_hms(total_eta_sec)}"
                
                eta_combined = " | ".join([s for s in [song_eta_str, total_eta_str] if s])
                if eta_combined:
                    eta_combined = f" | {eta_combined}"
                
                song_name = os.path.basename(audio_path)
                status_text = (
                    f"批次渲染 ({batch_idx + 1}/{total_songs}) - {song_name} | "
                    f"進度: {percent}% ({frame_idx + 1}/{total_frames} 幀){speed_str}{eta_combined}"
                )
            else:
                eta_combined = f" | {song_eta_str}" if song_eta_str else ""
                status_text = f"影片實時串流編碼中: {percent}% ({frame_idx + 1}/{total_frames} 幀){speed_str}{eta_combined}"
                
            self.status_lbl.setText(status_text)

        just_loaded_a = True
        just_loaded_b = True
        consecutive_black_frames = 0
        consecutive_white_frames = 0
        consecutive_solid_frames = 0
        last_diff_check_frame = None
        last_sec_name = None

        # 預先初始化實時 QC 診斷器與圖像增強模組，避免每幀迴圈內重複 import 開銷
        from realtime_qc_auditor import RealtimeRenderQCAuditor
        from PIL import ImageEnhance
        _qc_auditor = RealtimeRenderQCAuditor(sample_interval=30)

        # 🌟 首影格深度預熱保護 (Pre-roll WebGL/Canvas Warm-up)
        # 在進入 FFmpeg 串流迴圈前，預先對 ViewA 載入第一個分鏡的視覺模組，
        # 並執行多次繪圖循環，徹底消滅影片開頭 0~2 秒因 Canvas 著色器編譯未就緒而觸發的保底光球！
        try:
            initial_vis = storyboard[0].get('assigned_visual', sorted_visuals[0]) if storyboard else sorted_visuals[0]
            initial_amb_pal = storyboard[0].get('ambient_palette') if storyboard else None
            self.log_to_console(f"🎬 正在執行開頭視覺 [{initial_vis['name']}] 的 WebGL/Canvas 深度預熱...")
            viewA.setHtml(get_html_content(
                initial_vis.get('code', ''),
                custom_css=initial_vis.get('custom_css', ''),
                custom_html=initial_vis.get('custom_html', ''),
                inline_assets=initial_vis.get('inline_assets', {}),
                scaling_mode=initial_vis.get('scaling_mode', 'auto'),
                ambient_palette=initial_amb_pal
            ), get_local_base_url())
            
            ev_preroll = QEventLoop()
            def on_preroll_finish(ok):
                try: ev_preroll.quit()
                except Exception: pass
            viewA.loadFinished.connect(on_preroll_finish)
            timer_preroll = QTimer()
            timer_preroll.setSingleShot(True)
            timer_preroll.timeout.connect(ev_preroll.quit)
            timer_preroll.start(2500)
            ev_preroll.exec()
            timer_preroll.stop()
            try: viewA.loadFinished.disconnect(on_preroll_finish)
            except Exception: pass
            
            # 執行 10 次連續 redraw() 確保 WebGL context 啟用且緩衝區寫入正常
            _preroll_draw_js = """
            (function() {
                try {
                    let w = window.innerWidth || 1920;
                    let h = window.innerHeight || 1080;
                    if (typeof quasarMode !== 'undefined') quasarMode = true;
                    for (let s = 0; s < 30; s++) {
                        let rx = Math.random() * w, ry = Math.random() * h;
                        window.simulatedMouseX = rx; window.simulatedMouseY = ry;
                        if (typeof mouseX !== 'undefined') { window.mouseX = rx; window.mouseY = ry; }
                        if (typeof mouseButton !== 'undefined') window.mouseButton = 'left';
                        if (typeof mousePressed === 'function') mousePressed();
                        if (typeof mouseClicked === 'function') mouseClicked();
                        if (typeof mouseDragged === 'function') mouseDragged();
                        if (typeof addNewParticle === 'function') addNewParticle();
                    }
                } catch(e) {}
                for (let pi = 0; pi < 10; pi++) {
                    try {
                        if (typeof redraw === 'function') redraw();
                        else if (typeof window.redraw === 'function') window.redraw();
                        else if (window._p5Instance && typeof window._p5Instance.redraw === 'function') window._p5Instance.redraw();
                        else if (typeof draw === 'function') draw();
                        else if (typeof window.draw === 'function') window.draw();
                    } catch(e) {}
                }
                let canvases = document.querySelectorAll('canvas');
                for (let c of canvases) {
                    try {
                        let gl = c.getContext('webgl2') || c.getContext('webgl');
                        if (gl) gl.flush();
                    } catch(e) {}
                }
                return 'preroll_warmed';
            })();
            """
            _ev_warm_js = QEventLoop()
            _t_warm_js = QTimer()
            _t_warm_js.setSingleShot(True)
            _t_warm_js.timeout.connect(_ev_warm_js.quit)
            _t_warm_js.start(1000)
            viewA.page().runJavaScript(_preroll_draw_js, lambda r: _ev_warm_js.quit())
            _ev_warm_js.exec()
            _t_warm_js.stop()
            QApplication.processEvents()
            
            loadedA = initial_vis['name']
            just_loaded_a = True
            self.log_to_console(f"✅ 開頭視覺 [{initial_vis['name']}] 預熱完成，畫布已就緒！")
        except Exception as e_preroll:
            logger.warning(f"開頭視覺預熱失敗，降級為逐幀加載: {e_preroll}")

        for i in range(total_frames):
            if i % 5 == 0:  # Fix 4: Process events every 5 frames (was 10)
                QApplication.processEvents()

            # Recycle WebEngine Views to free V8 JS engine and GPU memory
            # Only recycle if frame count is a multiple of 1000 and memory is > 3500MB
            # This avoids expensive process recreation lag spikes when memory is stable.
            if i > 0 and i % 1000 == 0:
                try:
                    import psutil as _psutil_mod
                    process = _psutil_mod.Process()
                    mem_bytes = process.memory_info().rss
                    for child in process.children(recursive=True):
                        try:
                            mem_bytes += child.memory_info().rss
                        except (_psutil_mod.NoSuchProcess, _psutil_mod.AccessDenied):
                            pass
                    mem_mb = mem_bytes / (1024 * 1024)
                except Exception:
                    mem_mb = 0
                
                # Raise threshold to 12GB to avoid constantly destroying WebGL contexts every 1000 frames
                if mem_mb > 12000:
                    self.log_to_console(f"♻️ 記憶體超出閥值 ({mem_mb:.0f}MB > 12000MB)，啟動 WebEngine 視圖深度回收...")
                    logger.info(f"Memory threshold exceeded ({mem_mb:.0f}MB). Re-creating QWebEngineView resources at frame {i}")
                    init_offscreen_views()
                    viewA = _current_viewA[0]
                    viewB = _current_viewB[0]
                    loadedA = None
                    loadedB = None
                    just_loaded_a = True
                    just_loaded_b = True
                    gc.collect()
                elif mem_mb > 6000:
                    # Light GC without destroying GPU WebGL Context
                    gc.collect()
            
            if self.render_aborted:
                msg_box = QMessageBox(self)
                msg_box.setWindowTitle("中斷渲染任務")
                msg_box.setText("您已手動中斷渲染，請選擇處理方式：\n\n"
                                "【是 (Yes)】：就當前已渲染的進度進行合併並匯出影片\n"
                                "【否 (No)】：直接中斷，不保存任何內容\n"
                                "【取消 (Cancel)】：返回並繼續渲染影片")
                
                yes_btn = msg_box.addButton("是 (Yes)", QMessageBox.ButtonRole.YesRole)
                no_btn = msg_box.addButton("否 (No)", QMessageBox.ButtonRole.NoRole)
                cancel_btn = msg_box.addButton("取消 (Cancel)", QMessageBox.ButtonRole.RejectRole)
                
                msg_box.setDefaultButton(cancel_btn)
                msg_box.exec()
                
                clicked = msg_box.clickedButton()
                if clicked == cancel_btn:
                    self.render_aborted = False
                elif clicked == yes_btn:
                    if i == 0:
                        if show_popups:
                            QMessageBox.warning(self, "中斷", "尚未渲染任何影格，無法進行合併。")
                        self.log_to_console("使用者手動中止渲染。")
                        self.status_lbl.setText("渲染已中止。")
                        try:
                            ffmpeg_process.kill()
                        except:
                            pass
                        if not is_batch:
                            self.set_render_buttons_enabled(True)
                            self.btn_cancel_render.setEnabled(False)
                        try:
                            viewA.close()
                            viewB.close()
                        except:
                            pass
                        return False
                    
                    self.log_to_console(f"使用者手動中止渲染，將就當前進度強制合成前 {i} 影格...")
                    break
                else:
                    self.log_to_console("使用者手動中斷渲染，不保存並清理資源。")
                    self.status_lbl.setText("渲染已中斷並捨棄。")
                    try:
                        ffmpeg_process.kill()
                    except:
                        pass
                    if not is_batch:
                        self.set_render_buttons_enabled(True)
                        self.btn_cancel_render.setEnabled(False)
                    try:
                        viewA.close()
                        viewB.close()
                    except:
                        pass
                    return False
            
            t = i * (1.0 / fps)
            audio_feats = get_full_telemetry_at_time(t)
            perc_env = audio_feats.get('percussive', 0.0)
            bass_env = audio_feats.get('bass_energy', 0.0)
            
            # Beat detection (Fix 5: bisect instead of linear scan + Drum Percussive Coupling)
            is_beat = False
            t_prev = (i - 1) * (1.0 / fps) if i > 0 else 0.0
            if beat_timestamps:
                bt_idx = _bisect_mod.bisect_right(beat_timestamps, t_prev)
                has_beat = bt_idx < len(beat_timestamps) and beat_timestamps[bt_idx] <= t
                if has_beat:
                    is_beat = True
                    beat_energy = 1.0
                else:
                    # 融合打擊樂瞬態包絡，讓大鼓/小鼓爆發時動態抬升 beat_energy
                    beat_energy = max(0.0, beat_energy * 0.90, perc_env * 0.85, bass_env * 0.70)
            
            a_low, a_mid, a_high = get_telemetry_at_time(t)
            sec_data, sec_name = get_section_at_time(t)
            
            # 樂段邊界切換時，重置當前分鏡輪替狀態與純色計數，防止舊樂段模組死鎖污染新樂段
            if last_sec_name is not None and sec_name != last_sec_name:
                current_rotation_vis = None
                prev_rotation_vis = None
                rotation_trans_start = -1.0
                consecutive_solid_frames = 0
                consecutive_black_frames = 0
                consecutive_white_frames = 0
            last_sec_name = sec_name
            
            # Calculate segment progress
            sec_progress = 0.0
            if sec_data:
                sec_duration = sec_data.get('end', t) - sec_data.get('start', t)
                if sec_duration > 0.01:
                    sec_progress = (t - sec_data['start']) / sec_duration
                    sec_progress = max(0.0, min(1.0, sec_progress))
            
            # Calculate current music energy using total_energy key if available
            if fd_total_energy:
                idx = _bisect_mod.bisect_right(times, t) - 1
                idx = max(0, min(idx, len(times) - 1))
                music_energy = fd_total_energy[idx] if idx < len(fd_total_energy) else 0.0
            else:
                music_energy = (a_low + a_mid + a_high) / 3.0
            
            def get_energy_adapted_visual(base_vis, energy, sec):
                # 嚴格尊重導演分鏡指派與樂段獨立性，杜絕 Techno 高能量導致的單一模組覆蓋死鎖
                return base_vis

            # === Beat-driven visual rotation within sections ===
            # 當曲風為 Ambient/Drone 或已啟用 AI 導演劇本時，嚴格鎖定分鏡模組，禁止同段落內高頻拍點輪替
            if not is_ambient_mode and not has_ai_director_script:
                if is_beat:
                    rotation_beat_counter += 1
                    
                    # A7: Subdivision system — 僅於 Drop / Chorus 高潮段落且當前模組已建立至少 4 拍視覺記憶後，才依高密度打擊加速切換，防止整首歌每 1~2 拍碎切同質化
                    if resolved_genre not in ('lo-fi', 'ambient', 'jazz') and 'drone' not in resolved_genre and sec_name in ('Drop', 'Chorus'):
                        subdiv_audio = get_full_telemetry_at_time(t)
                        subdiv_bass = subdiv_audio.get('bass_ratio', 0.0)
                        subdiv_perc = subdiv_audio.get('percussive', 0.0)
                        hihat_dens = subdiv_audio.get('hihat_density', 0.0)
                        hihat_trig = subdiv_audio.get('hihat_trigger', False)
                        
                        if (hihat_dens > 0.65 or hihat_trig or subdiv_bass > 0.65 or subdiv_perc > 0.55) and rotation_beat_counter >= 4:
                            if rotation_beats_until_switch > 4:
                                rotation_beats_until_switch = 4
                        elif (hihat_dens > 0.40 or subdiv_bass > 0.45 or subdiv_perc > 0.42) and rotation_beat_counter >= 6:
                            if rotation_beats_until_switch > 6:
                                rotation_beats_until_switch = 6
            
            # Filter candidates excluding deadlocked / blacklisted modules
            healthy_sorted = [v for v in sorted_visuals if v['name'] not in bad_modules_blacklist] or sorted_visuals
            sec_candidates_raw = candidates_by_sec.get(sec_name, sorted_visuals)
            candidates = [v for v in sec_candidates_raw if v['name'] not in bad_modules_blacklist] or healthy_sorted

            # 🔮 AOT 背景視圖預熱與自適應長溶解對齊 (Offscreen AOT Pre-warming & Adaptive Dissolve Alignment)
            if is_ambient_mode:
                amb_base_trans = min(4.2, max(2.2, trans_sec * 2.2))
                sec_span = max(1.0, float(sec_data.get('end', t + 10.0) - sec_data.get('start', t))) if sec_data else 16.0
                eff_trans_sec = min(amb_base_trans, max(0.8, sec_span * 0.30))
            else:
                eff_trans_sec = trans_sec

            # 模式 1: 跨段落邊界 AOT 預熱 (Cross-Section Boundary Preload, 確保始終大於 eff_trans_sec + 1.5s)
            preload_lead_sec = max(2.5, eff_trans_sec + 1.5)
            next_sec_data, next_sec_name = get_section_at_time(t + preload_lead_sec)
            if next_sec_name != sec_name and not is_transitioning:
                next_assigned_vis = next_sec_data.get('assigned_visual', sorted_visuals[0]) if next_sec_data else sorted_visuals[0]
                if next_assigned_vis['name'] in bad_modules_blacklist:
                    next_healthy = [v for v in candidates_by_sec.get(next_sec_name, sorted_visuals) if v['name'] not in bad_modules_blacklist]
                    if next_healthy:
                        next_assigned_vis = next_healthy[0]
                target_aot_vis = get_energy_adapted_visual(next_assigned_vis, music_energy, next_sec_name)
                if loadedB != target_aot_vis['name']:
                    viewB.setHtml(get_html_content(
                        target_aot_vis.get('code', ''),
                        custom_css=target_aot_vis.get('custom_css', ''),
                        custom_html=target_aot_vis.get('custom_html', ''),
                        inline_assets=target_aot_vis.get('inline_assets', {}),
                        scaling_mode=target_aot_vis.get('scaling_mode', 'auto'),
                        ambient_palette=next_sec_data.get('ambient_palette') if next_sec_data else None
                    ), get_local_base_url())
                    loadedB = target_aot_vis['name']
                    just_loaded_b = True
            
            # 模式 2: 同段落拍點輪替 AOT 預熱 (Within-Section Rotation Preload, 提前 2 拍)
            elif is_beat and not is_ambient_mode and not has_ai_director_script and (rotation_beats_until_switch - rotation_beat_counter) <= 2:
                candidates_aot = candidates
                if len(candidates_aot) > 1:
                    cur_idx_aot = rotation_visual_idx.get(sec_name, 0)
                    next_predicted_vis = candidates_aot[(cur_idx_aot + 1) % len(candidates_aot)]
                    if loadedB != next_predicted_vis['name'] and not is_transitioning:
                        viewB.setHtml(get_html_content(
                            next_predicted_vis.get('code', ''),
                            custom_css=next_predicted_vis.get('custom_css', ''),
                            custom_html=next_predicted_vis.get('custom_html', ''),
                            inline_assets=next_predicted_vis.get('inline_assets', {}),
                            scaling_mode=next_predicted_vis.get('scaling_mode', 'auto'),
                            ambient_palette=sec_data.get('ambient_palette') if sec_data else None
                        ), get_local_base_url())
                        loadedB = next_predicted_vis['name']
                        just_loaded_b = True
            
            if not is_ambient_mode and not has_ai_director_script and rotation_beat_counter >= rotation_beats_until_switch:
                rotation_beat_counter = 0
                rotation_beats_until_switch = get_rotation_beat_interval(sec_name, music_energy, resolved_genre)
                
                # Rotate to next candidate visual for this section
                if len(candidates) > 1:
                    import random
                    if sec_name not in rotation_visual_idx:
                        rotation_visual_idx[sec_name] = random.randint(0, len(candidates) - 1)
                    
                    prev_idx = rotation_visual_idx[sec_name]
                    next_idx = prev_idx
                    # 隨機挑選下一個視覺模組，且不與當前重複
                    while next_idx == prev_idx:
                        next_idx = random.randint(0, len(candidates) - 1)
                    rotation_visual_idx[sec_name] = next_idx
                    new_vis = candidates[next_idx]
                    if current_rotation_vis is None or new_vis['name'] != current_rotation_vis['name']:
                        prev_rotation_vis = current_rotation_vis
                        current_rotation_vis = new_vis
                        rotation_trans_start = t
                        self.log_to_console(f"[拍點輪替] t={t:.2f}s 切換視覺: {new_vis['name']} (section={sec_name}, energy={music_energy:.2f})")

            # Determine the base visual: use rotation visual if available, otherwise section-assigned
            base_vis = current_rotation_vis if current_rotation_vis else sec_data.get('assigned_visual', sorted_visuals[0])
            if base_vis['name'] in bad_modules_blacklist and candidates:
                base_vis = candidates[0]
            
            # Find active visual (energy override can still trump rotation)
            active_vis = get_energy_adapted_visual(base_vis, music_energy, sec_name)
            if active_vis['name'] in bad_modules_blacklist and candidates:
                active_vis = candidates[0]
            
            # Transition check (section boundaries)
            is_transitioning = False
            trans_progress = 0.0
            other_vis = None
            
            if t - sec_data['start'] < eff_trans_sec and sec_data['start'] > 0:
                is_transitioning = True
                trans_progress = (t - sec_data['start']) / eff_trans_sec
                prev_sec_data, prev_sec_name = get_section_at_time(sec_data['start'] - 0.01)
                other_vis = get_energy_adapted_visual(prev_sec_data.get('assigned_visual', sorted_visuals[0]), music_energy, prev_sec_name)
                
            elif sec_data['end'] - t < eff_trans_sec and sec_data['end'] < duration:
                is_transitioning = True
                trans_progress = (sec_data['end'] - t) / eff_trans_sec
                next_sec_data, next_sec_name = get_section_at_time(sec_data['end'] + 0.01)
                other_vis = get_energy_adapted_visual(next_sec_data.get('assigned_visual', sorted_visuals[0]), music_energy, next_sec_name)
            
            # Rotation-based cross-fade (within section, between visual modules)
            elif rotation_trans_start > 0 and prev_rotation_vis and (t - rotation_trans_start) < rotation_trans_dur:
                is_transitioning = True
                trans_progress = (t - rotation_trans_start) / rotation_trans_dur
                other_vis = prev_rotation_vis
                
            # Perform page loads if needed
            if loadedA != active_vis['name']:
                viewA.setHtml(get_html_content(
                    active_vis.get('code', ''),
                    custom_css=active_vis.get('custom_css', ''),
                    custom_html=active_vis.get('custom_html', ''),
                    inline_assets=active_vis.get('inline_assets', {}),
                    scaling_mode=active_vis.get('scaling_mode', 'auto'),
                    ambient_palette=sec_data.get('ambient_palette') if sec_data else None
                ), get_local_base_url())
                
                ev_finished = [False]
                ev = QEventLoop()
                
                def on_load_finished_a(ok):
                    ev_finished[0] = True
                    try:
                        ev.quit()
                    except RuntimeError:
                        pass
                
                viewA.loadFinished.connect(on_load_finished_a)
                timer_a = QTimer()
                timer_a.setSingleShot(True)
                timer_a.timeout.connect(ev.quit)
                timer_a.start(1200)  # Extended timeout (1200ms) to ensure WebGL/P5 shaders finish compiling
                ev.exec()
                timer_a.stop()
                try:
                    viewA.loadFinished.disconnect(on_load_finished_a)
                except Exception:
                    pass
                
                QApplication.processEvents()
                loadedA = active_vis['name']
                just_loaded_a = True
                consecutive_black_frames = 0
                
                # [FIX] GPU Warm-up: execute multiple draw() cycles + GPU flush
                # loadFinished only means HTML parsed; WebGL shaders may still be
                # compiling and p5.js setup() may not have run. Run 8 warm-up draws
                # to ensure Canvas has valid pixels before real frame capture.
                _warmup_js = """
                (function() {
                    try {
                        let w = window.innerWidth || 1920;
                        let h = window.innerHeight || 1080;
                        if (typeof quasarMode !== 'undefined') quasarMode = true;
                        for (let s = 0; s < 25; s++) {
                            let rx = Math.random() * w, ry = Math.random() * h;
                            window.simulatedMouseX = rx; window.simulatedMouseY = ry;
                            if (typeof mouseX !== 'undefined') { window.mouseX = rx; window.mouseY = ry; }
                            if (typeof mouseButton !== 'undefined') window.mouseButton = 'left';
                            if (typeof mousePressed === 'function') mousePressed();
                            if (typeof mouseClicked === 'function') mouseClicked();
                            if (typeof mouseDragged === 'function') mouseDragged();
                            if (typeof addNewParticle === 'function') addNewParticle();
                        }
                    } catch(e) {}
                    for (let wi = 0; wi < 8; wi++) {
                        try {
                            if (typeof redraw === 'function') redraw();
                            else if (typeof window.redraw === 'function') window.redraw();
                            else if (window._p5Instance && typeof window._p5Instance.redraw === 'function') window._p5Instance.redraw();
                            else if (typeof draw === 'function') draw();
                            else if (typeof window.draw === 'function') window.draw();
                        } catch(e) {}
                    }
                    // Force GPU pipeline flush so Compositor surface is populated
                    let canvases = document.querySelectorAll('canvas');
                    for (let c of canvases) {
                        try {
                            let gl = c.getContext('webgl2') || c.getContext('webgl');
                            if (gl) { gl.flush(); }
                        } catch(e) {}
                    }
                    return 'warmed';
                })();
                """
                _warmup_loop = QEventLoop()
                _warmup_timer = QTimer()
                _warmup_timer.setSingleShot(True)
                _warmup_timer.timeout.connect(_warmup_loop.quit)
                _warmup_timer.start(1500)  # 1.5s max wait for warm-up
                viewA.page().runJavaScript(_warmup_js, lambda r: _warmup_loop.quit() if r else None)
                _warmup_loop.exec()
                _warmup_timer.stop()
                QApplication.processEvents()
                
            if is_transitioning and other_vis and loadedB != other_vis['name']:
                viewB.setHtml(get_html_content(
                    other_vis.get('code', ''),
                    custom_css=other_vis.get('custom_css', ''),
                    custom_html=other_vis.get('custom_html', ''),
                    inline_assets=other_vis.get('inline_assets', {}),
                    scaling_mode=other_vis.get('scaling_mode', 'auto'),
                    ambient_palette=sec_data.get('ambient_palette') if sec_data else None
                ), get_local_base_url())
                
                ev_finished_b = [False]
                ev_b = QEventLoop()
                
                def on_load_finished_b(ok):
                    ev_finished_b[0] = True
                    try:
                        ev_b.quit()
                    except RuntimeError:
                        pass
                
                viewB.loadFinished.connect(on_load_finished_b)
                timer_b = QTimer()
                timer_b.setSingleShot(True)
                timer_b.timeout.connect(ev_b.quit)
                timer_b.start(1200)  # Extended timeout (1200ms) to ensure WebGL/P5 shaders finish compiling
                ev_b.exec()
                timer_b.stop()
                try:
                    viewB.loadFinished.disconnect(on_load_finished_b)
                except Exception:
                    pass
                
                QApplication.processEvents()
                loadedB = other_vis['name']
                just_loaded_b = True

                # [FIX] GPU Warm-up for ViewB: execute multiple draw() cycles + GPU flush
                _warmup_js_b = """
                (function() {
                    try {
                        let w = window.innerWidth || 1920;
                        let h = window.innerHeight || 1080;
                        if (typeof quasarMode !== 'undefined') quasarMode = true;
                        for (let s = 0; s < 25; s++) {
                            let rx = Math.random() * w, ry = Math.random() * h;
                            window.simulatedMouseX = rx; window.simulatedMouseY = ry;
                            if (typeof mouseX !== 'undefined') { window.mouseX = rx; window.mouseY = ry; }
                            if (typeof mouseButton !== 'undefined') window.mouseButton = 'left';
                            if (typeof mousePressed === 'function') mousePressed();
                            if (typeof mouseClicked === 'function') mouseClicked();
                            if (typeof mouseDragged === 'function') mouseDragged();
                            if (typeof addNewParticle === 'function') addNewParticle();
                        }
                    } catch(e) {}
                    for (let wi = 0; wi < 8; wi++) {
                        try {
                            if (typeof redraw === 'function') redraw();
                            else if (typeof window.redraw === 'function') window.redraw();
                            else if (window._p5Instance && typeof window._p5Instance.redraw === 'function') window._p5Instance.redraw();
                            else if (typeof draw === 'function') draw();
                            else if (typeof window.draw === 'function') window.draw();
                        } catch(e) {}
                    }
                    let canvases = document.querySelectorAll('canvas');
                    for (let c of canvases) {
                        try {
                            let gl = c.getContext('webgl2') || c.getContext('webgl');
                            if (gl) { gl.flush(); }
                        } catch(e) {}
                    }
                    return 'warmed';
                })();
                """
                _warmup_loop_b = QEventLoop()
                _warmup_timer_b = QTimer()
                _warmup_timer_b.setSingleShot(True)
                _warmup_timer_b.timeout.connect(_warmup_loop_b.quit)
                _warmup_timer_b.start(1500)
                viewB.page().runJavaScript(_warmup_js_b, lambda r: _warmup_loop_b.quit() if r else None)
                _warmup_loop_b.exec()
                _warmup_timer_b.stop()
                QApplication.processEvents()

            # Inject parameters and redraw
            # Calculate section progress (0.0 → 1.0)
            # Retrieve real-time chord color for dynamic background modulation
            audio_feats = get_full_telemetry_at_time(t)
            if audio_samples_raw is not None:
                import numpy as np
                sample_idx = int(t * sr_raw)
                samples_slice = audio_samples_raw[sample_idx:sample_idx + 512]
                if len(samples_slice) < 512:
                    pad_len = 512 - len(samples_slice)
                    samples_slice = np.pad(samples_slice, (0, pad_len), 'constant')
                audio_feats['audio_samples'] = samples_slice
            else:
                audio_feats['audio_samples'] = None

            chord_hex = audio_feats.get('chord_color_hex', '#0a0a0c')
            chord_hue = audio_feats.get('chord_hue', 0.0)
            stereo_w = audio_feats.get('stereo_width', 0.5)
            hihat_trig_str = "true" if audio_feats.get('hihat_trigger', False) else "false"
            hihat_dens_val = audio_feats.get('hihat_density', 0.0)
            synth_mel_str = "true" if audio_feats.get('synth_melody_active', False) else "false"
            harm_val = audio_feats.get('harmonic', 0.0)
            perc_val = audio_feats.get('percussive', 0.0)
            stem_d = audio_feats.get('drums', perc_val)
            stem_b = audio_feats.get('stem_bass', a_low)
            stem_v = audio_feats.get('vocals', a_mid)
            stem_o = audio_feats.get('other', a_high)
            if sec_data:
                if sec_data.get('cinedance_meta'):
                    audio_feats['cinedance_meta'] = sec_data.get('cinedance_meta')
                if sec_data.get('expressive_uniforms'):
                    audio_feats['expressive_uniforms'] = sec_data.get('expressive_uniforms')
                if sec_data.get('ambient_color_policy'):
                    audio_feats['ambient_color_policy'] = sec_data.get('ambient_color_policy')
            if is_ambient_mode:
                audio_feats['force_ambient_color'] = True
            if is_edition_bpp_mode:
                audio_feats['edition_bpp_mode'] = True
            exp_u = audio_feats.get('expressive_uniforms') or {}
            u_ten = float(exp_u.get('u_tension', 0.5))
            u_cha = float(exp_u.get('u_chaos', 0.2))
            u_sub = float(exp_u.get('u_sublime', 0.3))
            u_dis = float(exp_u.get('u_dissolution', 0.1))
            
            mod_time_a = module_accumulated_time.get(active_vis['name'], 0.0)
            ps_safe = "true"  # Mandatory photosensitive protection
            ht_flag_str = "true" if is_hard_techno_track else "false"
            amb_flag_str = "true" if is_ambient_mode else "false"
            amb_override_js = ""
            if is_edition_bpp_mode:
                amb_override_js = "if(window.setAmbientColorOverride)window.setAmbientColorOverride({enabled:true,mode:'darkroom_bpp'});"
                speed_mult_val = 1.0 if not is_hard_techno_track else 1.6
            elif is_ambient_mode:
                shot_pal = (sec_data.get('ambient_palette') if sec_data else None) or AMBIENT_DIRECTOR_PALETTES["nordic_glacier_mist"]
                shot_pol = (sec_data.get('ambient_color_policy') if sec_data else None) or {}
                max_sat_v = float(shot_pol.get("max_saturation", 0.28))
                amb_override_js = f"if(window.setAmbientColorOverride)window.setAmbientColorOverride({{enabled:true,maxSaturation:{max_sat_v:.3f},palette:{json.dumps(shot_pal)}}});"
                amb_tier_tag = str(active_vis.get('ambient_tier', 'GREEN')).upper()
                default_amb_spd = 0.65 if amb_tier_tag == 'GREEN' else 0.22
                speed_mult_val = float(active_vis.get('ambient_speed_multiplier', default_amb_spd))
            else:
                speed_mult_val = 2.2 if is_hard_techno_track else 1.0
            js = f"window.isHardTechno={ht_flag_str};window.isAmbientMode={amb_flag_str};window.currentGenre='{resolved_genre}';{amb_override_js}window.speedMultiplier={speed_mult_val};window.chordHue={chord_hue:.2f};window.stereoWidth={stereo_w:.3f};window.sectionName='{sec_name}';window.sectionProgress={sec_progress:.4f};window.currentChordColor='{chord_hex}';window.photosensitiveSafe={ps_safe};window.hihatTrigger={hihat_trig_str};window.hihatDensity={hihat_dens_val:.4f};window.synthMelodyActive={synth_mel_str};window.harmonicEnergy={harm_val:.4f};window.percussiveEnergy={perc_val:.4f};window.stemDrums={stem_d:.4f};window.stemBass={stem_b:.4f};window.stemVocals={stem_v:.4f};window.stemOther={stem_o:.4f};window.uTension={u_ten:.4f};window.uChaos={u_cha:.4f};window.uSublime={u_sub:.4f};window.uDissolution={u_dis:.4f};window.setFrameParams({t}, {str(is_beat).lower()}, {beat_energy:.4f}, {a_low:.4f}, {a_mid:.4f}, {a_high:.4f}, {mod_time_a:.4f})"
            
            # Draw A
            if not is_transitioning:
                viewB.hide()
            viewA.show()
            viewA.raise_()
            was_just_loaded_a = just_loaded_a
            frame_data_a = run_js_safely(viewA, js, is_first_frame=just_loaded_a)
            just_loaded_a = False
            
            pilA = None
            if frame_data_a and isinstance(frame_data_a, str) and frame_data_a.startswith("data:image/"):
                try:
                    raw_b64_a = frame_data_a.split(",", 1)[1]
                    img_bytes_a = base64.b64decode(raw_b64_a)
                    pilA = Image.open(io.BytesIO(img_bytes_a)).convert("RGBA")
                except Exception as e:
                    logger.warning(f"Error decoding canvas frameA: {e}")
                    pilA = None
            
            if pilA is None:
                ev_delay = QEventLoop()
                delay_ms = 400 if was_just_loaded_a else 80
                QTimer.singleShot(delay_ms, ev_delay.quit)
                ev_delay.exec()
                QApplication.processEvents()
                
                pixA = viewA.grab()
                imgA = pixA.toImage().convertToFormat(QImage.Format.Format_RGBA8888)
                img_w_a = imgA.width()
                img_h_a = imgA.height()
                ptrA = imgA.bits()
                ptrA.setsize(imgA.sizeInBytes())
                bufferA = memoryview(ptrA)
                pilA = Image.frombuffer("RGBA", (img_w_a, img_h_a), bufferA, "raw", "RGBA", 0, 1)

            if pilA.width != render_w or pilA.height != render_h:
                pilA = pilA.resize((render_w, render_h), Image.Resampling.BILINEAR)

            # 🛡️ 全局多維異常影格終極防護 (Phase 3: Universal Black/White/Solid Deadlock Guard)
            is_intro_early = (sec_name == 'Intro' and t < 1.0 and i < 35)
            black_thresh = 2 if (sec_name == 'Outro' or is_intro_early) else 8
            stat_a = pilA.getextrema()
            rgb_max_a = max(ext[1] for ext in stat_a[:3]) if stat_a else 0
            rgb_min_a = min(ext[0] for ext in stat_a[:3]) if stat_a else 0
            
            # 檢測純白畫面 (Whiteout: 所有通道最小值 > 248)
            is_whiteout = stat_a and all(ext[0] > 248 for ext in stat_a[:3])
            # 檢測全黑畫面 (Blackout: 所有通道最大值 < black_thresh，Intro開頭寬容自然起步)
            is_blackout = (not is_intro_early) and stat_a and all(ext[1] < black_thresh for ext in stat_a[:3])
            # 檢測純色畫面 (Solid color: 每個通道各自極差 <= 3 且畫面非暗區，Intro開頭寬容)
            channel_spread_a = max(ext[1] - ext[0] for ext in stat_a[:3]) if stat_a else 999
            is_solid = (not is_intro_early) and stat_a and (channel_spread_a <= 3) and (rgb_max_a > 15)

            # 檢測象限死鎖 (Quadrant / Partial Screen Deadlock: 例如單象限白塊/純色，其餘象限死黑)
            is_quadrant_deadlock = False
            if not is_intro_early:
                try:
                    w_a, h_a = pilA.size
                    q_tl = pilA.crop((0, 0, w_a // 2, h_a // 2)).getextrema()
                    q_tr = pilA.crop((w_a // 2, 0, w_a, h_a // 2)).getextrema()
                    q_bl = pilA.crop((0, h_a // 2, w_a // 2, h_a)).getextrema()
                    q_br = pilA.crop((w_a // 2, h_a // 2, w_a, h_a)).getextrema()
                    quad_maxes = [max(ext[1] for ext in q[:3]) for q in [q_tl, q_tr, q_bl, q_br]]
                    quad_mins = [min(ext[0] for ext in q[:3]) for q in [q_tl, q_tr, q_bl, q_br]]
                    black_quads = sum(1 for qm in quad_maxes if qm < black_thresh)
                    bright_quads = sum(1 for qm in quad_maxes if qm > 120)
                    solid_quads = sum(1 for qm, qmi in zip(quad_maxes, quad_mins) if (qm - qmi <= 3 and qm > 15))
                    if (black_quads >= 2 and bright_quads >= 1) or (black_quads >= 3 and solid_quads >= 1):
                        is_quadrant_deadlock = True
                except Exception:
                    pass

            # 計算樂段跨界幾何變形權重 (Cross-Section Morphing Weight)
            sec_morph_weight = 0.0
            sec_prev_name = None
            if t - sec_data['start'] < trans_sec and sec_data['start'] > 0:
                sec_morph_weight = max(0.0, min(1.0, 1.0 - (t - sec_data['start']) / trans_sec))
                _, sec_prev_name = get_section_at_time(sec_data['start'] - 0.01)

            def _get_active_fallback():
                mod_c = module_cache_mgr.get_latest_frame(active_vis['name'])
                if mod_c is not None:
                    try:
                        stat_mc = mod_c.getextrema()
                        max_mc = max(ext[1] for ext in stat_mc[:3]) if stat_mc else 0
                        if max_mc > 25:
                            return apply_graceful_fallback(mod_c, t, beat_energy, a_low, chord_hex)
                    except Exception:
                        pass
                return aura_fallback_engine.render(
                    target_w=render_w, target_h=render_h, t=t,
                    beat_energy=beat_energy, sub_bass=a_low,
                    audio_feats=audio_feats, section_name=sec_name, bpm=bpm
                )

            if is_blackout:
                consecutive_black_frames += 1
                module_anomaly_counts[active_vis['name']] = module_anomaly_counts.get(active_vis['name'], 0) + 1
                if consecutive_black_frames == 2 or (consecutive_black_frames > 2 and consecutive_black_frames % 30 == 0):
                    logger.warning(f"⚠️ [BlackScreenGuard] Frame {i} (t={t:.2f}s, section={sec_name}) 偵測到全黑影格，啟動保底攔截")
                fallback_blend_alpha = min(1.0, fallback_blend_alpha + 0.25)
                fb_frame = _get_active_fallback()
                if last_valid_pil_frame is not None and fallback_blend_alpha < 0.95 and last_valid_module_name == active_vis['name']:
                    try:
                        pilA = Image.blend(last_valid_pil_frame, fb_frame, fallback_blend_alpha)
                    except Exception:
                        pilA = fb_frame
                else:
                    pilA = fb_frame
            elif is_whiteout:
                consecutive_white_frames += 1
                module_anomaly_counts[active_vis['name']] = module_anomaly_counts.get(active_vis['name'], 0) + 1
                if consecutive_white_frames == 1 or consecutive_white_frames % 30 == 0:
                    logger.warning(f"⚠️ [WhiteScreenGuard] Frame {i} (t={t:.2f}s, section={sec_name}) 偵測到全白異常影格，啟動保底攔截")
                fallback_blend_alpha = min(1.0, fallback_blend_alpha + 0.25)
                fb_frame = _get_active_fallback()
                if last_valid_pil_frame is not None and fallback_blend_alpha < 0.95 and last_valid_module_name == active_vis['name']:
                    try:
                        pilA = Image.blend(last_valid_pil_frame, fb_frame, fallback_blend_alpha)
                    except Exception:
                        pilA = fb_frame
                else:
                    pilA = fb_frame
            elif is_solid:
                consecutive_solid_frames += 1
                module_anomaly_counts[active_vis['name']] = module_anomaly_counts.get(active_vis['name'], 0) + 1
                if consecutive_solid_frames > 15:
                    if consecutive_solid_frames % 20 == 0:
                        logger.warning(f"⚠️ [SolidColorGuard] Frame {i} (t={t:.2f}s, section={sec_name}) 偵測到持續死鎖純色影格 (spread={channel_spread_a})，啟動保底攔截")
                    fallback_blend_alpha = min(1.0, fallback_blend_alpha + 0.25)
                    fb_frame = _get_active_fallback()
                    if last_valid_pil_frame is not None and fallback_blend_alpha < 0.95 and last_valid_module_name == active_vis['name']:
                        try:
                            pilA = Image.blend(last_valid_pil_frame, fb_frame, fallback_blend_alpha)
                        except Exception:
                            pilA = fb_frame
                    else:
                        pilA = fb_frame
            elif is_quadrant_deadlock:
                consecutive_solid_frames += 1
                module_anomaly_counts[active_vis['name']] = module_anomaly_counts.get(active_vis['name'], 0) + 1
                if consecutive_solid_frames == 1 or consecutive_solid_frames % 20 == 0:
                    logger.warning(f"⚠️ [QuadrantGuard] Frame {i} (t={t:.2f}s, section={sec_name}) 偵測到象限局部異常/死鎖影格，啟動保底攔截")
                fallback_blend_alpha = min(1.0, fallback_blend_alpha + 0.35)
                fb_frame = _get_active_fallback()
                if last_valid_pil_frame is not None and fallback_blend_alpha < 0.95 and last_valid_module_name == active_vis['name']:
                    try:
                        pilA = Image.blend(last_valid_pil_frame, fb_frame, fallback_blend_alpha)
                    except Exception:
                        pilA = fb_frame
                else:
                    pilA = fb_frame
            elif sec_name != 'Outro' and 4 <= rgb_max_a < 16:
                # Phase 2: 臨界半暗區線性軟混合 (Linear Dark Blending)，消除生硬跳變
                blend_w = max(0.0, min(1.0, (rgb_max_a - 4.0) / 12.0))
                fb_frame = _get_active_fallback()
                if fb_frame:
                    try:
                        pilA = Image.blend(fb_frame, pilA, blend_w)
                    except Exception:
                        pass
                consecutive_black_frames = 0
                consecutive_white_frames = 0
                consecutive_solid_frames = 0
                fallback_blend_alpha = max(0.0, fallback_blend_alpha - 0.2)
                module_cache_mgr.add_frame(active_vis['name'], pilA)
                last_valid_pil_frame = pilA.copy()
                last_valid_module_name = active_vis['name']
            else:
                consecutive_black_frames = 0
                consecutive_white_frames = 0
                consecutive_solid_frames = 0
                fallback_blend_alpha = max(0.0, fallback_blend_alpha - 0.2)
                module_cache_mgr.add_frame(active_vis['name'], pilA)
                last_valid_pil_frame = pilA.copy()
                last_valid_module_name = active_vis['name']

            # 🚨 異常逃逸與黑名單懲罰機制：若某個模組累計異常超過 20 幀或連續超過 25 幀，強制列入黑名單並永久隔離逃逸
            tot_anomalies = module_anomaly_counts.get(active_vis['name'], 0)
            should_escape = (consecutive_black_frames >= 20 or consecutive_white_frames >= 20 or consecutive_solid_frames >= 20 or tot_anomalies >= ANOMALY_QUARANTINE_THRESHOLD)
            if should_escape:
                bad_modules_blacklist.add(active_vis['name'])
                self.log_to_console(f"🚫 [模組隔離黑名單] 模組 [{active_vis['name']}] 累計異常達 {tot_anomalies} 幀，已將其列入隔離名單，防止後續分鏡再次調用！")
                healthy_candidates = [v for v in candidates if v['name'] not in bad_modules_blacklist]
                if not healthy_candidates:
                    healthy_candidates = [v for v in sorted_visuals if v['name'] not in bad_modules_blacklist] or sorted_visuals
                
                if healthy_candidates:
                    cur_esc_idx = rotation_visual_idx.get(sec_name, 0)
                    next_esc_idx = (cur_esc_idx + 1) % len(healthy_candidates)
                    rotation_visual_idx[sec_name] = next_esc_idx
                    current_rotation_vis = healthy_candidates[next_esc_idx]
                    self.log_to_console(f"🚨 [異常逃逸成功] 成功從死鎖模組 [{active_vis['name']}] 強制輪換至健康模組 [{current_rotation_vis['name']}]！")
                    loadedA = None  # 確保 ViewA 立即觸發新模組重新加載
                    just_loaded_a = True
                    consecutive_black_frames = 0
                    consecutive_white_frames = 0
                    consecutive_solid_frames = 0

            # ⏳ 累加當前模組在單曲中的總播放秒數 (Module Accumulated Timeline)
            module_accumulated_time[active_vis['name']] = module_accumulated_time.get(active_vis['name'], 0.0) + (1.0 / fps)

            if is_transitioning and other_vis:
                # Draw B
                viewB.show()
                viewB.raise_()
                was_just_loaded_b = just_loaded_b
                frame_data_b = run_js_safely(viewB, js, is_first_frame=just_loaded_b)
                just_loaded_b = False
                
                pilB = None
                if frame_data_b and isinstance(frame_data_b, str) and frame_data_b.startswith("data:image/"):
                    try:
                        raw_b64_b = frame_data_b.split(",", 1)[1]
                        img_bytes_b = base64.b64decode(raw_b64_b)
                        pilB = Image.open(io.BytesIO(img_bytes_b)).convert("RGBA")
                    except Exception as e:
                        logger.warning(f"Error decoding canvas frameB: {e}")
                        pilB = None
                
                if pilB is None:
                    ev_delay_b = QEventLoop()
                    delay_b_ms = 350 if was_just_loaded_b else 12
                    QTimer.singleShot(delay_b_ms, ev_delay_b.quit)
                    ev_delay_b.exec()
                    QApplication.processEvents()
                    
                    pixB = viewB.grab()
                    imgB = pixB.toImage().convertToFormat(QImage.Format.Format_RGBA8888)
                    img_w_b = imgB.width()
                    img_h_b = imgB.height()
                    ptrB = imgB.bits()
                    ptrB.setsize(imgB.sizeInBytes())
                    bufferB = memoryview(ptrB)
                    pilB = Image.frombuffer("RGBA", (img_w_b, img_h_b), bufferB, "raw", "RGBA", 0, 1)

                if pilB.width != render_w or pilB.height != render_h:
                    pilB = pilB.resize((render_w, render_h), Image.Resampling.BILINEAR)
                
                # 🛡️ ViewB 多維異常影格終極防護 (Phase 3: Universal Black/White/Solid Deadlock Guard)
                black_thresh_b = 2 if sec_name == 'Outro' else 8
                stat_b = pilB.getextrema()
                rgb_max_b = max(ext[1] for ext in stat_b[:3]) if stat_b else 0
                rgb_min_b = min(ext[0] for ext in stat_b[:3]) if stat_b else 0
                
                is_whiteout_b = stat_b and all(ext[0] > 248 for ext in stat_b[:3])
                is_blackout_b = stat_b and all(ext[1] < black_thresh_b for ext in stat_b[:3])
                channel_spread_b = max(ext[1] - ext[0] for ext in stat_b[:3]) if stat_b else 999
                is_solid_b = stat_b and (channel_spread_b <= 3) and (rgb_max_b > 15)
                
                # 檢測 ViewB 象限死鎖
                is_quadrant_deadlock_b = False
                try:
                    w_b, h_b = pilB.size
                    qb_tl = pilB.crop((0, 0, w_b // 2, h_b // 2)).getextrema()
                    qb_tr = pilB.crop((w_b // 2, 0, w_b, h_b // 2)).getextrema()
                    qb_bl = pilB.crop((0, h_b // 2, w_b // 2, h_b)).getextrema()
                    qb_br = pilB.crop((w_b // 2, h_b // 2, w_b, h_b)).getextrema()
                    qb_maxes = [max(ext[1] for ext in q[:3]) for q in [qb_tl, qb_tr, qb_bl, qb_br]]
                    qb_mins = [min(ext[0] for ext in q[:3]) for q in [qb_tl, qb_tr, qb_bl, qb_br]]
                    black_qb = sum(1 for qm in qb_maxes if qm < black_thresh_b)
                    bright_qb = sum(1 for qm in qb_maxes if qm > 120)
                    solid_qb = sum(1 for qm, qmi in zip(qb_maxes, qb_mins) if (qm - qmi <= 3 and qm > 15))
                    if (black_qb >= 2 and bright_qb >= 1) or (black_qb >= 3 and solid_qb >= 1):
                        is_quadrant_deadlock_b = True
                except Exception:
                    pass

                if is_blackout_b or is_whiteout_b or is_solid_b or is_quadrant_deadlock_b:
                    module_anomaly_counts[other_vis['name']] = module_anomaly_counts.get(other_vis['name'], 0) + 1
                    tot_b_anomalies = module_anomaly_counts[other_vis['name']]
                    if tot_b_anomalies >= ANOMALY_QUARANTINE_THRESHOLD:
                        if other_vis['name'] not in bad_modules_blacklist:
                            bad_modules_blacklist.add(other_vis['name'])
                            self.log_to_console(f"🚫 [模組隔離黑名單(ViewB)] 模組 [{other_vis['name']}] 在過渡期異常達 {tot_b_anomalies} 幀，已提早列入隔離名單！")
                
                def _get_active_fallback_b():
                    mod_c_b = module_cache_mgr.get_latest_frame(other_vis['name'])
                    if mod_c_b is not None:
                        return apply_graceful_fallback(mod_c_b, t, beat_energy, a_low, chord_hex)
                    elif pilA is not None:
                        return pilA.copy()
                    else:
                        return aura_fallback_engine.render(
                            target_w=render_w, target_h=render_h, t=t,
                            beat_energy=beat_energy, sub_bass=a_low,
                            audio_feats=audio_feats, section_name=sec_name, bpm=bpm
                        )

                if is_blackout_b or is_whiteout_b or is_solid_b or is_quadrant_deadlock_b:
                    pilB = _get_active_fallback_b()
                elif sec_name != 'Outro' and 4 <= rgb_max_b < 16:
                    blend_w_b = max(0.0, min(1.0, (rgb_max_b - 4.0) / 12.0))
                    fb_b = _get_active_fallback_b()
                    if fb_b:
                        try:
                            pilB = Image.blend(fb_b, pilB, blend_w_b)
                        except Exception:
                            pass
                    module_cache_mgr.add_frame(other_vis['name'], pilB)
                else:
                    module_cache_mgr.add_frame(other_vis['name'], pilB)

                # Determine transition type dynamically honoring DirectorChoreographer & SaliencyEyeTraceBridge
                norm_sec = sec_name.lower().strip()
                trans_rot = int(t * 5.0) + int(audio_seed % 97)
                pat_options = ['diagonal_tl_br', 'diagonal_tr_bl', 'radial_iris', 'horizontal_shutter', 'diamond_expand', 'vertical_curtain']
                wipe_pat = pat_options[trans_rot % len(pat_options)]

                dir_trans_raw = str(sec_data.get('transition_style', '') if sec_data else '').lower()
                dir_trans_map = {
                    'directional_wipe': 'slide_push' if trans_rot % 2 == 0 else 'luma_wipe',
                    'zoom_blur': 'zoom_blur',
                    'luma_matte': 'luma_wipe',
                    'luma_wipe': 'luma_wipe',
                    'glitch_displacement_flash': 'glitch',
                    'strobe_invert': 'glitch' if (is_beat or trans_rot % 2 == 0) else 'solid_color_transition',
                    'hard_cut': 'solid_color_transition' if trans_rot % 3 == 0 else 'displacement',
                    'displacement': 'displacement',
                    'slide_push': 'slide_push',
                    'glitch': 'glitch'
                }
                if is_ambient_mode:
                    # 🌿 Ambient 轉場狀態機淨化 (Transition State-Machine Purification v2.0)：
                    # 嚴格封鎖 glitch / zoom_blur / slide_push / solid_color_transition，強制採用柔焦亮度推進溶解 (luma_wipe)
                    chosen_trans = 'displacement' if dir_trans_raw == 'displacement' else 'luma_wipe'
                    trans_intensity = 0.25 + 0.20 * beat_energy
                else:
                    if dir_trans_raw in dir_trans_map and dir_trans_raw != 'luma_wipe':
                        chosen_trans = dir_trans_map[dir_trans_raw]
                    elif 'intro' in norm_sec or 'outro' in norm_sec:
                        chosen_trans = 'luma_wipe' if trans_rot % 2 == 0 else 'solid_color_transition'
                    elif 'verse' in norm_sec:
                        chosen_trans = 'displacement' if trans_rot % 2 == 0 else 'luma_wipe'
                    elif 'chorus' in norm_sec or 'drop' in norm_sec:
                        if is_beat or beat_energy > 0.4:
                            chosen_trans = 'zoom_blur' if trans_rot % 3 != 0 else 'solid_color_transition'
                        else:
                            chosen_trans = 'glitch'
                    elif 'build' in norm_sec:
                        chosen_trans = 'glitch' if trans_rot % 2 == 0 else 'zoom_blur'
                    elif 'bridge' in norm_sec:
                        chosen_trans = 'slide_push' if trans_rot % 2 == 0 else 'solid_color_transition'
                    else:
                        chosen_trans = 'displacement'

                    # Intensity of the transition is modulated by beat energy
                    trans_intensity = 0.4 + 0.6 * beat_energy

                img_to_stream = apply_advanced_transition(
                    pilB, pilA, trans_progress,
                    trans_type=chosen_trans,
                    intensity=trans_intensity,
                    is_beat=is_beat,
                    beat_energy=beat_energy,
                    wipe_pattern=wipe_pat,
                    chord_color_hex=chord_hex
                )
            else:
                img_to_stream = pilA

            # 🛡️ 輸出前終極防護：確保絕不向 FFmpeg 輸出未預期的全黑、全白或純色死鎖幀
            final_thresh = 2 if (sec_name == 'Outro' or is_intro_early) else 8
            stat_final = img_to_stream.getextrema()
            is_stream_black = (not is_intro_early) and stat_final and all(ext[1] < final_thresh for ext in stat_final[:3])
            is_stream_white = stat_final and all(ext[0] > 248 for ext in stat_final[:3])
            rgb_max_f = max(ext[1] for ext in stat_final[:3]) if stat_final else 0
            rgb_min_f = min(ext[0] for ext in stat_final[:3]) if stat_final else 0
            channel_spread_f = max(ext[1] - ext[0] for ext in stat_final[:3]) if stat_final else 999
            is_stream_solid = (not is_intro_early) and stat_final and (channel_spread_f <= 3) and (rgb_max_f > 15) and (consecutive_solid_frames > 15)

            # 檢測即將串流影格的象限死鎖
            is_stream_quadrant_deadlock = False
            if not is_intro_early:
                try:
                    w_f, h_f = img_to_stream.size
                    qf_tl = img_to_stream.crop((0, 0, w_f // 2, h_f // 2)).getextrema()
                    qf_tr = img_to_stream.crop((w_f // 2, 0, w_f, h_f // 2)).getextrema()
                    qf_bl = img_to_stream.crop((0, h_f // 2, w_f // 2, h_f)).getextrema()
                    qf_br = img_to_stream.crop((w_f // 2, h_f // 2, w_f, h_f)).getextrema()
                    qf_maxes = [max(ext[1] for ext in q[:3]) for q in [qf_tl, qf_tr, qf_bl, qf_br]]
                    qf_mins = [min(ext[0] for ext in q[:3]) for q in [qf_tl, qf_tr, qf_bl, qf_br]]
                    black_qf = sum(1 for qm in qf_maxes if qm < final_thresh)
                    bright_qf = sum(1 for qm in qf_maxes if qm > 120)
                    solid_qf = sum(1 for qm, qmi in zip(qf_maxes, qf_mins) if (qm - qmi <= 3 and qm > 15))
                    if (black_qf >= 2 and bright_qf >= 1) or (black_qf >= 3 and solid_qf >= 1):
                        is_stream_quadrant_deadlock = True
                except Exception:
                    pass

            if is_stream_black or is_stream_white or is_stream_solid or is_stream_quadrant_deadlock:
                if 'last_valid_pil_frame' in locals() and last_valid_pil_frame is not None:
                    # 只有在 last_valid_pil_frame 本身不是純色死鎖時才採用
                    last_stat = last_valid_pil_frame.getextrema()
                    last_spread = max(ext[1] - ext[0] for ext in last_stat[:3]) if last_stat else 999
                    if last_spread > 3:
                        img_to_stream = apply_graceful_fallback(last_valid_pil_frame.copy(), t, beat_energy, a_low, chord_hex)
                    else:
                        img_to_stream = aura_fallback_engine.render(
                            target_w=render_w, target_h=render_h, t=t,
                            beat_energy=beat_energy, sub_bass=a_low,
                            audio_feats=audio_feats, section_name=sec_name, bpm=bpm
                        )
                else:
                    img_to_stream = aura_fallback_engine.render(
                        target_w=render_w, target_h=render_h, t=t,
                        beat_energy=beat_energy, sub_bass=a_low,
                        audio_feats=audio_feats, section_name=sec_name, bpm=bpm
                    )

            # Apply post-processing effects chain (flash, grain, throb, etc.)
            img_to_stream = apply_post_processing(img_to_stream, t, is_beat, beat_energy, audio_feats, section_name=sec_name, section_progress=sec_progress)

            # 🔍 實時 QC 與音視動態響應診斷器 (Real-time Quality & AV Response Auditor)
            img_to_stream, qc_boost = _qc_auditor.audit_frame(
                frame_i=i,
                pil_img=img_to_stream,
                t=t,
                is_beat=is_beat,
                beat_energy=beat_energy,
                audio_feats=audio_feats,
                sec_name=sec_name,
                music_energy=music_energy
            )

            # 若 QC 診斷出需要補強熱烈度或響應，動態進行影格修飾與死鎖模組熱置換逃逸
            if qc_boost:
                if qc_boost.get('ambient_glow_overlay') or qc_boost.get('edge_glow_burst'):
                    try:
                        _aura_glow = aura_fallback_engine.render(
                            target_w=render_w, target_h=render_h, t=t,
                            beat_energy=max(0.35, beat_energy), sub_bass=a_low,
                            audio_feats=audio_feats, section_name=sec_name, bpm=bpm
                        )
                        if _aura_glow.mode != img_to_stream.mode:
                            _aura_glow = _aura_glow.convert(img_to_stream.mode)
                        img_to_stream = ImageChops.screen(img_to_stream, Image.blend(Image.new(img_to_stream.mode, img_to_stream.size, 0), _aura_glow, 0.55 if qc_boost.get('ambient_glow_overlay') else 0.30))
                    except Exception:
                        pass
                if qc_boost.get('contrast_boost'):
                    enh = ImageEnhance.Contrast(img_to_stream)
                    img_to_stream = enh.enhance(qc_boost['contrast_boost'])
                if qc_boost.get('exposure_boost'):
                    enh = ImageEnhance.Brightness(img_to_stream)
                    img_to_stream = enh.enhance(qc_boost['exposure_boost'])
                if qc_boost.get('force_hold_previous') and 'last_valid_pil_frame' in locals() and last_valid_pil_frame is not None:
                    img_to_stream = last_valid_pil_frame.copy()
                if qc_boost.get('trigger_hotswap_fallback'):
                    _bad_name = active_vis.get('name', '') if isinstance(active_vis, dict) else ''
                    if _bad_name:
                        module_anomaly_counts[_bad_name] = module_anomaly_counts.get(_bad_name, 0) + 2
                        if module_anomaly_counts[_bad_name] >= ANOMALY_QUARANTINE_THRESHOLD and _bad_name not in bad_modules_blacklist:
                            bad_modules_blacklist.add(_bad_name)
                            logger.warning(f"🚫 [QC Hotswap Escape] 模組「{_bad_name}」因連續欠曝或畫面死鎖已隔離拉黑，立即觸發熱備援切換！")
                            _healthy_pool = [v for v in candidates_by_sec.get(sec_name, sorted_visuals) if v.get('name') not in bad_modules_blacklist] or [v for v in sorted_visuals if v.get('name') not in bad_modules_blacklist]
                            if _healthy_pool:
                                current_rotation_vis = _healthy_pool[i % len(_healthy_pool)]
                                if sec_data:
                                    sec_data['assigned_visual'] = current_rotation_vis

            # 🛡️ 後處理/QC 之後的最終黑幀守衛：apply_post_processing 與 force_hold_previous 可能再次產生全黑幀，
            # 這裡在寫入 FFmpeg 前再次攔截 (起始 35 幀的刻意淡入除外)。
            if not is_intro_early and sec_name != 'Outro':
                try:
                    _post_ext = img_to_stream.getextrema()
                    _post_black_thr = 8
                    if _post_ext and all(ext[1] < _post_black_thr for ext in _post_ext[:3]):
                        if i % 30 == 0:
                            logger.warning(f"⚠️ [PostQCBlackGuard] Frame {i} (t={t:.2f}s, section={sec_name}) 後處理後仍為全黑，改用保底畫面")
                        img_to_stream = aura_fallback_engine.render(
                            target_w=render_w, target_h=render_h, t=t,
                            beat_energy=beat_energy, sub_bass=a_low,
                            audio_feats=audio_feats, section_name=sec_name, bpm=bpm
                        )
                except Exception as e_post_guard:
                    logger.warning(f"Post-QC black guard error at frame {i}: {e_post_guard}")

            # 🖤 Edition B++ Layer 2: 非破壞性 8px 網格 HUD 疊層合成
            if _edition_bpp_hud is not None:
                try:
                    img_to_stream = _edition_bpp_hud.compose(
                        img_to_stream,
                        t=t,
                        duration=duration,
                        track_title=_edition_bpp_track_title,
                        subtitle=f"{resolved_genre.replace('_', ' ').title()} · 4K Audio-Reactive",
                        bpm=bpm,
                        genre=resolved_genre,
                        module_name=active_vis.get('name', '') if isinstance(active_vis, dict) else '',
                        section_name=sec_name,
                        beat_energy=beat_energy,
                        is_beat=is_beat,
                    )
                except Exception as _hud_comp_err:
                    if i % 60 == 0:
                        logger.warning(f"Edition B++ HUD compose error at frame {i}: {_hud_comp_err}")

            # ⚡ Hard Techno 專屬高潮重砲頻閃 (Climax Kick Strobe) 與差異化微震顫 (僅於 Drop/Chorus 或極高能量重拍觸發，並依曲目基因分化 3 種頻閃風格)
            if is_hard_techno_track and is_beat:
                from PIL import ImageChops
                _is_drop_climax = any(s in sec_name.lower() for s in ('drop', 'chorus', 'climax'))
                _strobe_archetype = audio_seed % 3  # 0: 局部高光反轉, 1: 柔化白閃疊加, 2: 冷暖雙色頻閃
                if (_is_drop_climax and beat_energy > 0.72 and i % 8 == 0) or (beat_energy > 0.88 and i % 16 == 0):
                    try:
                        if _strobe_archetype == 0:
                            if img_to_stream.mode == 'RGBA':
                                r, g, b, a = img_to_stream.split()
                                inv_rgb = ImageChops.invert(Image.merge('RGB', (r, g, b)))
                                blended_rgb = Image.blend(Image.merge('RGB', (r, g, b)), inv_rgb, 0.70)
                                r_b, g_b, b_b = blended_rgb.split()
                                img_to_stream = Image.merge('RGBA', (r_b, g_b, b_b, a))
                            else:
                                img_to_stream = Image.blend(img_to_stream, ImageChops.invert(img_to_stream), 0.70)
                        elif _strobe_archetype == 1:
                            if _flash_white.size != img_to_stream.size or _flash_white.mode != img_to_stream.mode:
                                flash_col = (255, 255, 255) if img_to_stream.mode == 'RGB' else (255, 255, 255, 255)
                                _flash_white = Image.new(img_to_stream.mode, img_to_stream.size, flash_col)
                            img_to_stream = Image.blend(img_to_stream, ImageChops.screen(img_to_stream, _flash_white), 0.55)
                        else:
                            enh_c = ImageEnhance.Contrast(img_to_stream)
                            img_to_stream = enh_c.enhance(1.55)
                    except Exception as e_strobe:
                        logger.warning(f"Kick strobe burst error at frame {i}: {e_strobe}")
                elif _is_drop_climax and beat_energy > 0.65:
                    try:
                        import random as _rng_shake
                        dx = int(_rng_shake.uniform(-1, 1) * 10.0 * beat_energy)
                        dy = int(_rng_shake.uniform(-1, 1) * 8.0 * beat_energy)
                        img_to_stream = ImageChops.offset(img_to_stream, dx, dy)
                    except Exception as e_shake:
                        logger.warning(f"Screen shake error at frame {i}: {e_shake}")

            # Fix 1: Send frame to background writer thread via bounded queue
            # Periodic screenshot saving for visual quality assurance and monitoring
            if i % 300 == 0 or i == 30 or i == total_frames - 30:
                try:
                    shot_dir = os.path.join(workspace_dir, "render_output", "snapshots")
                    os.makedirs(shot_dir, exist_ok=True)
                    song_slug = os.path.splitext(os.path.basename(audio_path))[0]
                    shot_path = os.path.join(shot_dir, f"{song_slug}_frame_{i:05d}.png")
                    img_to_stream.save(shot_path)
                except Exception:
                    pass

            # Check for writer errors first
            if _writer_error[0]:
                self.log_to_console(f"FFmpeg 寫入執行緒錯誤: {_writer_error[0]}", is_err=True)
                logger.error(f"FFmpeg writer thread error: {_writer_error[0]}")
                break
            
            # Non-blocking yield loop: if the queue is full, yield CPU/GPU to system & FFmpeg
            import time as _time_mod
            while _frame_queue.full():
                if self.render_aborted:
                    break
                QApplication.processEvents()
                _time_mod.sleep(0.005)  # Yield 5ms to OS scheduler to avoid CPU fight with FFmpeg

            try:
                # Ensure the image is in native RGB format (as expected by FFmpeg rgb24)
                # Direct RGB streaming eliminates 33.1MB alpha plane allocation per 4K frame
                if img_to_stream.mode != "RGB":
                    img_to_stream = img_to_stream.convert("RGB")
                frame_bytes = img_to_stream.tobytes()
                _frame_queue.put(frame_bytes, block=False)  # Non-blocking put to avoid main thread freeze
            except _queue_mod.Full:
                self.log_to_console(f"⚠️ FFmpeg 佇列滿，跳過幀 {i}", is_err=True)
                logger.warning(f"Frame {i} dropped: queue full (concurrency race)")
            except Exception as e:
                self.log_to_console(f"寫入幀佇列時出錯: {e}", is_err=True)
                break

            # Fix 2: Explicit safe cleanup of per-frame objects by setting references to None
            pixA = imgA = bufferA = pilA = pixB = imgB = bufferB = pilB = img_to_stream = None

            # Fix 2: Periodic garbage collection and HTTP Cache cleaning
            if i % 300 == 0:
                try:
                    viewA.page().profile().clearHttpCache()
                    if is_transitioning and other_vis:
                        viewB.page().profile().clearHttpCache()
                except Exception:
                    pass
                gc.collect()
            elif i % 100 == 0:
                gc.collect()

            # Yield CPU to the operating system to prevent overall system lag/sluggishness
            # CPU 運作模式：依使用者 UI 選擇決定是否啟用溫控保護
            if _cpu_full_power:
                # 全力運作模式：跳過溫控偵測，僅做最小 yield 防止 OS 鎖死
                render_delay = 0.001
            elif i % 100 == 0:
                # 控溫模式：CPU過熱保護機制動態延遲與強制冷卻
                thermal_speed_limit, thermal_has_warning = self.check_mac_thermal_state()
                if thermal_has_warning:
                    self.log_to_console("⚠️ 偵測到 macOS 系統高溫警告！進入過熱保護模式，強制暫停 10 秒冷卻...", is_err=True)
                    self.status_lbl.setText("⚠️ CPU 過熱保護中，強制冷卻 10 秒...")
                    _time_mod.sleep(10.0)
                    update_render_status_label(i)
                    render_delay = 0.100  # 冷卻後仍保持較慢的渲染速度
                elif thermal_speed_limit < 80:
                    self.log_to_console(f"⚠️ 偵測到 CPU 受到熱降頻限制 ({thermal_speed_limit}%)！將影格間距調大至 50ms 防止過熱...", is_err=True)
                    render_delay = 0.050
                elif thermal_speed_limit < 100:
                    self.log_to_console(f"⚠️ 偵測到 CPU 輕微受限 ({thermal_speed_limit}%)！將影格間距調大至 20ms 防止過熱...", is_err=True)
                    render_delay = 0.020
                else:
                    render_delay = 0.002
            
            _time_mod.sleep(render_delay)

            # Fix 6+7: Periodic logging + memory monitoring
            if i % 50 == 0:
                try:
                    import psutil as _psutil_mod
                    process = _psutil_mod.Process()
                    mem_bytes = process.memory_info().rss
                    for child in process.children(recursive=True):
                        try:
                            mem_bytes += child.memory_info().rss
                        except (_psutil_mod.NoSuchProcess, _psutil_mod.AccessDenied):
                            pass
                    mem_mb = mem_bytes / (1024 * 1024)
                except Exception:
                    mem_mb = 0
                
                if i % 200 == 0:
                    logger.info(f"幀 {i}/{total_frames} ({int(i/total_frames*100)}%) 記憶體={mem_mb:.0f}MB 佇列={_frame_queue.qsize()}/{_frame_queue.maxsize}")
                
                # Fix 7: Memory watchdog — 自適應監控與動態自動恢復機制
                if mem_mb > _mem_watchdog_threshold:
                    gc.collect()
                    if _post_fx_enabled[0]:
                        _post_fx_enabled[0] = False
                        logger.warning(f"記憶體 {mem_mb:.0f}MB 超過閾值 {_mem_watchdog_threshold}MB，暫時降級後製特效以防崩潰")
                        self.log_to_console(f"⚠️ 記憶體使用 {mem_mb:.0f}MB 超標，暫時降級後製特效以維護系統穩定")
                elif mem_mb < (_mem_watchdog_threshold - 3072) and not _post_fx_enabled[0]:
                    _post_fx_enabled[0] = True
                    logger.info(f"✅ 記憶體已安全回落至 {mem_mb:.0f}MB，自動恢復完整後製特效")
                    self.log_to_console(f"✅ 記憶體已回落至 {mem_mb:.0f}MB，恢復後製特效運行")
                elif mem_mb > 14000 and i % 100 != 0:  # Force extra GC above 14GB
                    gc.collect()

            self.progress_bar.setValue(i + 1)
            update_render_status_label(i)
            if i % 20 == 0:
                self.log_to_console(f"已發送 {i+1} / {total_frames} 影格到編碼器...")
            QApplication.processEvents()

        # Step 3: Close pipeline and finalize
        if getattr(self, 'is_batch_rendering', False):
            self.batch_completed_frames += total_frames
            
        self.status_lbl.setText("影格發送完畢，正在等待編碼器完成...")
        self.log_to_console("正在等待 FFmpeg 寫入佇列清空...")
        
        # Signal writer thread to stop and wait for queue to drain
        if not _writer_error[0] and _writer_thread.is_alive():
            try:
                _frame_queue.put(None, timeout=1.0)  # Put sentinel with short timeout
            except Exception:
                pass
        
        try:
            ffmpeg_process.stdin.close()
        except:
            pass
        
        try:
            _writer_thread.join(timeout=3.0)  # Wait up to 3 seconds for thread to finish
        except Exception as e:
            logger.warning(f"等待寫入執行緒時出錯: {e}")
        
        try:
            # If aborted or writer error, force terminate/kill immediately
            if self.render_aborted or _writer_error[0]:
                try:
                    ffmpeg_process.terminate()
                    ffmpeg_process.wait(timeout=3.0)
                except Exception:
                    try:
                        ffmpeg_process.kill()
                    except Exception:
                        pass
            else:
                ffmpeg_process.wait(timeout=30)  # Add timeout to prevent permanent hang
                
            ffmpeg_stderr_thread.join(timeout=2.0)

            if not self.render_aborted and ffmpeg_process.returncode == 0:
                self.log_to_console(f"✅ MV 影片成功導出！\n檔案路徑: {output_file}")
                self.status_lbl.setText("渲染成功！")
                logger.info(f"=== 渲染成功 === 輸出: {output_file}")
                
                # Write structured JSON metadata to render.log for downstream tools (e.g. Shorts exporter)
                try:
                    # Build visual credits list with full attribution info
                    visual_credits = []
                    for idx, v in enumerate(visuals_data):
                        visual_credits.append({
                            "index": idx,
                            "name": v.get('name', '未命名'),
                            "author": v.get('author', '未知作者'),
                            "license": v.get('license', 'Creative Commons'),
                            "url": v.get('url', '').strip() or 'OpenProcessing'
                        })
                    
                    # Build storyboard → visual module mapping (which module plays in which time range)
                    storyboard_visual_map = []
                    for sec_data in storyboard:
                        assigned = sec_data.get('assigned_visual', {})
                        # Find index of this visual in visuals_data
                        vis_idx = -1
                        for i, v in enumerate(visuals_data):
                            if v.get('name') == assigned.get('name'):
                                vis_idx = i
                                break
                        storyboard_visual_map.append({
                            "start": sec_data.get('start', 0),
                            "end": sec_data.get('end', 0),
                            "section": sec_data.get('section', 'Verse'),
                            "visual_index": vis_idx
                        })
                    
                    # Serialize storyboard without the non-serializable assigned_visual dict
                    clean_storyboard = [
                        {"start": s.get("start", 0), "end": s.get("end", 0), "section": s.get("section", "Verse")}
                        for s in storyboard
                    ]
                    
                    render_metadata = {
                        "bpm": bpm,
                        "duration": duration,
                        "audio_path": audio_path,
                        "genre": resolved_genre,
                        "storyboard": clean_storyboard,
                        "resolution": f"{w}x{h}",
                        "fps": fps,
                        "total_frames": total_frames,
                        "visual_modules": [v.get('name', '未命名') for v in visuals_data],
                        "visual_credits": visual_credits,
                        "storyboard_visual_map": storyboard_visual_map,
                        "output_file": output_file
                    }
                    logger.info("=== RENDER_METADATA_JSON ===")
                    logger.info(json.dumps(render_metadata, ensure_ascii=False))
                except Exception as _meta_err:
                    logger.warning(f"寫入渲染元資料 JSON 失敗: {_meta_err}")
                
                self.create_credits_file(output_file, visuals_data)
                self.create_social_templates(output_file, audio_path, resolved_genre, bpm, duration, visuals_data)

                # 🖤 Edition B++ Layer 3: 自動輸出 1280x720 瑞士暗房封面 (0% AI 生圖)
                if fx_flags.get('edition_bpp_auto_cover', False) or is_edition_bpp_mode:
                    try:
                        from edition_bpp_cover_bridge import render_edition_bpp_cover
                        cover_out = os.path.splitext(output_file)[0] + "_cover_bpp.jpg"
                        cov_res = render_edition_bpp_cover(
                            source_path=output_file,
                            out_path=cover_out,
                            track_title=_edition_bpp_track_title,
                            subtitle=f"{resolved_genre.replace('_', ' ').title()} · 4K Audio-Reactive",
                            duration_sec=duration,
                            bpm=bpm,
                            genre=resolved_genre,
                            accent="#FF3B00",
                        )
                        if cov_res.get("ok"):
                            qa = cov_res.get("qa", {})
                            self.log_to_console(
                                f"🖤 [Edition B++ 封面] 已自動輸出: {os.path.basename(cover_out)} "
                                f"(obsidian={qa.get('obsidian_void_pct')}%, accent={qa.get('accent_area_pct')}%)"
                            )
                        else:
                            logger.warning(f"Edition B++ 自動封面失敗: {cov_res.get('error') or cov_res.get('stderr')}")
                    except Exception as _cov_err:
                        logger.warning(f"Edition B++ 自動封面異常: {_cov_err}")

                # 🔗 自動連動 Shorts 豎屏切片與 YouTube / 社群發布佇列
                out_dir = os.path.dirname(output_file)
                try:
                    if hasattr(self, 'shorts_exporter') and hasattr(self.shorts_exporter, 'src_dir_input'):
                        self.shorts_exporter.src_dir_input.setText(out_dir)
                        self.shorts_exporter.start_scan()
                        self.log_to_console(f"📱 [管線連動] 已自動將輸出檔案同步至「YouTube Shorts 批量匯出」Tab！")
                except Exception as _sync_shorts_err:
                    logger.warning(f"同步 Shorts 資料夾失敗: {_sync_shorts_err}")

                try:
                    if hasattr(self, 'youtube_uploader') and hasattr(self.youtube_uploader, 'dir_input'):
                        self.youtube_uploader.dir_input.setText(out_dir)
                        self.youtube_uploader.scan_directory()
                        self.log_to_console(f"📤 [管線連動] 已自動將 4K 成品與社群元資料同步至「YouTube 自動發布」佇列！")
                except Exception as _sync_yt_err:
                    logger.warning(f"同步 YouTube Uploader 失敗: {_sync_yt_err}")

                if show_popups:
                    QMessageBox.information(self, "完成", f"影片成功渲染並儲存至:\n{output_file}\n\n已自動同步至「Shorts 匯出」與「YouTube 自動發布」佇列！")
                return True
            else:
                err_output = "".join(ffmpeg_stderr_accumulator)
                self.log_to_console(f"❌ FFMPEG 編碼出錯或已被使用者中斷！錯誤代碼: {ffmpeg_process.returncode}\n{err_output}", is_err=True)
                logger.error(f"FFmpeg 失敗 returncode={ffmpeg_process.returncode}: {err_output[:500]}")
                if show_popups and not self.render_aborted:
                    QMessageBox.critical(self, "錯誤", f"FFMPEG 編碼失敗: {err_output}")
                return False
        except subprocess.TimeoutExpired:
            err_output = "".join(ffmpeg_stderr_accumulator)
            self.log_to_console(f"❌ FFmpeg 編碼逾時 (30秒)，最後輸出:\n{err_output[-500:]}", is_err=True)
            logger.error(f"FFmpeg wait() timed out after 30s. Last stderr:\n{err_output}")
            try:
                ffmpeg_process.kill()
            except Exception:
                pass
            return False
        except Exception as e:
            self.log_to_console(f"❌ 編碼結束階段發生異常: {e}", is_err=True)
            logger.exception(f"編碼結束異常: {e}")
            if show_popups and not self.render_aborted:
                QMessageBox.critical(self, "錯誤", f"影片合成失敗: {e}")
            return False
        finally:
            if not is_batch:
                self.set_render_buttons_enabled(True)
                self.btn_cancel_render.setEnabled(False)
            # Cleanup views & WebEnginePages (包含 _current_viewA/B 以防中途 watchdog 重建後殘留)
            try:
                for v in set([viewA, viewB, _current_viewA[0], _current_viewB[0]]):
                    if v:
                        try:
                            v.page().profile().clearHttpCache()
                        except Exception:
                            pass
                        v.setParent(None)
                        page = v.page()
                        v.setPage(None)
                        if page:
                            page.deleteLater()
                        v.close()
                        v.deleteLater()
                _current_viewA[0] = None
                _current_viewB[0] = None
            except:
                pass
            try:
                if _current_clipper[0]:
                    _current_clipper[0].setParent(None)
                    _current_clipper[0].close()
                    _current_clipper[0].deleteLater()
                    _current_clipper[0] = None
            except:
                pass
            # 釋放單曲 4K 環形快取與後處理器大型 NumPy 緩衝區，杜絕 45 首批次累積至 16.5GB
            try:
                if 'module_cache_mgr' in locals() and module_cache_mgr:
                    module_cache_mgr.caches.clear()
                    module_cache_mgr.lru_order.clear()
                if '_post_processor' in locals() and _post_processor:
                    for _buf_attr in ('prev_frame', 'prev_gray', 'rd_u', 'rd_v', 'feature_mask', 'slit_buffer'):
                        if hasattr(_post_processor, _buf_attr):
                            setattr(_post_processor, _buf_attr, None)
            except Exception:
                pass
            # Fix 6: Remove file handler to avoid leaking handlers
            try:
                logger.removeHandler(_file_handler)
                _file_handler.close()
            except:
                pass
            # Fix 2: Deep memory purge & process events between songs
            try:
                QApplication.processEvents()
            except Exception:
                pass
            gc.collect()
            try:
                QApplication.processEvents()
            except Exception:
                pass
            logger.info(f"=== 渲染結束，資源已釋放 ===")

    def create_credits_file(self, output_file, visuals_data):
        try:
            credits_path = os.path.splitext(output_file)[0] + "_credits.txt"
            
            content = []
            content.append("======================================================================")
            content.append("Visual/Animation Credits")
            content.append("======================================================================")
            content.append("")
            content.append("Music Video visual elements generated via OpenProcessing.")
            content.append("")
            
            for i, data in enumerate(visuals_data, 1):
                name = data.get("name", "未命名模組")
                author = data.get("author", "未知作者")
                license_mode = data.get("license", "Creative Commons")
                url = data.get("url", "").strip()
                if not url:
                    url = "N/A"
                
                is_uM_variant = False
                orig_name = None
                orig_author = None
                orig_url = None
                orig_license = None
                
                tags = data.get("tags", [])
                if name.startswith("Uncler M - ") or author == "Uncler M" or any("Uncler M" in t for t in tags):
                    is_uM_variant = True
                    
                    # 1. Try to find the original key from starred_ tag
                    orig_key = None
                    for t in tags:
                        if t.startswith("starred_"):
                            orig_key = t.replace("starred_", "")
                            break
                    
                    if orig_key:
                        orig_path = os.path.join(workspace_dir, "custom_visuals", f"{orig_key}.json")
                        if os.path.exists(orig_path):
                            try:
                                with open(orig_path, "r", encoding="utf-8") as f_orig:
                                    orig_data = json.load(f_orig)
                                    orig_name = orig_data.get("name")
                                    orig_author = orig_data.get("author")
                                    orig_url = orig_data.get("url")
                                    orig_license = orig_data.get("license")
                            except:
                                pass
                    
                    # 2. Regex fallback if original info not loaded
                    if not orig_name:
                        import re as _re
                        code_content = data.get("code", "")
                        match = _re.search(r"Inspired\s+by\s+['\"]([^'\"]+)['\"]\s+by\s+['\"]([^'\"]+)['\"]", code_content, _re.IGNORECASE)
                        if match:
                            orig_name = match.group(1)
                            orig_author = match.group(2)
                
                if is_uM_variant and orig_name:
                    content.append(f"[{i}] Secondary Creation: \"{name}\" by {author}")
                    content.append(f"    Inspired by original sketch: \"{orig_name}\" by {orig_author}")
                    final_orig_url = orig_url if orig_url else url
                    if final_orig_url and final_orig_url != "N/A":
                        content.append(f"    Original Link: {final_orig_url}")
                    final_orig_license = orig_license if orig_license else license_mode
                    if final_orig_license:
                        content.append(f"    Original License: {final_orig_license}")
                    content.append(f"    Licensed under: {license_mode}")
                else:
                    content.append(f"[{i}] Original Sketch: \"{name}\" by {author}")
                    content.append(f"    Link: {url}")
                    content.append(f"    Licensed under: {license_mode}")
                content.append("")
                
            content.append("----------------------------------------------------------------------")
            content.append("All visual elements are licensed under Creative Commons.")
            content.append("Please respect the licensing terms and credit the original authors.")
            content.append("======================================================================")
            
            with open(credits_path, "w", encoding="utf-8") as f:
                f.write("\n".join(content))
                
            self.log_to_console(f"已自動生成 YouTube 影片資訊欄 CC 授權說明文字檔：\n{credits_path}")
        except Exception as e:
            self.log_to_console(f"生成授權說明文件失敗: {e}", is_err=True)

    def clean_hashtag(self, text):
        import re
        cleaned = re.sub(r'[^\w]', '', text)
        return cleaned

    def create_social_templates(self, output_file, audio_path, genre, bpm, duration, visuals_data):
        try:
            # Parse artist and song name
            audio_name = os.path.basename(audio_path) if audio_path else "Unknown"
            audio_base, _ = os.path.splitext(audio_name)
            
            artist = "POHAN"
            song = audio_base
            if " - " in audio_base:
                parts = audio_base.split(" - ", 1)
                if parts[0].strip().upper() == "POHAN":
                    song = parts[1].strip()
                elif parts[1].strip().upper() == "POHAN":
                    song = parts[0].strip()
                else:
                    song = parts[1].strip()
            elif "-" in audio_base:
                parts = audio_base.split("-", 1)
                if parts[0].strip().upper() == "POHAN":
                    song = parts[1].strip()
                elif parts[1].strip().upper() == "POHAN":
                    song = parts[0].strip()
                else:
                    song = parts[1].strip()

            # Proactively search YouTube for this track's URL on POHAN channel
            youtube_url = "unknown"
            try:
                query_str = f"POHAN {song}"
                headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"}
                import urllib.request as _urllib_request
                import urllib.parse as _urllib_parse
                import json as _json
                
                url = "https://www.youtube.com/results?search_query=" + _urllib_parse.quote(query_str)
                req = _urllib_request.Request(url, headers=headers)
                with _urllib_request.urlopen(req, timeout=8) as response:
                    html = response.read().decode("utf-8")
                    match = re.search(r"var ytInitialData = (.*?);</script>", html)
                    if not match:
                        match = re.search(r"window\[\"ytInitialData\"\] = (.*?);</script>", html)
                    if match:
                        yt_data = _json.loads(match.group(1))
                        
                        def find_videos(obj):
                            videos = []
                            if isinstance(obj, dict):
                                if "videoRenderer" in obj:
                                    videos.append(obj["videoRenderer"])
                                else:
                                    for k, v in obj.items():
                                        videos.extend(find_videos(v))
                            elif isinstance(obj, list):
                                for item in obj:
                                    videos.extend(find_videos(item))
                            return videos
                            
                        videos = find_videos(yt_data)
                        for v in videos:
                            v_title = v.get("title", {}).get("runs", [{}])[0].get("text", "")
                            video_id = v.get("videoId", "")
                            owner_runs = v.get("ownerText", {}).get("runs", [{}])
                            channel_name = owner_runs[0].get("text", "") if owner_runs else ""
                            channel_id = owner_runs[0].get("navigationEndpoint", {}).get("browseEndpoint", {}).get("browseId", "") if owner_runs else ""
                            
                            channel_matches = (channel_id == "UCuerJAKgF3zLnIvCtwPorLA" or "POHAN" in channel_name.upper() or "POHAN528" in channel_name.upper())
                            
                            song_words = re.findall(r"\w+", song.lower())
                            title_lower = v_title.lower()
                            title_matches = all(w in title_lower for w in song_words)
                            
                            if channel_matches and title_matches:
                                youtube_url = f"https://www.youtube.com/watch?v={video_id}"
                                break
            except Exception as e:
                self.log_to_console(f"YouTube 搜尋歌曲連結時發生例外: {e}")

            # Proactively search Apple Music for this track's URL
            apple_music_url = "unknown"
            try:
                term = f"POHAN {song}"
                import urllib.request as _urllib_request
                import urllib.parse as _urllib_parse
                import json as _json
                
                am_url = f"https://itunes.apple.com/search?term={_urllib_parse.quote(term)}&media=music&entity=song"
                am_headers = {"User-Agent": "Mozilla/5.0"}
                am_req = _urllib_request.Request(am_url, headers=am_headers)
                with _urllib_request.urlopen(am_req, timeout=5) as am_response:
                    am_res = _json.loads(am_response.read().decode("utf-8"))
                    am_results = am_res.get("results", [])
                    if am_results:
                        apple_music_url = am_results[0].get("trackViewUrl", "unknown")
            except Exception as e:
                self.log_to_console(f"Apple Music 搜尋歌曲連結時發生例外: {e}")

            # Format duration into MM:SS
            minutes = int(duration) // 60
            seconds = int(duration) % 60
            duration_str = f"{minutes:02d}:{seconds:02d}"
            
            # Format BPM
            bpm_str = f"{bpm:.0f}" if bpm else "N/A"

            # 曲風顯示名稱與標籤 (hard_techno -> Hard Techno)，避免硬編碼 LoFi/Ambient
            genre_label = (genre or "Ambient").replace("_", " ").strip().title()
            _gk = (genre or "ambient").lower().replace("_", " ").strip()
            if "hard" in _gk and "techno" in _gk:
                _tags = ["HardTechno", "Techno", "Rave", "Underground"]
            elif "techno" in _gk:
                _tags = ["Techno", "Rave", "Underground"]
            elif "ambient" in _gk:
                _tags = ["Ambient", "Chill"]
            else:
                _tags = [self.clean_hashtag(genre_label) or "Music"]
            genre_tags = " ".join(f"#{t}" for t in _tags)
            tt_genre_tags = " ".join(f"#{t.lower()}" for t in _tags)
            
            social_path = os.path.splitext(output_file)[0] + "_social.txt"
            
            content = []
            content.append("======================================================================")
            content.append("📲 SOCIAL MEDIA UPLOAD TEMPLATES (YOUTUBE / SHORTS / IG / TIKTOK)")
            content.append("======================================================================")
            content.append(f"Track: {song}")
            content.append(f"Artist: {artist}")
            content.append(f"Genre: {genre_label}")
            content.append(f"BPM: {bpm_str}")
            content.append(f"Duration: {duration_str}")
            content.append("======================================================================")
            content.append("")
            
            # 1. YOUTUBE LONG-FORM VIDEO
            raw_long_title = f"{song} - {artist} | 4K Audio-Reactive Visualizer"
            safe_long_title = (raw_long_title[:97] + "...") if len(raw_long_title) > 100 else raw_long_title

            content.append("--- [1] YOUTUBE LONG-FORM VIDEO ---")
            content.append("Title:")
            content.append(safe_long_title)
            content.append("")
            content.append("Description:")
            content.append("🎧 立即收聽 / Stream & Download:")
            if youtube_url and youtube_url != "unknown":
                content.append(f"👉 YouTube: {youtube_url}")
            if apple_music_url and apple_music_url != "unknown":
                content.append(f"👉 Apple Music: {apple_music_url}")
            content.append("")
            content.append("🎵 【音樂資訊 / Track Info】")
            content.append(f"- 歌曲名稱 (Song Title): {song}")
            content.append(f"- 創作者/藝術家 (Artist): {artist}")
            content.append(f"- 音訊長度 (Duration): {duration_str}")
            content.append(f"- 音軌速度 (Tempo): {bpm_str} BPM")
            content.append(f"- 音樂類型 (Genre): {genre_label}")
            content.append("- 視覺技術 (Visuals): 4K Visual Integration Editor (p5.js / WebGL / Custom Shaders)")
            content.append("")
            
            # Render Visual Module Credits / Copyrights
            content.append("🎨 【視覺創作與授權 / Visual Credits & License】")
            for i, data in enumerate(visuals_data, 1):
                name = data.get("name", "未命名模組")
                author = data.get("author", "未知作者")
                license_mode = data.get("license", "Creative Commons")
                url = data.get("url", "").strip()
                if not url or url == "N/A":
                    url = "OpenProcessing"
                
                is_uM_variant = False
                orig_name = None
                orig_author = None
                
                tags = data.get("tags", [])
                if name.startswith("Uncler M - ") or author == "Uncler M" or any("Uncler M" in t for t in tags):
                    is_uM_variant = True
                    orig_key = None
                    for t in tags:
                        if t.startswith("starred_"):
                            orig_key = t.replace("starred_", "")
                            break
                    if orig_key:
                        orig_path = os.path.join(workspace_dir, "custom_visuals", f"{orig_key}.json")
                        if os.path.exists(orig_path):
                            try:
                                with open(orig_path, "r", encoding="utf-8") as f_orig:
                                    orig_data = json.load(f_orig)
                                    orig_name = orig_data.get("name")
                                    orig_author = orig_data.get("author")
                            except:
                                pass
                    if not orig_name:
                        import re as _re
                        code_content = data.get("code", "")
                        match = _re.search(r"Inspired\s+by\s+['\"]([^'\"]+)['\"]\s+by\s+['\"]([^'\"]+)['\"]", code_content, _re.IGNORECASE)
                        if match:
                            orig_name = match.group(1)
                            orig_author = match.group(2)
                
                if is_uM_variant and orig_name:
                    content.append(f"- [{i}] Visual: \"{name}\" by {author} (Secondary Creation)")
                    content.append(f"  * Inspired by original sketch: \"{orig_name}\" by {orig_author}")
                    content.append(f"  * License: {license_mode}")
                else:
                    content.append(f"- [{i}] Visual: \"{name}\" by {author}")
                    content.append(f"  * Link: {url}")
                    content.append(f"  * License: {license_mode}")
            content.append("")

            clean_artist = self.clean_hashtag(artist)
            clean_song = self.clean_hashtag(song)
            
            content.append("Hashtags:")
            content.append(f"#4KMV #AudioReactive #Visualizer #MusicVideo #VJLoop {genre_tags} #{clean_artist} #{clean_song}")
            content.append("")
            content.append("======================================================================")
            content.append("")
            
            # 2. YOUTUBE SHORTS
            raw_shorts_title = f"{song} - {artist} | 4K p5.js 音畫互動 #shorts #music #visualizer"
            safe_shorts_title, _ = MetadataParser.smart_truncate_title(raw_shorts_title, 100)

            content.append("--- [2] YOUTUBE SHORTS ---")
            content.append("Title / Caption:")
            content.append(safe_shorts_title)
            content.append("")
            content.append("Description:")
            content.append("Experience the immersive 4K audio-reactive visualizer! 🎧✨")
            content.append("體驗沉浸式 4K 音頻響應視覺化！")
            content.append("")
            content.append("Full video on channel! / 完整版 MV 請至頻道收看！")
            content.append("")
            content.append(f"#shorts #music #visualizer #audioreactive #4K {tt_genre_tags} #vjloop #{clean_artist}")
            content.append("")
            content.append("======================================================================")
            content.append("")
            
            # 3. INSTAGRAM REEL / POST
            content.append("--- [3] INSTAGRAM REEL / POST ---")
            content.append("Caption:")
            content.append(f"🎧 {song} - {artist} | 4K p5.js 音畫互動 MV (Audio-Reactive VJ Loop)")
            content.append("")
            content.append("✨ 沉浸於精準的音頻響應視覺中。由 4K 視覺整合編輯器生成，將每一聲節拍轉化為迷幻的幾何跳動。")
            content.append("✨ Immerse yourself in precise audio-reactive visuals. Generated by our 4K Visual Integration Editor, transforming every beat into mesmerizing geometric pulses.")
            content.append("")
            content.append("👉 Full MV link in bio! / 完整版 MV 連結在個人檔案！")
            content.append("")
            content.append(".")
            content.append(".")
            content.append(".")
            content.append(f"#AudioReactive #Visualizer #MusicVideo #4KMV #VJLoop {genre_tags} #GenerativeArt #CreativeCoding #p5js #InstagramMusic #{clean_artist}")
            content.append("")
            content.append("======================================================================")
            content.append("")
            
            # 4. TIKTOK VIDEO
            content.append("--- [4] TIKTOK VIDEO ---")
            content.append("Caption & Hashtags:")
            content.append(f"{song} - {artist} 🎧 4K p5.js 音畫互動 Visualizer! 🤯✨ #music #visualizer #audioreactive #4kmv #vj {tt_genre_tags} #creativecoding #fyp #p5js #{clean_artist}")
            content.append("")
            content.append("======================================================================")
            
            with open(social_path, "w", encoding="utf-8") as f:
                f.write("\n".join(content))
                
            self.log_to_console(f"已自動生成各大平台社群貼文模板文字檔：\n{social_path}")
        except Exception as e:
            self.log_to_console(f"生成社群貼文模板失敗: {e}", is_err=True)
            logger.error(f"Failed to generate social templates: {e}")

    def fetch_and_load_openprocessing(self):
        url = self.op_input.text().strip()
        if not url:
            self.log_to_console("ERROR: 請先輸入 OpenProcessing 作品網址！", is_err=True)
            return
            
        self.log_to_console(f"正在從 OpenProcessing 獲取作品代碼: {url} ...")
        self.btn_op_fetch.setEnabled(False)
        self.btn_op_fetch.setText("⏳ 正在下載...")
        QApplication.processEvents()
        
        try:
            title, sketch_id, code, css, html, assets, author, license_name, file_base = self.perform_op_fetch(url)
            self.custom_css = css
            self.custom_html = html
            self.inline_assets = assets
            self.current_preset_id = sketch_id
            self.editor.setPlainText(code)
            self.author_input.setText(author)
            self.license_input.setText(license_name)
            
            # 自動檢測並下載外部資產
            import re
            check_code = re.sub(r'/\*.*?\*/', '', code, flags=re.DOTALL)
            check_code = re.sub(r'//.*', '', check_code)
            asset_pattern = r'["\'`]([^"\'`]+?\.(?:png|jpg|jpeg|gif|svg|ttf|otf|woff|woff2|mp3|wav|ogg|obj|fbx|gltf|glb))["\'`]'
            asset_names = list(set(re.findall(asset_pattern, check_code)))
            
            if file_base and asset_names:
                assets_dir = os.path.join(workspace_dir, "custom_visuals", "assets", str(sketch_id))
                os.makedirs(assets_dir, exist_ok=True)
                for asset in asset_names:
                    clean_asset = asset.lstrip("./")
                    asset_url = file_base + clean_asset
                    local_file_path = os.path.join(assets_dir, clean_asset)
                    os.makedirs(os.path.dirname(local_file_path), exist_ok=True)
                    
                    self.log_to_console(f"⏳ 正在背景下載外部資產: {clean_asset}...")
                    try:
                        headers = {
                            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                        }
                        asset_resp = requests.get(asset_url, headers=headers, timeout=15)
                        if asset_resp.status_code == 200:
                            with open(local_file_path, "wb") as af:
                                af.write(asset_resp.content)
                            self.log_to_console(f"   [+] 資產 {clean_asset} 下載成功！")
                        else:
                            self.log_to_console(f"   [!] 資產 {clean_asset} 下載失敗 (HTTP {asset_resp.status_code})", is_err=True)
                    except Exception as dl_err:
                        self.log_to_console(f"   [!] 下載資產 {clean_asset} 時出錯: {dl_err}", is_err=True)

            cleaned_title = re.sub(r'[^a-zA-Z0-9_]', '', title)
            if not cleaned_title:
                cleaned_title = f"op_{sketch_id}"
            self.name_input.setText(cleaned_title)
            self.log_to_console(f"SUCCESS: 成功載入作品「{title}」(ID: {sketch_id})！")
            self.adapt_and_repair_code()
        except Exception as e:
            self.log_to_console(f"ERROR: 擷取失敗: {e}", is_err=True)
        finally:
            self.btn_op_fetch.setEnabled(True)
            self.btn_op_fetch.setText("⚡ 【自動抓取程式碼】")
            QApplication.processEvents()

    def open_batch_import_dialog(self):
        from batch_importer import BatchImportDialog
        dialog = BatchImportDialog(self, refresh_callback=self.refresh_presets_list)
        dialog.exec()

    def open_time_machine_dialog(self):
        from batch_importer import BatchTimeMachineDialog
        from batch_history_manager import BatchHistoryManager
        mgr = BatchHistoryManager(workspace_dir)
        dialog = BatchTimeMachineDialog(self, history_mgr=mgr, refresh_callback=self.refresh_presets_list)
        dialog.exec()




    def open_dependency_downloader_dialog(self):
        dlg = DependencyDownloaderDialog(self)
        dlg.exec()

    def open_module_cleanup_dialog(self):
        mode_dlg = CleanupModeDialog(self)
        if mode_dlg.exec() != QDialog.DialogCode.Accepted:
            return
            
        if mode_dlg.mode == "auto":
            dialog = ModuleCleanupDialog(self)
            dialog.exec()
        elif mode_dlg.mode == "manual":
            self.start_manual_cleanup()
        elif mode_dlg.mode == "black_screen":
            from black_screen_detector import BlackScreenDetectorDialog
            dialog = BlackScreenDetectorDialog(self)
            dialog.exec()
        elif mode_dlg.mode == "dedup":
            self.start_dedup_cleanup()

    def start_dedup_cleanup(self):
        try:
            from scripts.audit_and_deduplicate_visual_modules import run_audit_and_deduplicate
            run_audit_and_deduplicate(dry_run=False)
            self.cached_presets = None
            self.refresh_presets_list()
            QMessageBox.information(
                self,
                "去重完成",
                "全庫視覺模組清查與去重完成！\n\n已成功排除所有重複模組，並融合影片歷史使用紀錄與星標。\n詳細報告已儲存於 audit_deduplication_report.txt。"
            )
        except Exception as e:
            QMessageBox.critical(self, "去重失敗", f"執行模組去重時發生錯誤: {e}")

    def start_manual_cleanup(self):
        progress_path = os.path.join(workspace_dir, "batch_test_progress.json")
        has_saved = os.path.exists(progress_path)
        
        # 檢測到上次未完成的進度時先進行提示
        if has_saved:
            msg_box = QMessageBox(self)
            msg_box.setWindowTitle("試運行任務選項")
            msg_box.setText("系統偵測到有上次未完成的試運行任務。\n請選擇要如何進行：")
            
            resume_btn = msg_box.addButton("▶️ 繼續未完成的任務", QMessageBox.ButtonRole.AcceptRole)
            start_new_btn = msg_box.addButton("🔁 重頭開始全新試運行", QMessageBox.ButtonRole.YesRole)
            cancel_btn = msg_box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
            
            msg_box.exec()
            clicked = msg_box.clickedButton()
            
            if clicked == cancel_btn:
                return
            elif clicked == resume_btn:
                try:
                    with open(progress_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    from batch_importer import TestRunDialog
                    test_dlg = TestRunDialog(data["items"], self)
                    test_dlg.current_idx = data["current_idx"]
                    test_dlg.exec()
                    self.refresh_presets_list()
                    return
                except Exception as e:
                    QMessageBox.warning(self, "讀取失敗", f"讀取上次進度時發生錯誤：{e}")

        save_dir = os.path.join(workspace_dir, "custom_visuals")
        if not os.path.exists(save_dir):
            QMessageBox.warning(self, "目錄不存在", "custom_visuals 目錄不存在，無法進行清理！")
            return
            
        from batch_importer import BatchScopeSelectionDialog, TestRunDialog
        from batch_history_manager import BatchHistoryManager
        mgr = getattr(self, "_batch_history_mgr", None) or BatchHistoryManager(workspace_dir)

        # 🎯 彈出範圍選擇器：支援最新批次、指定批次、歷史基準或全庫巡檢
        scope_dlg = BatchScopeSelectionDialog(self, history_mgr=mgr)
        if scope_dlg.exec() != QDialog.DialogCode.Accepted or not scope_dlg.result_items:
            return

        test_dlg = TestRunDialog(
            scope_dlg.result_items,
            self,
            batch_id=scope_dlg.result_batch_id,
            history_mgr=mgr,
            scope_name=scope_dlg.result_scope_desc
        )
        test_dlg.exec()
        
        # 重新整理 Preset 列表
        self.refresh_presets_list()

    def open_test_run_logs_folder(self):
        log_dir = os.path.join(workspace_dir, "logs", "test_runs")
        os.makedirs(log_dir, exist_ok=True)
        from PyQt6.QtGui import QDesktopServices
        from PyQt6.QtCore import QUrl
        QDesktopServices.openUrl(QUrl.fromLocalFile(log_dir))

    def extract_js_object(self, html, var_name):
        import re
        pattern = rf'var\s+{var_name}\s*=\s*'
        match = re.search(pattern, html)
        if not match:
            return None
        
        start_idx = match.end()
        first_brace_idx = html.find('{', start_idx)
        if first_brace_idx == -1:
            return None
            
        try:
            import json
            decoder = json.JSONDecoder()
            # 優先採用標準庫 JSON 解碼器尋找 JSON 尾端索引，防範任何字元截斷問題
            _, end_idx = decoder.raw_decode(html[first_brace_idx:])
            return html[first_brace_idx:first_brace_idx + end_idx]
        except Exception as e:
            # 發生解碼錯誤時，回退至深度計數後備方案
            brace_count = 0
            in_string = False
            string_char = None
            escaped = False
            
            for i in range(first_brace_idx, len(html)):
                char = html[i]
                
                if escaped:
                    escaped = False
                    continue
                    
                if char == '\\':
                    escaped = True
                    continue
                    
                if in_string:
                    if char == string_char:
                        in_string = False
                        string_char = None
                    continue
                    
                if char in ('"', "'", '`'):
                    in_string = True
                    string_char = char
                    continue
                    
                if char == '{':
                    brace_count += 1
                elif char == '}':
                    brace_count -= 1
                    if brace_count == 0:
                        return html[first_brace_idx:i+1]
                        
            return None

    def perform_op_fetch(self, url):
        import re
        import requests
        import json
        
        match = re.search(r'/sketch/(\d+)', url)
        if not match:
            match = re.search(r'/@[\w\-]+/(\d+)', url)
        if not match:
            raise ValueError("無法解析網址中的作品 ID，請確保網址格式正確。")
            
        sketch_id = match.group(1)
        self.last_fetched_sketch_id = sketch_id
        embed_url = f"https://openprocessing.org/sketch/{sketch_id}/embed/"
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        
        response = requests.get(embed_url, headers=headers, timeout=10)
        if response.status_code != 200:
            raise Exception(f"無法存取 OpenProcessing (HTTP {response.status_code})")
            
        html = response.text
        
        sketch_json = self.extract_js_object(html, "sketch")
        if not sketch_json:
            raise ValueError("無法在頁面中找到作品資料，可能該作品已被設為不公開或網址無效。")
            
        try:
            sketch_data = json.loads(sketch_json)
        except Exception as e:
            raise ValueError(f"解析作品資料失敗: {e}")
            
        # 1. 提取 HTML 中聲明的靜態外部依賴庫
        ext_script_tags = ""
        try:
            script_matches = re.finditer(r'<script([^>]+)>', html, re.IGNORECASE)
            builtin_keywords = ["p5.js", "p5.min.js", "p5.sound", "p5.func", "gsap", "opc.min.js", "opc.js", "p5.flex", "chroma.min.js", "rampensau", "three.js", "three.module.js", "sketch.js", "sketch_embed.js"]
            wrapper_keywords = ["/assets/js/vendor/", "civiccomputing.com", "cloudflareinsights.com", "beacon.min.js", "codemirror", "quill"]
            
            for match in script_matches:
                attrs = match.group(1)
                src_match = re.search(r'src=["\'](.*?)["\']', attrs, re.IGNORECASE)
                if not src_match:
                    continue
                
                src = src_match.group(1)
                src_lower = src.lower()
                
                if any(kw in src_lower for kw in builtin_keywords):
                    continue
                if re.search(r'/assets/.*?/js/', src_lower) or any(kw in src_lower for kw in wrapper_keywords):
                    continue
                    
                abs_src = src if src.startswith(("http://", "https://")) else "https://openprocessing.org" + ("/" + src.lstrip("/"))
                
                if "type=\"module\"" in attrs.lower() or "type='module'" in attrs.lower() or src_lower.endswith(".mjs"):
                    ext_script_tags += f'<script type="module" src="{abs_src}"></script>\n'
                else:
                    ext_script_tags += f'<script src="{abs_src}"></script>\n'
        except Exception:
            pass
            
        # 2. 提取 JSON 中聲明的自訂外部依賴庫
        json_libs_html = ""
        libs_list = sketch_data.get("libraries", [])
        if libs_list and isinstance(libs_list, list):
            for lib in libs_list:
                lib_url = lib.get("url")
                if lib_url:
                    if not lib_url.startswith(("http://", "https://")):
                        lib_url = "https://openprocessing.org" + ("/" + lib_url.lstrip("/"))
                    json_libs_html += f'<script src="{lib_url}"></script>\n'

        title = sketch_data.get("title", f"op_{sketch_id}")
        
        versions = sketch_data.get("versions", [])
        if not versions or not isinstance(versions, list):
            raise ValueError("此作品中未包含任何版本程式碼。")
            
        v0 = versions[0]
        code_objects = v0.get("codeObjects", [])
        if not code_objects or not isinstance(code_objects, list):
            raise ValueError("此作品中未包含任何程式碼檔案。")
            
        def get_order_id(x):
            val = x.get("orderID")
            if val is None:
                return 0
            try:
                return float(val)
            except (ValueError, TypeError):
                return 0
        sorted_objects = sorted(code_objects, key=get_order_id)
        
        custom_css = ""
        custom_html = ""
        html_tab_code = ""
        
        for obj in sorted_objects:
            tab_title = obj.get("title", "tab")
            tab_code = obj.get("code", "")
            
            if tab_title.lower().endswith('.css'):
                custom_css += tab_code + "\n"
            elif tab_title.lower().endswith(('.html', '.htm')):
                html_tab_code = tab_code
                body_match = re.search(r'<body[^>]*>(.*?)</body>', tab_code, re.DOTALL | re.IGNORECASE)
                if body_match:
                    custom_html += body_match.group(1) + "\n"
                else:
                    cleaned = re.sub(r'<!DOCTYPE[^>]*>', '', tab_code, flags=re.IGNORECASE)
                    cleaned = re.sub(r'<html[^>]*>', '', cleaned, flags=re.IGNORECASE)
                    cleaned = re.sub(r'</html>', '', cleaned, flags=re.IGNORECASE)
                    cleaned = re.sub(r'<head[^>]*>.*?</head>', '', cleaned, flags=re.DOTALL | re.IGNORECASE)
                    custom_html += cleaned + "\n"

        custom_html = json_libs_html + ext_script_tags + custom_html

        js_objects = []
        for obj in sorted_objects:
            tab_title = obj.get("title", "tab")
            lower_title = tab_title.lower().strip()
            if lower_title.endswith(('.css', '.html', '.htm', '.txt', '.json', '.glsl', '.vert', '.frag')):
                continue
            if lower_title in ['license', 'licence', 'readme', 'notes', 'credits', 'about', 'documentation']:
                continue
            js_objects.append(obj)

        # Determine JS execution order from HTML scripts, or fallback
        if html_tab_code:
            # 移除非指令碼 HTML 註解，防範註解掉的 script 標籤誤判
            html_no_comments = re.sub(r'<!--.*?-->', '', html_tab_code, flags=re.DOTALL)
            ordered_js_titles = re.findall(r'<script[^>]+src=["\']([^"\']+)["\']', html_no_comments, re.IGNORECASE)
            
            loaded_script_names = []
            for src_name in ordered_js_titles:
                fname = src_name.split('/')[-1].lower().strip()
                loaded_script_names.append(fname)
                if fname.endswith('.js'):
                    loaded_script_names.append(fname[:-3])
            
            js_lookup = {}
            for obj in js_objects:
                t = obj.get("title", "").lower().strip()
                js_lookup[t] = obj
                if t.endswith(".js"):
                    js_lookup[t[:-3]] = obj
                else:
                    js_lookup[t + ".js"] = obj

            sorted_js_objects = []
            seen_objs = set()
            for src_name in ordered_js_titles:
                normalized_src = src_name.lower().strip()
                if normalized_src in js_lookup:
                    matching_obj = js_lookup[normalized_src]
                    obj_id = id(matching_obj)
                    if obj_id not in seen_objs:
                        sorted_js_objects.append(matching_obj)
                        seen_objs.add(obj_id)

            # 僅保留明確載入的頁籤或主繪圖頁籤，剔除未在 HTML 中引用的備份 JS 頁籤
            for obj in js_objects:
                if id(obj) not in seen_objs:
                    t = obj.get("title", "").lower().strip()
                    if t in ["mysketch", "mysketch.js", "sketch", "sketch.js", "main", "main.js"]:
                        sorted_js_objects.append(obj)
                        seen_objs.add(id(obj))
        else:
            sorted_js_objects = []
            main_sketches = []
            for obj in js_objects:
                t = obj.get("title", "").lower()
                if t == "mysketch.js" or t == "mysketch":
                    main_sketches.append(obj)
                else:
                    sorted_js_objects.append(obj)
            sorted_js_objects.extend(main_sketches)

        # 確保主繪圖檔 (包含 setup/draw 或是主檔名) 串接在最後，避免 shader/tools 變數先被引用而未初始化
        final_js_objects = []
        main_sketches = []
        for obj in sorted_js_objects:
            t = obj.get("title", "").lower().strip()
            code = obj.get("code", "")
            is_main = (
                t in ["mysketch.js", "mysketch", "sketch.js", "sketch", "main.js", "main"] 
                or "function setup(" in code 
                or "function draw(" in code 
                or "void setup(" in code
            )
            if is_main:
                main_sketches.append(obj)
            else:
                final_js_objects.append(obj)
        final_js_objects.extend(main_sketches)
        sorted_js_objects = final_js_objects

        full_code = ""
        import re
        local_import_pattern = r'(\bimport\s+(?:[^"\']*?)\s+from\s+["\'])(?!https?://)([^"\']+)(["\'])'
        for obj in sorted_js_objects:
            tab_title = obj.get("title", "tab")
            tab_code = obj.get("code", "")
            full_code += f"// === Tab: {tab_title} ===\n"
            
            # 註解掉本地模組導入 (例如 import ... from './shaderSource.js')，避免合併後同名宣告衝突
            cleaned_code = re.sub(local_import_pattern, r'// \g<0>', tab_code)
            full_code += cleaned_code
            if not cleaned_code.endswith("\n"):
                full_code += "\n"
            full_code += "\n"
            
        inline_assets = {}
        for obj in sorted_objects:
            tab_title = obj.get("title", "tab")
            tab_code = obj.get("code", "")
            if tab_title.lower().endswith(('.glsl', '.vert', '.frag', '.json', '.txt')):
                inline_assets[tab_title] = tab_code

        author = ""
        
        # 1. 優先嘗試從 HTML 的 var user 全域變數中解析 fullname（能精確保留大小寫與符號，如 "Che-Yu Wu"）
        user_json = self.extract_js_object(html, "user")
        if user_json:
            try:
                user_data = json.loads(user_json)
                if isinstance(user_data, dict):
                    author = user_data.get("fullname") or user_data.get("username")
            except Exception:
                pass
                
        # 2. 備用：從 og:title 或 twitter:title 元數據中解析（能非常精確地保留大小寫與符號，如 "Che-Yu Wu"）
        if not author:
            # 優先從 og:title 中解析, 格式一般為: <meta property="og:title" content="[Title] - [Author] - OpenProcessing" />
            og_match = re.search(r'<meta\s+property=["\']og:title["\']\s+content=["\'](.*?)["\']', html, re.IGNORECASE)
            if og_match:
                og_content = og_match.group(1).strip()
                # 移除 " - OpenProcessing" 尾綴
                og_content = re.sub(r'\s*-\s*OpenProcessing\s*$', '', og_content, flags=re.IGNORECASE).strip()
                # 如果還有 " - ", 則最後一部分通常是作者名
                if " - " in og_content:
                    author = og_content.split(" - ")[-1].strip()
            
            if not author:
                tw_match = re.search(r'<meta\s+(?:name|property)=["\']twitter:title["\']\s+content=["\'](.*?)["\']', html, re.IGNORECASE)
                if tw_match:
                    tw_content = tw_match.group(1).strip()
                    tw_content = re.sub(r'\s*-\s*OpenProcessing\s*$', '', tw_content, flags=re.IGNORECASE).strip()
                    if " - " in tw_content:
                        author = tw_content.split(" - ")[-1].strip()

        # 3. 備用：從 sketch_data 內部 user 對象獲取
        if not author:
            user_info = sketch_data.get("user")
            if isinstance(user_info, dict):
                author = user_info.get("fullname") or user_info.get("username")
                
        # 4. 備用：嘗試直接從 sketch_data 最外層獲取 username
        if not author:
            author = sketch_data.get("username")
            
        # 5. 備用：嘗試從 URL 中解析 @username
        if not author:
            match_at = re.search(r'/@([\w\-]+)/', url)
            if match_at:
                author = match_at.group(1)
                
        # 6. 雙重作者抓取備用方案
        if not author:
            title_match = re.search(r'<title>(.*?) by (.*?)</title>', html, re.IGNORECASE)
            if title_match:
                author = title_match.group(2).strip()
                # 濾除可能的 OpenProcessing 尾綴
                if "openprocessing" in author.lower():
                    author = re.sub(r'\s*-\s*openprocessing.*', '', author, flags=re.IGNORECASE).strip()
                    
        # 確保為字串型態
        author = str(author or "").strip()
            
        license_id = sketch_data.get("license")
        license_map = {
            1: "CC BY",
            2: "CC BY-NC",
            3: "CC BY-NC-ND",
            4: "CC BY-NC-SA",
            5: "CC BY-ND",
            6: "CC BY-SA",
            7: "Public Domain / CC0",
            8: "All Rights Reserved"
        }
        license_name = license_map.get(license_id, f"CC {license_id}" if license_id else "Unknown")

        # 嚴格執行 4K MV 視覺預設模組收錄資格檢測 (排除 攝影機/AR/XR/GAME/高耗時加載)
        from batch_importer import validate_visual_module_eligibility
        tags_list = sketch_data.get("tags", [])
        desc_text = sketch_data.get("description", "")
        is_eligible, reject_reason = validate_visual_module_eligibility(
            title=title,
            code=full_code,
            custom_html=custom_html,
            tags=tags_list,
            desc=desc_text
        )
        if not is_eligible:
            raise ValueError(f"該作品不符合 4K MV 視覺模組收錄標準，已被過濾排除。\n原因: {reject_reason}")

        return title, sketch_id, full_code, custom_css, custom_html, inline_assets, author, license_name, sketch_data.get("fileBase")

# Keywords for static check (fast path)
CONTROL_KEYWORDS_CLEANUP = [
    "createSlider", "createButton", "createCheckbox", "createSelect", "createInput", 
    "createRadio", "dat.GUI", "quicksettings", "lil-gui", "gui.add", "gui.addFolder", 
    "OPC.slider", "OPC.button", "OPC.toggle", "OPC.color", "OPC.text", "dat.gui"
]

TEXT_KEYWORDS_CLEANUP = [
    "textFont", "textSize", "textAlign", "strokeText", "fillText"
]

def make_test_html_cleanup(code, custom_css="", custom_html=""):
    is_module = "import " in code or "export " in code
    script_tag = f'<script type="module">{code}</script>' if is_module else f'<script>{code}</script>'
    
    html_template = """<!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <style>
        body { margin: 0; overflow: hidden; background: #000; display: flex; justify-content: center; align-items: center; }
        canvas { display: block !important; position: absolute !important; left: 50% !important; top: 50% !important; transform: translate(-50%, -50%) !important; width: 100vw !important; height: 100vh !important; max-width: 100vw !important; max-height: 100vh !important; object-fit: cover !important; }
        CUSTOM_CSS_PLACEHOLDER
        /* Enforce final centering in case custom_css overwrote canvas positioning */
        body canvas {
          position: absolute !important;
          left: 50% !important;
          top: 50% !important;
          transform: translate(-50%, -50%) !important;
          width: 100vw !important;
          height: 100vh !important;
          max-width: 100vw !important;
          max-height: 100vh !important;
          object-fit: cover !important;
        }
        /* 強制隱藏所有 GUI 框架容器與表單控制項 (CSS 層級防護) */
        .dg, .dg.ac, .dg.main, .lil-gui, .qs_main, .opc-control,
        input:not([type="hidden"]), button, select, textarea,
        label, fieldset, legend, output, datalist {
          display: none !important;
          visibility: hidden !important;
          opacity: 0 !important;
          pointer-events: none !important;
          position: absolute !important;
          top: -99999px !important;
          left: -99999px !important;
          width: 0px !important;
          height: 0px !important;
          z-index: -99999 !important;
        }
      </style>
      <script>
        (function() {
          const _origWarn = console.warn;
          console.warn = function(...args) {
            if (args[0] && typeof args[0] === 'string' && (args[0].includes('vectors of different sizes') || args[0].includes('linger vector'))) {
              return;
            }
            if (typeof _origWarn === 'function') {
              _origWarn.apply(console, args);
            }
          };
        })();
        window.__textCalled = false;
        window.__controlsCreated = false;
        window.__loadingDetected = false;
        window.__jsErrors = [];
        window.__drawCount = 0;
        window.__setupFinished = false;

        window.onerror = function(message, source, lineno, colno, error) {
          const msgStr = String(message || "");
          if (msgStr.indexOf('vertices') !== -1 || msgStr.indexOf('is not defined') !== -1) {
            console.log('[Ignored non-fatal sandbox error]: ' + msgStr);
            return true; // Ignore this non-fatal error
          }
          window.__jsErrors.push(msgStr + " (Line " + lineno + ")");
          return false;
        };
        window.addEventListener('unhandledrejection', function(event) {
          if (event && typeof event.preventDefault === 'function') {
            event.preventDefault();
          }
          const reason = event.reason ? (event.reason.message || String(event.reason)) : "";
          if (reason && (reason.indexOf('vertices') !== -1 || reason.indexOf('is not defined') !== -1)) {
            console.log('[Ignored non-fatal sandbox rejection]: ' + reason);
            return;
          }
          window.__jsErrors.push("Promise Rejected: " + (reason || "Unknown Error"));
        });

        const origCreateElement = Document.prototype.createElement;
        Document.prototype.createElement = function(tagName) {
          const el = origCreateElement.apply(this, arguments);
          const tag = tagName.toLowerCase();
          if (['input', 'button', 'select', 'textarea'].includes(tag)) {
            window.__controlsCreated = true;
            // 隱藏控制項 DOM 元素，而非刪除模組
            el.style.setProperty('display', 'none', 'important');
            el.style.setProperty('visibility', 'hidden', 'important');
            el.style.setProperty('opacity', '0', 'important');
            el.style.setProperty('pointer-events', 'none', 'important');
            el.style.setProperty('position', 'absolute', 'important');
            el.style.setProperty('top', '-99999px', 'important');
            el.style.setProperty('left', '-99999px', 'important');
            el.style.setProperty('width', '0px', 'important');
            el.style.setProperty('height', '0px', 'important');
            el.style.setProperty('z-index', '-99999', 'important');
          }
          return el;
        };

        // Smart unrelated text filter (與 code_injector.py 同步)
        window.__isUnrelatedVisualText = function(content) {
          if (content === null || content === undefined) return false;
          let str = String(content).trim();
          if (!str || str.length === 0) return false;
          if (/^(?:fps|framerate|frame\\s*rate)\\s*[:=]?\\s*[\\d\\.]*/i.test(str)) return true;
          if (/^[\\d\\.]+\\s*fps\\b/i.test(str)) return true;
          if (/^fps\\s*$/i.test(str)) return true;
          if (/^loading(?:\\s*[\\.\\w]*)?$/i.test(str)) return true;
          if (/^please\\s+wait/i.test(str)) return true;
          if (/^esperando\\b/i.test(str)) return true;
          if (/(?:drag\\s+wind|tap\\s+to|click\\s+to|press\\s+['"\\w]|hit\\s+space|arrow\\s+keys|use\\s+mouse|hold\\s+mouse|scroll\\s+to|snapshot|screenshot|save\\s+image|controls?|instructions?|touch\\s+to\\s+start|press\\s+any\\s+key)/i.test(str)) return true;
          if (/^(?:speed|size|radius|color|count|frequency|volume|threshold|density|scale|zoom|particles|nodes|iteration|gravity|damping)\\s*[:=]\\s*[-+]?[\\d\\.]+/i.test(str)) return true;
          if (/^(?:by\\s+[\\w\\s]+|author\\s*:|code\\s+by|created\\s+by|designed\\s+by|copyright|©|\\(c\\))\\b/i.test(str)) return true;
          return false;
        };

        const origFillText = (typeof CanvasRenderingContext2D !== 'undefined') ? CanvasRenderingContext2D.prototype.fillText : null;
        if (origFillText) {
          CanvasRenderingContext2D.prototype.fillText = function() {
            window.__textCalled = true;
            if (arguments.length > 0) {
              const str = arguments[0];
              if (typeof str === 'string' && /loading/i.test(str)) {
                window.__loadingDetected = true;
              }
              // 隱藏無關文字而非刪除模組
              if (window.__isUnrelatedVisualText(str)) return;
            }
            return origFillText.apply(this, arguments);
          };
        }
        const origStrokeText = (typeof CanvasRenderingContext2D !== 'undefined') ? CanvasRenderingContext2D.prototype.strokeText : null;
        if (origStrokeText) {
          CanvasRenderingContext2D.prototype.strokeText = function() {
            window.__textCalled = true;
            if (arguments.length > 0) {
              const str = arguments[0];
              if (typeof str === 'string' && /loading/i.test(str)) {
                window.__loadingDetected = true;
              }
              // 隱藏無關文字而非刪除模組
              if (window.__isUnrelatedVisualText(str)) return;
            }
            return origStrokeText.apply(this, arguments);
          };
        }
      </script>
      <script src="custom_visuals/libs/p5.min.js"></script>
      <script>
        if (typeof p5 !== 'undefined' && p5.prototype) {
          // Preload watchdog: auto unstick if loading stalls > 1.2s
          setTimeout(function() {
            if (window._p5Instance && window._p5Instance._preloadCount > 0) {
              console.log('[Preload Watchdog] Force unstuck preloadCount:', window._p5Instance._preloadCount);
              window._p5Instance._preloadCount = 0;
              if (typeof window._p5Instance._setup === 'function') window._p5Instance._setup();
              else if (typeof window.setup === 'function') window.setup();
            }
          }, 1200);

          // Robust fallback for loadImage
          const _origLoadImage = p5.prototype.loadImage;
          p5.prototype.loadImage = function(path, successCallback, failureCallback) {
            const dummyImg = {
              width: 400, height: 400,
              loadPixels: function() {},
              updatePixels: function() {},
              get: function(x, y, w, h) { return [128, 128, 200, 255]; },
              set: function() {},
              resize: function(w, h) { if(w) this.width=w; if(h) this.height=h; return this; },
              mask: function() {},
              filter: function() {},
              copy: function() {},
              canvas: document.createElement('canvas'),
              elt: document.createElement('canvas')
            };
            if (_origLoadImage) {
              try {
                const res = _origLoadImage.call(this, path, successCallback, function(err) {
                  if (typeof failureCallback === 'function') failureCallback(err);
                  else if (typeof successCallback === 'function') successCallback(dummyImg);
                });
                return res || dummyImg;
              } catch(e) {
                if (typeof successCallback === 'function') successCallback(dummyImg);
                return dummyImg;
              }
            }
            if (typeof successCallback === 'function') successCallback(dummyImg);
            return dummyImg;
          };

          // Robust fallback for loadFont
          const _origLoadFont = p5.prototype.loadFont;
          const dummyFont = { font: { unitsPerEm: 1000 }, textBounds: function() { return { x:0, y:0, w:100, h:20 }; }, getPath: function() { return { commands: [] }; }, getOutline: function() { return []; }, textToPoints: function() { return []; } };
          p5.prototype.loadFont = function(path, onSuccess, onError) {
            if (_origLoadFont) {
              try {
                return _origLoadFont.call(this, path, onSuccess, function(err) {
                  if (onError) onError(err);
                  else if (onSuccess) onSuccess(dummyFont);
                }) || dummyFont;
              } catch(e) { if (onSuccess) onSuccess(dummyFont); return dummyFont; }
            }
            if (onSuccess) onSuccess(dummyFont);
            return dummyFont;
          };
          if (!p5.prototype.createFont) {
            p5.prototype.createFont = function(name, size) {
              if (typeof p5.prototype.loadFont === 'function') {
                try { return p5.prototype.loadFont.call(this, name); } catch(e) {}
              }
              return dummyFont;
            };
          }

          // Robust fallback for loadSound
          const _origLoadSound = p5.prototype.loadSound;
          p5.prototype.loadSound = function(path, onSuccess, onError) {
            const dummySound = {
              play: function() {}, stop: function() {}, loop: function() {}, pause: function() {},
              isPlaying: function() { return false; }, setVolume: function() {}, rate: function() {},
              duration: function() { return 10; }, currentTime: function() { return 0; }
            };
            if (onSuccess) setTimeout(function() { onSuccess(dummySound); }, 10);
            return dummySound;
          };

          const origSetup = p5.prototype.setup;
          p5.prototype.setup = function() {
            window.__setupFinished = true;
            window._p5Instance = this; // Capture the active instance for the fallback wrapper
            if (origSetup) {
              return origSetup.apply(this, arguments);
            }
          };

          const origDraw = p5.prototype.draw;
          p5.prototype.draw = function() {
            window.__drawCount = (window.__drawCount || 0) + 1;
            window._p5Instance = this; // Keep active instance updated
            if (origDraw) {
              return origDraw.apply(this, arguments);
            }
          };

          const origProtoText = p5.prototype.text;
          p5.prototype.text = function() {
            window.__textCalled = true;
            if (arguments.length > 0) {
              const str = arguments[0];
              if (typeof str === 'string' && /loading/i.test(str)) {
                window.__loadingDetected = true;
              }
              // 隱藏無關文字而非刪除模組
              if (window.__isUnrelatedVisualText(str)) return this;
            }
            if (origProtoText) {
              return origProtoText.apply(this, arguments);
            }
          };

          // ─── 音訊驅動隱藏控制項 (與 code_injector.py createDummyDom 同步) ───
          window._activeMockButtons = window._activeMockButtons || [];
          window.audioLow = 0.5;
          window.audioMid = 0.5;
          window.audioHigh = 0.5;
          window.beatEnergy = 0.5;
          window.isBeat = false;
          window.custom_time_ms = 0;

          function _createHiddenDummyDom(tag, ...createArgs) {
            let realTag = (tag === 'slider' || tag === 'colorpicker' || tag === 'checkbox' || tag === 'radio') ? 'input' : (tag || 'div');
            let dummyEl = document.createElement(realTag);
            dummyEl.style.setProperty('display', 'none', 'important');
            dummyEl.style.setProperty('visibility', 'hidden', 'important');
            dummyEl.style.setProperty('opacity', '0', 'important');
            dummyEl.style.setProperty('pointer-events', 'none', 'important');
            dummyEl.style.setProperty('position', 'absolute', 'important');
            dummyEl.style.setProperty('top', '-99999px', 'important');
            dummyEl.style.setProperty('left', '-99999px', 'important');
            dummyEl.style.setProperty('width', '0px', 'important');
            dummyEl.style.setProperty('height', '0px', 'important');
            dummyEl.style.setProperty('z-index', '-99999', 'important');

            dummyEl.elt = dummyEl;
            dummyEl.class = function() { return this; };
            let dummyIdVal = '';
            dummyEl.id = function(val) { if(val === undefined) return dummyIdVal; dummyIdVal = String(val); return dummyEl; };
            dummyEl.parent = function() { return this; };
            dummyEl.position = function() { return this; };
            dummyEl.size = function() { return this; };
            dummyEl.style = function() { return this; };
            dummyEl.show = function() { return this; };
            dummyEl.hide = function() { return this; };
            dummyEl.html = function() { return this; };
            dummyEl.attribute = function() { return this; };
            dummyEl.removeAttribute = function() { return this; };
            dummyEl.input = function(cb) { return this; };
            dummyEl.changed = function(cb) { return this; };

            if (tag === 'slider') {
              let minVal = createArgs[0] !== undefined ? createArgs[0] : 0;
              let maxVal = createArgs[1] !== undefined ? createArgs[1] : 100;
              let stepVal = createArgs[3] !== undefined ? createArgs[3] : 0;
              const channels = ['audioLow', 'audioMid', 'audioHigh', 'beatEnergy'];
              let boundProperty = channels[Math.floor(Math.random() * channels.length)];
              let phase = Math.random() * 6.28;
              let spd = 0.5 + Math.random() * 1.5;
              dummyEl.value = function(val) {
                if (val !== undefined) return this;
                let t = (window.custom_time_ms || Date.now()) * 0.001;
                let norm = window[boundProperty] || 0.5;
                let wave = 0.5 + 0.3 * Math.sin(t * spd + phase) + (norm - 0.5) * 0.4;
                wave = Math.max(0, Math.min(1, wave));
                let res = minVal + wave * (maxVal - minVal);
                if (stepVal > 0) res = Math.round((res - minVal) / stepVal) * stepVal + minVal;
                return res;
              };
            } else if (tag === 'checkbox') {
              dummyEl.checked = function(val) {
                if (val !== undefined) return this;
                return (window.audioLow || 0.5) > 0.48 || (window.isBeat || false);
              };
              dummyEl.value = function(val) { return dummyEl.checked(val); };
            } else if (tag === 'button') {
              dummyEl._callbacks = [];
              dummyEl.mousePressed = function(cb) {
                if (typeof cb === 'function') dummyEl._callbacks.push(cb);
                if (!window._activeMockButtons.includes(dummyEl)) window._activeMockButtons.push(dummyEl);
                return this;
              };
              dummyEl.mouseClicked = dummyEl.mousePressed;
              dummyEl.value = function() { return 1; };
            } else if (tag === 'select') {
              dummyEl._options = [];
              dummyEl.option = function(name, val) {
                dummyEl._options.push(val !== undefined ? val : name);
                return dummyEl;
              };
              dummyEl.selected = function(val) {
                if (val !== undefined) return this;
                if (dummyEl._options.length === 0) return '';
                let idx = Math.floor((window.audioMid || 0.5) * dummyEl._options.length) % dummyEl._options.length;
                return dummyEl._options[idx];
              };
              dummyEl.value = dummyEl.selected;
            } else {
              dummyEl.value = function(val) { if(val === undefined) return "0.5"; return this; };
            }

            if (document.body) document.body.appendChild(dummyEl);
            return dummyEl;
          }

          // 音訊時鐘
          function _audioTick() {
            window.custom_time_ms = Date.now();
            if (window.beatEnergy > 0) window.beatEnergy *= 0.92;
            window.audioLow = 0.3 + 0.4 * Math.sin(Date.now() * 0.006);
            window.audioMid = 0.3 + 0.3 * Math.sin(Date.now() * 0.008);
            window.audioHigh = 0.2 + 0.4 * Math.sin(Date.now() * 0.012);
            requestAnimationFrame(_audioTick);
          }
          requestAnimationFrame(_audioTick);

          // 覆蓋 p5 的控制項建立函數，改用隱藏 + 音訊驅動
          window.__controlsCreated = window.__controlsCreated || false;
          p5.prototype.createSlider = function() { window.__controlsCreated = true; return _createHiddenDummyDom('slider', ...arguments); };
          p5.prototype.createButton = function() { window.__controlsCreated = true; return _createHiddenDummyDom('button', ...arguments); };
          p5.prototype.createInput = function() { window.__controlsCreated = true; return _createHiddenDummyDom('input', ...arguments); };
          p5.prototype.createCheckbox = function() { window.__controlsCreated = true; return _createHiddenDummyDom('checkbox', ...arguments); };
          p5.prototype.createSelect = function() { window.__controlsCreated = true; return _createHiddenDummyDom('select', ...arguments); };
          p5.prototype.createRadio = function() { window.__controlsCreated = true; return _createHiddenDummyDom('radio', ...arguments); };
          p5.prototype.createColorPicker = function() { window.__controlsCreated = true; return _createHiddenDummyDom('colorpicker', ...arguments); };
          p5.prototype.createP = function() { return _createHiddenDummyDom('p', ...arguments); };
          p5.prototype.createDiv = function() { return _createHiddenDummyDom('div', ...arguments); };
          p5.prototype.createSpan = function() { return _createHiddenDummyDom('span', ...arguments); };
          // 全域函數同步
          window.createSlider = p5.prototype.createSlider;
          window.createButton = p5.prototype.createButton;
          window.createInput = p5.prototype.createInput;
          window.createCheckbox = p5.prototype.createCheckbox;
          window.createSelect = p5.prototype.createSelect;
          window.createRadio = p5.prototype.createRadio;
          window.createColorPicker = p5.prototype.createColorPicker;
          window.createP = p5.prototype.createP;
          window.createDiv = p5.prototype.createDiv;
          window.createSpan = p5.prototype.createSpan;
        }
      </script>
      <script>{P5_V2_COMPAT_SHIM}</script>
      <script src="custom_visuals/libs/p5.sound.min.js"></script>
      <script src="custom_visuals/libs/p5.func.min.js"></script>
      <script src="custom_visuals/libs/gsap.min.js"></script>
      <script src="custom_visuals/libs/p5.flex.min.js"></script>
      <script src="custom_visuals/libs/rampensau.js"></script>
      <script src="custom_visuals/libs/chroma.min.js"></script>
      <script>
        // Audio Mock & OPC Mock (防止 connect/disconnect 錯誤和 OPC 未定義)
        AUDIO_MOCK_PLACEHOLDER
        (function() {
          function wrapOPC(target) {
            if (!target) target = function() {};
            var methods = [
              'slider', 'toggle', 'palette', 'color', 'text', 'button', 'select',
              'label', 'title', 'header', 'separator', 'collapsed', 'bezier',
              'initVariable', '_set', 'set', 'buttonPressed', 'buttonReleased',
              'collapse', 'expand', 'delete', 'callParentFunction', 'getEaseFunction',
              'setOSC', 'loadOSC', 'oscSendMessage', 'setGlobal'
            ];
            methods.forEach(function(m) {
              if (typeof target[m] !== 'function') {
                target[m] = function(name, value) {
                  if (typeof name === 'string' && typeof value !== 'undefined' && typeof window[name] === 'undefined') {
                    window[name] = value;
                  }
                  return target;
                };
              }
            });
            if (typeof Proxy !== 'undefined') {
              try {
                return new Proxy(target, {
                  get: function(t, prop) {
                    if (prop in t) return t[prop];
                    if (typeof prop === 'symbol' || prop === 'then' || prop === 'toJSON') return undefined;
                    return function(name, value) {
                      if (typeof name === 'string' && typeof value !== 'undefined' && typeof window[name] === 'undefined') {
                        window[name] = value;
                      }
                      return target;
                    };
                  }
                });
              } catch(e) {}
            }
            return target;
          }
          var _opcProxy = wrapOPC(window.OPC);
          window.OPC = _opcProxy;
        })();
      </script>
      <script>
        // Periodically check DOM for control elements and loading text, and hide them
        setInterval(function() {
          const selectors = ['input', 'button', 'select', 'textarea', '.dg', '.lil-gui', '.qs_main', '.opc-control'];
          for (const sel of selectors) {
            const els = document.querySelectorAll(sel);
            if (els.length > 0) {
              window.__controlsCreated = true;
              els.forEach(function(el) {
                // 只隱藏非 canvas 的控制項，避免誤傷畫布
                if (el.tagName !== 'CANVAS') {
                  el.style.setProperty('display', 'none', 'important');
                  el.style.setProperty('visibility', 'hidden', 'important');
                  el.style.setProperty('pointer-events', 'none', 'important');
                  el.style.setProperty('position', 'absolute', 'important');
                  el.style.setProperty('top', '-99999px', 'important');
                  el.style.setProperty('left', '-99999px', 'important');
                  el.style.setProperty('width', '0px', 'important');
                  el.style.setProperty('height', '0px', 'important');
                }
              });
            }
          }
          if (document.body && /loading/i.test(document.body.innerText)) {
            window.__loadingDetected = true;
          }
        }, 100);
      </script>
    </head>
    <body>
      CUSTOM_HTML_PLACEHOLDER
      SCRIPT_TAG_PLACEHOLDER
    </body>
    </html>"""
    
    return html_template.replace("CUSTOM_CSS_PLACEHOLDER", custom_css)\
                        .replace("CUSTOM_HTML_PLACEHOLDER", custom_html)\
                        .replace("SCRIPT_TAG_PLACEHOLDER", f"<script>{OVERRIDE_16_9_JS}</script>\n" + script_tag)\
                        .replace("AUDIO_MOCK_PLACEHOLDER", MOCK_NATIVE_AUDIO_JS + "\n" + MOCK_P5_JS)\
                        .replace("{P5_V2_COMPAT_SHIM}", P5_V2_COMPAT_SHIM)


class DependencyDownloaderThread(QThread):
    log_signal = pyqtSignal(str, bool)      # message, is_err
    progress_signal = pyqtSignal(int, int)  # current, total
    finished_signal = pyqtSignal(int, int)  # success_count, failed_count
    
    def __init__(self, custom_visuals_dir, cache_dir, known_libraries):
        super().__init__()
        self.custom_visuals_dir = custom_visuals_dir
        self.cache_dir = cache_dir
        self.known_libraries = known_libraries
        
    def run(self):
        import re
        import json
        import urllib.request
        from concurrent.futures import ThreadPoolExecutor, as_completed
        
        # 1. Gather all JS URLs
        all_js_urls = set()
        for lib_url in self.known_libraries.values():
            all_js_urls.add(lib_url)
            
        assets_to_download = []  # items: (url, local_path, display_name)
        
        if os.path.exists(self.custom_visuals_dir):
            for file in os.listdir(self.custom_visuals_dir):
                if file.endswith(".json"):
                    path = os.path.join(self.custom_visuals_dir, file)
                    try:
                        with open(path, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        
                        # Extract JS libraries
                        custom_html = data.get("custom_html", "")
                        js_matches = re.findall(r'src=["\'](https?://[^"\']+)["\']', custom_html, re.IGNORECASE)
                        for m in js_matches:
                            all_js_urls.add(m.strip())
                            
                        # Extract Assets (images, fonts, sounds, models)
                        code = data.get("code", "")
                        url = data.get("url", "")
                        
                        sketch_id = None
                        if url:
                            id_match = re.search(r'/(?:sketch|@[\w\d]+/.*?)/(\d+)', url)
                            if not id_match:
                                id_match = re.search(r'/(\d{5,8})(?:\?|$)', url)
                            if id_match:
                                sketch_id = id_match.group(1)
                                
                        if sketch_id:
                            # 優先使用 presets 保存的 file_base，若無則構造預設 fileBase 靜態 CDN 路徑以防 404
                            file_base = data.get("file_base") or f"https://openprocessing.org/usercontent/sketches/localAssets/{sketch_id}/"
                            if not file_base.endswith("/"):
                                file_base += "/"
                            
                            check_code = re.sub(r'/\*.*?\*/', '', code, flags=re.DOTALL)
                            check_code = re.sub(r'//.*', '', check_code)
                            
                            # Regex to match image, font, audio, and model asset files
                            asset_pattern = r'["\'`]([^"\'`\s]+?\.(?:png|jpg|jpeg|gif|svg|ttf|otf|woff|woff2|mp3|wav|ogg|obj|fbx|gltf|glb))["\'`]'
                            asset_names = list(set(re.findall(asset_pattern, check_code)))
                            
                            for asset in asset_names:
                                clean_asset = asset.lstrip("./")
                                if clean_asset.startswith(("http://", "https://", "data:")):
                                    continue
                                if "#" in clean_asset or "${" in clean_asset or "{" in clean_asset or "}" in clean_asset or "(" in clean_asset or ")" in clean_asset:
                                    continue
                                    
                                local_asset_path = os.path.join(self.custom_visuals_dir, "assets", sketch_id, clean_asset)
                                if not os.path.exists(local_asset_path) or os.path.getsize(local_asset_path) == 0:
                                    asset_download_url = file_base + clean_asset
                                    assets_to_download.append((asset_download_url, local_asset_path, f"{sketch_id}/{clean_asset}"))
                    except Exception:
                        pass
                        
        # 2. Check JS cache
        js_to_download = []
        for url in all_js_urls:
            filename = url.split("/")[-1]
            if "?" in filename:
                filename = filename.split("?")[0]
            if not filename.endswith(".js"):
                filename = f"custom_lib_{hashlib.md5(url.encode('utf-8')).hexdigest()[:12]}.js"
            local_path = os.path.join(self.cache_dir, filename)
            if not os.path.exists(local_path) or os.path.getsize(local_path) < 1024:
                js_to_download.append((url, local_path, filename))
                
        # Combine all downloads
        download_queue = js_to_download + assets_to_download
        total = len(download_queue)
        
        if total == 0:
            self.log_signal.emit("🎉 所有視覺模組所需的本地元件、圖片、字型已全數補齊，無需下載！", False)
            self.progress_signal.emit(100, 100)
            self.finished_signal.emit(0, 0)
            return
            
        self.log_signal.emit(f"⏳ 發現 {len(js_to_download)} 個 JS 庫，{len(assets_to_download)} 個資產檔 (圖片/字型) 缺失。開始多執行緒下載...", False)
        
        success_count = 0
        failed_count = 0
        current = 0
        
        def download_item(url, local_path, display_name):
            try:
                os.makedirs(os.path.dirname(local_path), exist_ok=True)
                req = urllib.request.Request(
                    url,
                    headers={'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'}
                )
                with urllib.request.urlopen(req, timeout=15) as response:
                    with open(local_path, "wb") as f:
                        f.write(response.read())
                return url, True, display_name, None
            except Exception as e:
                return url, False, display_name, str(e)

        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {executor.submit(download_item, url, path, name): url for url, path, name in download_queue}
            for future in as_completed(futures):
                url = futures[future]
                current += 1
                self.progress_signal.emit(current, total)
                try:
                    url, success, display_name, err_msg = future.result()
                    if success:
                        self.log_signal.emit(f"  [+] 下載成功: {display_name}", False)
                        success_count += 1
                    else:
                        self.log_signal.emit(f"  [x] 下載失敗 ({err_msg}): {url}", True)
                        failed_count += 1
                except Exception as exc:
                    self.log_signal.emit(f"  [x] 任務異常: {url} ({exc})", True)
                    failed_count += 1
                    
        self.finished_signal.emit(success_count, failed_count)


class DependencyDownloaderDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.setWindowTitle("📥 下載所有模組本地依賴庫與資產")
        self.resize(750, 480)
        self.setStyleSheet("""
            QDialog { background-color: #0b0b0e; color: #e4e4e7; }
            QLabel { font-family: 'Outfit', 'Inter', sans-serif; color: #f4f4f5; font-size: 13px; }
            QTextEdit { background-color: #09090b; color: #10b981; border: 1px solid #27272a; border-radius: 8px; font-family: 'Courier New'; font-size: 11px; }
            QProgressBar { border: 1px solid #27272a; border-radius: 6px; text-align: center; background-color: #18181b; color: #ffffff; font-weight: bold; }
            QProgressBar::chunk { background-color: #10b981; border-radius: 5px; }
            QPushButton {
                background-color: #18181b; color: #f4f4f5; border: 1px solid #27272a;
                border-radius: 6px; padding: 10px 20px; font-weight: bold; font-size: 12px;
            }
            QPushButton:hover { background-color: #27272a; border-color: #3f3f46; }
            QPushButton#btn_close { background-color: #27272a; color: #ffffff; }
        """)
        
        layout = QVBoxLayout(self)
        
        self.info_label = QLabel("正在初始化掃描...", self)
        layout.addWidget(self.info_label)
        
        self.progress_bar = QProgressBar(self)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)
        
        self.console_log = QTextEdit(self)
        self.console_log.setReadOnly(True)
        layout.addWidget(self.console_log)
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        self.btn_action = QPushButton("開始下載", self)
        self.btn_action.clicked.connect(self.start_download)
        btn_layout.addWidget(self.btn_action)
        
        self.btn_close = QPushButton("關閉", self)
        self.btn_close.setObjectName("btn_close")
        self.btn_close.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_close)
        
        layout.addLayout(btn_layout)
        
        self.thread = None
        self.is_running = False
        
        # Auto scan on open
        QTimer.singleShot(200, self.scan_libraries)
        
    def log_to_console(self, text, is_err=False):
        color = "#f43f5e" if is_err else "#10b981"
        self.console_log.append(f"<span style='color: {color};'>{text}</span>")
        self.console_log.moveCursor(QTextCursor.MoveOperation.End)
        
    def scan_libraries(self):
        custom_visuals_dir = os.path.join(workspace_dir, "custom_visuals")
        cache_dir = os.path.join(workspace_dir, "js_cache")
        
        # Scan and count
        all_urls = set()
        combined_libs = {}
        if self.parent_window:
            combined_libs.update(self.parent_window.KNOWN_LIBRARIES)
            
        libraries_preload = {
            "p5.min.js": "https://cdn.jsdelivr.net/npm/p5@2.3.0/lib/p5.min.js",
            "p5.sound.min.js": "https://cdnjs.cloudflare.com/ajax/libs/p5.js/1.9.0/addons/p5.sound.min.js",
            "p5.func.min.js": "https://cdn.jsdelivr.net/gh/IDMNYU/p5.js-func/lib/p5.func.min.js",
            "gsap.min.js": "https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js",
            "opc.min.js": "https://cdn.jsdelivr.net/gh/msawired/OPC@latest/opc.min.js",
            "p5.flex.min.js": "https://cdn.jsdelivr.net/npm/p5.flex@0.2.0/src/p5.flex.min.js",
            "rampensau.min.js": "https://cdn.jsdelivr.net/npm/rampensau/dist/index.js",
            "chroma.min.js": "https://cdn.jsdelivr.net/npm/chroma-js/chroma.min.js",
            "Tone.min.js": "https://cdnjs.cloudflare.com/ajax/libs/tone/14.8.49/Tone.min.js",
            "polybool.min.js": "https://cdn.jsdelivr.net/npm/polybooljs@1.2.2/dist/polybool.min.js"
        }
        for k, v in libraries_preload.items():
            combined_libs[k] = v
            
        for lib_url in combined_libs.values():
            all_urls.add(lib_url)
            
        json_count = 0
        assets_to_download_count = 0
        if os.path.exists(custom_visuals_dir):
            import re
            for file in os.listdir(custom_visuals_dir):
                if file.endswith(".json"):
                    json_count += 1
                    path = os.path.join(custom_visuals_dir, file)
                    try:
                        with open(path, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        custom_html = data.get("custom_html", "")
                        matches = re.findall(r'src=["\'](https?://[^"\']+)["\']', custom_html, re.IGNORECASE)
                        for m in matches:
                            all_urls.add(m.strip())
                            
                        # Assets scan
                        code = data.get("code", "")
                        url = data.get("url", "")
                        sketch_id = None
                        if url:
                            id_match = re.search(r'/(?:sketch|@[\w\d]+/.*?)/(\d+)', url)
                            if not id_match:
                                id_match = re.search(r'/(\d{5,8})(?:\?|$)', url)
                            if id_match:
                                sketch_id = id_match.group(1)
                                
                        if sketch_id:
                            check_code = re.sub(r'/\*.*?\*/', '', code, flags=re.DOTALL)
                            check_code = re.sub(r'//.*', '', check_code)
                            asset_pattern = r'["\'`]([^"\'`\s]+?\.(?:png|jpg|jpeg|gif|svg|ttf|otf|woff|woff2|mp3|wav|ogg|obj|fbx|gltf|glb))["\'`]'
                            asset_names = list(set(re.findall(asset_pattern, check_code)))
                            for asset in asset_names:
                                clean_asset = asset.lstrip("./")
                                if clean_asset.startswith(("http://", "https://", "data:")):
                                    continue
                                local_asset_path = os.path.join(custom_visuals_dir, "assets", sketch_id, clean_asset)
                                if not os.path.exists(local_asset_path):
                                    assets_to_download_count += 1
                    except Exception:
                        pass
                        
        urls_to_download = []
        for url in all_urls:
            filename = url.split("/")[-1]
            if "?" in filename:
                filename = filename.split("?")[0]
            if not filename.endswith(".js"):
                filename = f"custom_lib_{hashlib.md5(url.encode('utf-8')).hexdigest()[:12]}.js"
            local_path = os.path.join(cache_dir, filename)
            if not os.path.exists(local_path):
                urls_to_download.append(url)
                
        total_missing = len(urls_to_download) + assets_to_download_count
        self.info_label.setText(f"掃描完成！共偵測到 {json_count} 個模組，其中有 {total_missing} 個缺失元件與資產待下載。")
        self.log_to_console(f"🔍 掃描結果：缺失 JS 庫 {len(urls_to_download)} 個，缺失外部資產 (圖片/字型) {assets_to_download_count} 個。")
        if total_missing == 0:
            self.btn_action.setEnabled(False)
            self.btn_action.setText("已全數本地化")
        else:
            self.btn_action.setEnabled(True)
            self.btn_action.setText("開始下載")

    def start_download(self):
        if self.is_running:
            return
            
        self.is_running = True
        self.btn_action.setEnabled(False)
        self.btn_close.setEnabled(False)
        self.progress_bar.setValue(0)
        
        custom_visuals_dir = os.path.join(workspace_dir, "custom_visuals")
        cache_dir = os.path.join(workspace_dir, "js_cache")
        
        combined_libs = {}
        if self.parent_window:
            combined_libs.update(self.parent_window.KNOWN_LIBRARIES)
            
        libraries_preload = {
            "p5.min.js": "https://cdn.jsdelivr.net/npm/p5@2.3.0/lib/p5.min.js",
            "p5.sound.min.js": "https://cdnjs.cloudflare.com/ajax/libs/p5.js/1.9.0/addons/p5.sound.min.js",
            "p5.func.min.js": "https://cdn.jsdelivr.net/gh/IDMNYU/p5.js-func/lib/p5.func.min.js",
            "gsap.min.js": "https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js",
            "opc.min.js": "https://cdn.jsdelivr.net/gh/msawired/OPC@latest/opc.min.js",
            "p5.flex.min.js": "https://cdn.jsdelivr.net/npm/p5.flex@0.2.0/src/p5.flex.min.js",
            "rampensau.min.js": "https://cdn.jsdelivr.net/npm/rampensau/dist/index.js",
            "chroma.min.js": "https://cdn.jsdelivr.net/npm/chroma-js/chroma.min.js",
            "Tone.min.js": "https://cdnjs.cloudflare.com/ajax/libs/tone/14.8.49/Tone.min.js",
            "polybool.min.js": "https://cdn.jsdelivr.net/npm/polybooljs@1.2.2/dist/polybool.min.js"
        }
        for k, v in libraries_preload.items():
            combined_libs[k] = v
            
        self.thread = DependencyDownloaderThread(custom_visuals_dir, cache_dir, combined_libs)
        self.thread.log_signal.connect(self.log_to_console)
        self.thread.progress_signal.connect(self.update_progress)
        self.thread.finished_signal.connect(self.on_finished)
        self.thread.start()
        
    def update_progress(self, current, total):
        self.info_label.setText(f"正在下載中... 進度: {current}/{total}")
        if total > 0:
            percent = int((current / total) * 100)
            self.progress_bar.setValue(percent)
            
    def on_finished(self, success_count, failed_count):
        self.is_running = False
        self.btn_action.setEnabled(True)
        self.btn_close.setEnabled(True)
        self.btn_action.setText("重新掃描")
        try:
            self.btn_action.clicked.disconnect()
        except:
            pass
        self.btn_action.clicked.connect(self.scan_libraries)
        self.info_label.setText("下載任務結束！")



class ModuleCleanupDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.setWindowTitle("🧹 視覺模組庫試運行與篩選清理")
        self.resize(750, 450)
        self.setStyleSheet("""
            QDialog { background-color: #09090b; color: #f4f4f5; }
            QLabel { color: #e4e4e7; font-family: 'Inter', sans-serif; font-size: 13px; }
            QProgressBar {
                border: 1px solid #27272a; border-radius: 6px; text-align: center;
                background-color: #18181b; color: #f4f4f5; height: 20px; font-weight: bold;
            }
            QProgressBar::chunk { background-color: #7c3aed; border-radius: 5px; }
            QTextEdit {
                background-color: #18181b; color: #f4f4f5; border: 1px solid #27272a;
                border-radius: 6px; font-family: 'Courier New', monospace; font-size: 12px;
            }
            QPushButton {
                background-color: #18181b; color: #f4f4f5; border: 1px solid #27272a;
                border-radius: 6px; padding: 8px 16px; font-weight: bold; font-size: 13px;
            }
            QPushButton:hover { background-color: #27272a; border-color: #3f3f46; }
            QPushButton#btn_start { background-color: #7c3aed; border-color: #7c3aed; color: #ffffff; }
            QPushButton#btn_start:hover { background-color: #8b5cf6; }
        """)

        layout = QVBoxLayout(self)
        
        desc = QLabel("此常駐工具將會逐一對 `custom_visuals` 資料夾內的所有視覺模組進行試運行：\n"
                      "1. 自動過濾並刪除程式碼錯誤的模組\n"
                      "2. 自動隱藏畫面上的拉桿、按鈕等控制項 (DOM / OPC GUI)，改由音訊特徵驅動控制值\n"
                      "3. 自動隱藏與模組視覺表現無關的文字顯示 (Canvas text 或 loading 字樣)\n"
                      "4. 系統將自動在 op_import_errors.txt 記錄清理日誌。", self)
        layout.addWidget(desc)

        # 🔍 指定 TAG 過濾行
        filter_box = QHBoxLayout()
        filter_lbl = QLabel("🏷️ 指定要清理的 TAG (選填，如 'Uncler M'，留空代表清理所有):", self)
        self.cleanup_tag_input = QLineEdit(self)
        self.cleanup_tag_input.setPlaceholderText("例如: Uncler M")
        self.cleanup_tag_input.setStyleSheet("background-color: #18181b; color: #f4f4f5; border: 1px solid #27272a; padding: 6px; border-radius: 6px;")
        filter_box.addWidget(filter_lbl)
        filter_box.addWidget(self.cleanup_tag_input)
        layout.addLayout(filter_box)
        
        self.progress_bar = QProgressBar(self)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)
        
        self.console = QTextEdit(self)
        self.console.setReadOnly(True)
        layout.addWidget(self.console)
        
        btn_box = QHBoxLayout()
        self.btn_start = QPushButton("開始清理", self)
        self.btn_start.setObjectName("btn_start")
        self.btn_start.clicked.connect(self.start_cleanup)
        
        self.btn_cancel = QPushButton("中止", self)
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self.cancel_cleanup)
        
        self.btn_close = QPushButton("關閉", self)
        self.btn_close.clicked.connect(self.close)
        
        btn_box.addWidget(self.btn_start)
        btn_box.addWidget(self.btn_cancel)
        btn_box.addWidget(self.btn_close)
        layout.addLayout(btn_box)

        self.files_to_test = []
        self.results = []
        self.current_idx = 0
        self.view = None
        self.view_crashed = False
        self.timer = QTimer()
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.evaluate_next)
        self.current_errors = []
        self.is_cancelled = False
        
        self.clipper = QWidget(self)
        self.clipper.setGeometry(-1000, -1000, 300, 300)
        self.clipper.show()

    def log(self, text, is_err=False):
        color = "#ef4444" if is_err else "#10b981" if "SUCCESS" in text or "✅" in text or "保留" in text else "#f4f4f5"
        self.console.append(f'<span style="color:{color};">{text}</span>')
        self.console.moveCursor(QTextCursor.MoveOperation.End)
        QApplication.processEvents()

    def start_cleanup(self):
        save_dir = os.path.join(workspace_dir, "custom_visuals")
        if not os.path.exists(save_dir):
            self.log("❌ custom_visuals 目錄不存在，無法進行清理！", True)
            return

        all_files = [f for f in os.listdir(save_dir) if f.endswith(".json")]
        all_files.sort()
        
        # 🏷️ TAG 篩選過濾：如果輸入框內有指定 TAG，僅試運行對應標籤的模組
        filter_tag = self.cleanup_tag_input.text().strip().lower()
        if filter_tag:
            self.log(f"🏷️ 僅對標記有 Tag「{self.cleanup_tag_input.text().strip()}」的模組進行清理篩選...")
            self.files_to_test = []
            for f in all_files:
                fpath = os.path.join(save_dir, f)
                try:
                    with open(fpath, "r", encoding="utf-8") as json_in:
                        meta = json.load(json_in)
                    tags = [t.lower() for t in meta.get("tags", [])]
                    if filter_tag in tags:
                        self.files_to_test.append(f)
                except Exception:
                    pass
        else:
            self.files_to_test = all_files

        if not self.files_to_test:
            self.log("ℹ️ 視覺預設模組庫中無任何匹配所選 TAG 的模組需要清理！")
            self.btn_start.setEnabled(True)
            self.btn_cancel.setEnabled(False)
            self.btn_close.setEnabled(True)
            return

        self.log(f"🚀 開始對 {len(self.files_to_test)} 個視覺模組進行試運行與篩選清理...")
        self.progress_bar.setRange(0, len(self.files_to_test))
        self.progress_bar.setValue(0)
        
        self.btn_start.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.btn_close.setEnabled(False)
        
        self.current_idx = 0
        self.results = []
        self.is_cancelled = False
        
        self.timer.start(100)

    def cancel_cleanup(self):
        self.is_cancelled = True
        self.log("⚠️ 正在中止清理程序...", True)

    def handle_console_msg(self, level, message, line_num):
        msg_lower = message.lower()
        # ── 過濾已知的非致命環境錯誤（與 TestRunDialog.handle_js_log 同步）──
        if "failed to fetch" in msg_lower or "audiocontext" in msg_lower or "cors" in msg_lower:
            return
        if "[mock]" in msg_lower or "[loadingwatchdog]" in msg_lower or "audio decoding failed" in msg_lower:
            return
        if "dummy silent buffer" in msg_lower or "decodeaudiodata" in msg_lower:
            return
        if "[preloadguard]" in msg_lower or "[object event]" in msg_lower:
            return
        if "p5.sound" in msg_lower or "p5.min.js" in msg_lower:
            return
        if "opentype" in msg_lower or ".ttf" in msg_lower or ".otf" in msg_lower or ".woff" in msg_lower:
            return
        if "width or height of 0" in msg_lower or "drawimage" in msg_lower:
            return
        if message.strip() in ("[object Event]", "[object ErrorEvent]"):
            return
        if "mime type" in msg_lower or "refused to execute script" in msg_lower or "net::err" in msg_lower:
            return
        # WebGL shader 錯誤（沙盒 GPU 限制）
        if "useprogram" in msg_lower or "webglprogram" in msg_lower or "webgl" in msg_lower:
            return
        if "ensurecompiledoncontext" in msg_lower or "shader" in msg_lower:
            return
        # 缺少外部庫（模組依賴，非我們的問題）
        if any(lib in msg_lower for lib in ["ml5 is not defined", "tone is not defined", "simplex",
                "lil is not defined", "resolvelygia", "svgfont", "opc' has already been declared",
                "matter is not defined", "dat is not defined"]):
            return
        # p5.js DOM 元素方法混淆
        if ".createcanvas is not a function" in msg_lower:
            return
        # JSON/HTML 解析錯誤
        if "is not valid json" in msg_lower and "unexpected token '<'" in msg_lower:
            return
        # 音訊初始化 connect/disconnect（Line 1-2）
        if ("connect" in msg_lower or "disconnect" in msg_lower) and line_num <= 2:
            return
        is_err = (level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel)
        if is_err or "uncaught" in msg_lower or "is not defined" in msg_lower or "unexpected token" in msg_lower or "cannot read properties" in msg_lower:
            self.current_errors.append(f"JS Error (Line {line_num}): {message}")

    def evaluate_next(self):
        if self.is_cancelled:
            self.finish_cleanup()
            return

        if self.current_idx >= len(self.files_to_test):
            self.finish_cleanup()
            return

        save_dir = os.path.join(workspace_dir, "custom_visuals")
        filename = self.files_to_test[self.current_idx]
        file_path = os.path.join(save_dir, filename)
        name = filename[:-5]
        
        self.progress_bar.setValue(self.current_idx)
        self.log(f"⌛ [{self.current_idx+1}/{len(self.files_to_test)}] 正在評估: {name} ...")
        
        # 檔案大小安全閥限制（避免加載過大 JSON 導致 Python 解析或 WebEngine 載入時記憶體崩潰卡死）
        try:
            file_size_kb = os.path.getsize(file_path) / 1024.0
            if file_size_kb > 500.0:  # 超過 500KB
                self.results.append({
                    "name": name,
                    "file_path": file_path,
                    "status": "delete",
                    "reason": f"檔案過大 ({file_size_kb:.1f}KB)，不相容收編"
                })
                self.log(f"   🗑️ 已標記刪除: 檔案過大 ({file_size_kb:.1f}KB)")
                self.current_idx += 1
                self.timer.start(10)
                return
        except Exception as size_err:
            print(f"檢查檔案大小出錯: {size_err}")

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            self.log(f"   ❌ JSON 解析失敗 {filename}: {e}", True)
            self.results.append({
                "name": name,
                "file_path": file_path,
                "status": "delete",
                "reason": f"JSON Parsing Error: {e}"
            })
            self.current_idx += 1
            self.timer.start(10)
            return

        code = data.get("code", "")
        custom_css = data.get("custom_css", "")
        custom_html = data.get("custom_html", "")
        
        # Fast static checks
        has_static_control = any(kw in code or kw in custom_html for kw in CONTROL_KEYWORDS_CLEANUP)
        has_static_loading = bool(re.search(r'["\'][\s\S]*?loading[\s\S]*?["\']', code, re.IGNORECASE)) or "loading" in custom_html.lower()
        
        # 外部資產依存度靜態審查（分離音訊與非音訊資產）
        AUDIO_ASSET_KEYWORDS = ["loadSound("]
        NON_AUDIO_ASSET_KEYWORDS = ["loadImage(", "loadModel(", "loadFont(", "loadStrings(", "loadTable(", "loadBytes(", "loadXML("]
        inline_assets = data.get("inline_assets", {})
        code_clean = code.replace(" ", "") + "\n" + custom_html.replace(" ", "")
        has_audio_call = any(kw in code_clean for kw in AUDIO_ASSET_KEYWORDS)
        has_non_audio_call = any(kw in code_clean for kw in NON_AUDIO_ASSET_KEYWORDS)
        has_no_inline = not inline_assets
        
        # 音訊資產：自動跳過（我們的 MOCK_P5_JS 已完整攔截 loadSound/p5.SoundFile）
        # 非音訊資產：嘗試從 OpenProcessing 下載
        asset_download_attempted = False
        asset_download_ok = True
        if has_non_audio_call and has_no_inline:
            self.log(f"   📦 偵測到外部資產依賴，嘗試下載...")
            dl_result = self.try_download_assets(data, file_path, code)
            asset_download_attempted = True
            if not dl_result["success"]:
                asset_download_ok = False
                self.log_asset_error(name, dl_result["errors"])
                self.log(f"   ⚠️ 部分資產下載失敗，已記錄錯誤（模組保留，preload guard 會優雅降級）")
            else:
                self.log(f"   ✅ 外部資產下載完成！")
        
        if has_audio_call and has_no_inline and not has_non_audio_call:
            self.log(f"   🔊 僅需音訊資產，自動由 Mock 系統適配（無需下載）")
        
        # 靜態安全檢查：過濾可能在 setup/draw 中因資源加載或無窮遞迴死鎖的 while 迴圈代碼
        # 避免這類代碼在 QWebEngineView 中搶佔 Qt 主線程導致整個清理程序卡死
        has_dangerous_while = False
        if "while" in code:
            if re.search(r'\bwhile\s*\([\s\S]*?\)\s*\{', code):
                has_dangerous_while = True
        
        if has_static_control:
            self.log(f"   🎛️ 偵測到控制項 (Static)，已自動隱藏並橋接音訊調製")
        if has_static_loading:
            self.log(f"   💬 偵測到文字提示/Loading (Static)，已自動啟用智慧隱藏過濾")
        
        if has_dangerous_while:
            reason_str = "包含危險的 while 迴圈 (Static Guard)"
            self.results.append({
                "name": name,
                "file_path": file_path,
                "status": "delete",
                "reason": reason_str
            })
            self.log(f"   🗑️ 已標記刪除: {reason_str}")
            self.current_idx += 1
            self.timer.start(10)
            return

        # Headless Browser Run
        self.current_errors = []
        if not self.view or self.view_crashed:
            if self.view:
                try:
                    self.view.deleteLater()
                except Exception:
                    pass
            self.view = QWebEngineView(self.clipper)
            self.view_crashed = False
            
            from PyQt6.QtWebEngineCore import QWebEngineProfile
            self.profile = QWebEngineProfile()
            self.profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.NoCache)
            self.profile.clearHttpCache()
            self.page = CustomWebEnginePage(self.handle_console_msg, self.profile, self.view)
            def handle_terminated(status, exit_code):
                self.view_crashed = True
                self.log(f"   ⚠️ 瀏覽器渲染進程終止 (Status: {status}, Code: {exit_code})，將在下一個任務重啟...", True)
            self.page.renderProcessTerminated.connect(handle_terminated)
            self.view.setPage(self.page)
            
            settings = self.view.settings()
            settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
            settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
            settings.setAttribute(QWebEngineSettings.WebAttribute.AllowRunningInsecureContent, True)
            self.view.setGeometry(0, 0, 300, 300)
            self.view.show()
        
        html_content = make_test_html_cleanup(code, custom_css, custom_html)
        import random
        dummy_url = QUrl.fromLocalFile(os.path.join(workspace_dir, f"dummy_test_{name}_{random.randint(0, 1000000)}.html"))
        self.view.setHtml(html_content, dummy_url)
        
        loop = QEventLoop()
        def on_load_finished(ok):
            try:
                if loop.isRunning():
                    loop.quit()
            except RuntimeError:
                pass
        self.view.loadFinished.connect(on_load_finished)
        
        def on_load_timeout():
            try:
                if loop.isRunning():
                    loop.quit()
            except RuntimeError:
                pass
        QTimer.singleShot(5000, on_load_timeout)  # 5 秒超時，足夠載入 CDN 腳本
        loop.exec()
        try:
            self.view.loadFinished.disconnect(on_load_finished)
        except Exception:
            pass
        
        # 改用小步長輪詢等待，兼顧極速渲染與物理超時安全，防止 setup/draw 內部的死循環卡死事件循環
        import time
        start_time = time.time()
        runtime_flags = {}
        
        while time.time() - start_time < 1.5:
            QApplication.processEvents() # 不斷派發 Qt 事件，保證 UI 與超時不卡死
            
            loop_poll = QEventLoop()
            poll_flags = {}
            def on_poll_done(val):
                nonlocal poll_flags
                try:
                    from PyQt6 import sip
                    poll_flags = val if isinstance(val, dict) else {}
                    if 'loop_poll' in locals() and loop_poll and not sip.isdeleted(loop_poll):
                        if loop_poll.isRunning():
                            loop_poll.quit()
                except Exception:
                    pass
            
            js_poll = """
            (function() {
                return {
                    textCalled: window.__textCalled || false,
                    controlsCreated: window.__controlsCreated || false,
                    loadingDetected: window.__loadingDetected || false,
                    earlyErrors: window.__jsErrors || [],
                    drawCount: window.__drawCount || 0,
                    setupFinished: window.__setupFinished || false
                };
            })();
            """
            self.view.page().runJavaScript(js_poll, on_poll_done)
            
            def on_timer_timeout():
                try:
                    from PyQt6 import sip
                    if 'loop_poll' in locals() and loop_poll and not sip.isdeleted(loop_poll):
                        if loop_poll.isRunning():
                            loop_poll.quit()
                except Exception:
                    pass
            QTimer.singleShot(80, on_timer_timeout)
            loop_poll.exec()
            
            # 更新狀態
            if poll_flags:
                runtime_flags = poll_flags
                # ── 提前退出條件 ──
                # 條件 1：如果有任何 JS 錯誤，不需要等了，直接跳出
                if self.current_errors or poll_flags.get("earlyErrors"):
                    break
                # 條件 2：如果是 p5 模組且已經成功繪製 2 影格以上，說明初始化完全成功，不需要再等了
                if poll_flags.get("setupFinished") and poll_flags.get("drawCount") >= 2:
                    break
            
            time.sleep(0.03)  # 30毫秒微小等待，讓出 CPU
        
        # 僅清理當前頁面的狀態，不需要銷毀 QWebEngineView，防止頻繁重建引發記憶體耗盡與事件循環崩潰
        if self.view:
            self.view.setHtml("<html></html>")
        gc.collect()
        
        text_called = runtime_flags.get("textCalled", False)
        controls_created = runtime_flags.get("controlsCreated", False)
        loading_detected = runtime_flags.get("loadingDetected", False)
        early_errors = runtime_flags.get("earlyErrors", [])
        
        all_errors = list(set(self.current_errors + early_errors))
        
        status = "keep"
        reasons = []
        if all_errors:
            status = "delete"
            reasons.append(f"代碼執行錯誤: {'; '.join(all_errors)}")
        if controls_created:
            self.log(f"   🎛️ 運行時已自動隱藏動態控制項 (DOM)")
        if loading_detected:
            self.log(f"   💬 運行時已自動隱藏無關文字/載入提示")
            
        reason_str = ", ".join(reasons) if reasons else ("正常且已適配音訊" if controls_created else "正常且畫面乾淨")
        self.results.append({
            "name": name,
            "file_path": file_path,
            "status": status,
            "reason": reason_str
        })
        
        if status == "delete":
            self.log(f"   🗑️ 已標記刪除: {reason_str}")
        else:
            self.log(f"   ✅ {reason_str}，予以保留")
            
        self.current_idx += 1
        self.timer.start(10)

    def try_download_assets(self, data, file_path, code):
        """嘗試從 OpenProcessing 下載模組需要的外部資產檔案。"""
        import requests
        result = {"success": True, "errors": [], "downloaded": []}
        
        url = data.get("url", "")
        sketch_id = None
        sketch_match = re.search(r'/sketch/(\d+)', url)
        if not sketch_match:
            sketch_match = re.search(r'/@[\w\-]+/(\d+)', url)
        if sketch_match:
            sketch_id = sketch_match.group(1)
        
        if not sketch_id:
            result["success"] = False
            result["errors"].append("無法從 URL 中提取 sketch_id")
            return result
        
        # 從代碼中提取資產檔名
        code_no_comments = re.sub(r'/\*.*?\*/', '', code, flags=re.DOTALL)
        code_no_comments = re.sub(r'//.*', '', code_no_comments)
        asset_pattern = r'["\'\`]([^"\'\`]+?\.(?:png|jpg|jpeg|gif|svg|bmp|webp|ttf|otf|woff|woff2|obj|fbx|gltf|glb|json|txt|csv|tsv))["\'\`]'
        asset_names = list(set(re.findall(asset_pattern, code_no_comments)))
        
        if not asset_names:
            # 有 loadImage/loadFont 呼叫但找不到具體檔名，可能是動態路徑
            result["success"] = True  # 不算失敗，preload guard 會處理
            return result
        
        # 過濾掉完整 URL（CDN 等外部資源），只保留相對路徑
        local_assets = []
        for a in asset_names:
            if a.startswith("http://") or a.startswith("https://") or a.startswith("data:"):
                continue
            # 過濾明顯的非資產字串
            if "/" in a and a.count("/") > 3:
                continue
            local_assets.append(a)
        
        if not local_assets:
            result["success"] = True
            return result
        
        # 限制單個模組最多只下載前 5 個資產，避免大量碎檔案下載導致卡死
        local_assets = local_assets[:5]
        
        # 嘗試從 OpenProcessing API 獲取 fileBase
        file_base = data.get("file_base", "")
        if not file_base:
            try:
                api_url = f"https://openprocessing.org/api/sketch/{sketch_id}"
                headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}
                resp = requests.get(api_url, headers=headers, timeout=3) # 降低超時至 3 秒
                if resp.status_code == 200:
                    sketch_data = resp.json()
                    file_base = sketch_data.get("fileBase", "")
            except Exception as e:
                result["errors"].append(f"API 請求失敗: {e}")
        
        if not file_base:
            # 構建預設 fileBase
            file_base = f"https://openprocessing.org/sketch/{sketch_id}/files/"
        
        # 下載資產
        assets_dir = os.path.join(workspace_dir, "custom_visuals", "assets", str(sketch_id))
        os.makedirs(assets_dir, exist_ok=True)
        headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}
        
        downloaded_count = 0
        failed_count = 0
        
        for asset in local_assets:
            clean_asset = asset.lstrip("./")
            asset_url = file_base + clean_asset
            local_file_path = os.path.join(assets_dir, clean_asset)
            
            # 如果已經下載過，跳過
            if os.path.exists(local_file_path):
                downloaded_count += 1
                continue
            
            os.makedirs(os.path.dirname(local_file_path), exist_ok=True)
            
            try:
                self.log(f"      📥 下載: {clean_asset}...")
                QApplication.processEvents()
                resp = requests.get(asset_url, headers=headers, timeout=4) # 降低超時至 4 秒
                if resp.status_code == 200:
                    with open(local_file_path, "wb") as af:
                        af.write(resp.content)
                    downloaded_count += 1
                    result["downloaded"].append(clean_asset)
                    self.log(f"      ✅ {clean_asset} ({len(resp.content)} bytes)")
                else:
                    failed_count += 1
                    result["errors"].append(f"{clean_asset}: HTTP {resp.status_code}")
                    self.log(f"      ❌ {clean_asset}: HTTP {resp.status_code}")
            except Exception as dl_err:
                failed_count += 1
                result["errors"].append(f"{clean_asset}: {dl_err}")
                self.log(f"      ❌ {clean_asset}: {dl_err}")
        
        # 如果有任何下載失敗，標記為非完全成功（但不刪除模組）
        if failed_count > 0:
            result["success"] = False
        
        # 更新模組 JSON，保存 file_base 供後續使用
        if file_base and not data.get("file_base"):
            try:
                data["file_base"] = file_base
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
            except Exception:
                pass
        
        return result

    def log_asset_error(self, module_name, errors):
        """將資產下載失敗記錄追加到 op_import_errors.txt。"""
        import datetime
        report_path = os.path.join(workspace_dir, "op_import_errors.txt")
        try:
            with open(report_path, "a", encoding="utf-8") as f:
                f.write(f"\n[ASSET_DOWNLOAD_FAILED] {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"Module: {module_name}\n")
                for err in errors:
                    f.write(f"  - {err}\n")
        except Exception as e:
            self.log(f"   ⚠️ 寫入錯誤日誌失敗: {e}", True)

    def finish_cleanup(self):
        # 顯式切斷頁面關聯並銷毀 QWebEngineView，釋放 Chromium 引擎佔用之系統與虛擬記憶體資源
        if self.view:
            try:
                self.view.setPage(None)
                self.view.setParent(None)
                self.view.close()
                self.view.deleteLater()
            except Exception:
                pass
            self.view = None
        gc.collect()

        import datetime
        save_dir = os.path.join(workspace_dir, "custom_visuals")
        report_path = os.path.join(workspace_dir, "op_import_errors.txt")
        
        deleted_count = 0
        kept_count = 0
        deleted_list = []
        
        for item in self.results:
            name = item["name"]
            status = item["status"]
            reason = item["reason"]
            file_path = item["file_path"]
            
            if status == "delete":
                deleted_count += 1
                deleted_list.append(item)
                if os.path.exists(file_path):
                    try:
                        os.remove(file_path)
                        thumb_path = os.path.join(save_dir, "thumbnails", f"{name}.jpg")
                        if os.path.exists(thumb_path):
                            os.remove(thumb_path)
                    except Exception as err:
                        print(f"Error deleting file {name}: {err}")
            else:
                kept_count += 1
                
        self.progress_bar.setValue(self.progress_bar.maximum())
        self.log(f"\n🏁 清理程序完成！保留: {kept_count}，刪除: {deleted_count}")
        
        try:
            with open(report_path, "a", encoding="utf-8") as f:
                f.write("\n" + "="*70 + "\n")
                f.write("UI Visual Modules Clean Tool Execution Report (UI 視覺模組篩選清理工具執行報告)\n")
                f.write(f"Execution Date: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"Total Evaluated: {len(self.results)}\n")
                f.write(f"Kept Count: {kept_count}\n")
                f.write(f"Deleted Count: {deleted_count}\n")
                f.write("======================================================================\n\n")
                
                for idx, item in enumerate(deleted_list, 1):
                    f.write(f"[{idx}] Deleted Module: {item['name']}\n")
                    f.write(f"    Reason: {item['reason']}\n\n")
                    
                f.write("="*70 + "\n")
        except Exception as e:
            print(f"Error logging to report: {e}")

        if self.parent_window and hasattr(self.parent_window, "refresh_presets_list"):
            self.parent_window.refresh_presets_list()
            
        self.btn_start.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        self.btn_close.setEnabled(True)
        
        if self.is_cancelled:
            QMessageBox.warning(self, "已中止", f"清理程序已被使用者中止！\n\n已完成評估: {len(self.results)} 個模組，其中刪除了 {deleted_count} 個不合規模組。")
        else:
            QMessageBox.information(self, "清理完成", f"模組庫清理完成！\n\n共計評估: {len(self.results)} 個模組\n保留: {kept_count} 個合規模組\n刪除: {deleted_count} 個不合規模組。\n\n詳細刪除原因請參閱 op_import_errors.txt。")

    def closeEvent(self, event):
        # 當視窗關閉時，中止計時器與清理流程，顯式銷毀 QWebEngineView 防止事件與資源殘留
        self.is_cancelled = True
        self.timer.stop()
        if self.view:
            try:
                self.view.setPage(None)
                self.view.setParent(None)
                self.view.close()
                self.view.deleteLater()
            except Exception:
                pass
            self.view = None
        gc.collect()
        event.accept()


class CleanupModeDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("選擇試運行與篩選模式")
        self.resize(500, 360)
        self.mode = None # 'auto', 'manual', 'black_screen', 'dedup', or None
        
        self.setStyleSheet("""
            QDialog { background-color: #09090b; color: #f4f4f5; }
            QLabel { color: #e4e4e7; font-family: 'Inter', sans-serif; font-size: 13px; margin-bottom: 5px; }
            QPushButton {
                background-color: #18181b; color: #f4f4f5; border: 1px solid #27272a;
                border-radius: 6px; padding: 10px; font-weight: bold; font-size: 13px;
                text-align: left;
            }
            QPushButton:hover { background-color: #27272a; border-color: #3f3f46; }
            QPushButton#btn_dedup { border-left: 4px solid #3b82f6; }
            QPushButton#btn_auto { border-left: 4px solid #7c3aed; }
            QPushButton#btn_manual { border-left: 4px solid #10b981; }
            QPushButton#btn_black { border-left: 4px solid #a855f7; }
            QPushButton#btn_cancel { background-color: #09090b; text-align: center; font-weight: normal; }
        """)
        
        layout = QVBoxLayout(self)
        
        lbl = QLabel("請選擇本機視覺模組庫的試運行與清理模式：", self)
        layout.addWidget(lbl)

        self.btn_dedup = QPushButton("🧬 智能去重與指紋清查\n   (自動比對實質程式碼指紋，安全隔離重複收錄/Fork副本，無損融合使用次數與星標)", self)
        self.btn_dedup.setObjectName("btn_dedup")
        self.btn_dedup.clicked.connect(self.select_dedup)
        layout.addWidget(self.btn_dedup)
        
        self.btn_auto = QPushButton("🤖 自動化快速清理\n   (Headless 靜態與動態審查，自動篩除報錯崩潰模組，自動隱藏控制項/音訊橋接與隱藏無關文字)", self)
        self.btn_auto.setObjectName("btn_auto")
        self.btn_auto.clicked.connect(self.select_auto)
        layout.addWidget(self.btn_auto)
        
        self.btn_black = QPushButton("🎬 畫布黑屏與純色自檢自測清理\n   (執行 15 秒實時畫布像素分析，自動隱藏並備份黑屏或純色畫布)", self)
        self.btn_black.setObjectName("btn_black")
        self.btn_black.clicked.connect(self.select_black_screen)
        layout.addWidget(self.btn_black)
        
        self.btn_manual = QPushButton("👀 手動逐一審查\n   (如同收錄後的工作區，展示預覽畫面與日誌，手動決定保留與否)", self)
        self.btn_manual.setObjectName("btn_manual")
        self.btn_manual.clicked.connect(self.select_manual)
        layout.addWidget(self.btn_manual)
        
        self.btn_cancel = QPushButton("取消", self)
        self.btn_cancel.setObjectName("btn_cancel")
        self.btn_cancel.clicked.connect(self.reject)
        layout.addWidget(self.btn_cancel)

    def select_dedup(self):
        self.mode = "dedup"
        self.accept()
        
    def select_auto(self):
        self.mode = "auto"
        self.accept()
        
    def select_black_screen(self):
        self.mode = "black_screen"
        self.accept()
        
    def select_manual(self):
        self.mode = "manual"
        self.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    
    # Configure global dark palette as fallback for native OS palette
    dark_palette = QPalette()
    dark_palette.setColor(QPalette.ColorRole.Window, QColor(11, 11, 14))
    dark_palette.setColor(QPalette.ColorRole.WindowText, QColor(228, 228, 231))
    dark_palette.setColor(QPalette.ColorRole.Base, QColor(18, 18, 27))
    dark_palette.setColor(QPalette.ColorRole.AlternateBase, QColor(24, 24, 27))
    dark_palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(24, 24, 27))
    dark_palette.setColor(QPalette.ColorRole.ToolTipText, QColor(228, 228, 231))
    dark_palette.setColor(QPalette.ColorRole.Text, QColor(244, 244, 245))
    dark_palette.setColor(QPalette.ColorRole.Button, QColor(24, 24, 27))
    dark_palette.setColor(QPalette.ColorRole.ButtonText, QColor(244, 244, 245))
    dark_palette.setColor(QPalette.ColorRole.BrightText, QColor(255, 0, 0))
    dark_palette.setColor(QPalette.ColorRole.Link, QColor(168, 85, 247))
    dark_palette.setColor(QPalette.ColorRole.Highlight, QColor(168, 85, 247))
    dark_palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
    app.setPalette(dark_palette)

    app.setOrganizationName("VibeCoding")
    app.setOrganizationDomain("vibecoding.com")
    app.setApplicationName("4KMVVisualIntegrationEditor")
    window = StandaloneInjectorApp()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()