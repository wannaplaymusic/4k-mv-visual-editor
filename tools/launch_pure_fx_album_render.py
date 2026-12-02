#!/usr/bin/env python3
"""
🌊 Pure-FX 4K Album Batch Render Runner
----------------------------------------
自動為指定專輯資料夾啟動 100% 零視覺模組原生 4K 純特效自激渲染管線：
- 43 座世界母體零碰撞基因組
- 5 大電影級美學躍遷（實體剪影遮蔽、Chiaroscuro 負空間、微雙折射光芒、時間晶體低能速凍、保彩 ACES）
- 原生 4K (3840x2160) @ 30fps VideoToolbox 硬體編碼
"""
import sys
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

# 強制無頭離線渲染
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"

from PyQt6.QtWidgets import QApplication
from main import StandaloneInjectorApp

def main():
    album_dirs = [p for p in sys.argv[1:] if os.path.isdir(p)]
    if not album_dirs:
        album_dirs = ["/Users/unclerm/Desktop/音樂發行/AI音樂/Ambient-2026-2/Boreal Horizon"]

    app = QApplication(sys.argv)
    win = StandaloneInjectorApp()

    # 強制 4K (3840x2160) 原生解析度
    win.res_select.setCurrentIndex(0)
    print(f"✅ 解析度設定: {win.res_select.currentText()}")
    print(f"✅ 幀率設定: {win.fps_select.currentText()} FPS")

    for idx, album_dir in enumerate(album_dirs, 1):
        print(f"======================================================")
        print(f"🌊 啟動 Pure-FX 4K 批次渲染執行器 ({idx}/{len(album_dirs)})")
        print(f"📂 專輯目標目錄: {album_dir}")
        print(f"======================================================")
        ok = win.start_pure_fx_batch_rendering(audio_dir=album_dir, out_dir=album_dir)
        print(f"批次渲染完成狀態 [{os.path.basename(album_dir)}]: {ok}")

if __name__ == "__main__":
    main()
