# -*- coding: utf-8 -*-
"""
AUTOPOIESIS: Pure-FX Generative MV Studio Tab
---------------------------------------------
完全不依賴任何外部視覺模組（p5.js、WebGL 模板、圖片序列），
僅依托 92 款後製特效、流體粒子動力學、連續偏微分方程與控制論時空反饋，
從「虛無（聲學激勵光場）」中自組織生成整首 4K 音樂錄影帶的獨立工作台。

特別針對 Ambient / Drone / Meditative 曲風提供：
- 冰川級時間膨脹降頻 (Time Dilation κ = 0.02x ~ 0.15x)
- 無拍點多相位正弦潮汐包絡 (Continuous Envelope Tide Engine)
- 控制論雙曲正切自動增益 (Hyperbolic Tangent AGC) 防白熱暴走／防黑屏熱寂
- OKLab 莫蘭迪感知色度軟箝位與 ITU-R BT.1702 光敏安全防護
"""

import os
import time
import math
import logging
from typing import Dict, List, Any, Optional

import numpy as np
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSlider,
    QPushButton, QComboBox, QListWidget, QListWidgetItem,
    QGroupBox, QFrame, QProgressBar, QSizePolicy, QFileDialog
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from PyQt6.QtGui import QFont, QImage, QPixmap

from post_processor import AutonomousPureFXEngine

logger = logging.getLogger("VisualStudio.PureFXStudioTab")


class PureFXStudioTab(QWidget):
    """
    🌊 純特效自激生成工作台 (Pure-FX Autopoietic Studio)
    """
    parametersChanged = pyqtSignal(dict)
    presetSelected = pyqtSignal(str, dict)
    audioLoaded = pyqtSignal(str)
    albumFolderLoaded = pyqtSignal(str, list)
    startPureFXRenderRequested = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.engine = AutonomousPureFXEngine(
            seed_string="pure_fx_studio_live",
            preset_id="turrell_ganzfeld",
            mode="ambient"
        )
        self.current_audio_path: Optional[str] = None
        self.current_album_folder: Optional[str] = None
        self.album_tracks: List[str] = []
        self._genome_mutation_counter: int = 0
        self.is_preview_running: bool = True
        self.anim_t: float = 0.0
        self._last_frame_ts: float = time.perf_counter()
        self._fps_ema: float = 30.0

        self._setup_ui()
        self._populate_presets()

        # 啟動 30FPS 原生自激預覽計時器
        self.preview_timer = QTimer(self)
        self.preview_timer.timeout.connect(self._tick_native_preview)
        self.preview_timer.start(33)

    def _setup_ui(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #0b0d13;
                color: #c5cdd9;
                font-family: "Helvetica", "Arial", sans-serif;
            }
            QGroupBox {
                border: 1px solid #1a2234;
                border-radius: 8px;
                margin-top: 12px;
                font-weight: bold;
                font-size: 12px;
                color: #8b9bb4;
                padding-top: 16px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 4px;
            }
            QSlider::groove:horizontal {
                height: 4px;
                background: #1e2638;
                border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background: #38b2ac;
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                background: #81e6d9;
                border: 1px solid #e6fffa;
                width: 14px;
                margin-top: -5px;
                margin-bottom: -5px;
                border-radius: 7px;
            }
            QSlider::handle:horizontal:hover {
                background: #ffffff;
            }
            QListWidget {
                background-color: #0e121a;
                border: 1px solid #1a2233;
                border-radius: 6px;
                padding: 4px;
            }
            QListWidget::item {
                padding: 8px 10px;
                border-radius: 4px;
                margin-bottom: 3px;
            }
            QListWidget::item:selected {
                background-color: #162a33;
                color: #e6fffa;
                border-left: 3px solid #38b2ac;
            }
            QPushButton {
                background-color: #1a2233;
                border: 1px solid #2d3748;
                color: #cbd5e0;
                border-radius: 6px;
                padding: 7px 12px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #243047;
                border-color: #4a5568;
                color: #ffffff;
            }
        """)

        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(14)

        # ==================== 1. 左側：訊源、曲風核心模式與六大自激母題 ====================
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)

        header_title = QLabel("AUTOPOIESIS // PURE-FX")
        header_title.setFont(QFont("Monospace", 14, QFont.Weight.Bold))
        header_title.setStyleSheet("color: #4fd1c5; letter-spacing: 1.5px;")

        subtitle = QLabel("零視覺模組 · 92款特效自激湧現 · Ambient 冰川光場")
        subtitle.setStyleSheet("color: #718096; font-size: 11px;")
        left_layout.addWidget(header_title)
        left_layout.addWidget(subtitle)

        # 音訊訊源與專輯載入群組
        audio_group = QGroupBox("🎵 音訊與專輯訊源 (Audio & Album)")
        audio_layout = QVBoxLayout(audio_group)
        audio_layout.setSpacing(6)

        audio_btn_row = QHBoxLayout()
        self.btn_browse_audio = QPushButton("📁 單曲檔案")
        self.btn_browse_audio.setFixedHeight(28)
        self.btn_browse_audio.clicked.connect(self._on_browse_single_audio)

        self.btn_browse_album = QPushButton("📂 專輯資料夾")
        self.btn_browse_album.setFixedHeight(28)
        self.btn_browse_album.clicked.connect(self._on_browse_album_folder)

        audio_btn_row.addWidget(self.btn_browse_audio)
        audio_btn_row.addWidget(self.btn_browse_album)
        audio_layout.addLayout(audio_btn_row)

        self.track_combo = QComboBox()
        self.track_combo.setStyleSheet("""
            QComboBox {
                background: #131824;
                border: 1px solid #232d42;
                border-radius: 4px;
                padding: 5px 8px;
                color: #e2e8f0;
                font-size: 11px;
            }
        """)
        self.track_combo.addItem("請選擇歌曲或專輯資料夾...")
        self.track_combo.currentIndexChanged.connect(self._on_track_selected)
        audio_layout.addWidget(self.track_combo)

        self.lbl_audio_status = QLabel("狀態: 尚未載入音訊 (使用內建諧波潮汐自激預覽)")
        self.lbl_audio_status.setStyleSheet("color: #718096; font-size: 10px;")
        audio_layout.addWidget(self.lbl_audio_status)
        left_layout.addWidget(audio_group)

        # 曲風演化核心模式切換
        mode_group = QGroupBox("🧭 自激演化核心模式 (Core Mode)")
        mode_layout = QHBoxLayout(mode_group)
        mode_layout.setSpacing(6)

        self.btn_mode_ambient = QPushButton("🌊 Ambient 冰川冥想")
        self.btn_mode_kinetic = QPushButton("⚡ Kinetic 律動風暴")
        for b in (self.btn_mode_ambient, self.btn_mode_kinetic):
            b.setFixedHeight(30)
            mode_layout.addWidget(b)

        self.btn_mode_ambient.clicked.connect(lambda: self.set_engine_mode("ambient"))
        self.btn_mode_kinetic.clicked.connect(lambda: self.set_engine_mode("kinetic"))
        left_layout.addWidget(mode_group)

        # 六大無模組自激母題配方 + 5000+ 曲目無限基因自激引擎
        preset_group = QGroupBox("🌌 無模組自激母題 & 5000+ 無限基因")
        preset_layout = QVBoxLayout(preset_group)

        self.btn_compose_genome = QPushButton("🎲 演化下一首零撞臉基因 (5000+ Song DNA)")
        self.btn_compose_genome.setStyleSheet(
            "background-color: #1e3a5f; color: #90cdf4; font-weight: bold; border: 1px solid #3182ce; border-radius: 5px; padding: 6px 10px; font-size: 11px;"
        )
        self.btn_compose_genome.clicked.connect(self._on_compose_next_genome)
        preset_layout.addWidget(self.btn_compose_genome)

        self.preset_list_widget = QListWidget()
        self.preset_list_widget.currentItemChanged.connect(self._on_preset_item_changed)
        preset_layout.addWidget(self.preset_list_widget)

        self.lbl_preset_desc = QLabel("")
        self.lbl_preset_desc.setWordWrap(True)
        self.lbl_preset_desc.setStyleSheet("color: #81e6d9; font-size: 10px; padding: 4px 2px;")
        preset_layout.addWidget(self.lbl_preset_desc)

        left_layout.addWidget(preset_group)
        left_panel.setFixedWidth(290)
        main_layout.addWidget(left_panel)

        # ==================== 2. 中間：原生純特效自激實時預覽畫布 ====================
        center_panel = QWidget()
        center_layout = QVBoxLayout(center_panel)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(8)

        canvas_header = QHBoxLayout()
        canvas_title = QLabel("4K 原生純特效自激實時畫布 (Zero-Module Native Autopoietic View)")
        canvas_title.setStyleSheet("color: #a0aec0; font-size: 12px; font-weight: bold;")

        self.btn_toggle_preview = QPushButton("⏯️ 實時自激預覽 [運行中]")
        self.btn_toggle_preview.setStyleSheet(
            "background-color: #065f46; color: #34d399; font-weight: bold; border: 1px solid #10b981; border-radius: 5px; padding: 4px 10px; font-size: 11px;"
        )
        self.btn_toggle_preview.clicked.connect(self._toggle_preview)

        self.fps_indicator = QLabel("30.0 FPS // AGC STABLE")
        self.fps_indicator.setStyleSheet("color: #4fd1c5; font-family: Monospace; font-size: 11px;")

        canvas_header.addWidget(canvas_title)
        canvas_header.addSpacing(10)
        canvas_header.addWidget(self.btn_toggle_preview)
        canvas_header.addStretch()
        canvas_header.addWidget(self.fps_indicator)
        center_layout.addLayout(canvas_header)

        self.canvas_label = QLabel()
        self.canvas_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.canvas_label.setMinimumSize(480, 270)
        self.canvas_label.setStyleSheet("background-color: #05070a; border-radius: 8px; border: 1px solid #1a2234;")
        self.canvas_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        center_layout.addWidget(self.canvas_label, stretch=1)

        # 底部：四層自組織算子權重與控制論遙測面板
        telemetry_panel = QFrame()
        telemetry_panel.setStyleSheet("background-color: #0f131c; border: 1px solid #1a2233; border-radius: 6px; padding: 6px 10px;")
        telemetry_vbox = QVBoxLayout(telemetry_panel)
        telemetry_vbox.setContentsMargins(6, 4, 6, 4)
        telemetry_vbox.setSpacing(4)

        self.lbl_fx_stack = QLabel("🧬 自組織算子堆疊: 初始化中...")
        self.lbl_fx_stack.setStyleSheet("color: #4fd1c5; font-size: 11px; font-weight: bold;")
        telemetry_vbox.addWidget(self.lbl_fx_stack)

        self.lbl_telemetry = QLabel("🛡️ [控制論 AGC] 感知亮度 L=0.30 | AGC增益=1.00x | ITU-R BT.1702: SAFE")
        self.lbl_telemetry.setStyleSheet("color: #68d391; font-family: Monospace; font-size: 10px;")
        self.lbl_telemetry.setWordWrap(True)
        telemetry_vbox.addWidget(self.lbl_telemetry)

        center_layout.addWidget(telemetry_panel)
        main_layout.addWidget(center_panel, stretch=1)

        # ==================== 3. 右側：六大控制論調變推子與極速渲染 ====================
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(10)

        faders_group = QGroupBox("🎛️ 六大控制論自激調變推子")
        faders_layout = QVBoxLayout(faders_group)
        faders_layout.setSpacing(11)

        # 1. 時間膨脹降頻
        self.slider_time, self.label_time = self._create_fader(
            "⏳ 時間膨脹降頻 (Time Dilation κ)",
            "0.06x", 6, 1, 100,
            lambda v: self._update_param("time_dilation", v / 100.0, f"{v/100.0:.2f}x")
        )
        faders_layout.addLayout(self.slider_time)

        # 2. 初值光場能量
        self.slider_excite, self.label_excite = self._create_fader(
            "🌅 初值光場能量 (Excitation Gain)",
            "75%", 75, 25, 140,
            lambda v: self._update_param("excitation_luminance", v / 100.0, f"{v}%")
        )
        faders_layout.addLayout(self.slider_excite)

        # 3. 流體與拓撲深度
        self.slider_depth, self.label_depth = self._create_fader(
            "🌊 流體與拓撲深度 (Morph Depth)",
            "80%", 80, 15, 120,
            lambda v: self._update_param("fluid_morph_depth", v / 100.0, f"{v}%")
        )
        faders_layout.addLayout(self.slider_depth)

        # 4. 時空反饋記憶
        self.slider_fb, self.label_fb = self._create_fader(
            "♾️ 時空反饋記憶 (Feedback Memory)",
            "65%", 65, 10, 90,
            lambda v: self._update_param("feedback_persistence", v / 100.0, f"{v}%")
        )
        faders_layout.addLayout(self.slider_fb)

        # 5. 聲學粒子密度
        self.slider_part, self.label_part = self._create_fader(
            "✨ 聲學粒子密度 (Particle Density)",
            "85%", 85, 0, 100,
            lambda v: self._update_param("particle_density", v / 100.0, f"{v}%")
        )
        faders_layout.addLayout(self.slider_part)

        # 6. OKLab 莫蘭迪色度上限
        self.slider_chroma, self.label_chroma = self._create_fader(
            "🎨 OKLab 色度上限 (Chroma Ceiling)",
            "0.068", 68, 25, 180,
            lambda v: self._update_param("chroma_ceiling", v / 1000.0, f"{v/1000.0:.3f}")
        )
        faders_layout.addLayout(self.slider_chroma)

        # 7. 3D 具象點雲主體介入度 (3D Open Asset Presence Mode)
        asset_mode_row = QVBoxLayout()
        asset_mode_row.setSpacing(3)
        asset_lbl = QLabel("🗿 3D 免費資產光雕介入度 (3D Asset Presence)")
        asset_lbl.setStyleSheet("color: #e2e8f0; font-size: 11px;")
        asset_mode_row.addWidget(asset_lbl)
        self.combo_asset_presence = QComboBox()
        self.combo_asset_presence.setStyleSheet("""
            QComboBox {
                background: #131824;
                border: 1px solid #232d42;
                border-radius: 4px;
                padding: 4px 8px;
                color: #81e6d9;
                font-size: 11px;
            }
        """)
        self.combo_asset_presence.addItem("🧭 Auto (依母體 Tier-A/B/C 智能分流)", "auto")
        self.combo_asset_presence.addItem("💎 Translucent Cloud (半透明琉璃星霧光雕)", "translucent_cloud")
        self.combo_asset_presence.addItem("🏛️ Monumental Surfel (高雕塑感三景聚落)", "surfel_hybrid")
        self.combo_asset_presence.addItem("🌌 Pure Field Only (零 3D 資產 · 純流體場)", "pure_field")
        self.combo_asset_presence.currentIndexChanged.connect(self._on_asset_presence_changed)
        asset_mode_row.addWidget(self.combo_asset_presence)
        faders_layout.addLayout(asset_mode_row)

        right_layout.addWidget(faders_group)

        # 控制論能量守恆監控條
        agc_group = QGroupBox("⚖️ 控制論能量守恆儀 (Cybernetic Equilibrium)")
        agc_layout = QVBoxLayout(agc_group)
        self.luma_bar = QProgressBar()
        self.luma_bar.setRange(0, 100)
        self.luma_bar.setValue(32)
        self.luma_bar.setFixedHeight(8)
        self.luma_bar.setTextVisible(False)
        self.luma_bar.setStyleSheet("""
            QProgressBar { background: #131824; border-radius: 4px; }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #319795, stop:0.6 #4fd1c5, stop:1 #f6ad55);
                border-radius: 4px;
            }
        """)
        agc_layout.addWidget(self.luma_bar)
        right_layout.addWidget(agc_group)

        right_layout.addStretch()

        # 底部動作按鈕
        action_box = QVBoxLayout()
        action_box.setSpacing(8)

        self.btn_sync_main = QPushButton("✨ 同步純特效配方至 4K 主渲染器")
        self.btn_sync_main.setStyleSheet("""
            QPushButton {
                background-color: #2c7a7b;
                color: #ffffff;
                font-weight: bold;
                padding: 9px 14px;
                border-radius: 6px;
            }
            QPushButton:hover { background-color: #319795; }
        """)
        self.btn_sync_main.clicked.connect(self._on_sync_to_main_clicked)
        action_box.addWidget(self.btn_sync_main)

        self.btn_start_render = QPushButton("🚀 立即開始 4K 純特效極速渲染")
        self.btn_start_render.setStyleSheet("""
            QPushButton {
                background-color: #059669;
                color: #ffffff;
                font-weight: bold;
                font-size: 13px;
                padding: 10px 14px;
                border-radius: 6px;
                border: 1px solid #10b981;
            }
            QPushButton:hover {
                background-color: #10b981;
                border-color: #34d399;
            }
        """)
        self.btn_start_render.clicked.connect(self._on_start_render_clicked)
        action_box.addWidget(self.btn_start_render)

        right_layout.addLayout(action_box)
        right_panel.setFixedWidth(315)
        main_layout.addWidget(right_panel)

        self._refresh_mode_button_styles()

    def _create_fader(self, title: str, init_str: str, init_val: int, min_val: int, max_val: int, callback):
        layout = QVBoxLayout()
        layout.setSpacing(3)
        header = QHBoxLayout()
        name_lbl = QLabel(title)
        name_lbl.setStyleSheet("color: #e2e8f0; font-size: 11px;")
        val_lbl = QLabel(init_str)
        val_lbl.setStyleSheet("color: #4fd1c5; font-family: Monospace; font-size: 11px;")
        header.addWidget(name_lbl)
        header.addStretch()
        header.addWidget(val_lbl)
        layout.addLayout(header)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(min_val, max_val)
        slider.setValue(init_val)
        slider.valueChanged.connect(callback)
        layout.addWidget(slider)
        slider._val_lbl = val_lbl
        layout._slider = slider
        return layout, val_lbl

    def _populate_presets(self):
        self.preset_list_widget.clear()
        genome_item = QListWidgetItem("♾️ 5000+曲目無限基因自激宇宙 (Infinite Song DNA)")
        genome_item.setData(Qt.ItemDataRole.UserRole, AutonomousPureFXEngine.GENOME_PRESET_ID)
        self.preset_list_widget.addItem(genome_item)
        for pid, cfg in AutonomousPureFXEngine.AUTOPOIETIC_PRESETS.items():
            item = QListWidgetItem(cfg['title'])
            item.setData(Qt.ItemDataRole.UserRole, pid)
            self.preset_list_widget.addItem(item)
        if self.preset_list_widget.count() > 0:
            self.preset_list_widget.setCurrentRow(0)

    def _on_compose_next_genome(self):
        self._genome_mutation_counter += 1
        base_key = os.path.basename(self.current_audio_path) if self.current_audio_path else "live_session"
        song_key = f"{base_key}::mut_{self._genome_mutation_counter}"
        g = self.engine.compose_genome_for_song(song_key, mode=self.engine.mode)
        desc_text = g.summary_text()
        if self.engine.director_bridge is not None:
            ds = self.engine.director_bridge.director_script
            desc_text += f"\n🎬 導演合流: {ds.get('theme_archetype', '')}\n⏳ 母題: {ds.get('chronos_motif_title', '')}"
        self.lbl_preset_desc.setText(desc_text)
        td_val = int(round(float(g.time_dilation) * 100))
        self.slider_time._slider.setValue(max(1, min(100, td_val)))
        self._refresh_mode_button_styles()
        self.presetSelected.emit(AutonomousPureFXEngine.GENOME_PRESET_ID, self.get_export_config())

    def _refresh_mode_button_styles(self):
        active_css = "background-color: #285e61; color: #e6fffa; font-weight: bold; border: 1px solid #4fd1c5;"
        inactive_css = "background-color: #1a2233; color: #a0aec0; border: 1px solid #2d3748;"
        if self.engine.mode == "ambient":
            self.btn_mode_ambient.setStyleSheet(active_css)
            self.btn_mode_kinetic.setStyleSheet(inactive_css)
        else:
            self.btn_mode_ambient.setStyleSheet(inactive_css)
            self.btn_mode_kinetic.setStyleSheet(active_css)

    def set_engine_mode(self, mode: str):
        if mode not in ("ambient", "kinetic"):
            return
        self.engine.mode = mode
        if mode == "ambient":
            self.slider_time._slider.setValue(6)
            self.slider_chroma._slider.setValue(68)
        else:
            self.slider_time._slider.setValue(85)
            self.slider_chroma._slider.setValue(160)
        self._refresh_mode_button_styles()
        self.parametersChanged.emit(self.get_export_config())

    def _on_preset_item_changed(self, current: Optional[QListWidgetItem], _previous: Optional[QListWidgetItem]):
        if current is None:
            return
        pid = current.data(Qt.ItemDataRole.UserRole)
        if pid == AutonomousPureFXEngine.GENOME_PRESET_ID:
            self._on_compose_next_genome()
            return
        if not pid or pid not in AutonomousPureFXEngine.AUTOPOIETIC_PRESETS:
            return
        cfg = AutonomousPureFXEngine.AUTOPOIETIC_PRESETS[pid]
        self.engine.set_preset(pid)
        self.lbl_preset_desc.setText(f"💡 {cfg.get('desc', '')}\n算子鏈: {' → '.join(cfg.get('fx_stack', []))}")
        td_val = int(round(float(cfg.get('time_dilation', 0.06)) * 100))
        self.slider_time._slider.setValue(max(1, min(100, td_val)))
        self._refresh_mode_button_styles()
        self.presetSelected.emit(pid, self.get_export_config())

    def _update_param(self, key: str, val: float, text_repr: str):
        self.engine.update_params({key: val})
        if key == "time_dilation":
            self.label_time.setText(text_repr)
        elif key == "excitation_luminance":
            self.label_excite.setText(text_repr)
        elif key == "fluid_morph_depth":
            self.label_depth.setText(text_repr)
        elif key == "feedback_persistence":
            self.label_fb.setText(text_repr)
        elif key == "particle_density":
            self.label_part.setText(text_repr)
        elif key == "chroma_ceiling":
            self.label_chroma.setText(text_repr)
        self.parametersChanged.emit(self.get_export_config())

    def _on_asset_presence_changed(self, idx: int):
        if idx < 0:
            return
        mode_val = self.combo_asset_presence.itemData(idx)
        if mode_val:
            self.engine.update_params({"asset_presence_mode": str(mode_val)})
            self.parametersChanged.emit(self.get_export_config())

    def _toggle_preview(self):
        self.is_preview_running = not self.is_preview_running
        if self.is_preview_running:
            self.btn_toggle_preview.setText("⏯️ 實時自激預覽 [運行中]")
            self.btn_toggle_preview.setStyleSheet(
                "background-color: #065f46; color: #34d399; font-weight: bold; border: 1px solid #10b981; border-radius: 5px; padding: 4px 10px; font-size: 11px;"
            )
            self.preview_timer.start(33)
        else:
            self.btn_toggle_preview.setText("⏸️ 實時自激預覽 [已暫停]")
            self.btn_toggle_preview.setStyleSheet(
                "background-color: #744210; color: #fbd38d; font-weight: bold; border: 1px solid #d69e2e; border-radius: 5px; padding: 4px 10px; font-size: 11px;"
            )
            self.preview_timer.stop()

    def _tick_native_preview(self):
        if not self.is_preview_running:
            return
        now = time.perf_counter()
        dt = max(0.005, min(0.1, now - self._last_frame_ts))
        self._last_frame_ts = now
        self.anim_t += dt
        inst_fps = 1.0 / dt
        self._fps_ema = 0.88 * self._fps_ema + 0.12 * inst_fps

        # 使用 480x270 進行即時原生預覽，確保極低 CPU 佔用與 30FPS 絲滑流暢度
        is_beat = (self.engine.mode == "kinetic") and (int(self.anim_t * 2.0) != int((self.anim_t - dt) * 2.0))
        beat_energy = 0.78 if is_beat else (0.35 + 0.25 * math.sin(self.anim_t * 0.45))

        frame_rgb = self.engine.render_frame(
            w=480, h=270, t=self.anim_t,
            is_beat=is_beat, beat_energy=beat_energy
        )
        h_f, w_f, _ = frame_rgb.shape
        qimg = QImage(frame_rgb.data, w_f, h_f, w_f * 3, QImage.Format.Format_RGB888)
        pix = QPixmap.fromImage(qimg)
        lbl_w = max(320, self.canvas_label.width() - 4)
        lbl_h = max(180, self.canvas_label.height() - 4)
        self.canvas_label.setPixmap(
            pix.scaled(lbl_w, lbl_h, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        )

        tele = self.engine.last_telemetry
        luma_pct = int(round(float(tele.get('luma_mean', 0.30)) * 100))
        self.luma_bar.setValue(max(5, min(95, luma_pct)))

        fx_list = tele.get('active_fx', [])
        weights = tele.get('weights', [])
        pairs = [f"{fx}({w:.2f})" for fx, w in zip(fx_list, weights)]
        morph_badge = " [🔀同胚跨鏡漸變中]" if tele.get('in_homeomorphic_transition') else ""
        vol3d = tele.get('volumetric_3d') or {}
        m3d_title = vol3d.get('manifolds_3d_title', '')
        m3d_prefix = f"🌌 3D流形[{m3d_title}] × " if m3d_title else ""
        self.lbl_fx_stack.setText(f"🧬 {m3d_prefix}自組織潮汐堆疊{morph_badge}: {'  |  '.join(pairs)}")
        if tele.get('auteur_theme'):
            cam_fov = vol3d.get('camera_fov_deg', 48.0)
            cam_foc = vol3d.get('camera_focus_z', 3.4)
            cam_ap = vol3d.get('camera_aperture', 0.04)
            asset_tier = vol3d.get('asset_affinity_tier', 'Tier-B')
            asset_title = vol3d.get('asset_3d_title', '純流體')
            prom_pct = float(vol3d.get('geometry_prominence_ratio', 0.0)) * 100.0
            self.lbl_telemetry.setText(
                f"🎬 [導演×3D光雕] L1={tele.get('dialectical_stage', '')} | "
                f"🗿 3D[{asset_tier}:{asset_title} P={prom_pct:.1f}%] | "
                f"🎥 6-DOF(FOV={cam_fov:.1f}° Zf={cam_foc:.2f}m) | "
                f"L={tele.get('luma_mean', 0.3):.3f} | BT.1702: {tele.get('safety_status', 'SAFE')}"
            )
        else:
            self.lbl_telemetry.setText(
                f"🛡️ [控制論 AGC] 模式={tele.get('mode', 'ambient').upper()} | "
                f"感知亮度 L={tele.get('luma_mean', 0.3):.3f} | "
                f"AGC增益={tele.get('agc_gain', 1.0):.2f}x | "
                f"ITU-R BT.1702: {tele.get('safety_status', 'SAFE')}"
            )
        self.fps_indicator.setText(f"{self._fps_ema:.1f} FPS // AGC STABLE")

    def _on_browse_single_audio(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "選擇音訊檔案", "", "Audio Files (*.mp3 *.wav *.flac *.ogg *.m4a)"
        )
        if file_path and os.path.exists(file_path):
            self.current_album_folder = None
            self.album_tracks = [file_path]
            self.track_combo.blockSignals(True)
            self.track_combo.clear()
            self.track_combo.addItem(f"🎵 {os.path.basename(file_path)}", file_path)
            self.track_combo.blockSignals(False)
            self.btn_start_render.setText("🚀 立即開始 4K 純特效極速渲染 (單曲 · 零視覺模組)")
            self._set_active_audio(file_path)

    def _on_browse_album_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "選擇專輯音訊資料夾")
        if folder and os.path.isdir(folder):
            exts = ('.mp3', '.wav', '.flac', '.ogg', '.m4a')
            tracks = sorted([
                os.path.join(folder, f) for f in os.listdir(folder)
                if f.lower().endswith(exts) and not f.startswith('.')
            ])
            if tracks:
                self.current_album_folder = folder
                self.album_tracks = tracks
                self.track_combo.blockSignals(True)
                self.track_combo.clear()
                for idx, p in enumerate(tracks, 1):
                    self.track_combo.addItem(f"[{idx:02d}] {os.path.basename(p)}", p)
                self.track_combo.blockSignals(False)
                self.btn_start_render.setText(f"🚀 立即開始 4K 純特效批次渲染 (全資料夾 {len(tracks)} 首 · 零視覺模組)")
                self._set_active_audio(tracks[0])
                self.albumFolderLoaded.emit(folder, list(tracks))

    def _on_track_selected(self, index: int):
        if index < 0:
            return
        path = self.track_combo.itemData(index)
        if path and isinstance(path, str) and os.path.exists(path):
            self._set_active_audio(path)

    def _set_active_audio(self, file_path: str):
        self.current_audio_path = file_path
        base = os.path.basename(file_path)
        if len(self.album_tracks) > 1:
            self.lbl_audio_status.setText(f"已載入專輯 ({len(self.album_tracks)} 首) · 當前: {base}")
        else:
            self.lbl_audio_status.setText(f"已載入單曲: {base}")
        self.lbl_audio_status.setStyleSheet("color: #4fd1c5; font-size: 10px; font-weight: bold;")
        # 若處於無限基因模式，載入新曲目時自動依據曲目穩定鍵合成/重現專屬基因組與三大導演合流劇本
        if self.engine.preset_id == AutonomousPureFXEngine.GENOME_PRESET_ID or self.engine.genome is not None:
            from pure_fx_genome import PureFXGenomeComposer
            skey = PureFXGenomeComposer.canonical_song_key(file_path)
            g = self.engine.compose_genome_for_song(skey, mode=self.engine.mode)
            desc_text = g.summary_text()
            if self.engine.director_bridge is not None:
                ds = self.engine.director_bridge.director_script
                desc_text += f"\n🎬 導演合流: {ds.get('theme_archetype', '')}\n⏳ 母題: {ds.get('chronos_motif_title', '')}"
            self.lbl_preset_desc.setText(desc_text)
        self.audioLoaded.emit(file_path)

    def get_export_config(self) -> Dict[str, Any]:
        return {
            'pure_fx_mode': True,
            'native_4k': True,
            'preset_id': self.engine.preset_id,
            'mode': self.engine.mode,
            'fx_stack': self.engine.current_fx_stack(),
            'genome': self.engine.genome.to_dict() if self.engine.genome is not None else None,
            'director_script': self.engine.director_bridge.director_script if self.engine.director_bridge is not None else None,
            'params': dict(self.engine.params),
            'audio_path': self.current_audio_path,
            'album_folder': self.current_album_folder,
            'album_tracks': list(self.album_tracks),
        }

    def _on_sync_to_main_clicked(self):
        cfg = self.get_export_config()
        self.parametersChanged.emit(cfg)
        self.presetSelected.emit(self.engine.preset_id, cfg)

    def _on_start_render_clicked(self):
        cfg = self.get_export_config()
        self.startPureFXRenderRequested.connect(lambda _: None) if False else None
        self.startPureFXRenderRequested.emit(cfg)
