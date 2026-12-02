#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
YouTube Auto-Uploader Engine (4K Resumable Upload with Playlist & Premiere Support)
==================================================================================
- Google OAuth 2.0 Client Manager with Multi-Credential Pool (Quota rotation)
- Resumable Chunked Upload (10MB-20MB chunks) for large 4K files (1GB - 3GB+)
- Smart _social.txt Metadata Parsing (Title, Description, Hashtags, CC credits)
- Playlist Management (List existing playlists, create new playlist, add to playlist)
- Premiere & Scheduled Release (status.publishAt with UTC ISO 8601 conversion)
- macOS caffeinate integration to prevent sleep during 20GB transfers
- Persistent upload history (upload_history.json) to prevent duplicate uploads
"""

import os
import sys
import re
import json
import time
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Callable, Any, Tuple

# Google API Client Libraries (imported lazily or guarded)
try:
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    GOOGLE_API_AVAILABLE = True
except ImportError:
    GOOGLE_API_AVAILABLE = False


YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/youtubepartner"
]

from youtube_logger import logger, quota_tracker

CHUNK_SIZE = 10 * 1024 * 1024  # 10 MB per chunk for smooth progress reporting and memory efficiency


class MetadataParser:
    """Parses companion _social.txt and metadata files for videos."""

    @staticmethod
    def smart_truncate_title(title: str, max_len: int = 100) -> Tuple[str, Optional[str]]:
        """
        Safely truncates title to max_len (YouTube limit: 100 characters).
        Priority Strategy:
        1. Keep core Track Name and Artist intact.
        2. Progressively prune least important trailing hashtags (#Techno, #EDM, etc.) and tags from right to left.
        3. Drop secondary trailers separated by '|' or '-' if still exceeding limit.
        4. Smoothly clean up extra separators, without cutting mid-word.
        Returns: (safe_title, overflow_text_or_None)
        """
        clean_title = re.sub(r"\s+", " ", title).strip()
        if len(clean_title) <= max_len:
            return clean_title, None

        orig_title = clean_title
        current = clean_title

        # Step 1: Remove trailing hashtags one by one (#Shorts, #music, etc.)
        while len(current) > max_len:
            # Look for a hashtag at or near the end
            m_tag = re.search(r"(\s*#[\w\d_-]+\s*)$", current)
            if m_tag:
                current = current[:m_tag.start()].strip()
                continue

            # Look for hashtags anywhere in the trailing half
            all_tags = list(re.finditer(r"\s*#[\w\d_-]+", current))
            if all_tags:
                # Remove the last hashtag found
                last_tag = all_tags[-1]
                current = (current[:last_tag.start()] + current[last_tag.end():]).strip()
                # clean up double spaces
                current = re.sub(r"\s+", " ", current)
                continue
            break

        if len(current) <= max_len:
            return current, orig_title

        # Step 2: Split by ' | ' and drop segments from right to left (trailers/tech tags)
        parts = [p.strip() for p in current.split(" | ") if p.strip()]
        while len(parts) > 1 and len(" | ".join(parts)) > max_len:
            parts.pop()  # Drop the last / least important segment

        if parts:
            candidate = " | ".join(parts).strip()
            if len(candidate) <= max_len:
                return candidate, orig_title

        # Step 3: If still over 100 (e.g. single long segment), truncate at last clean word boundary
        truncated = current[:max_len - 3]
        last_space = truncated.rfind(" ")
        if last_space > 25:
            truncated = truncated[:last_space]
        safe_title = truncated.strip() + "..."
        return safe_title, orig_title

    @staticmethod
    def parse_social_file(social_path: str, clip_idx: Optional[int] = None) -> Dict[str, Any]:
        """
        Extracts YouTube Long-form or Shorts Video metadata from _social.txt or _shorts_social.txt
        """
        data = {
            "title": "",
            "description": "",
            "tags": [],
            "raw_hashtags": "",
            "track": "",
            "artist": "",
            "genre": "",
            "bpm": "",
            "duration": "",
            "instagram_caption": "",
            "tiktok_caption": ""
        }

        if not os.path.exists(social_path):
            return data

        try:
            with open(social_path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()

            # 1. Basic Header Track Info
            m_track = re.search(r"^Track:\s*(.+)$", content, re.M)
            if m_track: data["track"] = m_track.group(1).strip()

            m_artist = re.search(r"^Artist:\s*(.+)$", content, re.M)
            if m_artist: data["artist"] = m_artist.group(1).strip()

            m_genre = re.search(r"^Genre:\s*(.+)$", content, re.M)
            if m_genre: data["genre"] = m_genre.group(1).strip()

            m_bpm = re.search(r"^BPM:\s*(\d+)", content, re.M)
            if m_bpm: data["bpm"] = m_bpm.group(1).strip()

            m_dur = re.search(r"^Duration:\s*(.+)$", content, re.M)
            if m_dur: data["duration"] = m_dur.group(1).strip()

            # 2. Check Shorts format (e.g. --- [Clip 1] --- and 【YouTube Shorts Title】)
            if clip_idx is not None or "【YouTube Shorts Title】" in content or "--- [Clip" in content:
                clip_num = clip_idx if clip_idx is not None else 1
                clip_pattern = rf"---\s*\[Clip\s*{clip_num}\](?:.*?)\s*---(.*?)(?:---\s*\[Clip|\Z)"
                clip_match = re.search(clip_pattern, content, re.DOTALL | re.IGNORECASE)
                section_text = clip_match.group(1) if clip_match else content

                # Shorts Title
                st_match = re.search(r"【YouTube Shorts Title】\s*\n+([^\n]+)", section_text)
                if st_match:
                    data["title"] = st_match.group(1).strip()

                # Shorts Description
                sd_match = re.search(r"【YouTube Shorts Description】\s*\n+(.*?)(?=【Instagram|【TikTok|【Hashtags|\Z)", section_text, re.DOTALL)
                if sd_match:
                    data["description"] = sd_match.group(1).strip()

                # Hashtags
                sh_match = re.search(r"【Hashtags】\s*\n*([^\n=]+)", section_text)
                if sh_match:
                    raw_tags = sh_match.group(1).strip()
                    data["raw_hashtags"] = raw_tags
                    tags_clean = [t.strip("#").strip() for t in re.split(r"[\s,]+", raw_tags) if t.strip("#").strip()]
                    data["tags"] = tags_clean[:30]

            # 3. Standard Long-form Video parsing (if not Shorts or if title empty)
            if not data["title"]:
                yt_section_match = re.search(
                    r"---\s*\[1\]\s*YOUTUBE LONG-FORM VIDEO\s*---(.*?)(?:---|===|$)",
                    content,
                    re.DOTALL | re.IGNORECASE
                )
                section_text = yt_section_match.group(1) if yt_section_match else content

                # Extract Title
                title_match = re.search(
                    r"Title:\s*\n+([^\n]+)",
                    section_text,
                    re.IGNORECASE
                )
                if title_match:
                    data["title"] = title_match.group(1).strip()

                # Extract Description
                desc_match = re.search(
                    r"Description:\s*\n(.*?)(?=\nHashtags:|\n===|\n---|$)",
                    section_text,
                    re.DOTALL | re.IGNORECASE
                )
                if desc_match:
                    data["description"] = desc_match.group(1).strip()

                # Extract Hashtags / Tags
                tags_match = re.search(
                    r"Hashtags:\s*\n*([^\n=]+)",
                    section_text,
                    re.IGNORECASE
                )
                if tags_match:
                    raw_tags = tags_match.group(1).strip()
                    data["raw_hashtags"] = raw_tags
                    tags_clean = [t.strip("#").strip() for t in re.split(r"[\s,]+", raw_tags) if t.strip("#").strip()]
                    data["tags"] = tags_clean[:30]

            # 4. Extract Instagram & TikTok metadata if present
            ig_match = re.search(
                r"【Instagram Reels Caption】\s*\n+(.*?)(?=【TikTok|\n===|\n---|$)",
                content,
                re.DOTALL | re.IGNORECASE
            )
            if not ig_match:
                ig_match = re.search(
                    r"--- \[3\] INSTAGRAM REEL / POST ---\s*\n+Caption:\s*\n+(.*?)(?=---|===|$)",
                    content,
                    re.DOTALL | re.IGNORECASE
                )
            if ig_match:
                data["instagram_caption"] = ig_match.group(1).strip()
            else:
                data["instagram_caption"] = data["description"][:2200]

            tt_match = re.search(
                r"【TikTok Caption】\s*\n+(.*?)(?=【Hashtags|\n===|\n---|$)",
                content,
                re.DOTALL | re.IGNORECASE
            )
            if not tt_match:
                tt_match = re.search(
                    r"--- \[4\] TIKTOK VIDEO ---\s*\n+Caption & Hashtags:\s*\n+(.*?)(?=---|===|$)",
                    content,
                    re.DOTALL | re.IGNORECASE
                )
            if tt_match:
                data["tiktok_caption"] = tt_match.group(1).strip()
            else:
                data["tiktok_caption"] = (data["title"] + " " + data["raw_hashtags"])[:2000]

        except Exception as e:
            print(f"[MetadataParser] Error reading {social_path}: {e}", file=sys.stderr)

        return data


class CredentialPoolManager:
    """
    Manages multiple Google OAuth 2.0 client_secrets to bypass the 10,000 quota limit per project.
    Allows seamless rotation when one project's daily quota is exhausted.
    """

    def __init__(self, credentials_dir: Optional[str] = None):
        if credentials_dir is None:
            # Default to youtube_credentials/ or current workspace
            base_dir = Path(__file__).resolve().parent
            self.cred_dir = base_dir / "youtube_credentials"
        else:
            self.cred_dir = Path(credentials_dir)

        self.cred_dir.mkdir(parents=True, exist_ok=True)
        self.client_secrets_files: List[Path] = []
        self.current_index: int = 0
        self.reload_secrets()

    def reload_secrets(self):
        """Scans for client_secrets*.json in cred_dir and root workspace."""
        found: List[Path] = []
        # Check inside credentials_dir
        if self.cred_dir.exists():
            for p in sorted(self.cred_dir.glob("*.json")):
                if p.name.startswith("token_"):
                    continue
                if "client_secret" in p.name.lower() or "client_id" in p.name.lower():
                    found.append(p)

        # Also check root workspace
        root_dir = Path(__file__).resolve().parent
        for p in sorted(root_dir.glob("client_secrets*.json")):
            if not p.name.startswith("token_") and p not in found:
                found.append(p)

        self.client_secrets_files = found
        print(f"[CredentialPool] Found {len(found)} client_secrets file(s): {[f.name for f in found]}")

    def has_credentials(self) -> bool:
        return len(self.client_secrets_files) > 0

    def get_active_secret_file(self) -> Optional[Path]:
        if not self.client_secrets_files:
            return None
        return self.client_secrets_files[self.current_index % len(self.client_secrets_files)]

    def auto_select_available(self):
        """Automatically advances current_index to a project that still has remaining daily quota."""
        today = datetime.now().strftime("%Y-%m-%d")
        data = quota_tracker.usage_data.get(today, {})
        for offset in range(len(self.client_secrets_files)):
            idx = (self.current_index + offset) % len(self.client_secrets_files)
            candidate = self.client_secrets_files[idx]
            used = data.get(candidate.stem, {}).get("total_points", 0)
            if used < 10000:
                if self.current_index != idx:
                    self.current_index = idx
                    print(f"[CredentialPool] ⚡ Auto-selected project with remaining quota: {candidate.name} (used {used}/10000)")
                return candidate
        return self.get_active_secret_file()

    def rotate_to_next(self) -> bool:
        """Rotates to the next credential project in the pool. Returns True if a new project was chosen."""
        if len(self.client_secrets_files) <= 1:
            return False
        self.current_index = (self.current_index + 1) % len(self.client_secrets_files)
        print(f"[CredentialPool] 🔄 Rotated to credential project: {self.get_active_secret_file().name}")
        return True

    def get_authenticated_service(self, headless_port: int = 0, allow_browser: bool = True):
        """
        Authenticates using the currently active client_secrets.
        Stores token_<index>.json in cred_dir.
        """
        if not GOOGLE_API_AVAILABLE:
            raise RuntimeError("Google API packages are not installed. Run: pip install google-api-python-client google-auth-oauthlib")

        secret_file = self.get_active_secret_file()
        if not secret_file:
            raise FileNotFoundError(f"No client_secrets.json found in {self.cred_dir}. Please refer to YOUTUBE_API_SETUP_GUIDE.md")

        token_file = self.cred_dir / f"token_{secret_file.stem}.json"
        creds = None

        if token_file.exists():
            try:
                creds = Credentials.from_authorized_user_file(str(token_file), YOUTUBE_SCOPES)
            except Exception:
                try:
                    # Graceful fallback: reuse existing active token without forcing browser re-auth
                    creds = Credentials.from_authorized_user_file(str(token_file))
                except Exception as e:
                    print(f"[CredentialPool] Existing token invalid: {e}")
                    creds = None

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except Exception as e:
                    print(f"[CredentialPool] Failed to refresh token: {e}, clearing expired token...")
                    creds = None
                    try:
                        if token_file.exists():
                            token_file.unlink()
                    except Exception:
                        pass

            if not creds:
                if not allow_browser:
                    print("[CredentialPool] Interactive browser authorization required but allow_browser is False.")
                    return None
                flow = InstalledAppFlow.from_client_secrets_file(str(secret_file), YOUTUBE_SCOPES)
                creds = flow.run_local_server(port=headless_port)

            if creds:
                tmp_token_file = token_file.with_suffix(".json.tmp")
                with open(tmp_token_file, "w", encoding="utf-8") as token_out:
                    token_out.write(creds.to_json())
                os.chmod(tmp_token_file, 0o600)
                os.replace(tmp_token_file, token_file)
                os.chmod(token_file, 0o600)

        # Build YouTube v3 service
        if not creds:
            return None
        service = build("youtube", "v3", credentials=creds)
        return service


class YouTubeUploaderEngine:
    """
    Main Upload Engine handling 4K Resumable Chunked Video Uploads,
    Playlists, and Scheduled Premiere Releases.
    """

    def __init__(self, credentials_dir: Optional[str] = None):
        self.cred_manager = CredentialPoolManager(credentials_dir)
        self.service = None
        self._caffeinate_proc = None
        self._cancel_requested = False

    def request_cancel(self):
        self._cancel_requested = True

    def reset_cancel(self):
        self._cancel_requested = False

    def connect(self, allow_browser: bool = True) -> Any:
        """Initializes YouTube API client, automatically skipping exhausted projects."""
        self.cred_manager.auto_select_available()
        self.service = self.cred_manager.get_authenticated_service(allow_browser=allow_browser)
        return self.service

    def get_channel_info(self) -> Dict[str, str]:
        """Fetches title, id, and customUrl of the currently authenticated channel."""
        if not self.service:
            self.connect()
        if not self.service:
            return {"error": "Not authenticated", "id": "", "title": "未知頻道", "custom_url": "", "description": ""}
        try:
            req = self.service.channels().list(part="snippet", mine=True)
            resp = req.execute()
            proj = self.cred_manager.get_active_secret_file().stem if self.cred_manager.get_active_secret_file() else "default"
            quota_tracker.record_action(proj, "channels.list")
            items = resp.get("items", [])
            if items:
                snippet = items[0].get("snippet", {})
                return {
                    "id": items[0].get("id", ""),
                    "title": snippet.get("title", "未命名頻道"),
                    "custom_url": snippet.get("customUrl", ""),
                    "description": snippet.get("description", "")
                }
        except Exception as e:
            print(f"[YouTubeUploaderEngine] Error getting channel info: {e}", file=sys.stderr)
        return {"id": "", "title": "未知頻道", "custom_url": "", "description": ""}

    def logout(self):
        """Removes saved token so user can switch channel/account on next login."""
        self.service = None
        secret_file = self.cred_manager.get_active_secret_file()
        if secret_file:
            token_file = self.cred_manager.cred_dir / f"token_{secret_file.stem}.json"
            if token_file.exists():
                try:
                    token_file.unlink()
                    print(f"[YouTubeUploaderEngine] Removed token {token_file.name}")
                except Exception as e:
                    print(f"[YouTubeUploaderEngine] Error removing token: {e}")

    # --------------------------------------------------------------------------
    # Sleep Prevention (macOS caffeinate)
    # --------------------------------------------------------------------------
    def start_sleep_prevention(self):
        """Prevents macOS from sleeping during large 4K uploads."""
        if sys.platform == "darwin" and self._caffeinate_proc is None:
            try:
                self._caffeinate_proc = subprocess.Popen(
                    ["caffeinate", "-d", "-i", "-s", "-w", str(os.getpid())],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
                print("[SleepPrevention] ☕ Activated macOS caffeinate.")
            except Exception as e:
                print(f"[SleepPrevention] Note: Could not start caffeinate: {e}")

    def stop_sleep_prevention(self):
        if self._caffeinate_proc:
            try:
                self._caffeinate_proc.terminate()
                self._caffeinate_proc.wait(timeout=2)
            except Exception:
                pass
            self._caffeinate_proc = None
            print("[SleepPrevention] ☕ Deactivated macOS caffeinate.")

    # --------------------------------------------------------------------------
    # Playlist Management
    # --------------------------------------------------------------------------
    def list_playlists(self) -> List[Dict[str, str]]:
        """Fetches up to 50 playlists belonging to the authenticated channel."""
        if not self.service:
            self.connect()

        playlists = []
        try:
            req = self.service.playlists().list(
                part="snippet,contentDetails",
                mine=True,
                maxResults=50
            )
            resp = req.execute()
            proj = self.cred_manager.get_active_secret_file().stem if self.cred_manager.get_active_secret_file() else "default"
            quota_tracker.record_action(proj, "playlists.list")
            for item in resp.get("items", []):
                playlists.append({
                    "id": item["id"],
                    "title": item["snippet"]["title"],
                    "item_count": str(item.get("contentDetails", {}).get("itemCount", 0)),
                    "privacy": item["snippet"].get("privacyStatus", "public")
                })
        except Exception as e:
            print(f"[YouTubeUploaderEngine] Error listing playlists: {e}", file=sys.stderr)
            raise e

        return playlists

    def create_playlist(self, title: str, description: str = "", privacy: str = "public") -> str:
        """Creates a new playlist and returns its playlistId."""
        if not self.service:
            self.connect()

        body = {
            "snippet": {
                "title": title,
                "description": description
            },
            "status": {
                "privacyStatus": privacy
            }
        }
        resp = self.service.playlists().insert(
            part="snippet,status",
            body=body
        ).execute()

        playlist_id = resp["id"]
        proj = self.cred_manager.get_active_secret_file().stem if self.cred_manager.get_active_secret_file() else "default"
        q = quota_tracker.record_action(proj, "playlists.insert")
        logger.info(f"✅ Created playlist '{title}' (ID: {playlist_id}) [Quota: -50, used {q['total']}/10000 on {proj}]")
        return playlist_id

    def add_video_to_playlist(self, video_id: str, playlist_id: str, position: Optional[int] = None) -> bool:
        """Adds a video to an existing playlist. Retries up to 3 times on transient errors."""
        if not self.service:
            self.connect()

        snippet = {
            "playlistId": playlist_id,
            "resourceId": {
                "kind": "youtube#video",
                "videoId": video_id
            }
        }
        if position is not None:
            snippet["position"] = position

        max_retries = 3
        for attempt in range(max_retries):
            try:
                self.service.playlistItems().insert(
                    part="snippet",
                    body={"snippet": snippet}
                ).execute()
                proj = self.cred_manager.get_active_secret_file().stem if self.cred_manager.get_active_secret_file() else "default"
                q = quota_tracker.record_action(proj, "playlistItems.insert")
                logger.info(f"➕ Video {video_id} added to playlist {playlist_id} [Quota: -50, used {q['total']}/10000 on {proj}]")
                return True
            except (TimeoutError, OSError) as e:
                if attempt < max_retries - 1:
                    wait_sec = 5 * (2 ** attempt)  # 5s, 10s, 20s
                    logger.warning(f"⏳ Playlist insert timeout (attempt {attempt+1}/{max_retries}), retrying in {wait_sec}s: {e}")
                    time.sleep(wait_sec)
                    continue
                logger.error(f"Failed to add video {video_id} to playlist {playlist_id} after {max_retries} retries: {e}", exc_info=True)
                return False
            except Exception as e:
                logger.error(f"Failed to add video {video_id} to playlist {playlist_id}: {e}", exc_info=True)
                return False

    # --------------------------------------------------------------------------
    # Scheduled Release & Batch Schedule Management
    # --------------------------------------------------------------------------
    def execute_with_quota_retry(self, api_func: Callable[[Any], Any], action_name: str = "api_call") -> Any:
        """Executes an API call function, automatically rotating credentials if quota is exceeded."""
        max_attempts = max(1, len(self.cred_manager.client_secrets_files))
        for attempt in range(max_attempts):
            if not self.service:
                self.connect()
            try:
                return api_func(self.service)
            except HttpError as http_err:
                err_str = str(http_err)
                if "quotaExceeded" in err_str or getattr(http_err, "resp", None) and http_err.resp.status in (403, 429):
                    logger.warning(f"⚠️ Quota exceeded during {action_name}. Attempting credential rotation...")
                    if self.cred_manager.rotate_to_next():
                        self.service = None
                        self.connect()
                        continue
                raise http_err
            except Exception as e:
                raise e

    def get_uploads_playlist_id(self) -> str:
        """Fetches the special uploads playlist ID for the authenticated channel."""
        def call_fn(svc):
            req = svc.channels().list(part="contentDetails", mine=True)
            resp = req.execute()
            items = resp.get("items", [])
            if items:
                proj = self.cred_manager.get_active_secret_file().stem if self.cred_manager.get_active_secret_file() else "default"
                quota_tracker.record_action(proj, "channels.list")
                return items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
            return ""
        return self.execute_with_quota_retry(call_fn, "channels.list")

    @staticmethod
    def extract_video_ids(text: str) -> Tuple[List[str], Optional[str]]:
        """
        Parses video URLs, playlist URLs, and raw IDs from input text.
        Returns (video_ids_list, playlist_id_or_None).
        """
        lines = text.strip().splitlines()
        video_ids = []
        playlist_id = None
        
        pl_match = re.search(r"[?&]list=([a-zA-Z0-9_-]+)", text)
        if pl_match:
            playlist_id = pl_match.group(1)

        vid_pattern = re.compile(
            r"(?:https?://)?(?:www\.)?(?:youtube\.com/(?:watch\?v=|shorts/|embed/|v/)|youtu\.be/)([a-zA-Z0-9_-]{11})"
        )
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            matches = vid_pattern.findall(line)
            if matches:
                for vid in matches:
                    if vid not in video_ids:
                        video_ids.append(vid)
            else:
                tokens = re.findall(r"\b[a-zA-Z0-9_-]{11}\b", line)
                for tok in tokens:
                    if tok not in video_ids:
                        video_ids.append(tok)
                        
        return video_ids, playlist_id

    @staticmethod
    def parse_iso_duration(dur_str: str) -> int:
        """Parses ISO 8601 duration format (e.g. PT1M25S, PT45S, PT1H2M) into total seconds."""
        if not dur_str:
            return 0
        m = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', dur_str)
        if not m:
            return 0
        hrs = int(m.group(1) or 0)
        mins = int(m.group(2) or 0)
        secs = int(m.group(3) or 0)
        return hrs * 3600 + mins * 60 + secs

    @staticmethod
    def format_duration(seconds: int) -> str:
        """Formats seconds into readable mm:ss or hh:mm:ss format."""
        if seconds <= 0:
            return "00:00"
        mins = seconds // 60
        secs = seconds % 60
        if mins < 60:
            return f"{mins:02d}:{secs:02d}"
        hrs = mins // 60
        mins = mins % 60
        return f"{hrs}:{mins:02d}:{secs:02d}"



    def get_videos_by_ids(self, video_ids: List[str]) -> List[Dict[str, Any]]:
        """Fetches snippet, status, and contentDetails for a list of video IDs."""
        if not video_ids:
            return []
        
        results = []
        chunk_size = 50
        for i in range(0, len(video_ids), chunk_size):
            chunk = video_ids[i:i + chunk_size]
            def call_fn(svc):
                req = svc.videos().list(
                    part="snippet,status,contentDetails",
                    id=",".join(chunk)
                )
                resp = req.execute()
                proj = self.cred_manager.get_active_secret_file().stem if self.cred_manager.get_active_secret_file() else "default"
                quota_tracker.record_action(proj, "videos.list")
                return resp.get("items", [])
            
            items = self.execute_with_quota_retry(call_fn, "videos.list")
            for item in items:
                v_id = item["id"]
                snippet = item.get("snippet", {})
                status = item.get("status", {})
                details = item.get("contentDetails", {})
                thumbnails = snippet.get("thumbnails", {})
                thumb_url = (thumbnails.get("medium") or thumbnails.get("default") or {}).get("url", "")
                
                raw_duration = details.get("duration", "")
                dur_sec = self.parse_iso_duration(raw_duration)

                title_str = snippet.get("title", "")
                desc_str = snippet.get("description", "")
                title_lower = title_str.lower()
                desc_lower = desc_str.lower()

                # Shorts identification: duration <= 60s, or tagged with #shorts up to 180s
                is_short = False
                if 0 < dur_sec <= 60:
                    is_short = True
                elif ("#shorts" in title_lower or "#shorts" in desc_lower) and dur_sec <= 180:
                    is_short = True

                results.append({
                    "id": v_id,
                    "title": title_str,
                    "description": desc_str,
                    "published_at": snippet.get("publishedAt", ""),
                    "privacy_status": status.get("privacyStatus", "unknown"),
                    "publish_at": status.get("publishAt", None),
                    "upload_status": status.get("uploadStatus", ""),
                    "duration": raw_duration,
                    "duration_sec": dur_sec,
                    "duration_str": self.format_duration(dur_sec),
                    "is_short": is_short,
                    "thumbnail_url": thumb_url,
                    "url": f"https://www.youtube.com/watch?v={v_id}",
                    "studio_url": f"https://studio.youtube.com/video/{v_id}/edit"
                })
        return results

    def get_channel_videos(
        self,
        filter_mode: str = "scheduled_and_private",
        video_type: str = "all",
        max_count: int = 50,
        progress_cb: Optional[Callable[[int, int], None]] = None
    ) -> List[Dict[str, Any]]:
        """
        Fetches channel videos by querying the uploads playlist.
        Filters based on filter_mode:
        - 'scheduled_and_private': private or scheduled videos
        - 'only_scheduled': videos with publishAt
        - 'only_private': videos private without publishAt
        - 'all': all videos
        Filters based on video_type:
        - 'all': both long-form and shorts
        - 'regular': only regular / long-form videos
        - 'shorts': only Shorts videos
        """
        uploads_id = self.get_uploads_playlist_id()
        if not uploads_id:
            logger.error("[YouTubeUploaderEngine] Could not retrieve uploads playlist ID.")
            return []

        all_matched_videos: List[Dict[str, Any]] = []
        next_page_token = None

        while len(all_matched_videos) < max_count and not self._cancel_requested:
            def fetch_playlist_items(svc):
                req = svc.playlistItems().list(
                    part="snippet,contentDetails",
                    playlistId=uploads_id,
                    maxResults=min(50, max(10, max_count)),
                    pageToken=next_page_token
                )
                resp = req.execute()
                proj = self.cred_manager.get_active_secret_file().stem if self.cred_manager.get_active_secret_file() else "default"
                quota_tracker.record_action(proj, "playlistItems.list")
                return resp

            resp = self.execute_with_quota_retry(fetch_playlist_items, "playlistItems.list")
            items = resp.get("items", [])
            if not items:
                break

            video_ids = [it["contentDetails"]["videoId"] for it in items if "contentDetails" in it and "videoId" in it["contentDetails"]]
            if not video_ids:
                break

            details = self.get_videos_by_ids(video_ids)
            for v in details:
                priv = v["privacy_status"]
                pub_at = v["publish_at"]
                
                matched = False
                if filter_mode == "scheduled_and_private":
                    matched = (priv == "private") or bool(pub_at)
                elif filter_mode == "only_scheduled":
                    matched = bool(pub_at)
                elif filter_mode == "only_private":
                    matched = (priv == "private" and not pub_at)
                elif filter_mode == "all":
                    matched = True
                
                if matched:
                    if video_type == "regular" and v.get("is_short"):
                        matched = False
                    elif video_type == "shorts" and not v.get("is_short"):
                        matched = False

                if matched:
                    all_matched_videos.append(v)
                    if len(all_matched_videos) >= max_count:
                        break

            if progress_cb:
                progress_cb(len(all_matched_videos), max_count)

            next_page_token = resp.get("nextPageToken")
            if not next_page_token:
                break

        return all_matched_videos

    def get_videos_from_playlist(self, playlist_id: str, max_count: int = 50) -> List[Dict[str, Any]]:
        """Fetches videos from a specific playlist."""
        def fetch_fn(svc):
            req = svc.playlistItems().list(
                part="snippet,contentDetails",
                playlistId=playlist_id,
                maxResults=min(50, max_count)
            )
            resp = req.execute()
            proj = self.cred_manager.get_active_secret_file().stem if self.cred_manager.get_active_secret_file() else "default"
            quota_tracker.record_action(proj, "playlistItems.list")
            return resp

        resp = self.execute_with_quota_retry(fetch_fn, "playlistItems.list")
        items = resp.get("items", [])
        v_ids = [it["contentDetails"]["videoId"] for it in items if "contentDetails" in it and "videoId" in it["contentDetails"]]
        return self.get_videos_by_ids(v_ids)

    def update_video_schedule(
        self,
        video_id: str,
        publish_at: Optional[datetime] = None,
        privacy_status: str = "private"
    ) -> Dict[str, Any]:
        """
        Updates the schedule (publishAt) or privacy status of an uploaded video.
        Note: When publishAt is set, YouTube strictly requires privacyStatus='private'.
        """
        body_status: Dict[str, Any] = {}
        if publish_at is not None:
            utc_dt = publish_at.astimezone(timezone.utc)
            body_status["privacyStatus"] = "private"
            body_status["publishAt"] = utc_dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        else:
            body_status["privacyStatus"] = privacy_status

        body = {
            "id": video_id,
            "status": body_status
        }

        def call_update(svc):
            req = svc.videos().update(
                part="status",
                body=body
            )
            resp = req.execute()
            proj = self.cred_manager.get_active_secret_file().stem if self.cred_manager.get_active_secret_file() else "default"
            quota_tracker.record_action(proj, "videos.update")
            return resp

        resp = self.execute_with_quota_retry(call_update, "videos.update")
        res_status = resp.get("status", {})
        return {
            "id": video_id,
            "privacy_status": res_status.get("privacyStatus", ""),
            "publish_at": res_status.get("publishAt", None),
            "updated": True
        }

    # --------------------------------------------------------------------------
    # Thumbnail, Pinned Comment & Transcode Sentinel
    # --------------------------------------------------------------------------
    @staticmethod
    def extract_golden_thumbnail(video_path: str, output_path: Optional[str] = None) -> Optional[str]:
        """
        Extracts a vibrant, non-black 4K golden frame at high visual energy point using OpenCV.
        Saves JPEG under 2MB (YouTube thumbnail requirement).
        """
        try:
            import cv2
            import numpy as np
            cap = cv2.VideoCapture(video_path)
            try:
                fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
                total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                duration = total_frames / fps if fps > 0 else 0

                if duration <= 1:
                    return None

                # Sample 8 candidates across the video (15% to 75%)
                candidates = np.linspace(duration * 0.15, duration * 0.75, 8)
                best_frame = None
                best_score = -1.0

                for sec in candidates:
                    cap.set(cv2.CAP_PROP_POS_MSEC, sec * 1000)
                    ret, frame = cap.read()
                    if ret and frame is not None:
                        mean_b = float(np.mean(frame))
                        std_c = float(np.std(frame))
                        if 20 < mean_b < 235:
                            score = std_c * 1.5 + min(mean_b, 120.0)
                            if score > best_score:
                                best_score = score
                                best_frame = frame
            finally:
                cap.release()

            if best_frame is None:
                return None

            if not output_path:
                stem = Path(video_path).stem
                output_path = str(Path(video_path).parent / f"{stem}_thumb.jpg")

            # Save JPEG with quality 90
            cv2.imwrite(output_path, best_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 90])

            # Check file size < 2MB
            if os.path.exists(output_path) and os.path.getsize(output_path) > 2 * 1024 * 1024:
                resized = cv2.resize(best_frame, (1920, 1080), interpolation=cv2.INTER_AREA)
                cv2.imwrite(output_path, resized, [int(cv2.IMWRITE_JPEG_QUALITY), 92])

            return output_path
        except Exception as e:
            print(f"[YouTubeUploaderEngine] Error extracting thumbnail: {e}", file=sys.stderr)
            return None

    def set_thumbnail(self, video_id: str, thumbnail_path: str) -> bool:
        """Sets a custom thumbnail for a video."""
        if not self.service:
            self.connect()
        try:
            req = self.service.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(thumbnail_path, mimetype="image/jpeg")
            )
            req.execute()
            proj = self.cred_manager.get_active_secret_file().stem if self.cred_manager.get_active_secret_file() else "default"
            q = quota_tracker.record_action(proj, "thumbnails.set")
            logger.info(f"🖼️ Custom thumbnail set for video {video_id} [Quota: -50, used {q['total']}/10000 on {proj}]")
            return True
        except Exception as e:
            logger.error(f"Failed to set thumbnail for {video_id}: {e}", exc_info=True)
            return False

    def post_pinned_comment(self, video_id: str, comment_text: str) -> Optional[str]:
        """Posts an initial engagement comment on the video."""
        if not self.service:
            self.connect()
        try:
            body = {
                "snippet": {
                    "videoId": video_id,
                    "topLevelComment": {
                        "snippet": {
                            "textOriginal": comment_text
                        }
                    }
                }
            }
            resp = self.service.commentThreads().insert(
                part="snippet",
                body=body
            ).execute()
            comment_id = resp["id"]
            proj = self.cred_manager.get_active_secret_file().stem if self.cred_manager.get_active_secret_file() else "default"
            q = quota_tracker.record_action(proj, "commentThreads.insert")
            logger.info(f"💬 Posted engagement comment for video {video_id} (ID: {comment_id}) [Quota: -50, used {q['total']}/10000 on {proj}]")
            return comment_id
        except Exception as e:
            logger.error(f"Failed to post comment on {video_id}: {e}", exc_info=True)
            return None

    def check_transcode_status(self, video_id: str) -> Dict[str, Any]:
        """Checks if 4K/HD video processing is complete on YouTube servers."""
        if not self.service:
            self.connect()
        try:
            resp = self.service.videos().list(
                part="processingDetails,status,contentDetails",
                id=video_id
            ).execute()
            proj = self.cred_manager.get_active_secret_file().stem if self.cred_manager.get_active_secret_file() else "default"
            quota_tracker.record_action(proj, "videos.list")
            items = resp.get("items", [])
            if items:
                proc = items[0].get("processingDetails", {})
                content = items[0].get("contentDetails", {})
                status = items[0].get("status", {})
                is_ready = proc.get("processingStatus") == "succeeded"
                definition = content.get("definition", "sd")
                logger.info(f"🛡️ [Sentinel] Video {video_id} status: {proc.get('processingStatus')} | Definition: {definition} | Ready: {is_ready}")
                return {
                    "ready": is_ready,
                    "status": proc.get("processingStatus", "unknown"),
                    "definition": definition,
                    "is_hd_or_4k": definition == "hd",
                    "upload_status": status.get("uploadStatus", "")
                }
        except Exception as e:
            logger.error(f"Error checking transcode status for {video_id}: {e}", exc_info=True)
        return {"ready": False, "status": "error", "definition": "sd", "is_hd_or_4k": False}

    # --------------------------------------------------------------------------
    # Video Scanning & History
    # --------------------------------------------------------------------------
    @staticmethod
    def scan_directory(dir_path: str) -> List[Dict[str, Any]]:
        """
        Scans directory for .mp4 files and pairs them with companion _social.txt.
        Checks upload_history.json to indicate if already uploaded.
        """
        p = Path(dir_path)
        if not p.is_dir():
            return []

        history_file = p / "upload_history.json"
        history = {}
        if history_file.exists():
            try:
                with open(history_file, "r", encoding="utf-8") as f:
                    history = json.load(f)
            except Exception:
                history = {}

        video_items = []
        mp4_files = sorted(p.glob("*.mp4"))
        if not mp4_files:
            mp4_files = sorted(p.rglob("*.mp4"))

        for file in mp4_files:
            file_name = file.name
            stem = file.stem
            parent_dir = file.parent
            size_bytes = file.stat().st_size
            size_gb = size_bytes / (1024 * 1024 * 1024)
            size_mb = size_bytes / (1024 * 1024)
            size_str = f"{size_gb:.2f} GB" if size_gb >= 1.0 else f"{size_mb:.1f} MB"

            # Check matching _social.txt or _shorts_social.txt
            social_file = parent_dir / f"{stem}_social.txt"
            clip_idx = None
            m_clip = re.search(r"_short_0*(\d+)", stem)
            if m_clip:
                clip_idx = int(m_clip.group(1))
                prefix = stem[:m_clip.start()]
                candidate_shorts_social = parent_dir / f"{prefix}_shorts_social.txt"
                if candidate_shorts_social.exists():
                    social_file = candidate_shorts_social
            elif not social_file.exists():
                candidate_shorts = parent_dir / f"{stem}_shorts_social.txt"
                if candidate_shorts.exists():
                    social_file = candidate_shorts
                else:
                    # Fallback to any _shorts_social.txt or _social.txt in same directory if single pair
                    all_shorts_social = list(parent_dir.glob("*_shorts_social.txt"))
                    if all_shorts_social:
                        social_file = all_shorts_social[0]

            metadata = MetadataParser.parse_social_file(str(social_file), clip_idx=clip_idx)

            # If title is empty in social, default to clean filename
            if not metadata["title"]:
                metadata["title"] = f"{stem} | 4K Audio-Reactive MV"

            raw_title = metadata["title"]
            safe_title, _ = MetadataParser.smart_truncate_title(raw_title, 100)

            is_uploaded = file_name in history
            hist_info = history.get(file_name, {})

            video_items.append({
                "filename": file_name,
                "path": str(file),
                "stem": stem,
                "size_bytes": size_bytes,
                "size_str": size_str,
                "title": safe_title,
                "raw_title": raw_title,
                "description": metadata["description"],
                "tags": metadata["tags"],
                "raw_hashtags": metadata["raw_hashtags"],
                "track": metadata["track"] or stem,
                "artist": metadata["artist"] or "POHAN",
                "genre": metadata["genre"],
                "bpm": metadata["bpm"],
                "instagram_caption": metadata.get("instagram_caption", ""),
                "tiktok_caption": metadata.get("tiktok_caption", ""),
                "uploaded": is_uploaded,
                "video_id": hist_info.get("video_id", ""),
                "youtube_url": hist_info.get("url", ""),
                "upload_time": hist_info.get("upload_time", "")
            })

        return video_items

    @staticmethod
    def record_upload_history(dir_path: str, filename: str, info: Dict[str, Any]):
        """Persists successful upload record in upload_history.json."""
        p = Path(dir_path)
        history_file = p / "upload_history.json"
        history = {}
        if history_file.exists():
            try:
                with open(history_file, "r", encoding="utf-8") as f:
                    history = json.load(f)
            except Exception:
                history = {}

        history[filename] = info
        with open(history_file, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2, ensure_ascii=False)

    # --------------------------------------------------------------------------
    # Resumable Chunked Video Upload (with Premiere & Quota handling)
    # --------------------------------------------------------------------------
    def upload_video(
        self,
        video_path: str,
        title: str,
        description: str,
        tags: List[str],
        privacy_status: str = "unlisted",
        publish_at: Optional[datetime] = None,
        playlist_id: Optional[str] = None,
        category_id: str = "10",  # 10 = Music
        auto_thumbnail: bool = True,
        auto_comment: bool = True,
        album_nav: Optional[Dict[str, str]] = None,
        progress_cb: Optional[Callable[[int, int, float, float], None]] = None,
        status_cb: Optional[Callable[[str], None]] = None,
        qc_report: Optional[Dict[str, Any]] = None,
        manual_override: bool = False,
    ) -> Dict[str, Any]:
        """
        Uploads a video to YouTube with resumable chunked upload.
        - publish_at: if set, privacy_status must be 'private', YouTube will schedule Premiere at that time.
        - auto_thumbnail: extracts 4K non-black high-contrast frame and sets as custom thumbnail.
        - auto_comment: posts initial engagement comment with playlist link.
        - album_nav: dict with prev_title, prev_url, next_title, next_url, playlist_url to chain in description.
        - qc_report / manual_override: P2-B 發行品質閘門，低於標準或偵測同質化/熔斷時自動阻斷上傳。
        """
        if qc_report is not None:
            from distribution_quality_gate import evaluate_release_quality_gate
            gate = evaluate_release_quality_gate(qc_report, manual_override=manual_override)
            if not gate.approved:
                if status_cb:
                    status_cb(gate.reason)
                raise ValueError(gate.reason)

        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video file not found: {video_path}")

        file_size = os.path.getsize(video_path)
        self.reset_cancel()
        self.start_sleep_prevention()

        if status_cb:
            status_cb(f"🚀 Preparing upload for '{os.path.basename(video_path)}' ({file_size / (1024**3):.2f} GB)...")

        # YouTube Scheduling Constraint:
        # If publishAt is specified, privacyStatus MUST be set to 'private'
        body_status: Dict[str, Any] = {}
        if publish_at:
            # Ensure UTC timezone
            if publish_at.tzinfo is None:
                # Assume local time, convert to UTC
                local_now = datetime.now()
                utc_now = datetime.now(timezone.utc)
                offset = local_now.astimezone().utcoffset()
                publish_at = publish_at.replace(tzinfo=timezone.utc) - offset

            # Format to ISO 8601: YYYY-MM-DDTHH:MM:SSZ
            iso_publish = publish_at.strftime("%Y-%m-%dT%H:%M:%SZ")
            body_status["privacyStatus"] = "private"
            body_status["publishAt"] = iso_publish
            if status_cb:
                status_cb(f"⏰ Scheduled Premiere set for: {iso_publish} (UTC)")
        else:
            body_status["privacyStatus"] = privacy_status

        body_status["selfDeclaredMadeForKids"] = False
        body_status["embeddable"] = True

        safe_title, overflow = MetadataParser.smart_truncate_title(title, 100)
        final_desc = description
        if overflow:
            final_desc = f"📌 【完整曲目標題 / Full Title】: {title}\n\n" + description
            if status_cb:
                status_cb(f"⚠️ 標題超過 100 字元限制，已自動安全平滑縮短為: '{safe_title}' (完整標題已收錄於說明欄)")

        # Append Chained Navigation Links if provided
        if album_nav:
            nav_lines = ["\n\n======================================================================", "💿 【專輯曲目導覽 / Album Navigation】"]
            if album_nav.get("prev_title"):
                prev_text = f"⏮️ 上一首 (Previous): {album_nav['prev_title']}"
                if album_nav.get("prev_url"):
                    prev_text += f" ▶ {album_nav['prev_url']}"
                nav_lines.append(prev_text)
            if album_nav.get("next_title"):
                next_text = f"⏭️ 下一首 (Next): {album_nav['next_title']}"
                if album_nav.get("next_url"):
                    next_text += f" ▶ {album_nav['next_url']}"
                nav_lines.append(next_text)
            if album_nav.get("playlist_url"):
                nav_lines.append(f"📀 完整專輯 4K 清單 (Full Playlist): {album_nav['playlist_url']}")
            nav_lines.append("======================================================================")
            final_desc += "\n".join(nav_lines)

        # YouTube Data API disallows '<' and '>' in video descriptions
        safe_desc = final_desc.replace("<", "＜").replace(">", "＞")[:5000]

        body = {
            "snippet": {
                "title": safe_title,
                "description": safe_desc,
                "tags": tags[:30],
                "categoryId": category_id
            },
            "status": body_status
        }

        # Attempt upload with quota auto-rotation
        max_retries = max(1, len(self.cred_manager.client_secrets_files))
        for attempt in range(max_retries):
            if self._cancel_requested:
                raise InterruptedError("Upload was cancelled by user.")

            try:
                if not self.service:
                    self.connect()

                media = MediaFileUpload(
                    video_path,
                    mimetype="video/mp4",
                    chunksize=CHUNK_SIZE,
                    resumable=True
                )

                request = self.service.videos().insert(
                    part="snippet,status",
                    body=body,
                    media_body=media
                )
                proj = self.cred_manager.get_active_secret_file().stem if self.cred_manager.get_active_secret_file() else "default"
                q = quota_tracker.record_action(proj, "videos.insert")

                # Chunked upload loop with automatic resumable retry on network interrupts
                response = None
                start_time = time.time()
                last_time = start_time
                last_bytes = 0
                chunk_retries = 0
                max_chunk_retries = 10
                bytes_uploaded = 0

                while response is None:
                    if self._cancel_requested:
                        raise InterruptedError("Upload was cancelled by user.")

                    try:
                        status, response = request.next_chunk()
                        chunk_retries = 0  # Reset retry counter on successful chunk
                    except (HttpError, TimeoutError, OSError, ConnectionError, Exception) as chunk_err:
                        err_str = str(chunk_err)
                        # Check for non-recoverable client HTTP errors
                        if isinstance(chunk_err, HttpError):
                            # Fatal client errors or quotaExceeded need to break to outer handler
                            if (
                                chunk_err.resp.status in (400, 401, 403, 404, 429)
                                or "quota" in err_str.lower()
                                or "uploadlimitexceeded" in err_str.lower()
                                or "insufficientpermissions" in err_str.lower()
                            ):
                                raise chunk_err

                        # Transient / Network error: perform exponential backoff and resume chunk
                        chunk_retries += 1
                        if chunk_retries > max_chunk_retries:
                            logger.error(f"❌ 斷點續傳重試超過 {max_chunk_retries} 次依然失敗: {chunk_err}")
                            raise chunk_err

                        backoff_sec = min(60.0, (2 ** min(chunk_retries, 6)) + (time.time() % 1.0))
                        pct = (bytes_uploaded / file_size * 100) if file_size > 0 else 0
                        logger.warning(
                            f"⚠️ 網路暫態中斷 (目前完成 {pct:.1f}%, 斷點續傳重試 {chunk_retries}/{max_chunk_retries})，"
                            f"將於 {backoff_sec:.1f} 秒後自動原點續傳: {chunk_err}"
                        )
                        if status_cb:
                            status_cb(f"⚠️ 連線中斷 (已傳 {pct:.1f}%)，正在自動原點續傳 (重試 {chunk_retries}/{max_chunk_retries}，等待 {backoff_sec:.1f}s)...")
                        time.sleep(backoff_sec)
                        continue

                    if status:
                        bytes_uploaded = status.resumable_progress
                        now = time.time()
                        delta_t = now - last_time
                        if delta_t >= 0.5:
                            speed = (bytes_uploaded - last_bytes) / delta_t  # bytes/sec
                            speed_mb = speed / (1024 * 1024)
                            remaining_bytes = file_size - bytes_uploaded
                            eta = remaining_bytes / speed if speed > 0 else 0

                            if progress_cb:
                                progress_cb(bytes_uploaded, file_size, speed_mb, eta)

                            last_time = now
                            last_bytes = bytes_uploaded

                # Upload finished!
                video_id = response.get("id")
                video_url = f"https://www.youtube.com/watch?v={video_id}"
                if status_cb:
                    status_cb(f"🎉 Upload Complete! Video ID: {video_id} -> {video_url}")

                # Optional: Add to Playlist
                if playlist_id and video_id:
                    if status_cb:
                        status_cb(f"📋 Adding video {video_id} to playlist {playlist_id}...")
                    self.add_video_to_playlist(video_id, playlist_id)

                # Optional: Auto-Thumbnail (Beat-Synced 4K Golden Frame)
                thumb_path = None
                if auto_thumbnail and video_id:
                    try:
                        if status_cb:
                            status_cb("🖼️ 正在由 4K 畫面自動抽取最佳視覺高潮影格作為自訂封面...")
                        thumb_path = self.extract_golden_thumbnail(video_path)
                        if thumb_path and os.path.exists(thumb_path):
                            self.set_thumbnail(video_id, thumb_path)
                            if status_cb:
                                status_cb(f"✅ 4K 高畫質黃金封面已成功設定！({os.path.basename(thumb_path)})")
                    except Exception as e:
                        if status_cb:
                            status_cb(f"⚠️ 設定封面時略過: {e}")

                # Optional: Auto-Comment (Engagement & Streaming Links)
                if auto_comment and video_id:
                    try:
                        comment_lines = [
                            f"🎧 感謝收聽《{title}》！",
                            "✨ 4K 音畫互動生成藝術 (Audio-Reactive Generative MV) ✨"
                        ]
                        if playlist_id:
                            comment_lines.append(f"👉 完整專輯 4K 播放清單：https://www.youtube.com/playlist?list={playlist_id}")
                        comment_lines.append("💬 你最喜歡本曲哪一段節拍視覺變化？歡迎在下方留言分享！")
                        self.post_pinned_comment(video_id, "\n\n".join(comment_lines))
                        if status_cb:
                            status_cb("💬 已自動發表官方置頂導流留言！")
                    except Exception as e:
                        if status_cb:
                            status_cb(f"⚠️ 發表留言時略過: {e}")

                result_info = {
                    "id": video_id,
                    "video_id": video_id,
                    "url": video_url,
                    "studio_url": f"https://studio.youtube.com/video/{video_id}/edit",
                    "title": safe_title,
                    "upload_time": datetime.now().isoformat(),
                    "privacy": body_status["privacyStatus"],
                    "publish_at": body_status.get("publishAt", ""),
                    "playlist_id": playlist_id or ""
                }

                upload_duration = max(0.1, time.time() - start_time)
                avg_speed_mb = (file_size / (1024 * 1024)) / upload_duration
                logger.info(
                    f"📊 [Transfer Metrics] File: '{os.path.basename(video_path)}' | Size: {file_size/(1024**3):.2f} GB | "
                    f"Time: {upload_duration:.1f}s | Avg Speed: {avg_speed_mb:.2f} MB/s | "
                    f"Quota: {q['total']}/10000 used on '{proj}' (Remaining: {q['remaining']})"
                )

                # Record in history
                parent_dir = os.path.dirname(os.path.abspath(video_path))
                self.record_upload_history(parent_dir, os.path.basename(video_path), result_info)

                return result_info

            except HttpError as http_err:
                error_content = str(http_err)
                if "uploadLimitExceeded" in error_content or "insufficientPermissions" in error_content:
                    raise http_err
                # Detect quotaExceeded
                if "quotaExceeded" in error_content or http_err.resp.status in (403, 429):
                    if status_cb:
                        status_cb(f"⚠️ Project quota exceeded ({http_err.resp.status}). Attempting credential rotation...")
                    rotated = self.cred_manager.rotate_to_next()
                    if rotated:
                        self.service = None  # Reconnect with next credentials
                        if status_cb:
                            status_cb("🔄 Switched to next credential project in pool! Retrying upload...")
                        continue
                    else:
                        raise RuntimeError(
                            "❌ YouTube API daily quota exceeded (10,000 units) and no alternative credentials available. "
                            "You can add client_secrets_2.json to the credentials folder or wait for tomorrow's quota reset."
                        ) from http_err
                else:
                    raise http_err

            finally:
                self.stop_sleep_prevention()

        raise RuntimeError("Failed to upload video after exhausting available credentials.")
