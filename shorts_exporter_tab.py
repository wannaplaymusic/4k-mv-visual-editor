import os
import re
import json
import logging
import subprocess
import cv2
import numpy as np

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QPushButton, QLabel,
    QTextEdit, QLineEdit, QComboBox, QProgressBar, QCheckBox,
    QGroupBox, QScrollArea, QMessageBox, QFileDialog,
    QListWidget
)
from PyQt6.QtCore import QThread, pyqtSignal

from audio_analyzer import AudioBeatDetector

logger = logging.getLogger("StandaloneInjector.ShortsExporter")

def setup_exporter_logger():
    workspace_dir = os.path.dirname(os.path.abspath(__file__))
    log_dir = os.path.join(workspace_dir, "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, "shorts_exporter.log")
    
    if not logger.handlers:
        file_handler = logging.FileHandler(log_file, mode="a", encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        formatter = logging.Formatter(
            "[%(asctime)s] [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        logger.setLevel(logging.DEBUG)

setup_exporter_logger()

def get_ffmpeg_path():
    paths = ['/opt/homebrew/bin/ffmpeg', '/usr/local/bin/ffmpeg', 'ffmpeg']
    for p in paths:
        try:
            subprocess.run([p, "-version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return p
        except FileNotFoundError:
            continue
    return 'ffmpeg'

class RenderLogParser:
    @staticmethod
    def parse_credits_file(credits_path):
        """Parse *_credits.txt to extract visual modules attribution info."""
        credits = []
        if not credits_path or not os.path.exists(credits_path):
            return credits
        try:
            with open(credits_path, 'r', encoding='utf-8') as f:
                text = f.read()
            items = re.split(r'\[\d+\]', text)
            for it in items[1:]:
                lines = [l.strip() for l in it.strip().split('\n') if l.strip()]
                if not lines:
                    continue
                first_line = lines[0]
                name = 'Visual'
                author = 'Unknown'
                m = re.search(r'\"([^\"]+)\"\s+by\s+(.+)', first_line)
                if m:
                    name = m.group(1)
                    author = m.group(2)
                
                orig_name = None
                orig_author = None
                orig_url = ''
                lic = 'Creative Commons'
                
                for l in lines[1:]:
                    if 'Inspired by original sketch:' in l:
                        m2 = re.search(r'\"([^\"]+)\"\s+by\s+(.+)', l)
                        if m2:
                            orig_name = m2.group(1)
                            orig_author = m2.group(2)
                    elif 'Original Link:' in l or 'Link:' in l:
                        orig_url = l.split(':', 1)[1].strip()
                    elif 'Licensed under:' in l or 'License:' in l:
                        lic = l.split(':', 1)[1].strip()
                
                credits.append({
                    'index': len(credits),
                    'name': name,
                    'author': author,
                    'inspired_by': f'"{orig_name}" by {orig_author}' if orig_name and orig_author else None,
                    'url': orig_url,
                    'license': lic
                })
        except Exception as e:
            logger.warning(f"讀取 credits 檔案失敗 {credits_path}: {e}")
        return credits

    @staticmethod
    def parse_social_file(social_path):
        """Parse *_social.txt to extract official YouTube URL, Apple Music URL, genre, BPM, etc."""
        info = {'youtube_url': '', 'apple_music_url': '', 'genre': '', 'bpm': ''}
        if not social_path or not os.path.exists(social_path):
            return info
        try:
            with open(social_path, 'r', encoding='utf-8') as f:
                text = f.read()
            m_yt = re.search(r'👉 YouTube:\s*(https?://[^\s\n]+)', text)
            if m_yt:
                info['youtube_url'] = m_yt.group(1).strip()
            m_apple = re.search(r'👉 Apple Music:\s*(https?://[^\s\n]+)', text)
            if m_apple:
                info['apple_music_url'] = m_apple.group(1).strip()
            m_genre = re.search(r'Genre:\s*(.+)', text)
            if m_genre:
                info['genre'] = m_genre.group(1).strip()
            m_bpm = re.search(r'BPM:\s*(.+)', text)
            if m_bpm:
                info['bpm'] = m_bpm.group(1).strip()
        except Exception as e:
            logger.warning(f"讀取 social 檔案失敗 {social_path}: {e}")
        return info

    @staticmethod
    def parse_render_log(log_path):
        if not log_path or not os.path.exists(log_path):
            return None
        
        try:
            with open(log_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            # Strategy 1: Find JSON metadata marker and parse the JSON on the next line
            marker = "=== RENDER_METADATA_JSON ==="
            json_metadata = None
            for i, line in enumerate(lines):
                if marker in line:
                    # The JSON is on the next line, after the logging timestamp/level prefix
                    if i + 1 < len(lines):
                        json_line = lines[i + 1].strip()
                        json_match = re.search(r'\{.*\}', json_line)
                        if json_match:
                            try:
                                json_metadata = json.loads(json_match.group())
                            except json.JSONDecodeError as e:
                                logger.error(f"JSON 解析失敗 {log_path}: {e}")
            
            result = json_metadata if json_metadata else {
                "bpm": 120.0,
                "duration": 0.0,
                "storyboard": [],
                "genre": "Unknown",
                "resolution": "1920x1080",
                "fps": 30,
                "audio_path": "",
                "visual_credits": [],
                "storyboard_visual_map": [],
                "youtube_url": "",
                "apple_music_url": ""
            }
            
            if not json_metadata:
                content = ''.join(lines)
                bpm_match = re.search(r'BPM[=:]\s*([\d.]+)', content, re.IGNORECASE)
                if bpm_match:
                    result["bpm"] = float(bpm_match.group(1))
                
                res_match = re.search(r'(\d{3,4})x(\d{3,4})@(\d+)fps', content)
                if res_match:
                    result["resolution"] = f"{res_match.group(1)}x{res_match.group(2)}"
                    result["fps"] = int(res_match.group(3))
                
                frames_match = re.search(r'總幀數[=:]\s*(\d+)', content)
                if frames_match and result["fps"] > 0:
                    result["duration"] = int(frames_match.group(1)) / result["fps"]
                
                output_match = re.search(r'輸出:\s*(.+\.mp4)', content)
                if output_match:
                    mp4_path = output_match.group(1).strip()
                    base = os.path.splitext(mp4_path)[0]
                    for ext in ['.mp3', '.wav', '.m4a', '.flac']:
                        if os.path.exists(base + ext):
                            result["audio_path"] = base + ext
                            break
            
            # Always ensure visual_credits, youtube_url, apple_music_url are filled from sibling files if missing
            log_dir = os.path.dirname(log_path)
            log_base = os.path.basename(log_path)
            if "_render.log" in log_base:
                base_name = log_base.replace("_render.log", "")
            else:
                base_name = os.path.splitext(log_base)[0]
                
            if not result.get("visual_credits"):
                credits_path = os.path.join(log_dir, f"{base_name}_credits.txt")
                if os.path.exists(credits_path):
                    result["visual_credits"] = RenderLogParser.parse_credits_file(credits_path)
                    
            if not result.get("youtube_url") or not result.get("apple_music_url"):
                social_path = os.path.join(log_dir, f"{base_name}_social.txt")
                if os.path.exists(social_path):
                    soc_info = RenderLogParser.parse_social_file(social_path)
                    if soc_info.get("youtube_url") and not result.get("youtube_url"):
                        result["youtube_url"] = soc_info["youtube_url"]
                    if soc_info.get("apple_music_url") and not result.get("apple_music_url"):
                        result["apple_music_url"] = soc_info["apple_music_url"]
            
            return result if result.get("duration", 0) > 0 or json_metadata else None
        except Exception as e:
            logger.error(f"讀取 {log_path} 失敗: {e}")
            return None

class HighlightAnalyzer:
    @staticmethod
    def analyze_track(video_path, render_log_path=None, num_clips=3, clip_duration=60):
        metadata = None
        if render_log_path and os.path.exists(render_log_path):
            metadata = RenderLogParser.parse_render_log(render_log_path)
            
        storyboard = []
        filter_dynamics = None
        if metadata and "storyboard" in metadata and metadata["storyboard"]:
            storyboard = metadata["storyboard"]
        else:
            base_name = os.path.splitext(os.path.basename(video_path))[0]
            detector = AudioBeatDetector()
            analysis = None
            
            # 優先搜尋全域快取 (避免重複耗時分析)
            if os.path.exists(detector.cache_dir):
                for npz_file in os.listdir(detector.cache_dir):
                    if npz_file.startswith("audio_v10_") and npz_file.endswith(".npz"):
                        full_npz = os.path.join(detector.cache_dir, npz_file)
                        try:
                            c = np.load(full_npz, allow_pickle=True)['result'].item()
                            c_path = c.get('audio_path', '')
                            if base_name in os.path.basename(c_path):
                                analysis = c
                                logger.info(f"⚡ [Global Cache Hit] 命中既有高保真音訊分析快取: {npz_file}")
                                break
                        except Exception:
                            pass
                            
            if analysis:
                storyboard = analysis.get("storyboard", [])
                filter_dynamics = analysis.get("filter_dynamics")
            else:
                logger.info(f"無有效快取，提取音訊分析: {video_path}")
                base_temp_wav = os.path.splitext(video_path)[0] + ".temp.wav"
                temp_wav = video_path + ".temp.wav"
                if os.path.exists(base_temp_wav):
                    target_wav = base_temp_wav
                    cleanup_wav = False
                elif os.path.exists(temp_wav):
                    target_wav = temp_wav
                    cleanup_wav = False
                else:
                    target_wav = temp_wav
                    cleanup_wav = True
                    ffmpeg_path = get_ffmpeg_path()
                    cmd = [ffmpeg_path, "-y", "-i", video_path, "-vn", "-ac", "1", "-ar", "22050", "-f", "wav", target_wav]
                    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
                
                try:
                    if os.path.exists(target_wav) and os.path.getsize(target_wav) > 0:
                        analysis = detector.analyze(target_wav, genre='Auto (自動偵測)')
                        storyboard = analysis.get("storyboard", [])
                        filter_dynamics = analysis.get("filter_dynamics")
                    else:
                        logger.error(f"音訊提取失敗或產生空檔案: {target_wav}")
                except Exception as e:
                    logger.error(f"音訊分析失敗: {e}")
                
                if cleanup_wav and os.path.exists(target_wav):
                    try:
                        os.remove(target_wav)
                    except Exception:
                        pass
                
        weights = {
            "Drop": 1.0, "Chorus": 0.9, "Build-up": 0.7, 
            "Verse": 0.4, "Bridge": 0.3, "Intro": 0.1, "Outro": 0.1
        }
        
        times_arr = None
        energy_arr = None
        if filter_dynamics and "times" in filter_dynamics and "total_energy" in filter_dynamics:
            times_arr = np.array(filter_dynamics["times"])
            energy_arr = np.array(filter_dynamics["total_energy"])

        scored_sections = []
        for sec in storyboard:
            sec_name = sec.get("section", "Verse")
            weight = weights.get(sec_name, 0.4)
            start = sec.get("start", 0.0)
            end = sec.get("end", 0.0)
            dur = end - start
            
            duration_factor = 1.0 if dur >= 15 else 0.5
            
            climax_start = start
            peak_energy = 0.0
            if times_arr is not None and energy_arr is not None and len(times_arr) > 1:
                mask = (times_arr >= start) & (times_arr <= end)
                sub_times = times_arr[mask]
                sub_energy = energy_arr[mask]
                dt = times_arr[1] - times_arr[0]
                w_len = int(clip_duration / dt)
                if len(sub_energy) >= w_len and w_len > 0:
                    roll_e = np.convolve(sub_energy, np.ones(w_len)/w_len, mode='valid')
                    best_local_idx = int(np.argmax(roll_e))
                    climax_start = float(sub_times[best_local_idx])
                    peak_energy = float(roll_e[best_local_idx])
                elif len(sub_energy) > 0:
                    peak_energy = float(np.mean(sub_energy))
                    climax_start = max(0.0, min(start, float(times_arr[-1]) - clip_duration))

            score = (weight * 0.4 + peak_energy * 0.6) * duration_factor if peak_energy > 0 else weight * duration_factor
            
            scored_sections.append({
                "start": climax_start,
                "end": climax_start + clip_duration,
                "section": sec_name,
                "score": score,
                "peak_energy": peak_energy
            })
            
        scored_sections.sort(key=lambda x: x["score"], reverse=True)
        
        selected = []
        for sec in scored_sections:
            if len(selected) >= num_clips:
                break
                
            valid = True
            for sel in selected:
                if abs(sec["start"] - sel["start"]) < 60.0:
                    valid = False
                    break
            
            if valid:
                selected.append(sec)

        # 若需要更多片段 (如長曲目或 num_clips > 結構分鏡數)，自能量動態連續波峰中補足
        if len(selected) < num_clips and times_arr is not None and energy_arr is not None and len(times_arr) > 1:
            dt = times_arr[1] - times_arr[0]
            w_len = int(clip_duration / dt)
            if w_len > 0 and len(energy_arr) >= w_len:
                roll_e = np.convolve(energy_arr, np.ones(w_len) / w_len, mode='valid')
                roll_times = times_arr[:len(roll_e)]
                sorted_roll_idx = np.argsort(roll_e)[::-1]
                min_sep = 120.0 if float(times_arr[-1]) > 1800 else 60.0
                for r_idx in sorted_roll_idx:
                    if len(selected) >= num_clips:
                        break
                    t = float(roll_times[r_idx])
                    if t + clip_duration > times_arr[-1]:
                        continue
                    if any(abs(t - s['start']) < min_sep for s in selected):
                        continue
                    sec_name = "Bridge"
                    for sb in storyboard:
                        if sb.get("start", 0) <= t <= sb.get("end", 0):
                            sec_name = sb.get("section", "Bridge")
                            break
                    selected.append({
                        "start": round(t, 2),
                        "end": round(t + clip_duration, 2),
                        "section": sec_name,
                        "score": float(roll_e[r_idx]),
                        "peak_energy": float(roll_e[r_idx])
                    })
                
        selected.sort(key=lambda x: x["start"])
        
        cap = cv2.VideoCapture(video_path)
        final_clips = []
        
        for i, clip in enumerate(selected):
            clip_dict = {
                "index": i + 1,
                "start": clip["start"],
                "end": clip["start"] + clip_duration,
                "section": clip["section"],
                "score": clip["score"]
            }
            
            frames_to_check = [clip_dict["start"] + 1.0, clip_dict["start"] + clip_duration/2]
            variances = []
            for t in frames_to_check:
                cap.set(cv2.CAP_PROP_POS_MSEC, int(t * 1000))
                ret, frame = cap.read()
                if ret:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    variances.append(np.var(gray))
            
            if variances and np.mean(variances) < 500:
                logger.warning(f"偵測到靜態畫面於 {clip_dict['start']}s")
                clip_dict["static"] = True
            else:
                clip_dict["static"] = False
                
            final_clips.append(clip_dict)
            
        cap.release()
        return final_clips, metadata


class FolderScanWorker(QThread):
    scan_complete = pyqtSignal(list)
    progress_update = pyqtSignal(str)

    def __init__(self, folder_path):
        super().__init__()
        self.folder_path = folder_path

    def run(self):
        self.progress_update.emit(f"開始掃描資料夾: {self.folder_path}")
        results = []
        
        try:
            for root, dirs, files in os.walk(self.folder_path):
                # Skip exported shorts directories
                dirs[:] = [d for d in dirs if d.lower() not in ["short", "shorts", ".git", ".cache", ".tmp"]]
                
                for file in files:
                    if file.startswith("."):
                        continue
                    if file.lower().endswith((".mp4", ".mov", ".mkv")):
                        # Skip files that are themselves exported shorts (e.g. Song_short_01.mp4)
                        if re.search(r'_short_\d+\.(mp4|mov|mkv)$', file, re.IGNORECASE):
                            continue
                            
                        video_path = os.path.join(root, file)
                        base_name = os.path.splitext(file)[0]
                        
                        log_path = os.path.join(root, f"{base_name}_render.log")
                        if not os.path.exists(log_path):
                            log_path = None
                            
                        results.append({
                            "video_path": video_path,
                            "render_log": log_path,
                            "name": base_name
                        })
                        
            self.progress_update.emit(f"掃描完成，找到 {len(results)} 個影片。")
            self.scan_complete.emit(results)
        except Exception as e:
            logger.error(f"掃描失敗: {e}", exc_info=True)
            self.progress_update.emit(f"掃描失敗: {e}")
            self.scan_complete.emit([])


class HighlightAnalysisWorker(QThread):
    progress_update = pyqtSignal(str, int)
    analysis_complete = pyqtSignal(dict)

    def __init__(self, tracks, num_clips, clip_duration, cache_dir=None):
        super().__init__()
        self.tracks = tracks
        self.num_clips = num_clips
        self.clip_duration = clip_duration
        self.cache_dir = cache_dir
        self._is_running = True
        self.cache_file = os.path.join(self.cache_dir, ".shorts_analysis_cache.json") if self.cache_dir else None

    def stop(self):
        self._is_running = False

    def load_cache(self):
        if self.cache_file and os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"讀取分析快取失敗: {e}")
        return {}

    def save_cache(self, results):
        if self.cache_file:
            try:
                temp_file = self.cache_file + ".tmp"
                with open(temp_file, "w", encoding="utf-8") as f:
                    json.dump(results, f, ensure_ascii=False, indent=2)
                os.replace(temp_file, self.cache_file)
            except Exception as e:
                logger.warning(f"儲存分析快取失敗: {e}")

    def run(self):
        results = self.load_cache()
        total_tracks = len(self.tracks)
        cached_count = sum(1 for t in self.tracks if t["name"] in results and len(results[t["name"]].get("clips", [])) > 0)
        
        if cached_count > 0:
            self.progress_update.emit(f"🔄 偵測到歷史分析快取，已載入 {cached_count}/{total_tracks} 首曲目...", int((cached_count / total_tracks) * 100))
        
        for i, track in enumerate(self.tracks):
            if not self._is_running:
                break
                
            track_name = track["name"]
            
            # Check if this track was already analyzed and has valid clips
            if track_name in results and len(results[track_name].get("clips", [])) > 0:
                pct = int(((i + 1) / total_tracks) * 100)
                self.progress_update.emit(f"⚡ [已快取跳過] ({i+1}/{total_tracks}): {track_name}", pct)
                continue
                
            pct = int(((i + 1) / total_tracks) * 100)
            self.progress_update.emit(f"正在分析 ({i+1}/{total_tracks}): {track_name}", pct)
            try:
                clips, metadata = HighlightAnalyzer.analyze_track(
                    track["video_path"], 
                    track["render_log"],
                    self.num_clips,
                    self.clip_duration
                )
                results[track_name] = {
                    "video_path": track["video_path"],
                    "clips": clips,
                    "metadata": metadata
                }
                # Save checkpoint immediately after each track is analyzed
                self.save_cache(results)
            except Exception as e:
                logger.error(f"分析 {track_name} 失敗: {e}", exc_info=True)
                
        self.progress_update.emit("AI 分析完成。", 100)
        self.analysis_complete.emit(results)


class ShortsExportWorker(QThread):
    progress_update = pyqtSignal(str, int)
    export_complete = pyqtSignal(bool)
    single_clip_done = pyqtSignal(str)

    def __init__(self, analysis_results, output_dir, delogo_box=None):
        super().__init__()
        self.analysis_results = analysis_results
        self.output_dir = output_dir
        self.delogo_box = delogo_box
        self._is_running = True
        self._ffmpeg_proc = None

    def is_valid_mp4(self, file_path):
        """Check if output mp4 exists and is not corrupt/empty (at least 100KB)."""
        if not os.path.exists(file_path):
            return False
        try:
            if os.path.getsize(file_path) < 100 * 1024:
                return False
            # Quick check with cv2
            cap = cv2.VideoCapture(file_path)
            if not cap.isOpened():
                cap.release()
                return False
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            cap.release()
            return frame_count > 0
        except Exception:
            return False

    def run(self):
        ffmpeg_path = get_ffmpeg_path()
        os.makedirs(self.output_dir, exist_ok=True)
        
        total_clips = sum(len(track_data["clips"]) for track_data in self.analysis_results.values())
        processed_clips = 0
        
        # Check for macOS videotoolbox
        hw_accel = ""
        try:
            output = subprocess.check_output([ffmpeg_path, "-encoders"], text=True)
            if "h264_videotoolbox" in output:
                hw_accel = "h264_videotoolbox"
            else:
                hw_accel = "libx264"
        except Exception:
            hw_accel = "libx264"
            
        for track_name, track_data in self.analysis_results.items():
            if not self._is_running:
                break
                
            video_path = track_data["video_path"]
            clips = track_data["clips"]
            metadata = track_data.get("metadata")
            
            for clip in clips:
                if not self._is_running:
                    break
                    
                start = clip["start"]
                dur = clip["end"] - clip["start"]
                idx = clip["index"]
                
                out_name = f"{track_name}_short_{idx:02d}.mp4"
                out_path = os.path.join(self.output_dir, out_name)
                
                # Check for existing valid export (Resume/續傳功能)
                if self.is_valid_mp4(out_path):
                    processed_clips += 1
                    pct = int((processed_clips / total_clips) * 100) if total_clips > 0 else 100
                    self.progress_update.emit(f"⚡ [已存在跳過] {out_name}", pct)
                    continue
                
                # Temp file to ensure atomic write on completion
                temp_out_path = os.path.join(self.output_dir, f".tmp_{out_name}")
                if os.path.exists(temp_out_path):
                    try:
                        os.remove(temp_out_path)
                    except Exception:
                        pass
                
                pct = int((processed_clips / total_clips) * 100) if total_clips > 0 else 0
                self.progress_update.emit(f"🎬 正在匯出: {out_name}", pct)
                
                vf_filter = "crop='min(iw,ih*9/16):ih:(iw-min(iw,ih*9/16))/2:0',scale=1080:1920"
                if self.delogo_box:
                    dx = self.delogo_box.get("x", 110)
                    dy = self.delogo_box.get("y", 1680)
                    dw = self.delogo_box.get("w", 790)
                    dh = self.delogo_box.get("h", 120)
                    vf_filter += f",delogo=x={dx}:y={dy}:w={dw}:h={dh}"

                cmd = [
                    ffmpeg_path, "-y",
                    "-ss", str(start),
                    "-i", video_path,
                    "-t", str(dur),
                    "-vf", vf_filter,
                    "-c:v", hw_accel,
                    "-b:v", "8M",
                    "-c:a", "aac",
                    "-b:a", "192k",
                    temp_out_path
                ]
                
                try:
                    self._ffmpeg_proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                    _, stderr_bytes = self._ffmpeg_proc.communicate(timeout=300)
                    ret_code = self._ffmpeg_proc.returncode
                    self._ffmpeg_proc = None
                    if not self._is_running:
                        if os.path.exists(temp_out_path):
                            try:
                                os.remove(temp_out_path)
                            except Exception:
                                pass
                        break
                    if ret_code == 0 and self.is_valid_mp4(temp_out_path):
                        os.replace(temp_out_path, out_path)
                        processed_clips += 1
                        self.single_clip_done.emit(out_name)
                    else:
                        stderr_str = stderr_bytes.decode("utf-8", errors="replace") if stderr_bytes else ""
                        err_tail = stderr_str.strip().splitlines()[-3:] if stderr_str else []
                        err_detail = " | ".join(err_tail)
                        logger.error(f"FFmpeg 匯出失敗或檔案損毀: {out_name} (錯誤: {err_detail})")
                        if os.path.exists(temp_out_path):
                            os.remove(temp_out_path)
                except subprocess.TimeoutExpired:
                    if self._ffmpeg_proc:
                        try:
                            self._ffmpeg_proc.kill()
                            self._ffmpeg_proc.wait(timeout=2)
                        except Exception:
                            pass
                        self._ffmpeg_proc = None
                    logger.error(f"FFmpeg 匯出超時 (超過 300 秒): {out_name}")
                    if os.path.exists(temp_out_path):
                        try:
                            os.remove(temp_out_path)
                        except Exception:
                            pass
                except Exception as e:
                    self._ffmpeg_proc = None
                    logger.error(f"FFmpeg 錯誤 {out_name}: {e}")
                    if os.path.exists(temp_out_path):
                        try:
                            os.remove(temp_out_path)
                        except Exception:
                            pass
            
            # Generate social text with visual credits
            self.generate_shorts_social_text(track_name, clips, self.output_dir, metadata)
            
        if self._is_running:
            self.progress_update.emit("批次匯出完成", 100)
            self.export_complete.emit(True)
        else:
            self.progress_update.emit("匯出已中止（已保留進度，下次重啟將自動續傳）", int((processed_clips / total_clips) * 100) if total_clips > 0 else 0)

    def stop(self):
        self._is_running = False
        proc = self._ffmpeg_proc
        if proc and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def generate_shorts_social_text(self, track_name, clips, output_dir, metadata=None):
        text_path = os.path.join(output_dir, f"{track_name}_shorts_social.txt")
        
        # Parse artist/song from track name (e.g., "PoHan - Neon Dreams")
        artist = "PoHan"
        song = track_name
        if " - " in track_name:
            parts = track_name.split(" - ", 1)
            if parts[0].strip().upper() in ["POHAN", "POHAN528"]:
                song = parts[1].strip()
            else:
                song = parts[1].strip()
        
        clean_song = re.sub(r'[^\w]', '', song)
        clean_artist = "PoHan"
        
        # Extract visual credits and storyboard-visual mapping from metadata
        visual_credits = []
        storyboard_visual_map = []
        youtube_url = "https://www.youtube.com/@pohan528"
        apple_music_url = ""
        
        if metadata:
            visual_credits = metadata.get("visual_credits", [])
            storyboard_visual_map = metadata.get("storyboard_visual_map", [])
            if metadata.get("youtube_url"):
                youtube_url = metadata["youtube_url"]
            if metadata.get("apple_music_url"):
                apple_music_url = metadata["apple_music_url"]
        
        # Fallback: search for *_credits.txt and *_social.txt in video directories
        if not visual_credits or not apple_music_url or youtube_url == "https://www.youtube.com/@pohan528":
            search_dirs = []
            # First check this specific track's own directory
            curr_track_data = self.analysis_results.get(track_name, {})
            curr_vpath = curr_track_data.get("video_path", "")
            if curr_vpath and os.path.exists(curr_vpath):
                search_dirs.append(os.path.dirname(curr_vpath))
                search_dirs.append(os.path.dirname(os.path.dirname(curr_vpath)))
                
            for track_data in self.analysis_results.values():
                vpath = track_data.get("video_path", "")
                if vpath and os.path.exists(vpath):
                    d = os.path.dirname(vpath)
                    if d not in search_dirs:
                        search_dirs.append(d)
            
            for sdir in search_dirs:
                if not os.path.exists(sdir):
                    continue
                cand_cred = os.path.join(sdir, f"{track_name}_credits.txt")
                if os.path.exists(cand_cred) and not visual_credits:
                    visual_credits = RenderLogParser.parse_credits_file(cand_cred)
                cand_soc = os.path.join(sdir, f"{track_name}_social.txt")
                if os.path.exists(cand_soc):
                    soc_info = RenderLogParser.parse_social_file(cand_soc)
                    if soc_info.get("youtube_url") and youtube_url == "https://www.youtube.com/@pohan528":
                        youtube_url = soc_info["youtube_url"]
                    if soc_info.get("apple_music_url") and not apple_music_url:
                        apple_music_url = soc_info["apple_music_url"]
        
        def get_clip_visual_credits(clip_idx, clip_start, clip_end):
            """Find which visual modules appear during this clip's time range."""
            if not visual_credits:
                return []
            
            if storyboard_visual_map:
                seen_indices = set()
                for seg in storyboard_visual_map:
                    seg_start = seg.get("start", 0)
                    seg_end = seg.get("end", 0)
                    vis_idx = seg.get("visual_index", -1)
                    if seg_end > clip_start and seg_start < clip_end and vis_idx >= 0:
                        seen_indices.add(vis_idx)
                
                matched = [c for c in visual_credits if c.get("index") in seen_indices]
                if matched:
                    return matched

            # Smart distribute: if no storyboard map, distribute visual credits across clips
            if len(visual_credits) <= len(clips):
                target_idx = (clip_idx - 1) % len(visual_credits)
                return [visual_credits[target_idx]]
            else:
                # E.g. 10 credits across 3 clips: give 2-3 credits per clip
                chunk_size = max(1, len(visual_credits) // len(clips))
                start_i = (clip_idx - 1) * chunk_size
                end_i = start_i + chunk_size if clip_idx < len(clips) else len(visual_credits)
                return visual_credits[start_i:end_i]
        
        lines = [
            "======================================================================",
            f"📱 YOUTUBE SHORTS BATCH EXPORT — {track_name}",
            "======================================================================",
            f"Track: {song}",
            f"Artist: {artist}",
            f"Clips: {len(clips)}",
            "======================================================================",
            "",
        ]
        
        for clip in clips:
            dur = clip['end'] - clip['start']
            
            # Get visual credits for this specific clip's time range
            clip_credits = get_clip_visual_credits(clip['index'], clip['start'], clip['end'])
            
            # Smart Title Generation with <= 100 character guarantee
            from youtube_uploader_engine import MetadataParser
            raw_shorts_title = f"{song} - {artist} | 4K Audio-Reactive p5.js Visualizer 🔥 #shorts #p5js #visualizer"
            safe_shorts_title, _ = MetadataParser.smart_truncate_title(raw_shorts_title, 100)

            clip_desc_lines = [
                f"--- [Clip {clip['index']}] ({dur:.0f}s) ---",
                "",
                "【YouTube Shorts Title】",
                safe_shorts_title,
                "",
                "【YouTube Shorts Description】",
                f"Experience the immersive 4K audio-reactive generative art powered by p5.js! 🎧✨",
                "",
                "🎧 Listen & Stream:",
            ]
            if youtube_url and "unknown" not in youtube_url.lower() and "youtube.com/@" not in youtube_url:
                clip_desc_lines.append(f"👉 YouTube (Full MV): {youtube_url}")
            else:
                clip_desc_lines.append("👉 YouTube: https://www.youtube.com/@pohan528")
                
            if apple_music_url and "unknown" not in apple_music_url.lower():
                clip_desc_lines.append(f"👉 Apple Music: {apple_music_url}")
                
            clip_desc_lines.append("")
            lines.extend(clip_desc_lines)
            
            # Per-clip visual credits (only modules appearing in this clip)
            if clip_credits:
                lines.append("🎨 【Visual Credits & Licensing】")
                for credit in clip_credits:
                    name = credit.get("name", "Visual")
                    author = credit.get("author", "Unknown")
                    lic = credit.get("license") or "Creative Commons"
                    url = credit.get("url", "")
                    lines.append(f"  - Visual: \"{name}\" by {author}")
                    if credit.get("inspired_by"):
                        lines.append(f"    * Inspired by original sketch: {credit['inspired_by']}")
                    if url and url != "OpenProcessing" and url != "N/A":
                        lines.append(f"    * Link: {url}")
                    lines.append(f"    * License: {lic}")
                lines.append("  All visual elements are licensed under Creative Commons.")
                lines.append("  Please respect the licensing terms and credit the original authors.")
            else:
                lines.append("🎨 Visual licensing details can be found in the full MV description.")
            
            ig_yt_link = youtube_url if (youtube_url and "unknown" not in youtube_url.lower() and "youtube.com/@" not in youtube_url) else "https://www.youtube.com/@pohan528"
            ig_lines = [
                "",
                "【Instagram Reels Caption】",
                f"🎧 {song} - {artist} | Audio-Reactive p5.js Visualizer ✨",
                "Immerse yourself in precision audio-reactive generative visuals 🌊",
                f"👉 Watch Full 4K MV: {ig_yt_link}",
            ]
            if apple_music_url and "unknown" not in apple_music_url.lower():
                ig_lines.append(f"👉 Apple Music: {apple_music_url}")
            ig_lines.extend([
                "",
                "【TikTok Caption】",
                f"{song} - {artist} 🎧 4K Audio-Reactive p5.js Visualizer! 🤯✨ #p5js #audioreactive #visualizer #generativeart #creativecoding #shorts #fyp",
                "",
                "【Hashtags】",
                f"#shorts #p5js #AudioReactive #GenerativeArt #CreativeCoding #Visualizer #MusicVideo #{clean_song} #{clean_artist} #pohan528 #4KMV #VJLoop #edm #music #beat",
                "",
            ])
            lines.extend(ig_lines)
        
        lines.extend([
            "======================================================================",
            "⚖️ COPYRIGHT NOTICE",
            "All visual elements in this video are created using open-source",
            "sketches licensed under Creative Commons. Original authors are",
            "credited above for each clip. Please respect their licensing terms.",
            "For full credits and complete audiovisual experience, visit: https://www.youtube.com/@pohan528",
            "======================================================================",
            "",
            "Generated by 4K MV Visual Integration Editor — Shorts Batch Exporter",
            "======================================================================",
        ])
        
        try:
            with open(text_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            logger.info(f"社群文字已寫入: {text_path}")
        except Exception as e:
            logger.error(f"寫入 social text 失敗: {e}")


class ShortsExporterTab(QWidget):
    def __init__(self, parent_app=None):
        super().__init__()
        self.app = parent_app
        self.scanned_tracks = []
        self.analysis_results = {}
        
        self.scan_worker = None
        self.analyze_worker = None
        self.export_worker = None
        
        self.init_tab()

    def init_tab(self):
        if self.layout() is not None:
            return
            
        self.setStyleSheet("background-color: #0b0b0e; color: #f4f4f5;")
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(8)

        # Scroll Area
        scroll_area = QScrollArea(self)
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet("""
            QScrollArea { border: none; background-color: #0b0b0e; }
            QWidget { background-color: #0b0b0e; }
            QScrollBar:vertical { width: 8px; background: #121215; }
            QScrollBar::handle:vertical { background: #3f3f46; border-radius: 4px; }
            QScrollBar::handle:vertical:hover { background: #a855f7; }
        """)
        
        scroll_content = QWidget()
        layout = QVBoxLayout(scroll_content)
        layout.setSpacing(10)
        
        # Section 1: Folder Selection
        folder_group = QGroupBox("📁 資料夾選擇")
        folder_group.setStyleSheet("QGroupBox { border: 1px solid #27272a; border-radius: 6px; padding-top: 18px; font-weight: bold; }")
        folder_layout = QGridLayout(folder_group)
        
        self.src_folder_input = QLineEdit()
        self.src_folder_input.setStyleSheet("background-color: #18181b; border: 1px solid #27272a; padding: 4px;")
        src_btn = QPushButton("瀏覽來源...")
        src_btn.setStyleSheet("background-color: #3f3f46; padding: 4px 8px; border-radius: 4px;")
        src_btn.clicked.connect(self.browse_src_folder)
        
        self.out_folder_input = QLineEdit()
        self.out_folder_input.setStyleSheet("background-color: #18181b; border: 1px solid #27272a; padding: 4px;")
        out_btn = QPushButton("瀏覽匯出...")
        out_btn.setStyleSheet("background-color: #3f3f46; padding: 4px 8px; border-radius: 4px;")
        out_btn.clicked.connect(self.browse_out_folder)
        
        folder_layout.addWidget(QLabel("來源資料夾:"), 0, 0)
        folder_layout.addWidget(self.src_folder_input, 0, 1)
        folder_layout.addWidget(src_btn, 0, 2)
        folder_layout.addWidget(QLabel("輸出資料夾:"), 1, 0)
        folder_layout.addWidget(self.out_folder_input, 1, 1)
        folder_layout.addWidget(out_btn, 1, 2)
        
        layout.addWidget(folder_group)
        
        # Section 2: Scan Results
        scan_group = QGroupBox("📊 掃描結果")
        scan_group.setStyleSheet("QGroupBox { border: 1px solid #27272a; border-radius: 6px; padding-top: 18px; font-weight: bold; }")
        scan_layout = QVBoxLayout(scan_group)
        
        self.scan_count_label = QLabel("找到 0 首曲目 (0 有 render.log)")
        self.file_list = QListWidget()
        self.file_list.setStyleSheet("background-color: #18181b; border: 1px solid #27272a;")
        
        scan_layout.addWidget(self.scan_count_label)
        scan_layout.addWidget(self.file_list)
        layout.addWidget(scan_group)
        
        # Section 3: Configuration
        config_group = QGroupBox("⚙️ 匯出設定")
        config_group.setStyleSheet("QGroupBox { border: 1px solid #27272a; border-radius: 6px; padding-top: 18px; font-weight: bold; }")
        config_layout = QHBoxLayout(config_group)
        
        config_layout.addWidget(QLabel("Shorts 時長 (秒):"))
        self.duration_combo = QComboBox()
        self.duration_combo.addItems(["15", "30", "45", "60"])
        self.duration_combo.setCurrentText("60")
        self.duration_combo.setStyleSheet("background-color: #18181b; border: 1px solid #27272a; padding: 4px;")
        config_layout.addWidget(self.duration_combo)
        
        config_layout.addWidget(QLabel("每首擷取數量:"))
        self.clips_combo = QComboBox()
        self.clips_combo.addItems(["1", "2", "3", "4", "5", "6", "8", "10", "12"])
        self.clips_combo.setCurrentText("3")
        self.clips_combo.setStyleSheet("background-color: #18181b; border: 1px solid #27272a; padding: 4px;")
        config_layout.addWidget(self.clips_combo)
        
        self.ai_checkbox = QCheckBox("🤖 啟用 AI 導演分析")
        self.ai_checkbox.setStyleSheet("color: #c084fc;")
        config_layout.addWidget(self.ai_checkbox)
        config_layout.addStretch()
        
        layout.addWidget(config_group)
        
        # Section 4: Action Buttons
        btn_layout = QHBoxLayout()
        
        self.btn_scan = QPushButton("掃描資料夾")
        self.btn_scan.setStyleSheet("background-color: #0f1117; color: #00e676; border: 1px solid #00e676; padding: 8px 12px; border-radius: 2px; font-weight: 600;")
        self.btn_scan.clicked.connect(self.start_scan)
        
        self.btn_analyze = QPushButton("AI 分析高潮段")
        self.btn_analyze.setStyleSheet("background-color: #141720; color: #f2f4f8; border: 1px solid rgba(255,255,255,0.22); padding: 8px 12px; border-radius: 2px; font-weight: 600;")
        self.btn_analyze.clicked.connect(self.start_analysis)
        
        self.btn_export = QPushButton("批量匯出 Shorts")
        self.btn_export.setStyleSheet("background-color: #ffb800; color: #090a0d; border: 1px solid #ffb800; padding: 8px 12px; border-radius: 2px; font-weight: 700;")
        self.btn_export.clicked.connect(self.start_export)

        self.btn_gen_3dir_shorts = QPushButton("9:16 三方向封面")
        self.btn_gen_3dir_shorts.setStyleSheet("background-color: #141720; color: #ffb800; border: 1px solid #ffb800; padding: 8px 12px; border-radius: 2px; font-weight: 600;")
        self.btn_gen_3dir_shorts.clicked.connect(self.generate_shorts_three_direction_covers)
        
        self.btn_stop = QPushButton("中止")
        self.btn_stop.setStyleSheet("background-color: #2b1114; color: #ff3b30; border: 1px solid #ff3b30; padding: 8px 12px; border-radius: 2px; font-weight: 600;")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.stop_all)
        
        btn_layout.addWidget(self.btn_scan)
        btn_layout.addWidget(self.btn_analyze)
        btn_layout.addWidget(self.btn_export)
        btn_layout.addWidget(self.btn_gen_3dir_shorts)
        btn_layout.addWidget(self.btn_stop)
        
        layout.addLayout(btn_layout)
        
        # Section 5: Analysis Preview
        self.preview_text = QTextEdit()
        self.preview_text.setReadOnly(True)
        self.preview_text.setStyleSheet("background-color: #18181b; border: 1px solid #27272a; padding: 4px; font-family: monospace;")
        layout.addWidget(QLabel("👁️ 分析預覽:"))
        layout.addWidget(self.preview_text)
        
        # Section 6: Progress
        self.progress_bar = QProgressBar()
        self.progress_bar.setStyleSheet("""
            QProgressBar { background-color: #090a0d; border: 1px solid rgba(255,255,255,0.14); border-radius: 2px; text-align: center; color: #f2f4f8; }
            QProgressBar::chunk { background-color: #ffb800; width: 10px; }
        """)
        self.progress_label = QLabel("準備就緒")
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.progress_label)
        
        # Section 7: Console Log
        self.console_log = QTextEdit()
        self.console_log.setReadOnly(True)
        self.console_log.setStyleSheet("background-color: #000000; color: #a1a1aa; border: 1px solid #27272a; font-family: monospace;")
        layout.addWidget(QLabel("📝 系統日誌:"))
        layout.addWidget(self.console_log)
        
        scroll_area.setWidget(scroll_content)
        main_layout.addWidget(scroll_area)

        # Load persisted settings if available
        self.load_config()

    def get_config_path(self):
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "shorts_exporter_config.json")

    def load_config(self):
        cfg_file = self.get_config_path()
        if os.path.exists(cfg_file):
            try:
                with open(cfg_file, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                if cfg.get("src_folder"):
                    self.src_folder_input.setText(cfg["src_folder"])
                if cfg.get("out_folder"):
                    self.out_folder_input.setText(cfg["out_folder"])
                if cfg.get("duration"):
                    self.duration_combo.setCurrentText(str(cfg["duration"]))
                if cfg.get("num_clips"):
                    self.clips_combo.setCurrentText(str(cfg["num_clips"]))
                if "ai_director" in cfg:
                    self.ai_checkbox.setChecked(bool(cfg["ai_director"]))
            except Exception as e:
                logger.warning(f"讀取匯出設定檔失敗: {e}")

    def save_config(self):
        cfg = {
            "src_folder": self.src_folder_input.text().strip(),
            "out_folder": self.out_folder_input.text().strip(),
            "duration": self.duration_combo.currentText(),
            "num_clips": self.clips_combo.currentText(),
            "ai_director": self.ai_checkbox.isChecked()
        }
        try:
            with open(self.get_config_path(), "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"儲存匯出設定檔失敗: {e}")

    def log_to_console(self, msg):
        logger.info(msg)
        self.console_log.append(f"> {msg}")
        # Scroll to bottom
        scrollbar = self.console_log.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def browse_src_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "選擇來源資料夾")
        if folder:
            self.src_folder_input.setText(folder)
            self.save_config()

    def browse_out_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "選擇輸出資料夾")
        if folder:
            self.out_folder_input.setText(folder)
            self.save_config()

    def start_scan(self):
        src = self.src_folder_input.text().strip()
        if not src or not os.path.isdir(src):
            QMessageBox.warning(self, "錯誤", "請選擇有效的來源資料夾")
            return
            
        self.save_config()
        self.btn_scan.setEnabled(False)
        self.log_to_console(f"開始掃描: {src}")
        
        self.scan_worker = FolderScanWorker(src)
        self.scan_worker.progress_update.connect(self.log_to_console)
        self.scan_worker.scan_complete.connect(self.on_scan_complete)
        self.scan_worker.start()

    def on_scan_complete(self, results):
        self.btn_scan.setEnabled(True)
        self.scanned_tracks = results
        self.file_list.clear()
        
        log_count = 0
        for item in results:
            has_log = item['render_log'] is not None
            if has_log:
                log_count += 1
                icon = "✅"
            else:
                icon = "⚠️"
            self.file_list.addItem(f"{icon} {item['name']}")
            
        self.scan_count_label.setText(f"找到 {len(results)} 首曲目 ({log_count} 有 render.log)")
        self.log_to_console("掃描完成。")
        
        # Auto-load existing analysis cache if available (重啟無縫接軌，無需重新分析)
        src = self.src_folder_input.text().strip()
        cache_file = os.path.join(src, ".shorts_analysis_cache.json") if src else None
        if cache_file and os.path.exists(cache_file):
            try:
                with open(cache_file, "r", encoding="utf-8") as f:
                    cached_results = json.load(f)
                if cached_results:
                    self.analysis_results = cached_results
                    self.preview_text.clear()
                    for name, data in cached_results.items():
                        self.preview_text.append(f"🎵 {name}")
                        for clip in data.get("clips", []):
                            self.preview_text.append(f"  Clip {clip.get('index', 1)}: {clip.get('start', 0):.1f} - {clip.get('end', 0):.1f} ({clip.get('section', 'Clip')}, Energy: {clip.get('score', 0.5):.2f})")
                        self.preview_text.append("")
                    self.progress_bar.setValue(100)
                    self.progress_label.setText(f"已自動載入歷史分析快取 ({len(cached_results)} 首曲目，可直接匯出)")
                    self.log_to_console(f"⚡ 已自動從快取載入 {len(cached_results)} 首曲目的分析結果，您可以直接點擊「🚀 批量匯出 Shorts」！")
                    self.btn_export.setEnabled(True)
            except Exception as e:
                logger.warning(f"自動讀取快取失敗: {e}")

    def start_analysis(self):
        if not self.scanned_tracks:
            QMessageBox.warning(self, "錯誤", "請先掃描資料夾並確認有影片檔案。")
            return
            
        try:
            num_clips = int(self.clips_combo.currentText())
            clip_dur = int(self.duration_combo.currentText())
        except ValueError:
            return
            
        self.btn_scan.setEnabled(False)
        self.btn_analyze.setEnabled(False)
        self.btn_export.setEnabled(False)
        self.btn_stop.setEnabled(True)
        
        self.progress_bar.setValue(0)
        self.progress_label.setText("正在分析高潮段...")
        
        src_dir = self.src_folder_input.text().strip()
        self.analyze_worker = HighlightAnalysisWorker(self.scanned_tracks, num_clips, clip_dur, cache_dir=src_dir)
        self.analyze_worker.progress_update.connect(self.update_progress_label)
        self.analyze_worker.analysis_complete.connect(self.on_analysis_complete)
        self.analyze_worker.start()

    def update_progress_label(self, msg, pct=None):
        self.progress_label.setText(msg)
        self.log_to_console(msg)
        if pct is not None:
            self.progress_bar.setValue(pct)

    def on_analysis_complete(self, results):
        self.btn_scan.setEnabled(True)
        self.btn_analyze.setEnabled(True)
        self.btn_export.setEnabled(True)
        self.btn_stop.setEnabled(False)
        
        self.analysis_results = results
        self.preview_text.clear()
        
        for name, data in results.items():
            self.preview_text.append(f"🎵 {name}")
            for clip in data["clips"]:
                self.preview_text.append(f"  Clip {clip['index']}: {clip['start']:.1f} - {clip['end']:.1f} ({clip['section']}, Energy: {clip['score']:.2f})")
            self.preview_text.append("")
            
        self.progress_bar.setValue(100)
        self.progress_label.setText("分析完成。")

    def start_export(self):
        if not self.analysis_results:
            QMessageBox.warning(self, "錯誤", "請先進行 AI 分析。")
            return
            
        out_dir = self.out_folder_input.text().strip()
        if not out_dir:
            QMessageBox.warning(self, "錯誤", "請指定輸出資料夾。")
            return
            
        self.save_config()
        self.btn_scan.setEnabled(False)
        self.btn_analyze.setEnabled(False)
        self.btn_export.setEnabled(False)
        self.btn_stop.setEnabled(True)
        
        self.progress_bar.setValue(0)
        self.progress_label.setText("開始匯出...")
        self.log_to_console("開始批次匯出 Shorts...")
        
        self.export_worker = ShortsExportWorker(self.analysis_results, out_dir)
        self.export_worker.progress_update.connect(self.update_export_progress)
        self.export_worker.single_clip_done.connect(lambda name: self.log_to_console(f"成功匯出: {name}"))
        self.export_worker.export_complete.connect(self.on_export_complete)
        self.export_worker.start()

    def update_export_progress(self, msg, pct):
        self.progress_label.setText(msg)
        self.progress_bar.setValue(pct)
        if "已存在跳過" in msg or "正在匯出" in msg or "完成" in msg or "中止" in msg:
            self.log_to_console(msg)

    def on_export_complete(self, success):
        self.btn_scan.setEnabled(True)
        self.btn_analyze.setEnabled(True)
        self.btn_export.setEnabled(True)
        self.btn_stop.setEnabled(False)
        
        if success:
            QMessageBox.information(self, "完成", "批次匯出 Shorts 完成！")
            self.progress_label.setText("全部匯出完成")
            self.progress_bar.setValue(100)

    def stop_all(self):
        if self.analyze_worker and self.analyze_worker.isRunning():
            self.analyze_worker.stop()
            self.analyze_worker.wait(3000)
            if self.analyze_worker.isRunning():
                self.analyze_worker.terminate()
            
        if self.export_worker and self.export_worker.isRunning():
            self.export_worker.stop()
            self.export_worker.wait(3000)
            if self.export_worker.isRunning():
                self.export_worker.terminate()
            
        self.btn_scan.setEnabled(True)
        self.btn_analyze.setEnabled(True)
        self.btn_export.setEnabled(True)
        self.btn_stop.setEnabled(False)
        
        self.log_to_console("🛑 操作已由使用者中止（已儲存斷點進度，下次重啟/點擊將自動續傳）。")
        self.progress_label.setText("已中止（進度已保存）")

    def generate_shorts_three_direction_covers(self):
        """為當前選取或掃描到的曲目生成 9:16 垂直 Shorts 三方向門 Anti-Slop 封面"""
        try:
            from three_direction_cover_generator import ThreeDirectionCoverGenerator
            from PyQt6.QtGui import QDesktopServices
            from PyQt6.QtCore import QUrl
        except ImportError as e:
            QMessageBox.critical(self, "錯誤", f"無法載入封面生成模組: {e}")
            return

        selected_items = self.file_list.selectedItems()
        if selected_items:
            track_title = selected_items[0].text().split(" [")[0].strip()
        elif self.file_list.count() > 0:
            track_title = self.file_list.item(0).text().split(" [")[0].strip()
        else:
            track_title = "SAVAP 4K SHORTS MASTER"

        out_dir = self.out_folder_input.text().strip() or os.path.join(os.getcwd(), "render_output", "shorts_covers")
        os.makedirs(out_dir, exist_ok=True)

        suite = ThreeDirectionCoverGenerator.generate_three_directions_suite(
            track_title=track_title,
            output_dir=out_dir,
            subtitle="9:16 VERTICAL SHORTS // 4K UHD SOURCE",
            aspect="9:16"
        )
        self.log_to_console(f"已生成 9:16 Shorts 三方向門封面 ({track_title}): {suite['direction_board_html']}")
        if os.path.exists(suite["direction_board_html"]):
            QDesktopServices.openUrl(QUrl.fromLocalFile(suite["direction_board_html"]))
        QMessageBox.information(
            self,
            "9:16 三方向門生成完成",
            f"已為「{track_title}」產出 Swiss / Tarkovsky / Industrial 三款 1080×1920 垂直封面！"
        )
