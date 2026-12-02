#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
4K MV Visual Integration Editor - Windows Remote Render Daemon
=============================================================================
職責：
1. 作為常駐 Windows 背景服務/守護進程，監聽指定連接埠 (預設 8765)。
2. 接收來自 OSX (Mac) 端直接上傳的 4K MV 專輯專案包 (ZIP/資產)。
3. 在背景調用 NVIDIA GPU 執行原生 4K 批次渲染 (render_worker.py)。
4. 實時回傳渲染進度（曲目、幀數、FPS、剩餘時間、GPU 狀態）給 Mac 端。
5. 支援遠端任務中斷與成品影片下載。
=============================================================================
"""

import os
import sys
import hmac
import json
import time
import socket
import shutil
import zipfile
import threading
import subprocess
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Dict, Any, Optional

DEFAULT_PORT = 8765
WORK_DIR = Path(__file__).resolve().parent
TASKS_DIR = WORK_DIR / "remote_tasks"
OUTPUT_DIR = WORK_DIR / "output_4k"

TASKS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def _safe_resolve_within(base_dir: Path, rel_path: str) -> Path:
    """防止路徑穿越（Path Traversal）：確保解析後的路徑嚴格位於 base_dir 內部"""
    base_resolved = base_dir.resolve()
    candidate = (base_resolved / rel_path).resolve()
    try:
        candidate.relative_to(base_resolved)
    except ValueError:
        raise ValueError(f"不安全的路徑穿越嘗試: {rel_path}")
    return candidate


def _safe_extract_zip(zip_path: Path, dest_dir: Path) -> None:
    """安全解壓 ZIP：逐一校驗每個成員路徑，徹底封堵 Zip Slip 攻擊"""
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(zip_path, 'r') as zf:
        for member in zf.infolist():
            member_name = member.filename
            if os.path.isabs(member_name) or member_name.startswith(("/", "\\")):
                raise ValueError(f"ZIP 含有非法絕對路徑成員: {member_name}")
            target_path = (dest_resolved / member_name).resolve()
            try:
                target_path.relative_to(dest_resolved)
            except ValueError:
                raise ValueError(f"偵測到 Zip Slip 路徑穿越攻擊: {member_name}")
            if member.is_dir():
                target_path.mkdir(parents=True, exist_ok=True)
            else:
                target_path.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member, 'r') as src, open(target_path, 'wb') as dst:
                    shutil.copyfileobj(src, dst)


class RenderTaskManager:
    """管理本機 Windows 渲染任務生命週期與進度記錄"""

    def __init__(self):
        self.lock = threading.Lock()
        self.state = "IDLE"  # IDLE, PREPARING, RENDERING, FINISHED, ERROR, CANCELLED
        self.current_album = ""
        self.current_track = ""
        self.track_index = 0
        self.total_tracks = 0
        self.current_frame = 0
        self.total_frames = 0
        self.current_fps = 0.0
        self.percent = 0.0
        self.overall_percent = 0.0
        self.message = "等待任務指派..."
        self.current_process: Optional[subprocess.Popen] = None
        self.cancel_requested = False

    def get_status(self) -> Dict[str, Any]:
        with self.lock:
            gpu_info = self._detect_gpu()
            return {
                "state": self.state,
                "hostname": socket.gethostname(),
                "platform": sys.platform,
                "gpu": gpu_info,
                "current_album": self.current_album,
                "current_track": self.current_track,
                "track_index": self.track_index,
                "total_tracks": self.total_tracks,
                "current_frame": self.current_frame,
                "total_frames": self.total_frames,
                "current_fps": round(self.current_fps, 1),
                "track_percent": round(self.percent, 1),
                "overall_percent": round(self.overall_percent, 1),
                "message": self.message,
            }

    def _detect_gpu(self) -> str:
        try:
            res = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                capture_output=True, text=True, timeout=2
            )
            if res.returncode == 0 and res.stdout.strip():
                return res.stdout.strip().replace("\n", " | ")
        except Exception:
            pass
        return "Generic GPU / CPU Acceleration"

    def cancel(self):
        with self.lock:
            self.cancel_requested = True
            if self.current_process and self.current_process.poll() is None:
                try:
                    self.current_process.terminate()
                except Exception:
                    pass
            self.state = "CANCELLED"
            self.message = "使用者已遠端取消任務"

    def run_album_job(self, zip_path: Path):
        """背景線程：解包並逐曲目調用 render_worker.py 進行 4K 壓製"""
        with self.lock:
            self.state = "PREPARING"
            self.cancel_requested = False
            self.message = f"正在解壓縮專案包: {zip_path.name}..."

        album_job_dir = TASKS_DIR / zip_path.stem
        if album_job_dir.exists():
            shutil.rmtree(album_job_dir)
        album_job_dir.mkdir(parents=True, exist_ok=True)

        try:
            _safe_extract_zip(zip_path, album_job_dir)

            # 讀取 manifest
            manifest_p = album_job_dir / "project_manifest.json"
            if not manifest_p.exists():
                raise RuntimeError("專案包中缺少 project_manifest.json")

            manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
            tracks = manifest.get("tracks", [])
            album_name = Path(str(manifest.get("album_name", zip_path.stem))).name or zip_path.stem

            with self.lock:
                self.current_album = album_name
                self.total_tracks = len(tracks)
                self.state = "RENDERING"

            # 安全強制：禁止執行上傳 ZIP 包內的不可信 render_worker.py（封堵 RCE），僅使用本機受信任腳本
            worker_script = WORK_DIR / "render_worker.py"
            if not worker_script.exists():
                raise RuntimeError(f"本機缺少受信任的渲染引擎腳本: {worker_script}")

            output_album_dir = _safe_resolve_within(OUTPUT_DIR, album_name)
            output_album_dir.mkdir(parents=True, exist_ok=True)

            for idx, trk in enumerate(tracks, 1):
                if self.cancel_requested:
                    break

                title = Path(str(trk.get("title", f"Track_{idx:02d}"))).name or f"Track_{idx:02d}"
                audio_rel = trk.get("audio_rel_path")
                audio_p = _safe_resolve_within(album_job_dir, audio_rel) if audio_rel else None
                npz_rel = trk.get("npz_rel_path")
                npz_p = _safe_resolve_within(album_job_dir, npz_rel) if npz_rel else None
                matrix = trk.get("world_matrix", "UNIVERSAL_SACRED_MONOLITH")
                out_mp4 = _safe_resolve_within(output_album_dir, f"{title}_4K_Master.mp4")

                with self.lock:
                    self.current_track = title
                    self.track_index = idx
                    self.current_frame = 0
                    self.total_frames = 1
                    self.percent = 0.0
                    self.overall_percent = ((idx - 1) / len(tracks)) * 100.0
                    self.message = f"[{idx}/{len(tracks)}] 正在渲染 4K 電影母帶: 《{title}》..."

                cmd = [
                    sys.executable, str(worker_script),
                    "--audio", str(audio_p),
                    "--npz", str(npz_p),
                    "--title", title,
                    "--matrix", matrix,
                    "--width", "3840",
                    "--height", "2160",
                    "--fps", "30",
                    "--bitrate", "60M",
                    "--output", str(out_mp4)
                ]

                proc = subprocess.Popen(
                    cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, bufsize=1, cwd=str(album_job_dir)
                )
                self.current_process = proc

                # 實時讀取 worker 標準輸出監控進度
                t0 = time.time()
                frames_done = 0
                for line in proc.stdout:
                    if self.cancel_requested:
                        proc.terminate()
                        break
                    line_s = line.strip()
                    if "[WORKER] 🚀 進度:" in line_s or "[WORKER] 進度:" in line_s:
                        # 解析 "進度: 幀 150/5400 (2.8%)"
                        try:
                            parts = line_s.split("幀")[1].split()[0].split("/")
                            cur_f, tot_f = int(parts[0]), int(parts[1])
                            elapsed = max(1e-3, time.time() - t0)
                            fps_calc = cur_f / elapsed
                            with self.lock:
                                self.current_frame = cur_f
                                self.total_frames = tot_f
                                self.current_fps = fps_calc
                                self.percent = (cur_f / tot_f) * 100.0
                                self.overall_percent = (((idx - 1) + (cur_f / tot_f)) / len(tracks)) * 100.0
                                self.message = f"[{idx}/{len(tracks)}] 正在壓製 4K 《{title}》: 幀 {cur_f}/{tot_f} ({self.percent:.1f}%) @ {fps_calc:.1f} FPS"
                        except Exception:
                            pass

                proc.wait()
                if self.cancel_requested:
                    break

            with self.lock:
                if self.cancel_requested:
                    self.state = "CANCELLED"
                    self.message = "任務已被使用者中斷"
                else:
                    self.state = "FINISHED"
                    self.overall_percent = 100.0
                    self.message = f"🎉 全專輯 {len(tracks)} 首 4K 電影母帶全數渲染完成！輸出資料夾: {output_album_dir}"

        except Exception as e:
            with self.lock:
                self.state = "ERROR"
                self.message = f"渲染異常中斷: {e}"


manager = RenderTaskManager()


class DaemonRequestHandler(BaseHTTPRequestHandler):
    """處理遠端 REST API 請求"""

    def _send_json(self, data: Dict[str, Any], status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/status" or self.path == "/":
            self._send_json(manager.get_status())
        elif self.path == "/progress":
            self._send_json(manager.get_status())
        elif self.path.startswith("/outputs"):
            # 列出完成的 4K 檔案清單
            files = [str(f.name) for f in OUTPUT_DIR.glob("**/*.mp4")]
            self._send_json({"outputs": files})
        else:
            self.send_error(404, "Not Found")

    def _verify_auth(self) -> bool:
        """當設定環境變數 SAVAP_DAEMON_SECRET 時，強制驗證 X-SAVAP-Token（防時序攻擊）"""
        expected = os.environ.get("SAVAP_DAEMON_SECRET", "").strip()
        if not expected:
            return True
        provided = (self.headers.get("X-SAVAP-Token") or "").strip()
        if not provided or not hmac.compare_digest(provided, expected):
            self._send_json({"error": "Unauthorized: invalid X-SAVAP-Token"}, status=401)
            return False
        return True

    def do_POST(self):
        if not self._verify_auth():
            return
        if self.path == "/cancel":
            manager.cancel()
            self._send_json({"status": "cancelled"})
        elif self.path == "/submit_album":
            content_type = self.headers.get("Content-Type", "")
            content_length = int(self.headers.get("Content-Length", 0))
            if content_length <= 0:
                self.send_error(400, "Bad Request: Empty Payload")
                return

            # 接收上傳的 ZIP 檔案
            target_zip = TASKS_DIR / f"upload_{int(time.time())}.zip"
            remaining = content_length
            with open(target_zip, "wb") as f:
                while remaining > 0:
                    chunk = self.rfile.read(min(remaining, 65536))
                    if not chunk:
                        break
                    f.write(chunk)
                    remaining -= len(chunk)

            # 啟動背景算繪任務
            th = threading.Thread(target=manager.run_album_job, args=(target_zip,), daemon=True)
            th.start()
            self._send_json({
                "status": "accepted",
                "message": "專案已成功接收，Windows 4K 批次算繪已啟動！",
                "zip_size": target_zip.stat().st_size
            })
        else:
            self.send_error(404, "Not Found")

    def log_message(self, format, *args):
        # 簡化日誌輸出
        pass


def get_local_ip() -> str:
    """獲取本機內網局域網 IP"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def main():
    port = DEFAULT_PORT
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            pass

    server_address = ("0.0.0.0", port)
    httpd = HTTPServer(server_address, DaemonRequestHandler)
    local_ip = get_local_ip()

    print("============================================================================")
    print("  🌌 4K MV STUDIO - WINDOWS REMOTE RENDER DAEMON (遠端算力節點)")
    print("============================================================================")
    print(f"  [主機名稱] : {socket.gethostname()}")
    print(f"  [監聽端口] : {port}")
    print(f"  [局域網 IP]: {local_ip}")
    print(f"  [連線位址] : http://{local_ip}:{port}")
    print(f"  [檢測 GPU] : {manager._detect_gpu()}")
    print("============================================================================")
    print("  ✅ 守護服務已就緒！請在 Mac (OSX) 端的『遠端 Windows 節點』填入上方連線位址。")
    print("  隨時待命接收 Mac 端推送之 4K 專輯渲染任務...")
    print("============================================================================\n")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[DAEMON] 服務已手動中止。")
        httpd.server_close()


if __name__ == "__main__":
    main()
