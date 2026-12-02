@echo off
chcp 65001 >nul
title [4K MV Studio] Windows Remote Render Daemon Node
color 0a

echo ============================================================================
echo   🌌 4K MV VISUAL INTEGRATION EDITOR - WINDOWS REMOTE RENDER NODE
echo ============================================================================
echo.

where python >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] 找不到 Python！請確保已在 Windows 安裝 Python 3.10+ 並加入 PATH。
    pause
    exit /b 1
)

where ffmpeg >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [WARNING] 系統 PATH 中未檢測到 ffmpeg，若渲染異常請將 ffmpeg 加入 PATH。
)

echo [OK] 正在啟動 Windows 遠端渲染伺服器...
echo.

python "%~dp0windows_render_daemon.py"

pause
