# -*- coding: utf-8 -*-
"""
=============================================================================
🌐 World Model 4K MV Studio Tab (世界模型 4K MV 自動生成工廠 V2)
=============================================================================
升級職責：
1. 實體 3D Surfel 表面光學與深度排序碟盤視口 (Painter's Algorithm + 3點動態布光)
2. 整合 3d-cinematic-staging Skill (阿恩海姆視覺力矩、三分法黃金構圖、地表物理吸附、接觸陰影)
3. 整合 Open3DAssetIngester：支援 Poly Haven CC0 3D 模型一鍵自動聯網檢索、下載與動態輪替
4. 整合 Preview Gate：0.5 秒極速生成六分鏡全景審查矩陣
5. 四大作者世界觀 (塔可夫斯基/特瑞爾/基里科/庫柏力克) 即時動態切換視口排演
6. 跨平台 Windows 原生 4K Surfel 批次封裝
=============================================================================
"""

import os
import sys
import json
import math
import time
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple

import cv2
import numpy as np
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QListWidget, QListWidgetItem, QGroupBox, QFrame,
    QProgressBar, QFileDialog, QTextEdit, QLineEdit, QSplitter,
    QApplication, QMessageBox, QProgressDialog
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer, QThread
from PyQt6.QtGui import QFont, QImage, QPixmap, QColor

WORKSPACE_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(WORKSPACE_ROOT))
staging_skill_dir = WORKSPACE_ROOT / ".agents" / "skills" / "3d-cinematic-staging"
if staging_skill_dir.exists():
    sys.path.insert(0, str(staging_skill_dir))

from ambient_world_model_orchestrator import AmbientWorldModelOrchestrator
from tools.blender_geometric_alchemist import BAKED_NPZ_DIR
from tools.open_3d_asset_ingester import Open3DAssetIngester
from tools.remote_render_client import RemoteRenderClient
from staging_engine import CinematicStagingEngine, oklab_recolor_surfel

logger = logging.getLogger("VisualStudio.WorldModelStudioTab")


class WorldModelStudioTab(QWidget):
    """
    🌐 世界模型 4K MV 自動生成工廠工作台 (V2 實體 Surfel 升級版)
    """
    albumLoaded = pyqtSignal(str)
    worldMeshGenerated = pyqtSignal(str, str)
    proxyReady = pyqtSignal(str)
    windowsPackageReady = pyqtSignal(str)

    AUTEUR_PRESETS = [
        ("塔可夫斯基時間雕刻 (Tarkovsky)", "Tarkovsky"),
        ("詹姆斯·特瑞爾純粹光場 (Turrell)", "Turrell"),
        ("喬治·德·基里科形而上孤獨 (De Chirico)", "De Chirico"),
        ("史丹利·庫柏力克神聖對稱 (Kubrick)", "Kubrick"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.orchestrator: Optional[AmbientWorldModelOrchestrator] = None
        self.ingester = Open3DAssetIngester()
        self.staging_engine = CinematicStagingEngine()

        self.current_track_meta: Optional[Dict[str, Any]] = None
        self.current_points: Optional[np.ndarray] = None
        self.current_normals: Optional[np.ndarray] = None
        self.current_curv: Optional[np.ndarray] = None
        self.current_matrix_name: str = "UNIVERSAL_SACRED_MONOLITH"
        self.occurrence_idx: int = 0
        self.anim_t: float = 0.0

        # 即時大氣浮游流體星塵微粒 (1,200 顆)
        np.random.seed(99)
        n_vp = 1200
        rad_v = np.random.uniform(0.8, 3.5, n_vp).astype(np.float32)
        th_v = np.random.uniform(0, 2 * np.pi, n_vp).astype(np.float32)
        ph_v = np.random.uniform(-0.8, 0.8, n_vp).astype(np.float32)
        self.vp_px = rad_v * np.cos(th_v) * np.cos(ph_v)
        self.vp_py = rad_v * np.sin(ph_v)
        self.vp_pz = rad_v * np.sin(th_v) * np.cos(ph_v)
        self.vp_size = np.random.uniform(1.2, 3.2, n_vp).astype(np.float32)

        # 遠端 Windows 渲染客戶端與輪詢計時器
        self.remote_client = RemoteRenderClient()
        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self._on_poll_remote_status)

        self._setup_ui()
        self._load_default_mesh()

        # 啟動 30FPS 即時 6-DOF 視口預覽計時器
        self.preview_timer = QTimer(self)
        self.preview_timer.timeout.connect(self._tick_preview)
        self.preview_timer.start(33)

    def _setup_ui(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #0b0d13;
                color: #c5cdd9;
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            }
            QGroupBox {
                border: 1px solid #1a2333;
                border-radius: 8px;
                margin-top: 14px;
                font-weight: bold;
                font-size: 13px;
                color: #70a5fd;
                padding-top: 16px;
                background-color: #0f131c;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 14px;
                padding: 0 6px;
            }
            QPushButton {
                background-color: #1a2538;
                border: 1px solid #2b3b55;
                border-radius: 6px;
                color: #e2e8f0;
                padding: 8px 14px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #273752;
                border: 1px solid #3b82f6;
            }
            QPushButton:pressed {
                background-color: #1e3a8a;
            }
            QPushButton#primaryBtn {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563eb, stop:1 #3b82f6);
                border: 1px solid #60a5fa;
                color: #ffffff;
            }
            QPushButton#primaryBtn:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1d4ed8, stop:1 #2563eb);
            }
            QPushButton#successBtn {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #10b981);
                border: 1px solid #34d399;
                color: #ffffff;
            }
            QPushButton#successBtn:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #047857, stop:1 #059669);
            }
            QPushButton#amberBtn {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #d97706, stop:1 #f59e0b);
                border: 1px solid #fbbf24;
                color: #ffffff;
            }
            QPushButton#amberBtn:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #b45309, stop:1 #d97706);
            }
            QListWidget {
                background-color: #0a0d14;
                border: 1px solid #1a2233;
                border-radius: 6px;
                padding: 4px;
            }
            QListWidget::item {
                padding: 10px;
                border-radius: 4px;
                margin-bottom: 4px;
                border-left: 3px solid transparent;
            }
            QListWidget::item:selected {
                background-color: #1e293b;
                border-left: 3px solid #3b82f6;
                color: #93c5fd;
            }
            QTextEdit, QLineEdit, QComboBox {
                background-color: #090c12;
                border: 1px solid #1e293b;
                border-radius: 6px;
                color: #f1f5f9;
                padding: 6px;
                font-family: "JetBrains Mono", "Courier New", monospace;
                font-size: 11px;
            }
            QComboBox {
                padding: 4px 8px;
            }
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        # 頂部標題與說明
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title_label = QLabel("🌐 世界模型 4K MV 自動生成工廠 (World Model 4K Studio V2)")
        title_label.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        title_label.setStyleSheet("color: #60a5fa;")
        desc_label = QLabel("全自動 12 步管線：音訊分析 ➔ 語意分鏡 ➔ Poly Haven CC0 3D 自動獲取 ➔ 阿恩海姆力矩排演 ➔ 實體 Surfel 視口 ➔ 0.5s 全景審查 ➔ Windows 4K 批次包")
        desc_label.setStyleSheet("color: #94a3b8; font-size: 11px;")
        title_box.addWidget(title_label)
        title_box.addWidget(desc_label)
        header_layout.addLayout(title_box)
        header_layout.addStretch()

        # 選擇專輯按鈕
        self.btn_select_album = QPushButton("📁 載入單曲 / 專輯目錄")
        self.btn_select_album.setObjectName("primaryBtn")
        self.btn_select_album.clicked.connect(self._on_select_album)
        header_layout.addWidget(self.btn_select_album)

        # ⚡ 一鍵全自動智能生產全專輯 (直達 Windows 4K 批次包)
        self.btn_autopilot_album = QPushButton("⚡ 一鍵全自動智能生產全專輯 (直達 Windows 4K 批次包)")
        self.btn_autopilot_album.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #0284c7);
                color: #ffffff;
                font-weight: bold;
                font-size: 13px;
                padding: 7px 18px;
                border-radius: 6px;
                border: 1px solid #38bdf8;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #10b981, stop:1 #38bdf8);
            }
        """)
        self.btn_autopilot_album.clicked.connect(self._on_autopilot_album)
        header_layout.addWidget(self.btn_autopilot_album)

        main_layout.addLayout(header_layout)

        # 核心分割器：左側控制器 + 右側預覽審核
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # =====================================================================
        # 左側控制區 (Left Panel)
        # =====================================================================
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 8, 0)
        left_layout.setSpacing(12)

        # 1. 曲目清單組
        group_tracks = QGroupBox("🎵 專輯曲目清單 (Tracks & Status)")
        tracks_layout = QVBoxLayout(group_tracks)
        self.track_list = QListWidget()
        self.track_list.itemClicked.connect(self._on_track_selected)
        tracks_layout.addWidget(self.track_list)

        btn_run_storyboard = QPushButton("🧠 執行語意分析與分鏡劇本產出")
        btn_run_storyboard.clicked.connect(self._on_run_storyboard)
        tracks_layout.addWidget(btn_run_storyboard)
        left_layout.addWidget(group_tracks)

        # 2. 開源 3D 模型自動獲取組 (Poly Haven CC0 Ingestion)
        group_3d = QGroupBox("🏛️ 開源 3D 模型全自動獲取與輪替 (Poly Haven CC0)")
        g3d_layout = QVBoxLayout(group_3d)

        btn_row_3d = QHBoxLayout()
        self.btn_auto_ingest_3d = QPushButton("🌐 一鍵自動聯網獲取 3D 模型")
        self.btn_auto_ingest_3d.setObjectName("primaryBtn")
        self.btn_auto_ingest_3d.clicked.connect(self._on_auto_ingest_3d)
        self.btn_rotate_3d = QPushButton("🔀 輪替下一款模型 (Variation +1)")
        self.btn_rotate_3d.clicked.connect(self._on_rotate_3d_asset)
        btn_row_3d.addWidget(self.btn_auto_ingest_3d)
        btn_row_3d.addWidget(self.btn_rotate_3d)
        g3d_layout.addLayout(btn_row_3d)

        self.lbl_asset_info = QLabel("資產狀態: 已就緒 (43 座世界母體自動映射庫)")
        self.lbl_asset_info.setStyleSheet("color: #10b981; font-size: 11px;")
        g3d_layout.addWidget(self.lbl_asset_info)
        left_layout.addWidget(group_3d)

        # 3. 語意世界觀與作者風格 (Auteur Worldview & Staging)
        group_prompt = QGroupBox("🎭 作者哲學世界觀與動態排演 (Auteur Worldview)")
        prompt_layout = QVBoxLayout(group_prompt)
        
        info_row = QHBoxLayout()
        self.lbl_matrix = QLabel("世界母體: 尚未分析")
        self.lbl_matrix.setStyleSheet("color: #38bdf8; font-weight: bold;")
        info_row.addWidget(self.lbl_matrix)
        
        lbl_auteur_title = QLabel("作者風格:")
        lbl_auteur_title.setStyleSheet("color: #a78bfa; font-weight: bold;")
        self.combo_auteur = QComboBox()
        for label, val in self.AUTEUR_PRESETS:
            self.combo_auteur.addItem(label, val)
        self.combo_auteur.currentIndexChanged.connect(self._on_auteur_changed)
        info_row.addWidget(lbl_auteur_title)
        info_row.addWidget(self.combo_auteur)
        prompt_layout.addLayout(info_row)

        self.txt_prompt = QTextEdit()
        self.txt_prompt.setPlaceholderText("點擊『執行語意分析』後將自動產出格式化生圖提示詞...")
        self.txt_prompt.setFixedHeight(75)
        prompt_layout.addWidget(self.txt_prompt)

        btn_copy_prompt = QPushButton("📋 一鍵複製提示詞至剪貼簿")
        btn_copy_prompt.clicked.connect(self._on_copy_prompt)
        prompt_layout.addWidget(btn_copy_prompt)
        left_layout.addWidget(group_prompt)

        # 4. 2D 概念圖升維為 3D 泊松流形 (備用旁路)
        group_ingest = QGroupBox("🔮 2D 概念圖手動升維旁路 (Blender 4.5 Alchemist)")
        ingest_layout = QVBoxLayout(group_ingest)
        
        file_row = QHBoxLayout()
        self.edit_concept_img = QLineEdit()
        self.edit_concept_img.setPlaceholderText("可選：指定手動 2D 概念圖路徑 (PNG/JPG)...")
        btn_browse_img = QPushButton("瀏覽...")
        btn_browse_img.clicked.connect(self._on_browse_concept_image)
        file_row.addWidget(self.edit_concept_img)
        file_row.addWidget(btn_browse_img)
        ingest_layout.addLayout(file_row)

        self.btn_build_mesh = QPushButton("⚡ 手動呼叫 Blender 4.5 煉金術士升維 (.npz)")
        self.btn_build_mesh.clicked.connect(self._on_build_world_mesh)
        ingest_layout.addWidget(self.btn_build_mesh)

        self.lbl_mesh_status = QLabel("幾何狀態: 使用預設通用神聖幾何流形")
        self.lbl_mesh_status.setStyleSheet("color: #94a3b8; font-size: 11px;")
        ingest_layout.addWidget(self.lbl_mesh_status)
        left_layout.addWidget(group_ingest)

        splitter.addWidget(left_widget)

        # =====================================================================
        # 右側視口與產出區 (Right Panel)
        # =====================================================================
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(8, 0, 0, 0)
        right_layout.setSpacing(12)

        # 5. 即時 6-DOF 實體 Surfel 視口預覽
        group_viewport = QGroupBox("🎥 即時 3D 光場與 6-DOF 運鏡視口 (Realtime 3D Surfel Viewport)")
        vp_layout = QVBoxLayout(group_viewport)

        self.viewport_label = QLabel()
        self.viewport_label.setFixedSize(540, 304)
        self.viewport_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.viewport_label.setStyleSheet("background-color: #03060a; border: 1px solid #1e293b; border-radius: 6px;")
        vp_layout.addWidget(self.viewport_label, alignment=Qt.AlignmentFlag.AlignCenter)

        vp_info_row = QHBoxLayout()
        self.lbl_vp_fps = QLabel("FPS: 30.0")
        self.lbl_vp_pts = QLabel("頂點數: 65,536")
        self.lbl_vp_cam = QLabel("相機: 阿恩海姆動態平衡")
        self.lbl_vp_ground = QLabel("地表: 物理接觸吸附")
        self.lbl_vp_fps.setStyleSheet("color: #10b981; font-weight: bold;")
        self.lbl_vp_pts.setStyleSheet("color: #60a5fa;")
        self.lbl_vp_cam.setStyleSheet("color: #f59e0b;")
        self.lbl_vp_ground.setStyleSheet("color: #a78bfa;")
        vp_info_row.addWidget(self.lbl_vp_fps)
        vp_info_row.addWidget(self.lbl_vp_pts)
        vp_info_row.addWidget(self.lbl_vp_cam)
        vp_info_row.addWidget(self.lbl_vp_ground)
        vp_layout.addLayout(vp_info_row)

        action_row = QHBoxLayout()
        self.btn_preview_gate = QPushButton("⚡ 生成六分鏡全景審查矩陣 (0.5s)")
        self.btn_preview_gate.setObjectName("amberBtn")
        self.btn_preview_gate.clicked.connect(self._on_generate_preview_gate)

        self.btn_gen_proxy = QPushButton("🎬 極速輸出 480p 代理影片 (15s)")
        self.btn_gen_proxy.clicked.connect(self._on_generate_proxy)

        self.btn_approve = QPushButton("✅ 審查通過 (Approve Track)")
        self.btn_approve.setObjectName("successBtn")
        self.btn_approve.clicked.connect(self._on_approve_track)

        action_row.addWidget(self.btn_preview_gate)
        action_row.addWidget(self.btn_gen_proxy)
        action_row.addWidget(self.btn_approve)
        vp_layout.addLayout(action_row)

        # 480p 代理即時進度條與狀態反饋
        self.proxy_progress_bar = QProgressBar()
        self.proxy_progress_bar.setFixedHeight(8)
        self.proxy_progress_bar.setTextVisible(False)
        self.proxy_progress_bar.setStyleSheet("""
            QProgressBar {
                border: 1px solid #1e293b;
                border-radius: 4px;
                background-color: #0f172a;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #38bdf8, stop:1 #10b981);
                border-radius: 3px;
            }
        """)
        self.proxy_progress_bar.setVisible(False)
        vp_layout.addWidget(self.proxy_progress_bar)

        self.lbl_proxy_status = QLabel("")
        self.lbl_proxy_status.setStyleSheet("color: #38bdf8; font-size: 11px;")
        self.lbl_proxy_status.setVisible(False)
        vp_layout.addWidget(self.lbl_proxy_status)

        right_layout.addWidget(group_viewport)

        # 6. 跨平台 Windows 原生 4K 批次生產 (支援局域網遠端直連與離線打包)
        group_pack = QGroupBox("📦 跨平台 Windows 原生 4K 批次生產 (Windows 4K Rig)")
        pack_layout = QVBoxLayout(group_pack)

        # A. 遠端 Windows 渲染子程序連線 (Remote Render Daemon)
        remote_box = QGroupBox("🖥️ 遠端 Windows 算力節點 (LAN Render Node)")
        remote_box.setStyleSheet("QGroupBox { border-color: #0284c7; }")
        remote_layout = QVBoxLayout(remote_box)

        url_row = QHBoxLayout()
        url_lbl = QLabel("節點位址:")
        url_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        self.edit_remote_url = QLineEdit("http://192.168.1.100:8765")
        self.edit_remote_url.setPlaceholderText("http://<Windows_IP>:8765")
        self.edit_remote_url.setStyleSheet("background: #0f172a; border: 1px solid #334155; border-radius: 4px; padding: 4px 8px; color: #38bdf8;")

        self.btn_ping_remote = QPushButton("🔍 測試連線 (Ping GPU)")
        self.btn_ping_remote.clicked.connect(self._on_ping_remote_node)

        url_row.addWidget(url_lbl)
        url_row.addWidget(self.edit_remote_url, 1)
        url_row.addWidget(self.btn_ping_remote)
        remote_layout.addLayout(url_row)

        self.lbl_remote_status = QLabel("節點狀態: 尚未連線 (請在 Windows 執行 start_windows_daemon.bat)")
        self.lbl_remote_status.setStyleSheet("color: #64748b; font-size: 11px;")
        remote_layout.addWidget(self.lbl_remote_status)

        # 一鍵智能生產並遠端推送到 Windows
        self.btn_push_remote_render = QPushButton("⚡ 一鍵智能生產並推送到 Windows 算繪")
        self.btn_push_remote_render.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #059669);
                color: #ffffff;
                font-weight: bold;
                font-size: 12px;
                padding: 7px 14px;
                border-radius: 6px;
                border: 1px solid #38bdf8;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #38bdf8, stop:1 #10b981);
            }
        """)
        self.btn_push_remote_render.clicked.connect(self._on_push_remote_render)
        remote_layout.addWidget(self.btn_push_remote_render)

        # 遠端即時進度條
        self.remote_progress_bar = QProgressBar()
        self.remote_progress_bar.setFixedHeight(8)
        self.remote_progress_bar.setTextVisible(False)
        self.remote_progress_bar.setStyleSheet("""
            QProgressBar { border: 1px solid #1e293b; border-radius: 4px; background: #0f172a; }
            QProgressBar::chunk { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #10b981); border-radius: 3px; }
        """)
        self.remote_progress_bar.setVisible(False)
        remote_layout.addWidget(self.remote_progress_bar)

        self.lbl_remote_detail = QLabel("")
        self.lbl_remote_detail.setStyleSheet("color: #38bdf8; font-size: 11px;")
        self.lbl_remote_detail.setVisible(False)
        remote_layout.addWidget(self.lbl_remote_detail)

        pack_layout.addWidget(remote_box)

        # B. 離線手動打包 (.ZIP)
        self.btn_pack_windows = QPushButton("📦 離線手動封裝 Windows 原生 4K 批次包 (.ZIP)")
        self.btn_pack_windows.setObjectName("primaryBtn")
        self.btn_pack_windows.setFixedHeight(34)
        self.btn_pack_windows.clicked.connect(self._on_pack_windows)
        pack_layout.addWidget(self.btn_pack_windows)

        self.lbl_pack_result = QLabel("打包狀態: 待命")
        self.lbl_pack_result.setStyleSheet("color: #64748b; font-size: 11px;")
        pack_layout.addWidget(self.lbl_pack_result)

        right_layout.addWidget(group_pack)

        splitter.addWidget(right_widget)
        splitter.setSizes([480, 560])
        main_layout.addWidget(splitter)

    def _load_default_mesh(self):
        """加載預設通用神聖幾何流形作為起始預覽"""
        def_path = BAKED_NPZ_DIR / "UNIVERSAL_SACRED_MONOLITH_mesh.npz"
        if def_path.exists():
            try:
                npz = np.load(def_path)
                self.current_points = npz["points"].astype(np.float32)
                self.current_normals = npz["normals"].astype(np.float32) if "normals" in npz else self.current_points.copy()
                self.current_curv = npz["curvature"].astype(np.float32) if "curvature" in npz else np.zeros(len(self.current_points), dtype=np.float32)
                self.lbl_vp_pts.setText(f"頂點數: {len(self.current_points):,}")
                return
            except Exception:
                pass

        # 備用幾何球體
        n_pts = 32768
        u = np.linspace(0, np.pi, 128)
        v = np.linspace(0, 2 * np.pi, 256)
        uu, vv = np.meshgrid(u, v)
        x = (np.sin(uu) * np.cos(vv)).flatten()
        y = (np.sin(uu) * np.sin(vv)).flatten()
        z = np.cos(uu).flatten()
        self.current_points = np.column_stack([x * 0.8, y * 0.8, z * 0.8]).astype(np.float32)
        self.current_normals = self.current_points.copy()
        self.current_curv = np.zeros(len(self.current_points), dtype=np.float32)
        self.lbl_vp_pts.setText(f"頂點數: {len(self.current_points):,}")

    def _on_auteur_changed(self):
        """當使用者切換作者風格時，即刻重置物理動態並更新視口"""
        self.staging_engine.reset_physics()

    def _on_select_album(self):
        folder = QFileDialog.getExistingDirectory(self, "選擇單曲或專輯資料夾")
        if folder:
            self.orchestrator = AmbientWorldModelOrchestrator(folder)
            self.track_list.clear()
            for f in self.orchestrator.audio_files:
                item = QListWidgetItem(f"🎵 {f.stem}")
                item.setData(Qt.ItemDataRole.UserRole, f.stem)
                self.track_list.addItem(item)

            if self.orchestrator.audio_files:
                self.track_list.setCurrentRow(0)
                self.albumLoaded.emit(folder)
                self._on_run_storyboard()

    def _on_autopilot_album(self):
        """⚡ 一鍵無腦全自動完成一張專輯所有程序直到輸出 Windows 原生 4K 批次渲染包 (.ZIP)"""
        if not self.orchestrator:
            folder = QFileDialog.getExistingDirectory(self, "選擇欲全自動智能生產之專輯資料夾")
            if not folder:
                return
            self.orchestrator = AmbientWorldModelOrchestrator(folder)
            self.track_list.clear()
            for f in self.orchestrator.audio_files:
                item = QListWidgetItem(f"🎵 {f.stem}")
                item.setData(Qt.ItemDataRole.UserRole, f.stem)
                self.track_list.addItem(item)
            if self.orchestrator.audio_files:
                self.track_list.setCurrentRow(0)
                self.albumLoaded.emit(folder)

        if not self.orchestrator or not self.orchestrator.audio_files:
            QMessageBox.warning(self, "警告", "所選目錄內未找到任何有效音軌檔案 (WAV/FLAC/MP3)！")
            return

        progress = QProgressDialog("正在啟動全自動生產管線...", "取消", 0, 100, self)
        progress.setWindowTitle("⚡ 4K MV 全自動智能生產工廠")
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        progress.setValue(5)
        QApplication.processEvents()

        def on_progress(pct, msg):
            progress.setValue(pct)
            progress.setLabelText(msg)
            QApplication.processEvents()

        try:
            zip_path = self.orchestrator.run_full_album_autopilot_pipeline(progress_callback=on_progress)
            progress.setValue(100)

            # 更新 UI 曲目清單與狀態
            for i in range(self.track_list.count()):
                item = self.track_list.item(i)
                title = item.data(Qt.ItemDataRole.UserRole)
                for m in self.orchestrator.track_metadata:
                    if m["title"] == title:
                        item.setText(f"✅ {title}  [{m['world_matrix']}]  [APPROVED]")
                        break

            if self.orchestrator.track_metadata:
                self._update_track_ui(self.orchestrator.track_metadata[0])

            self.lbl_pack_result.setText(f"打包狀態: 🎉 全自動打包完成 ({zip_path.stat().st_size / 1024 / 1024:.2f} MB)")
            self.lbl_pack_result.setStyleSheet("color: #10b981; font-weight: bold;")
            self.windowsPackageReady.emit(str(zip_path))

            # 呼叫系統打開 Finder / 檔案總管並選中 ZIP
            import subprocess
            if sys.platform == "darwin":
                subprocess.Popen(["open", "-R", str(zip_path)])
            elif sys.platform == "win32":
                subprocess.Popen(f'explorer /select,"{zip_path}"')

            QMessageBox.information(
                self,
                "⚡ 全自動生產大功告成",
                f"🎉 整張專輯所有程序已無腦智能全自動完成！\n\n"
                f"📦 Windows 4K 批次包位置:\n{zip_path}\n\n"
                f"✨ 核心升級成果:\n"
                f"1. 零撞臉保證: 專輯內每首歌的世界母體與 3D 模型 100% 互斥且已寫入歷史庫。\n"
                f"2. 算力全釋放: 內建升級版 262K Surfel 幾何超採樣 + 40,000 顆 3D 體積流體渦流星塵。\n"
                f"3. 極簡渲染: 解壓縮後雙擊 render_4k.bat 即可一鍵雙擊由 NVIDIA 顯卡全速壓製！"
            )
        except Exception as e:
            QMessageBox.critical(self, "生產異常", f"全自動生產過程中出現異常: {e}")
        finally:
            progress.close()

    def _on_run_storyboard(self):
        if not self.orchestrator:
            QMessageBox.information(self, "提示", "請先點選右上角『載入單曲 / 專輯目錄』！")
            return

        meta_list = self.orchestrator.run_semantic_and_storyboard_synthesis()
        for i in range(self.track_list.count()):
            item = self.track_list.item(i)
            title = item.data(Qt.ItemDataRole.UserRole)
            for m in meta_list:
                if m["title"] == title:
                    item.setText(f"🎵 {title}  [{m['world_matrix']}]")
                    break

        if meta_list:
            self._update_track_ui(meta_list[0])

    def _on_track_selected(self, item: QListWidgetItem):
        title = item.data(Qt.ItemDataRole.UserRole)
        if not self.orchestrator:
            return
        for m in self.orchestrator.track_metadata:
            if m["title"] == title:
                self._update_track_ui(m)
                break

    def _update_track_ui(self, meta: Dict[str, Any]):
        self.current_track_meta = meta
        matrix_name = meta.get("world_matrix", "UNIVERSAL_SACRED_MONOLITH")
        self.current_matrix_name = matrix_name
        self.occurrence_idx = 0

        self.lbl_matrix.setText(f"世界母體: {matrix_name}")
        self.txt_prompt.setPlainText(meta.get("world_model_prompt", ""))

        # 嘗試載入或自動獲取 3D 幾何
        npz_p = self.ingester.get_unique_baked_asset_for_matrix(matrix_name, occurrence_index=self.occurrence_idx)
        if npz_p and npz_p.exists():
            self._load_mesh_from_path(npz_p)
            self.lbl_asset_info.setText(f"資產狀態: ✅ 已載入 {npz_p.name}")
        else:
            self.lbl_asset_info.setText(f"資產狀態: 點擊『一鍵自動聯網獲取』可即刻下載")

    def _load_mesh_from_path(self, mesh_p: Path):
        try:
            data = np.load(mesh_p)
            self.current_points = data["points"].astype(np.float32)
            self.current_normals = data["normals"].astype(np.float32) if "normals" in data else self.current_points.copy()
            self.current_curv = data["curvature"].astype(np.float32) if "curvature" in data else np.zeros(len(self.current_points), dtype=np.float32)
            self.lbl_mesh_status.setText(f"幾何狀態: ✨ 已載入 3D 泊松流形 ({len(self.current_points):,} 頂點)")
            self.lbl_mesh_status.setStyleSheet("color: #10b981; font-size: 11px;")
            self.lbl_vp_pts.setText(f"頂點數: {len(self.current_points):,}")
        except Exception as e:
            self.lbl_mesh_status.setText(f"載入異常: {e}")

    def _on_auto_ingest_3d(self):
        """一鍵自動聯網檢索、下載並烘焙 Poly Haven CC0 3D 模型"""
        target_matrix = self.current_matrix_name
        self.lbl_asset_info.setText(f"資產狀態: 🌐 正在聯網下載 Poly Haven 3D 模型...")
        self.lbl_asset_info.setStyleSheet("color: #38bdf8;")
        QApplication.processEvents()

        npz_p = self.ingester.get_unique_baked_asset_for_matrix(target_matrix, occurrence_index=self.occurrence_idx)
        if npz_p and npz_p.exists():
            self._load_mesh_from_path(npz_p)
            self.lbl_asset_info.setText(f"資產狀態: ✨ 下載烘焙完成: {npz_p.name}")
            self.lbl_asset_info.setStyleSheet("color: #10b981; font-weight: bold;")
            QMessageBox.information(self, "3D 資產獲取成功", f"世界母體 [{target_matrix}] 已成功聯網獲取真 3D 模型！\n檔案: {npz_p.name}\n頂點數: {len(self.current_points):,}")
        else:
            self.lbl_asset_info.setText(f"資產狀態: ⚠️ 聯網獲取失敗，使用程序化幾何")
            self.lbl_asset_info.setStyleSheet("color: #f59e0b;")

    def _on_rotate_3d_asset(self):
        """輪替下一款不同的 3D 模型 (Variation +1)"""
        self.occurrence_idx += 1
        target_matrix = self.current_matrix_name
        self.lbl_asset_info.setText(f"資產狀態: 🔀 正在輪替第 {self.occurrence_idx + 1} 款 3D 模型...")
        QApplication.processEvents()

        npz_p = self.ingester.get_unique_baked_asset_for_matrix(target_matrix, occurrence_index=self.occurrence_idx)
        if npz_p and npz_p.exists():
            self._load_mesh_from_path(npz_p)
            self.lbl_asset_info.setText(f"資產狀態: ✨ 成功輪替第 {self.occurrence_idx + 1} 款: {npz_p.name}")
            self.lbl_asset_info.setStyleSheet("color: #10b981; font-weight: bold;")
        else:
            self.lbl_asset_info.setText(f"資產狀態: 已是最新模型")

    def _on_copy_prompt(self):
        prompt_txt = self.txt_prompt.toPlainText().strip()
        if prompt_txt:
            clipboard = QApplication.clipboard()
            clipboard.setText(prompt_txt)
            QMessageBox.information(self, "複製成功", "結構化生圖提示詞已複製至剪貼簿！")

    def _on_browse_concept_image(self):
        img_p, _ = QFileDialog.getOpenFileName(self, "選擇 2D 概念圖", "", "Images (*.png *.jpg *.jpeg *.webp)")
        if img_p:
            self.edit_concept_img.setText(img_p)

    def _on_build_world_mesh(self):
        img_p = self.edit_concept_img.text().strip()
        if not img_p or not os.path.exists(img_p):
            QMessageBox.warning(self, "缺少圖片", "請先指定有效的 2D 概念圖檔案路徑！")
            return

        track_title = self.current_track_meta["title"] if self.current_track_meta else "WORLD_MODEL_CUSTOM"
        self.lbl_mesh_status.setText("幾何狀態: 🚀 正在調用 Blender 4.5 煉金術士生成 3D 幾何...")
        QApplication.processEvents()

        if self.orchestrator:
            mesh_p = self.orchestrator.build_world_from_concept_image(track_title, img_p)
        else:
            from tools.blender_geometric_alchemist import ingest_2d_concept_to_world_mesh
            mesh_p = ingest_2d_concept_to_world_mesh(img_p, target_name=f"WORLD_{track_title.replace(' ', '_').upper()}")

        if mesh_p.exists():
            self._load_mesh_from_path(mesh_p)
            QMessageBox.information(self, "幾何升維成功", f"2D 概念圖已由 Blender 4.5 成功升維為 3D 泊松流形！\n路徑: {mesh_p.name}")

    def _on_generate_preview_gate(self):
        """0.5 秒生成六分鏡全景審查矩陣"""
        if not self.orchestrator or not self.current_track_meta:
            QMessageBox.information(self, "提示", "請先載入專輯並選擇曲目！")
            return

        title = self.current_track_meta["title"]
        self.btn_preview_gate.setEnabled(False)
        self.btn_preview_gate.setText("⏳ 正在計算六分鏡...")
        QApplication.processEvents()

        strip_path = self.orchestrator.generate_keyframe_preview_gate(title, occurrence_index=self.occurrence_idx)
        self.btn_preview_gate.setEnabled(True)
        self.btn_preview_gate.setText("⚡ 生成六分鏡全景審查矩陣 (0.5s)")

        if strip_path and strip_path.exists():
            # 呼叫系統預設圖片檢視器打開
            import subprocess
            if sys.platform == "darwin":
                subprocess.Popen(["open", str(strip_path)])
            elif sys.platform == "win32":
                os.startfile(str(strip_path))
            QMessageBox.information(self, "六分鏡全景審查圖就緒", f"🎉 Preview Gate 六分鏡審查圖已輸出完畢！\n路徑: {strip_path}\n已為您打開檢視全景 6 幕光影演進。")

    def _on_generate_proxy(self):
        if not self.orchestrator or not self.current_track_meta:
            QMessageBox.information(self, "提示", "請先載入專輯並選擇曲目！")
            return

        title = self.current_track_meta["title"]
        total_frames = int(12.0 * 30)

        # 1. 設置進度條與狀態反饋
        self.btn_gen_proxy.setEnabled(False)
        self.btn_gen_proxy.setText("⏳ 正在輸出實體 480p 代理...")
        self.proxy_progress_bar.setVisible(True)
        self.proxy_progress_bar.setMaximum(total_frames)
        self.proxy_progress_bar.setValue(0)
        self.lbl_proxy_status.setVisible(True)
        self.lbl_proxy_status.setText(f"🚀 正在壓製 480p 實體 Surfel 代理: 幀 0/{total_frames} (0%)")

        progress_dialog = QProgressDialog(f"正在壓製 480p 實體 Surfel 代理影片: 《{title}》...", "取消", 0, total_frames, self)
        progress_dialog.setWindowTitle("🎬 480p 代理影片極速輸出")
        progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
        progress_dialog.setMinimumDuration(0)
        progress_dialog.setValue(0)
        QApplication.processEvents()

        def on_proxy_frame(cur, total):
            if progress_dialog.wasCanceled():
                return False
            pct = int((cur / total) * 100)
            progress_dialog.setValue(cur)
            progress_dialog.setLabelText(f"正在壓製 480p 實體 Surfel 代理影片: 《{title}》\n進度: 幀 {cur}/{total} ({pct}%)")
            self.proxy_progress_bar.setValue(cur)
            self.lbl_proxy_status.setText(f"🚀 正在壓製 480p 代理: 幀 {cur}/{total} ({pct}%)")
            self.btn_gen_proxy.setText(f"⏳ 480p 輸出中 ({pct}%)")
            QApplication.processEvents()
            return True

        proxy_path = None
        try:
            proxy_path = self.orchestrator.render_480p_fast_proxy(
                title,
                duration_sec=12.0,
                fps=30,
                progress_callback=on_proxy_frame
            )
        except Exception as e:
            QMessageBox.critical(self, "輸出失敗", f"480p 代理影片渲染異常: {e}")
        finally:
            progress_dialog.close()
            self.proxy_progress_bar.setVisible(False)
            self.lbl_proxy_status.setVisible(False)
            self.btn_gen_proxy.setEnabled(True)
            self.btn_gen_proxy.setText("🎬 極速輸出 480p 代理影片 (15s)")

        if proxy_path and proxy_path.exists():
            self.proxyReady.emit(str(proxy_path))
            import subprocess
            if sys.platform == "darwin":
                subprocess.Popen(["open", str(proxy_path)])
            elif sys.platform == "win32":
                os.startfile(str(proxy_path))
            QMessageBox.information(
                self,
                "代理影片就緒",
                f"🎉 480p 實體 Surfel 審查影片已生成！\n\n路徑: {proxy_path}\n已為您自動開啟播放供即時審查 6-DOF 運鏡與光影。"
            )

    def _on_approve_track(self):
        if not self.current_track_meta:
            return
        title = self.current_track_meta["title"]
        self.current_track_meta["status"] = "APPROVED"
        for i in range(self.track_list.count()):
            item = self.track_list.item(i)
            if item.data(Qt.ItemDataRole.UserRole) == title:
                item.setText(f"✅ {title}  [APPROVED]")
                break
        QMessageBox.information(self, "審查通過", f"曲目《{title}》已標記為審查通過！\n所有分鏡、光場與 3D 幾何已就緒供 4K 原生生產。")

    def _on_pack_windows(self):
        if not self.orchestrator:
            QMessageBox.information(self, "提示", "請先載入專輯目錄！")
            return

        self.btn_pack_windows.setEnabled(False)
        self.lbl_pack_result.setText("打包狀態: ⏳ 正在封裝 Windows 4K 批次包 (含實體 Surfel 核心)...")
        QApplication.processEvents()

        try:
            zip_p = self.orchestrator.package_for_windows_4k_rig()
            self.lbl_pack_result.setText(f"打包狀態: 🎉 打包完成 ({zip_p.stat().st_size / 1024 / 1024:.2f} MB)")
            self.lbl_pack_result.setStyleSheet("color: #10b981; font-weight: bold;")
            self.windowsPackageReady.emit(str(zip_p))
            QMessageBox.information(
                self,
                "Windows 4K 封裝完成",
                f"🎉 Windows 4K 批次生產包已封裝完成！\n\n檔案位置:\n{zip_p}\n\n說明:\n已包含升級版實體 Surfel 4K 引擎，解壓縮後雙擊 render_4k.bat 即可享受 NVIDIA 顯卡全速壓製！"
            )
        except Exception as e:
            self.lbl_pack_result.setText(f"打包異常: {e}")
            self.lbl_pack_result.setStyleSheet("color: #ef4444;")
        finally:
            self.btn_pack_windows.setEnabled(True)

    def _on_ping_remote_node(self):
        url = self.edit_remote_url.text().strip()
        if not url:
            QMessageBox.warning(self, "缺少位址", "請先輸入 Windows 節點位址 (例如 http://192.168.1.100:8765)！")
            return
        self.remote_client.set_node_url(url)
        self.lbl_remote_status.setText("節點狀態: 正在探測連線...")
        self.lbl_remote_status.setStyleSheet("color: #38bdf8; font-size: 11px;")
        QApplication.processEvents()

        ok, data, msg = self.remote_client.ping_node()
        if ok:
            gpu = data.get("gpu", "GPU")
            host = data.get("hostname", "Windows")
            st = data.get("state", "IDLE")
            self.lbl_remote_status.setText(f"🟢 已連線: [{host}] | {gpu} | 狀態: {st}")
            self.lbl_remote_status.setStyleSheet("color: #10b981; font-weight: bold; font-size: 11px;")
            QMessageBox.information(self, "連線成功", f"🎉 已成功連線至 Windows 算力節點！\n\n主機名稱: {host}\nGPU 硬體: {gpu}\n節點狀態: {st}\n隨時可接收 4K 批次渲染任務！")
        else:
            self.lbl_remote_status.setText(f"🔴 連線失敗: {msg}")
            self.lbl_remote_status.setStyleSheet("color: #ef4444; font-size: 11px;")
            QMessageBox.warning(self, "連線失敗", f"無法連線至 Windows 渲染節點！\n\n原因: {msg}\n\n請確認:\n1. Windows 端已執行 start_windows_daemon.bat。\n2. Windows 與 Mac 位於同一 Wi-Fi 或區域網路。\n3. Windows 防火牆允許連接埠 8765 通訊。")

    def _on_push_remote_render(self):
        url = self.edit_remote_url.text().strip()
        self.remote_client.set_node_url(url)

        # 1. 檢查連線
        ok, data, msg = self.remote_client.ping_node()
        if not ok:
            QMessageBox.warning(self, "節點未連線", f"請先確保 Windows 渲染伺服器已啟動並連線！\n\n錯誤訊息: {msg}\n請在 Windows 電腦執行 start_windows_daemon.bat")
            return

        # 2. 檢查或選擇專輯
        if not self.orchestrator:
            folder = QFileDialog.getExistingDirectory(self, "選擇欲推送渲染之專輯資料夾")
            if not folder:
                return
            self.orchestrator = AmbientWorldModelOrchestrator(folder)
            self.track_list.clear()
            for f in self.orchestrator.audio_files:
                item = QListWidgetItem(f"🎵 {f.stem}")
                item.setData(Qt.ItemDataRole.UserRole, f.stem)
                self.track_list.addItem(item)
            if self.orchestrator.audio_files:
                self.track_list.setCurrentRow(0)
                self.albumLoaded.emit(folder)

        if not self.orchestrator or not self.orchestrator.audio_files:
            QMessageBox.warning(self, "警告", "專輯目錄內未找到任何有效音軌！")
            return

        # 3. 執行全自動準備管線並封裝 ZIP
        progress = QProgressDialog("正在準備專輯專案並傳輸至 Windows...", "取消", 0, 100, self)
        progress.setWindowTitle("🌐 遠端 Windows 渲染推送中")
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        progress.setValue(10)
        QApplication.processEvents()

        try:
            def on_prep(pct, m):
                progress.setValue(int(pct * 0.8))
                progress.setLabelText(m)
                QApplication.processEvents()

            # 準備專輯與打包
            zip_p = self.orchestrator.run_full_album_autopilot_pipeline(progress_callback=on_prep)

            progress.setValue(85)
            progress.setLabelText("正在將 4K MV 生產包高速上傳至 Windows 節點...")
            QApplication.processEvents()

            # 推送至 Windows
            ok, push_msg = self.remote_client.push_album_job(zip_p)
            if not ok:
                raise RuntimeError(push_msg)

            progress.setValue(100)

            # 啟動遠端輪詢監控
            self.remote_progress_bar.setVisible(True)
            self.remote_progress_bar.setValue(0)
            self.lbl_remote_detail.setVisible(True)
            self.lbl_remote_detail.setText("🚀 任務已成功推送至 Windows！正在啟動 4K 批次渲染...")
            self.poll_timer.start(1000)

            QMessageBox.information(
                self,
                "遠端渲染已啟動",
                f"🎉 專案包已成功傳輸至 Windows 節點！\n\n節點主機: {data.get('hostname')}\nGPU 加速: {data.get('gpu')}\n\n說明:\nWindows 正在全速調用顯卡壓製原生 4K 母帶，本介面將即時同步渲染幀數與進度！"
            )
        except Exception as e:
            QMessageBox.critical(self, "推送異常", f"推送到 Windows 失敗: {e}")
        finally:
            progress.close()

    def _on_poll_remote_status(self):
        status = self.remote_client.poll_progress()
        state = status.get("state", "IDLE")

        if state == "RENDERING":
            overall = int(status.get("overall_percent", 0.0))
            self.remote_progress_bar.setValue(overall)
            cur_trk = status.get("current_track", "")
            idx = status.get("track_index", 1)
            total = status.get("total_tracks", 1)
            f_cur = status.get("current_frame", 0)
            f_tot = status.get("total_frames", 1)
            fps = status.get("current_fps", 0.0)
            self.lbl_remote_detail.setText(
                f"🖥️ Windows 渲染中 [{idx}/{total}] 《{cur_trk}》: 幀 {f_cur}/{f_tot} ({status.get('track_percent', 0):.1f}%) @ {fps} FPS (總進度 {overall}%)"
            )
        elif state == "FINISHED":
            self.poll_timer.stop()
            self.remote_progress_bar.setValue(100)
            self.lbl_remote_detail.setText("🎉 遠端 Windows 渲染大功告成！全專輯 4K 電影母帶全數壓製完成！")
            self.lbl_remote_detail.setStyleSheet("color: #10b981; font-weight: bold; font-size: 11px;")
            QMessageBox.information(self, "Windows 渲染完畢", status.get("message", "全專輯 4K 電影母帶全數渲染完成！"))
        elif state == "ERROR":
            self.poll_timer.stop()
            self.lbl_remote_detail.setText(f"❌ 遠端算繪錯誤: {status.get('message')}")
            self.lbl_remote_detail.setStyleSheet("color: #ef4444; font-size: 11px;")

    def _tick_preview(self):
        """
        30FPS 繪製即時實體 3D Surfel 視口 (Painter's Algorithm + 阿恩海姆力矩排演 + 地表接觸陰影)
        """
        if self.current_points is None or not self.isVisible():
            return

        self.anim_t += 0.033
        t = self.anim_t
        w, h = 540, 304

        # 1. 獲取作者風格與排演參數
        auteur_key = self.combo_auteur.currentData() or "Tarkovsky"
        cam_pos = np.array([0.0, 0.0, 0.0], dtype=np.float32)
        cam_rot = np.eye(3, dtype=np.float32)

        # 2. 調用 3d-cinematic-staging 引擎計算空間排演與地表吸附
        pts_in = self.current_points
        norms_in = self.current_normals if self.current_normals is not None else pts_in
        step = max(1, len(pts_in) // 18000)
        pts_sub = pts_in[::step]
        norms_sub = norms_in[::step]
        curv_sub = self.current_curv[::step] if self.current_curv is not None else np.zeros(len(pts_sub), dtype=np.float32)

        world_pts, world_norms, staging_meta = self.staging_engine.compute_staging_pose(
            raw_pts=pts_sub,
            raw_norms=norms_sub,
            world_matrix=self.current_matrix_name,
            cam_pos=cam_pos,
            cam_rot=cam_rot,
            fov_deg=52.0,
            aspect=float(w) / float(h),
            target_coverage=0.60,
            t=t,
            audio_feats={"sub_bass": 0.45 + 0.25 * math.sin(t * 1.5), "is_beat": (math.sin(t * 3.0) > 0.85)},
            auteur_worldview=auteur_key,
            dialectical_stage="Thesis",
            occurrence_index=self.occurrence_idx
        )

        # 3. 視口畫布與深邃漸變天頂
        canvas = np.zeros((h, w, 3), dtype=np.uint8)
        y_grad = np.linspace(0.12, 0.02, h, dtype=np.float32)[:, None, None]
        bg_color = np.array([18, 22, 34], dtype=np.float32)[None, None, :] * y_grad
        canvas[:, :] = np.clip(bg_color, 0, 255).astype(np.uint8)

        # 4. 地平面與接觸陰影 (Ground Plane & Contact Shadow)
        ground_y = staging_meta.get("ground_y", -1.25)
        focal = h * 0.95
        # 計算地平線在螢幕上的位置
        horizon_py = int(h * 0.58)
        if 0 <= horizon_py < h:
            # 繪製微弱地平線光暈
            canvas[horizon_py:horizon_py+2, :] = [35, 45, 65]

        # 繪製地表接觸陰影橢圓
        c_shadow_x = int(staging_meta.get("x_offset", 0.0) / staging_meta.get("z_opt", 3.8) * focal + w * 0.5)
        c_shadow_y = int(-ground_y / staging_meta.get("z_opt", 3.8) * focal + h * 0.5)
        if 0 <= c_shadow_x < w and 0 <= c_shadow_y < h:
            sh_r = max(6, int(staging_meta.get("contact_shadow_radius", 18.0) * (focal / 450.0)))
            cv2.ellipse(canvas, (c_shadow_x, c_shadow_y), (sh_r, max(3, sh_r // 3)), 0, 0, 360, (6, 8, 12), -1)

        # 5. 透視投影與深度過濾
        rx = world_pts[:, 0]
        ry = world_pts[:, 1]
        rz = world_pts[:, 2]

        valid = rz > 0.4
        if np.count_nonzero(valid) > 16:
            cz = rz[valid]
            cx = rx[valid]
            cy = ry[valid]
            wn = world_norms[valid]
            cv_val = curv_sub[valid]

            sx = (cx / cz * focal + w * 0.5).astype(np.int32)
            sy = (-cy / cz * focal + h * 0.5).astype(np.int32)
            in_view = (sx >= 0) & (sx < w) & (sy >= 0) & (sy < h)

            if np.count_nonzero(in_view) > 16:
                cz_in = cz[in_view]
                sx_in = sx[in_view]
                sy_in = sy[in_view]
                wn_in = wn[in_view]
                cv_in = cv_val[in_view]

                # 6. 電影級三點布光 (Key / Rim / Fill)
                l_key = np.array([0.577, 0.577, -0.577], dtype=np.float32)
                l_rim = np.array([-0.577, 0.25, 0.76], dtype=np.float32)
                c_key = np.array([245, 215, 160], dtype=np.float32) / 255.0
                c_rim = np.array([125, 215, 255], dtype=np.float32) / 255.0
                c_deep = np.array([24, 28, 42], dtype=np.float32) / 255.0

                n_dot_l = np.clip(np.sum(wn_in * l_key[None, :], axis=1), 0.0, 1.0)[:, None]
                fresnel = np.power(np.clip(1.0 - np.abs(wn_in[:, 2]), 0.0, 1.0), 2.2)[:, None]
                cavity_ao = np.clip(1.0 - cv_in[:, None] * 1.5, 0.35, 1.0)

                base_albedo = np.array([0.92, 0.82, 0.65], dtype=np.float32)
                col = (
                    base_albedo[None, :] * (c_key[None, :] * n_dot_l * 1.35 + c_deep[None, :] * 0.45) * cavity_ao
                    + c_rim[None, :] * (fresnel * 1.75)
                )
                col_u8 = np.clip(col * 255.0, 0, 255).astype(np.uint8)

                # 7. 畫家演算法 (Painter's Algorithm 深度排序)
                sort_idx = np.argsort(-cz_in)
                cz_s = cz_in[sort_idx]
                sx_s = sx_in[sort_idx]
                sy_s = sy_in[sort_idx]
                col_s = col_u8[sort_idx]

                # 8. 實體 Surfel 碟盤繪製
                rad_px = np.clip(focal * 0.028 / cz_s, 2.0, 14.0).astype(np.int32)
                for k in range(len(cz_s)):
                    rk = int(rad_px[k])
                    c_bgr = (int(col_s[k, 2]), int(col_s[k, 1]), int(col_s[k, 0]))
                    if rk <= 2:
                        canvas[sy_s[k], sx_s[k]] = c_bgr
                    else:
                        cv2.circle(canvas, (int(sx_s[k]), int(sy_s[k])), rk, c_bgr, -1)

        # 8B. 即時大氣浮游流體星塵層 (Realtime Viewport Stardust & Fluid Particles)
        if hasattr(self, "vp_px") and self.vp_px is not None:
            om_vp = 0.15
            c_om, s_om = math.cos(om_vp * 0.033), math.sin(om_vp * 0.033)
            nx_p = self.vp_px * c_om - self.vp_pz * s_om
            nz_p = self.vp_px * s_om + self.vp_pz * c_om
            ny_p = self.vp_py + math.sin(t * 0.8) * 0.002
            self.vp_px, self.vp_py, self.vp_pz = nx_p, ny_p, nz_p

            z_opt = staging_meta.get("z_opt", 3.8) if 'staging_meta' in locals() else 3.8
            v_rx = self.vp_px - cam_pos[0]
            v_ry = self.vp_py - cam_pos[1]
            v_rz = self.vp_pz + z_opt

            v_val = v_rz > 0.4
            if np.count_nonzero(v_val) > 10:
                v_cz = v_rz[v_val]
                v_sx = (v_rx[v_val] / v_cz * focal + w * 0.5).astype(np.int32)
                v_sy = (-v_ry[v_val] / v_cz * focal + h * 0.5).astype(np.int32)
                v_in = (v_sx >= 0) & (v_sx < w) & (v_sy >= 0) & (v_sy < h)
                if np.count_nonzero(v_in) > 0:
                    vsx_in = v_sx[v_in]
                    vsy_in = v_sy[v_in]
                    vcz_in = v_cz[v_in]
                    vsz_in = self.vp_size[v_val][v_in]
                    for kp in range(len(vsx_in)):
                        rad_p = max(1, int(vsz_in[kp] * (focal * 0.0025 / vcz_in[kp])))
                        col_p = (220, 205, 140) if kp % 2 == 0 else (240, 180, 110)
                        if rad_p <= 1:
                            canvas[vsy_in[kp], vsx_in[kp]] = col_p
                        else:
                            cv2.circle(canvas, (int(vsx_in[kp]), int(vsy_in[kp])), rad_p, col_p, -1)

        # 9. 視口資訊更新
        cam_info = f"相機: {auteur_key}"
        self.lbl_vp_cam.setText(cam_info)

        # 轉換為 QPixmap 渲染
        qimg = QImage(canvas.data, w, h, w * 3, QImage.Format.Format_BGR888)
        self.viewport_label.setPixmap(QPixmap.fromImage(qimg))
