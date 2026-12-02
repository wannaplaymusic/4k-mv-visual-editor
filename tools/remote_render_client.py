#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
4K MV Visual Integration Editor - Remote Render Client (Mac/OSX -> Windows)
=============================================================================
職責：
1. 檢測並探測 Windows 遠端渲染節點健康狀態與 GPU 資訊。
2. 透過局域網高速將全專輯打包之 ZIP 推送至 Windows 端渲染伺服器。
3. 輪詢並實時回傳 Windows 端的渲染進度 (當前曲目、幀數、FPS、總百分比)。
4. 支援取消遠端任務。
=============================================================================
"""

import os
import sys
import json
import time
import urllib.request
import urllib.error
from pathlib import Path
from typing import Dict, Any, Optional, Tuple


class RemoteRenderClient:
    """與 Windows 遠端渲染守護伺服器通訊之客戶端"""

    def __init__(self, node_url: str = "http://127.0.0.1:8765"):
        self.node_url = node_url.rstrip("/")

    def set_node_url(self, url: str):
        self.node_url = url.rstrip("/")

    def ping_node(self, timeout: float = 3.0) -> Tuple[bool, Dict[str, Any], str]:
        """
        探測 Windows 節點健康狀態
        返回: (is_online, status_dict, message)
        """
        endpoint = f"{self.node_url}/status"
        try:
            req = urllib.request.Request(endpoint, headers={"User-Agent": "Mac-4K-Studio-Client"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    gpu = data.get("gpu", "Unknown GPU")
                    host = data.get("hostname", "Windows-PC")
                    state = data.get("state", "IDLE")
                    msg = f"✅ 已成功連線至 [{host}] | GPU: {gpu} | 狀態: {state}"
                    return True, data, msg
                else:
                    return False, {}, f"伺服器回應異常: HTTP {resp.status}"
        except Exception as e:
            return False, {}, f"無法連線至 {self.node_url} ({e})"

    def push_album_job(
        self,
        zip_path: Path,
        progress_callback=None,
        timeout: float = 60.0
    ) -> Tuple[bool, str]:
        """
        將本機封裝完成的 ZIP 專案包直接上傳至 Windows 節點
        """
        if not zip_path.exists():
            return False, f"專案包檔案不存在: {zip_path}"

        endpoint = f"{self.node_url}/submit_album"
        file_size = zip_path.stat().st_size
        
        try:
            # 讀取並直接以二進制流推送
            with open(zip_path, "rb") as f:
                data_bytes = f.read()

            req = urllib.request.Request(
                endpoint,
                data=data_bytes,
                headers={
                    "Content-Type": "application/zip",
                    "Content-Length": str(len(data_bytes)),
                    "User-Agent": "Mac-4K-Studio-Client"
                },
                method="POST"
            )

            if progress_callback:
                progress_callback(10, f"正在傳輸專案包至 Windows ({file_size / 1024 / 1024:.1f} MB)...")

            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    res_json = json.loads(resp.read().decode("utf-8"))
                    return True, res_json.get("message", "任務已成功推送！")
                else:
                    return False, f"上傳失敗: HTTP {resp.status}"
        except Exception as e:
            return False, f"傳輸失敗: {e}"

    def poll_progress(self, timeout: float = 2.0) -> Dict[str, Any]:
        """輪詢目前 Windows 端算繪進度"""
        endpoint = f"{self.node_url}/progress"
        try:
            req = urllib.request.Request(endpoint, headers={"User-Agent": "Mac-4K-Studio-Client"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    return json.loads(resp.read().decode("utf-8"))
        except Exception:
            pass
        return {"state": "DISCONNECTED", "message": "失去節點訊號"}

    def cancel_task(self, timeout: float = 3.0) -> bool:
        """遠端中斷當前任務"""
        endpoint = f"{self.node_url}/cancel"
        try:
            req = urllib.request.Request(endpoint, data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status == 200
        except Exception:
            return False
