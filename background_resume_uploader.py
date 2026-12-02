#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Background YouTube Batch Resume Uploader
========================================
Resumes batch upload of 4K / Shorts videos to YouTube in the background.
- Scans target directory
- Skips already completed videos from upload_history.json and social_upload_matrix.json
- Automatically anchors scheduled premiere dates (+12h sequence)
- Supports Google Cloud credential project auto-rotation
- Live logs to logs/background_uploader.log and console
"""

import os
import sys
import time
import json
import signal
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional

# Ensure project root is in sys.path
WORKSPACE_DIR = Path(__file__).resolve().parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))

from youtube_uploader_engine import (
    YouTubeUploaderEngine,
    CredentialPoolManager,
    MetadataParser,
    GOOGLE_API_AVAILABLE
)
from social_uploader_engine import SocialMatrixManager
from youtube_logger import quota_tracker

# Setup dedicated background logger
LOG_DIR = WORKSPACE_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
BG_LOG_FILE = LOG_DIR / "background_uploader.log"

logger = logging.getLogger("BackgroundUploader")
logger.setLevel(logging.INFO)

if not logger.handlers:
    fh = logging.FileHandler(str(BG_LOG_FILE), encoding="utf-8")
    fh.setLevel(logging.INFO)
    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    fh.setFormatter(formatter)
    logger.addHandler(fh)

    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(formatter)
    logger.addHandler(ch)


class BackgroundResumeUploader:
    def __init__(self, target_dir: str = "/Volumes/3TB-2/p5js MV/SRC 2_Short"):
        self.target_dir = Path(target_dir)
        if not self.target_dir.exists():
            raise FileNotFoundError(f"目標目錄不存在: {self.target_dir}")

        self.credentials_dir = WORKSPACE_DIR / "youtube_credentials"
        self.engine = YouTubeUploaderEngine(credentials_dir=self.credentials_dir)
        self.matrix_mgr = SocialMatrixManager(str(self.target_dir))
        self.is_running = True

        # Signal handlers for graceful exit
        signal.signal(signal.SIGINT, self._handle_exit)
        signal.signal(signal.SIGTERM, self._handle_exit)

    def _handle_exit(self, signum, frame):
        logger.warning(f"🛑 收到終止訊號 ({signum})，正在安全停止背景上傳任務...")
        self.is_running = False
        if hasattr(self.engine, "request_cancel"):
            self.engine.request_cancel()

    def load_upload_history(self) -> Dict[str, Any]:
        hist_file = self.target_dir / "upload_history.json"
        if hist_file.exists():
            try:
                with open(hist_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"讀取 upload_history.json 失敗: {e}")
        return {}

    def get_first_publish_anchor(self, hist: Dict[str, Any], all_items: List[Dict[str, Any]]) -> datetime:
        """Anchors the start time based on row 0 from existing history."""
        if all_items and hist:
            first_fn = all_items[0]["filename"]
            if first_fn in hist and hist[first_fn].get("publish_at"):
                utc_str = hist[first_fn]["publish_at"]
                try:
                    dt_utc = datetime.fromisoformat(utc_str.replace("Z", "+00:00")).replace(tzinfo=None)
                    dt_local = dt_utc + timedelta(hours=8)
                    return dt_local
                except Exception as e:
                    logger.warning(f"解析第一部影片時間失敗: {e}")
        # Default fallback anchor: 2026-10-27 07:00 (Taipei time)
        return datetime(2026, 10, 27, 7, 0, 0)

    def run(self):
        logger.info("==================================================================")
        logger.info("🚀 [YouTube 背景續傳程式啟動]")
        logger.info(f"📁 目標目錄: {self.target_dir}")
        logger.info(f"🔑 憑證目錄: {self.credentials_dir}")
        logger.info("==================================================================")

        # 1. 掃描全部影片
        all_items = YouTubeUploaderEngine.scan_directory(str(self.target_dir))
        total_found = len(all_items)
        hist = self.load_upload_history()
        logger.info(f"📊 目錄內共計 {total_found} 部影片，歷史紀錄中已完成 {len(hist)} 部。")

        # 2. 計算排程錨定時間
        start_anchor = self.get_first_publish_anchor(hist, all_items)
        stagger_secs = 43200  # 12 小時
        logger.info(f"⏰ 排程起始錨點 (Row 0): {start_anchor.strftime('%Y-%m-%d %H:%M')} (間隔 {stagger_secs/3600:.1f} 小時)")

        # 3. 挑選待上傳項目
        queue: List[Dict[str, Any]] = []
        for r, item in enumerate(all_items):
            fn = item["filename"]
            mat_status = self.matrix_mgr.get_status(fn)
            yt_done = (fn in hist) or (mat_status.get("youtube", {}).get("status") == "done")
            if not yt_done:
                item_copy = dict(item)
                item_copy["row_idx"] = r
                target_dt = start_anchor + timedelta(seconds=stagger_secs * r)
                item_copy["scheduled_publish_at"] = target_dt
                queue.append(item_copy)

        remaining_count = len(queue)
        if remaining_count == 0:
            logger.info("🎉 佇列中所有影片皆已發布完成，無需續傳！")
            return

        first_pending = queue[0]
        first_pub_str = first_pending["scheduled_publish_at"].strftime("%Y-%m-%d %H:%M")
        logger.info(f"🎯 待續傳影片數量: {remaining_count} 部 (從第 {first_pending['row_idx'] + 1} 部「{first_pending['filename']}」開始)")
        logger.info(f"⏰ 首部續傳排程時間: {first_pub_str} (台北時間)")

        # 4. 初始化連線
        try:
            self.engine.connect(allow_browser=False)
            ch_info = self.engine.get_channel_info()
            logger.info(f"✅ YouTube API 連線成功！當前頻道: 【{ch_info.get('title')}】 (ID: {ch_info.get('id')})")
        except Exception as e:
            logger.error(f"❌ YouTube API 連線失敗: {e}")
            return

        # 5. 開始續傳迴圈
        completed_in_session = 0
        for i, item in enumerate(queue):
            if not self.is_running:
                logger.info("🛑 收到取消請求，正在停止任務...")
                break

            fn = item["filename"]
            row_idx = item["row_idx"]
            video_path = item["path"]
            title = item.get("title", fn)
            desc = item.get("description", "")
            tags = item.get("tags", [])
            publish_dt = item["scheduled_publish_at"]
            pub_str = publish_dt.strftime("%Y-%m-%d %H:%M")

            logger.info("------------------------------------------------------------------")
            logger.info(f"[{i+1}/{remaining_count}] ▶ 開始上傳 (Row {row_idx+1}): {fn}")
            logger.info(f"     標題: {title}")
            logger.info(f"     預計發布時間: {pub_str} (台北時間)")

            # 進度回調
            def progress_cb(bytes_done, total_bytes, speed_mb, eta_s):
                pct = (bytes_done / total_bytes * 100) if total_bytes > 0 else 0
                sys.stdout.write(f"\r     ⏳ 傳輸進度: {pct:.1f}% | 速度: {speed_mb:.2f} MB/s | 剩餘時間: {int(eta_s)}s   ")
                sys.stdout.flush()

            def status_cb(msg):
                logger.info(f"     ℹ️ {msg}")

            upload_success = False
            max_attempts = 2
            for attempt in range(max_attempts):
                if not self.is_running:
                    break
                try:
                    res = self.engine.upload_video(
                        video_path=video_path,
                        title=title,
                        description=desc,
                        tags=tags,
                        privacy_status="private",
                        publish_at=publish_dt,
                        auto_thumbnail=True,
                        auto_comment=True,
                        progress_cb=progress_cb,
                        status_cb=status_cb
                    )
                    sys.stdout.write("\n")
                    logger.info(f"     ✅ 上傳成功！影片網址: {res.get('url')} (Video ID: {res.get('video_id')})")

                    # 更新 matrix
                    self.matrix_mgr.update_platform_status(
                        fn, "youtube", "done",
                        {"id": res.get("video_id") or res.get("id"), "url": res.get("url")}
                    )
                    completed_in_session += 1
                    upload_success = True
                    break

                except Exception as upload_err:
                    sys.stdout.write("\n")
                    err_str = str(upload_err)
                    logger.warning(f"     ⚠️ 上傳時發生錯誤: {err_str}")

                    # 頻道上傳數量限制處理 (YouTube 帳號層級 24 小時滾動上限)
                    if "uploadlimitexceeded" in err_str.lower():
                        logger.error("     🛑 [YouTube 頻道每日上傳部數達到上限 (uploadLimitExceeded)]")
                        logger.error("     ⚠️ 這是 YouTube 官方對【頻道帳號】實施的 24 小時滾動上傳部數限制（約 100 部/天），並非 Google Cloud 專案配額問題。")
                        logger.error("     ⏳ 由於昨日 (10/26 18:00~18:55) 已成功上傳 101 部 Shorts，需等待 24 小時滾動冷卻期結束（預計今日傍晚 18:55 起開始解鎖額度）。")
                        logger.error("     🛡️ 任務已自動安全暫停，未修改之影片狀態已完整保留，屆時直接執行本腳本即可無縫續傳！")
                        self.is_running = False
                        break

                    # 配額耗盡處理 (Google Cloud 專案配額)
                    if "quota" in err_str.lower():
                        logger.warning("     ⚠️ 偵測到當前 Google API 配額耗盡，正在嘗試輪換金鑰池...")
                        rotated = False
                        if hasattr(self.engine, "cred_manager") and self.engine.cred_manager:
                            if self.engine.cred_manager.rotate_to_next():
                                new_sec = self.engine.cred_manager.get_active_secret_file()
                                logger.info(f"     🔄 已輪換至憑證: {new_sec.name if new_sec else '未知'}，重新連線...")
                                try:
                                    self.engine.connect(allow_browser=False)
                                    time.sleep(2)
                                    rotated = True
                                    continue  # 重試當前影片
                                except Exception as conn_err:
                                    logger.error(f"     ❌ 輪換憑證連線失敗: {conn_err}")

                        if not rotated:
                            logger.error("     ❌ 金鑰池內所有可用憑證之每日配額皆已耗盡！任務將安全暫停。")
                            logger.error("     💡 建議等待明日配額重置 (台灣時間 15:00/16:00) 或添加 client_secrets 憑證後再續傳。")
                            self.is_running = False
                            break

                    if attempt < max_attempts - 1 and self.is_running:
                        logger.info("     ⏳ 5 秒後進行重試...")
                        time.sleep(5)
                    else:
                        logger.error(f"     ❌ 影片 '{fn}' 上傳失敗，記錄至狀態檔案中。")
                        self.matrix_mgr.update_platform_status(fn, "youtube", "failed", {"error": err_str})

            # 短暫冷卻，避免觸發 API 頻率限制
            if upload_success and self.is_running:
                time.sleep(3)

        logger.info("==================================================================")
        logger.info(f"🏁 背景續傳任務結束！本工作階段共發布完成 {completed_in_session} 部影片。")
        logger.info("==================================================================")


def main():
    target_dir = "/Volumes/3TB-2/p5js MV/SRC 2_Short"
    if len(sys.argv) > 1:
        target_dir = sys.argv[1]

    uploader = BackgroundResumeUploader(target_dir=target_dir)
    uploader.run()


if __name__ == "__main__":
    main()
