#!/usr/bin/env python3
"""
Standalone ToS-Compliant YouTube Distribution & Maintenance Tool
已從 4K MV Visual Integration Editor 主程式解耦獨立。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
for p in (str(HERE), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from PyQt6.QtWidgets import QApplication, QMainWindow, QTabWidget
from youtube_uploader_tab import YouTubeUploaderTab
from youtube_video_optimizer_tab import YouTubeVideoOptimizerTab
from shorts_exporter_tab import ShortsExporterTab


def main():
    app = QApplication(sys.argv)
    win = QMainWindow()
    win.setWindowTitle("YouTube Distribution & Channel Maintenance (Standalone)")
    win.resize(1280, 860)
    tabs = QTabWidget(win)
    tabs.addTab(YouTubeUploaderTab(win), "📤 YouTube 發布與排程")
    tabs.addTab(YouTubeVideoOptimizerTab(win), "🎯 影片縮圖與隱私批次維護")
    tabs.addTab(ShortsExporterTab(win), "📱 Shorts 批次匯出")
    win.setCentralWidget(tabs)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
