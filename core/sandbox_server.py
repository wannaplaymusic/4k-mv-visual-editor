"""
SAVAP Isolated Local Sandbox HTTP Server
========================================
取代危險的 `file://` + `--disable-web-security` 全域停用同源政策方案。
僅綁定本機回環 `127.0.0.1` 隨機埠號，並以嚴格白名單限定可存取之靜態目錄
（`custom_visuals/`, `js_cache/`, `shaders/`, `font/`, `visual_studio_web/`），
徹底阻斷第三方視覺腳本讀取 `ai_engine_config.json`、`youtube_credentials/`
或其他工作區敏感檔案。
"""

import atexit
import functools
import http.server
import logging
import os
import posixpath
import threading
import urllib.parse
from pathlib import Path
from typing import Optional

logger = logging.getLogger("SAVAP.SandboxServer")

ALLOWED_EXACT_OR_PREFIXES = (
    "custom_visuals/libs/",
    "custom_visuals/assets/",
    "js_cache/",
    "shaders/",
    "font/",
    "visual_studio_web/",
    "ambient_color_guard.js",
)

FORBIDDEN_FRAGMENTS = (
    "..",
    ".git",
    ".env",
    "youtube_credentials",
    "client_secrets",
    "ai_engine_config",
    "social_browser_profile",
    ".batch_manifest",
    "module_usage_history",
)


class _IsolatedSandboxHandler(http.server.SimpleHTTPRequestHandler):
    """僅允許白名單靜態資產目錄（禁止目錄列表與原始 JSON 讀取）的 HTTP 處理器"""

    def list_directory(self, path):
        self.send_error(403, "Forbidden: directory listing disabled")
        return None

    def translate_path(self, path: str) -> str:
        parsed = urllib.parse.urlsplit(path).path
        clean = posixpath.normpath(urllib.parse.unquote(parsed)).lstrip("/")
        return os.path.join(self.directory, clean)

    def _is_path_allowed(self, raw_path: str) -> bool:
        parsed = urllib.parse.urlsplit(raw_path).path
        decoded = urllib.parse.unquote(parsed)
        lowered = decoded.lower()
        for bad in FORBIDDEN_FRAGMENTS:
            if bad in lowered:
                return False
        norm = posixpath.normpath(decoded).lstrip("/")
        if norm in ("", ".", "index.html", "sandbox.html", "dummy.html"):
            return True
        if norm == "ambient_color_guard.js":
            return True
        return any(norm.startswith(prefix) for prefix in ALLOWED_EXACT_OR_PREFIXES if prefix.endswith("/"))

    def do_GET(self):
        if not self._is_path_allowed(self.path):
            self.send_error(403, "Forbidden: path outside sandbox asset allowlist")
            return
        parsed = urllib.parse.urlsplit(self.path).path.lstrip("/")
        if parsed in ("", "index.html", "sandbox.html", "dummy.html"):
            body = b"<!doctype html><html><head><meta charset='utf-8'></head><body></body></html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def do_HEAD(self):
        if not self._is_path_allowed(self.path):
            self.send_error(403, "Forbidden: path outside sandbox asset allowlist")
            return
        parsed = urllib.parse.urlsplit(self.path).path.lstrip("/")
        if parsed in ("", "index.html", "sandbox.html", "dummy.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        super().do_HEAD()

    def end_headers(self):
        # 允許同源 localhost 資產載入，但不再開放任意外部寫入
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def log_message(self, format, *args):
        # 靜音一般靜態資產請求，僅於異常時記錄
        pass


class _ThreadedHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


_SERVER_LOCK = threading.Lock()
_SERVER_INSTANCE: Optional[_ThreadedHTTPServer] = None
_SERVER_PORT: Optional[int] = None


def ensure_sandbox_server(workspace_dir: Optional[str] = None) -> str:
    """啟動（或重用）本機隔離資產 HTTP 伺服器並回傳 base URL。"""
    global _SERVER_INSTANCE, _SERVER_PORT
    with _SERVER_LOCK:
        if _SERVER_INSTANCE is not None and _SERVER_PORT is not None:
            return f"http://127.0.0.1:{_SERVER_PORT}/sandbox.html"

        root = str(Path(workspace_dir or Path(__file__).resolve().parent.parent).resolve())
        handler_cls = functools.partial(_IsolatedSandboxHandler, directory=root)
        server = _ThreadedHTTPServer(("127.0.0.1", 0), handler_cls)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, name="SAVAP-SandboxHTTP", daemon=True)
        thread.start()

        _SERVER_INSTANCE = server
        _SERVER_PORT = port

        def _shutdown():
            try:
                server.shutdown()
                server.server_close()
            except Exception:
                pass

        atexit.register(_shutdown)
        logger.info("Isolated sandbox HTTP server listening on http://127.0.0.1:%d/", port)
        return f"http://127.0.0.1:{port}/sandbox.html"
