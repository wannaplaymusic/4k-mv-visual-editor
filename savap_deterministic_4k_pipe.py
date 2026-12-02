"""
SAVAP (Surreal-AudioVisual Asset Pipeline) Deterministic 4K 60FPS Offline Pipe
依據 Google Antigravity SAVAP Technical Blueprint 第 10 頁設計：

1. Time-Step Hook: 確定性步進時鐘，解耦 Wall-Clock 實時依賴
2. Pixel Capture: 3840x2160 未壓縮 RGBA Frame Buffer
3. HW Pipe Stream: 零磁碟中介寫入 (Zero-disk write)，直接將 byte stream 推送至 FFmpeg stdin
4. Mux & Render: Apple Silicon VideoToolbox / NVIDIA NVENC 硬體加速編碼
"""

import os
import sys
import time
import shutil
import subprocess
import threading
import collections
import logging
from typing import Optional, Tuple, Callable
import numpy as np

logger = logging.getLogger("SAVAP.Deterministic4KPipe")


def _generate_blue_noise_tile(size: int = 256, seed: int = 2026) -> np.ndarray:
    """
    生成確定性週期藍噪聲 LUT (Spectral High-Pass Rank-Uniform Blue Noise Tile)：
    透過 2D FFT 高通濾波消除低頻團聚，並執行等分位均勻化 (Rank Equalization) 映射至 [-0.5, 0.5]，
    以極低啟動延遲 (<10ms) 取代白噪聲假藍噪聲，徹底消除暗部大氣漸層色帶。
    """
    rng = np.random.RandomState(seed)
    white = rng.randn(size, size).astype(np.float32)
    freqs = np.fft.fftfreq(size)
    fy, fx = np.meshgrid(freqs, freqs, indexing="ij")
    radius = np.sqrt(fx * fx + fy * fy)
    # 高通濾波器：抑制低頻能量，僅保留高頻藍噪聲特徵
    hp_mask = 1.0 - np.exp(-(radius * radius) / (2.0 * (0.14 ** 2)))
    filtered = np.fft.ifft2(np.fft.fft2(white) * hp_mask).real
    # Rank Equalization 保證幅度均勻分佈於 [-0.5, 0.5]
    order = np.argsort(filtered.ravel())
    ranks = np.empty_like(order, dtype=np.float32)
    ranks[order] = np.linspace(-0.5, 0.5, size * size, dtype=np.float32)
    return ranks.reshape(size, size, 1)


def _linear_to_srgb_oetf(mapped: np.ndarray) -> np.ndarray:
    m = np.clip(mapped.astype(np.float32), 0.0, 1.0)
    return np.where(m <= 0.0031308, m * 12.92, 1.055 * np.power(m, 1.0 / 2.4) - 0.055).astype(np.float32)


def apply_linear_aces_filmic(linear_rgb: np.ndarray, exposure: float = 1.0) -> np.ndarray:
    """
    單次線性空間 ACES Filmic 色調映射 (Narkowicz 曲線) + sRGB OETF（保留向下相容）。
    """
    x = np.maximum(0.0, linear_rgb.astype(np.float32) * float(exposure))
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    mapped = np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0)
    return _linear_to_srgb_oetf(mapped)


def apply_agx_tonemap(linear_rgb: np.ndarray, exposure: float = 1.0) -> np.ndarray:
    """
    Blender / Troy Sobotka AgX 色調映射 + sRGB OETF（v2 預設）：
    透過 AgX Inset 矩陣 + Log2 動態壓縮 + 6 階多項式 Sigmoid + Outset 矩陣，
    使高強度純藍/純紅自然往白色柔順去飽和，徹底根除 ACES 藍轉紫高光色偏。
    """
    x = np.maximum(1e-6, linear_rgb.astype(np.float32) * float(exposure))
    agx_inset = np.array([
        [0.842479062253094,  0.0784335999999992, 0.0792237451477643],
        [0.0423282422610123, 0.878468636469772,  0.0791661274605434],
        [0.0423756549057051, 0.0784336,          0.879142973793104],
    ], dtype=np.float32)
    agx_outset = np.array([
        [ 1.19687900512017,   -0.0980208811401368, -0.0990297440797205],
        [-0.0528968517574562,  1.15190312990417,   -0.0989611768448433],
        [-0.0529716355144438, -0.0980434501171241,  1.15107367264116],
    ], dtype=np.float32)

    v = np.tensordot(x, agx_inset.T, axes=([-1], [0]))
    min_ev, max_ev = -12.47393, 4.026069
    v = np.clip((np.log2(np.maximum(v, 1e-6)) - min_ev) / (max_ev - min_ev), 0.0, 1.0)
    # 6th-order AgX default contrast sigmoid approximation
    v2 = v * v
    v4 = v2 * v2
    val = (
        15.5 * v4 * v2
        - 40.14 * v4 * v
        + 31.96 * v4
        - 6.868 * v2 * v
        + 0.4298 * v2
        + 0.1191 * v
        - 0.00232
    )
    out = np.tensordot(np.clip(val, 0.0, 1.0), agx_outset.T, axes=([-1], [0]))
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def apply_khronos_pbr_neutral(linear_rgb: np.ndarray, exposure: float = 1.0) -> np.ndarray:
    """
    Khronos PBR Neutral 色調映射 + sRGB OETF（精準還原 3D 資產與設計色票本色）。
    """
    color = np.maximum(0.0, linear_rgb.astype(np.float32) * float(exposure))
    start_compression = 0.8 - 0.04
    desaturation = 0.15

    x = np.min(color, axis=-1, keepdims=True)
    offset = np.where(x < 0.08, x - 6.25 * x * x, 0.04)
    color = color - offset

    peak = np.max(color, axis=-1, keepdims=True)
    d = 1.0 - start_compression
    new_peak = 1.0 - (d * d) / np.maximum(peak + d - start_compression, 1e-6)
    compressed = color * (new_peak / np.maximum(peak, 1e-6))
    g = 1.0 - 1.0 / (desaturation * np.maximum(peak - new_peak, 0.0) + 1.0)
    compressed = compressed * (1.0 - g) + new_peak * g

    mapped = np.where(peak < start_compression, color, compressed)
    return _linear_to_srgb_oetf(mapped)


def apply_tonemap(linear_rgb: np.ndarray, mode: str = "agx", exposure: float = 1.0) -> np.ndarray:
    """統一 Single-Pass 色調映射入口：支援 'agx'（預設）| 'pbr_neutral' | 'aces'"""
    m = (mode or "agx").strip().lower()
    if m == "pbr_neutral":
        return apply_khronos_pbr_neutral(linear_rgb, exposure=exposure)
    if m == "aces":
        return apply_linear_aces_filmic(linear_rgb, exposure=exposure)
    return apply_agx_tonemap(linear_rgb, exposure=exposure)


def _roll_stbn_tile(base_tile: np.ndarray, frame_idx: int) -> np.ndarray:
    """
    Spatio-Temporal Blue Noise (STBN) 確定性平移：
    採用 Martin Roberts R2 二維低差異序列 (0.7548777, 0.5698403) 隨 frame_idx 平移藍噪聲 LUT，
    徹底消除靜態重複紋理並保持同一 frame_idx 位元級確定性。
    """
    h, w = base_tile.shape[:2]
    shift_y = int(round(((frame_idx * 0.7548776662) % 1.0) * h))
    shift_x = int(round(((frame_idx * 0.5698402910) % 1.0) * w))
    return np.roll(np.roll(base_tile, shift_y, axis=0), shift_x, axis=1)


class SAVAPDeterministic4KPipe:
    """
    確定性 4K 60FPS 離線硬體編碼管線（支援 8-bit RGBA 相容模式與真 16-bit rgb48le -> 10-bit HEVC 模式）
    """
    _DEFAULT_DITHER_TILE = _generate_blue_noise_tile(256, seed=2026)

    def __init__(
        self,
        output_path: str,
        width: int = 3840,
        height: int = 2160,
        fps: int = 60,
        audio_path: Optional[str] = None,
        bitrate: str = "80M",
        enable_10bit: bool = True,
        enable_true_10bit_input: bool = False,
    ):
        self.output_path = output_path
        self.width = width
        self.height = height
        self.fps = fps
        self.audio_path = audio_path
        self.bitrate = bitrate
        self.enable_10bit = enable_10bit
        self.enable_true_10bit_input = enable_true_10bit_input
        self.input_pix_fmt = "rgb48le" if enable_true_10bit_input else "rgba"
        
        self.ffmpeg_process: Optional[subprocess.Popen] = None
        self._stderr_deque: collections.deque = collections.deque(maxlen=50)
        self._stderr_thread: Optional[threading.Thread] = None
        self._dither_tile: np.ndarray = SAVAPDeterministic4KPipe._DEFAULT_DITHER_TILE
        self.frames_rendered = 0
        self.encoder_name = self._detect_best_hw_encoder()

    def _detect_best_hw_encoder(self) -> str:
        """偵測最佳硬體加速編碼器"""
        if sys.platform == "darwin":
            # macOS: 優先使用 VideoToolbox HEVC / H.264
            return "hevc_videotoolbox"
        else:
            # 嘗試檢測 NVENC
            try:
                probe = subprocess.run(
                    ["ffmpeg", "-encoders"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=3
                )
                if "hevc_nvenc" in probe.stdout:
                    return "hevc_nvenc"
                if "h264_nvenc" in probe.stdout:
                    return "h264_nvenc"
            except Exception:
                pass
            return "libx265" if self.enable_10bit else "libx264"

    def start_pipeline(self):
        """啟動無中介磁碟寫入的 FFmpeg stdin 管道進程"""
        ffmpeg_bin = shutil.which("ffmpeg") or "ffmpeg"
        
        # 基礎輸入參數：從 pipe:0 讀取 rawvideo (預設 rgba 或真 10-bit 管線的 rgb48le)
        cmd = [
            ffmpeg_bin,
            "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{self.width}x{self.height}",
            "-pix_fmt", self.input_pix_fmt,
            "-r", str(self.fps),
            "-i", "pipe:0"
        ]

        # 若有音軌，合併音訊
        if self.audio_path and os.path.exists(self.audio_path):
            cmd.extend([
                "-i", self.audio_path,
                "-c:a", "aac",
                "-b:a", "320k"
            ])

        # 編碼器與 10-bit 抗色帶品質參數 (Anti-Banding for Ambient Ganzfeld Fog)
        pix_fmt = "yuv420p10le" if self.enable_10bit else "yuv420p"
        cmd.extend([
            "-c:v", self.encoder_name,
            "-pix_fmt", pix_fmt
        ])

        if "videotoolbox" in self.encoder_name:
            # VideoToolbox HEVC 10-bit
            cmd.extend(["-b:v", self.bitrate, "-tag:v", "hvc1"])
            if self.enable_10bit and "hevc" in self.encoder_name:
                cmd.extend(["-profile:v", "main10"])
        elif "nvenc" in self.encoder_name:
            cmd.extend(["-b:v", self.bitrate, "-preset", "p7"])
            if self.enable_10bit:
                cmd.extend(["-profile:v", "main10"])
        else:
            cmd.extend(["-preset", "fast", "-crf", "16"])

        cmd.extend([
            "-shortest",
            self.output_path
        ])

        logger.info(f"SAVAP: 啟動確定性 4K 離線編碼進程 (編碼器: {self.encoder_name}, 10-bit: {self.enable_10bit})...")
        self._stderr_deque.clear()
        self.ffmpeg_process = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE
        )

        def _drain_stderr(stream, sink: collections.deque):
            try:
                for line in iter(stream.readline, b""):
                    sink.append(line.decode("utf-8", errors="replace").rstrip())
            except Exception:
                pass

        if self.ffmpeg_process.stderr is not None:
            self._stderr_thread = threading.Thread(
                target=_drain_stderr,
                args=(self.ffmpeg_process.stderr, self._stderr_deque),
                daemon=True
            )
            self._stderr_thread.start()

        self.frames_rendered = 0

    def apply_blue_noise_dither(self, frame_rgba_np: Optional[np.ndarray] = None, strength: float = 1.5) -> np.ndarray:
        """
        對輸出幀施加高頻藍噪聲/三角隨機抖動 (Stochastic Dithering)
        消除大氣光霧、微光暈染在量化時產生的色帶 (Anti-Banding)
        使用預分配 256x256 藍噪聲 Tile 避免每幀分配 66.3MB 隨機矩陣
        """
        if isinstance(self, np.ndarray):
            # 相容靜態呼叫 SAVAPDeterministic4KPipe.apply_blue_noise_dither(frame, strength)
            if frame_rgba_np is not None:
                strength = float(frame_rgba_np)
            frame_rgba_np = self
            base_tile = SAVAPDeterministic4KPipe._DEFAULT_DITHER_TILE
        else:
            base_tile = getattr(self, "_dither_tile", SAVAPDeterministic4KPipe._DEFAULT_DITHER_TILE)
        h, w, c = frame_rgba_np.shape
        scaled_tile = base_tile * (strength * 2.0)
        reps_y = (h + 255) // 256
        reps_x = (w + 255) // 256
        noise = np.tile(scaled_tile, (reps_y, reps_x, 1))[:h, :w, :]
        dithered_rgb = np.clip(frame_rgba_np[:, :, :3].astype(np.float32) + noise, 0, 255).astype(np.uint8)
        frame_rgba_np[:, :, :3] = dithered_rgb
        return frame_rgba_np

    def push_frame_rgba(self, frame_bytes) -> bool:
        """
        將一幀 uncompressed 4K RGBA 記憶體直接 push 給 FFmpeg stdin
        長度必須嚴格等於 width * height * 4
        """
        if not self.ffmpeg_process or not self.ffmpeg_process.stdin:
            raise RuntimeError("FFmpeg 離線渲染進程未啟動")

        expected_size = self.width * self.height * 4
        actual_size = frame_bytes.nbytes if isinstance(frame_bytes, memoryview) else len(frame_bytes)
        if actual_size != expected_size:
            raise ValueError(f"幀緩衝區大小不匹配: 期望 {expected_size} bytes，收到 {actual_size} bytes")

        try:
            self.ffmpeg_process.stdin.write(frame_bytes)
            self.frames_rendered += 1
            return True
        except (BrokenPipeError, IOError) as e:
            logger.error(f"FFmpeg 管道斷開: {e}")
            return False

    def convert_linear_fp16_to_rgb48le(
        self,
        frame_linear: np.ndarray,
        exposure: float = 1.0,
        dither_strength: float = 0.75,
        frame_idx: int = 0,
        tonemap_mode: str = "agx",
    ) -> np.ndarray:
        """
        端到端 Linear FP16/FP32 -> Single-Pass AgX/PBR Neutral/ACES -> R2 STBN 10-bit 藍噪聲抖動 -> uint16 (rgb48le)
        完全跳過中間 8-bit uint8 截斷，直通 10-bit HEVC 編碼器。
        """
        rgb_lin = frame_linear[:, :, :3] if frame_linear.shape[2] > 3 else frame_linear
        srgb_f32 = apply_tonemap(rgb_lin, mode=tonemap_mode, exposure=exposure)
        h, w = srgb_f32.shape[:2]
        stbn_tile = _roll_stbn_tile(self._dither_tile, frame_idx=frame_idx)
        # 10-bit LSB 級距 STBN 藍噪聲抖動 (1 / 1023.0)
        reps_y = (h + 255) // 256
        reps_x = (w + 255) // 256
        noise = np.tile(stbn_tile, (reps_y, reps_x, 1))[:h, :w, :] * (dither_strength / 1023.0)
        dithered = np.clip(srgb_f32 + noise, 0.0, 1.0)
        return np.round(dithered * 65535.0).astype("<u2")

    def push_frame_linear_fp16(
        self,
        frame_linear: np.ndarray,
        exposure: float = 1.0,
        tonemap_mode: str = "agx",
    ) -> bool:
        """
        推送 Linear FP16/FP32 幀至真 10-bit (rgb48le) FFmpeg 管線（帶 R2 STBN 時空藍噪聲）。
        若管線處於舊版 rgba 模式，則自動無縫降級輸出 8-bit RGBA (1/256 級距 STBN)。
        """
        if not self.ffmpeg_process or not self.ffmpeg_process.stdin:
            raise RuntimeError("FFmpeg 離線渲染進程未啟動")
        if self.input_pix_fmt == "rgb48le":
            rgb16 = np.ascontiguousarray(
                self.convert_linear_fp16_to_rgb48le(
                    frame_linear, exposure=exposure, frame_idx=self.frames_rendered, tonemap_mode=tonemap_mode
                )
            )
            expected_size = self.width * self.height * 6
            if rgb16.nbytes != expected_size:
                raise ValueError(f"rgb48le 幀緩衝區大小不匹配: 期望 {expected_size} bytes，收到 {rgb16.nbytes} bytes")
            try:
                self.ffmpeg_process.stdin.write(memoryview(rgb16))
                self.frames_rendered += 1
                return True
            except (BrokenPipeError, IOError) as e:
                logger.error(f"FFmpeg 管道斷開: {e}")
                return False
        else:
            rgb_lin = frame_linear[:, :, :3] if frame_linear.shape[2] > 3 else frame_linear
            srgb_f32 = apply_tonemap(rgb_lin, mode=tonemap_mode, exposure=exposure)
            h, w = srgb_f32.shape[:2]
            stbn_tile = _roll_stbn_tile(self._dither_tile, frame_idx=self.frames_rendered)
            noise = np.tile(stbn_tile, ((h + 255) // 256, (w + 255) // 256, 1))[:h, :w, :] * (1.0 / 256.0)
            srgb8 = np.round(np.clip(srgb_f32 + noise, 0.0, 1.0) * 255.0).astype(np.uint8)
            alpha = np.full((h, w, 1), 255, dtype=np.uint8)
            rgba8 = np.concatenate([srgb8, alpha], axis=-1)
            return self.push_frame_numpy(rgba8)

    def push_frame_numpy(self, frame_np: np.ndarray) -> bool:
        """支援傳入 NumPy 陣列 (H, W, 4)"""
        return self.push_frame_rgba(memoryview(np.ascontiguousarray(frame_np)))

    def finalize(self) -> Tuple[bool, str]:
        """結束管道並等待封裝完成"""
        if not self.ffmpeg_process:
            return False, "Process not running"

        try:
            if self.ffmpeg_process.stdin:
                self.ffmpeg_process.stdin.close()
                self.ffmpeg_process.stdin = None
            return_code = self.ffmpeg_process.wait(timeout=60)
            if self._stderr_thread is not None and self._stderr_thread.is_alive():
                self._stderr_thread.join(timeout=2.0)

            if return_code == 0:
                logger.info(f"SAVAP: 確定性 4K 輸出成功！共計渲染 {self.frames_rendered} 幀 -> {self.output_path}")
                return True, self.output_path
            else:
                err_msg = "\n".join(self._stderr_deque) if self._stderr_deque else "未知錯誤"
                logger.error(f"FFmpeg 編碼退出異常 ({return_code}): {err_msg}")
                return False, err_msg
        except Exception as e:
            logger.exception(f"等待 FFmpeg 封裝時逾時或出錯: {e}")
            if self.ffmpeg_process:
                self.ffmpeg_process.kill()
            return False, str(e)


class DeterministicTimeStepClock:
    """
    確定性時間步進控制器
    將動畫運算與系統實時時鐘完全解耦
    """
    def __init__(self, fps: int = 60, total_duration_seconds: float = 10.0):
        self.fps = fps
        self.dt = 1.0 / fps
        self.total_duration = total_duration_seconds
        self.total_frames = int(round(total_duration_seconds * fps))
        self.current_frame = 0

    def step(self) -> Tuple[int, float, bool]:
        """
        步進到下一幀
        回傳: (當前幀索引, 當前時間戳秒, 是否已完成)
        """
        if self.current_frame >= self.total_frames:
            return self.current_frame, self.current_frame * self.dt, True

        frame_idx = self.current_frame
        timestamp = frame_idx * self.dt
        self.current_frame += 1
        is_done = self.current_frame >= self.total_frames
        return frame_idx, timestamp, is_done

    def reset(self):
        self.current_frame = 0
