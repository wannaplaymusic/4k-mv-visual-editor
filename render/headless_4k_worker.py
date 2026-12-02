"""
SAVAP Headless Deterministic 4K Render Worker (P1-B Out-of-Qt-Main-Thread Pipeline)
===================================================================================
將離線 4K 算繪徹底移出 Qt GUI 主執行緒（消滅 QEventLoop 嵌套與 viewA.grab() 卡死）：
1. DeterministicProjectManifest：鎖定 audio_sha256、prng_seed、解析度、FPS、真 10-bit 模式與
   ShotPlanIR 列表，確保 Mac 預覽與 Windows 離線壓製逐幀像素確定性一致。
2. Headless4KRenderWorker：以純背景進程/執行緒執行確定性步進時脈 -> 渲染 -> Sentinel QC ->
   阻尼 Trim 回寫 -> SAVAPDeterministic4KPipe 輸出，並透過 SAVAPEventBus 發布即時進度事件。
"""

import hashlib
import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import numpy as np

from core.event_bus import SAVAPEventBus, get_global_event_bus
from savap_deterministic_4k_pipe import DeterministicTimeStepClock


def compute_file_sha256(file_path: Optional[str]) -> str:
    if not file_path:
        return "none"
    p = Path(file_path)
    if not p.exists() or not p.is_file():
        return "missing"
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass
class DeterministicProjectManifest:
    """跨平台（Mac / Windows）逐幀像素確定性鎖定清單"""
    project_name: str
    audio_path: Optional[str] = None
    audio_sha256: str = "none"
    prng_seed: int = 20260401
    width: int = 3840
    height: int = 2160
    fps: int = 60
    duration_sec: float = 10.0
    enable_true_10bit_input: bool = True
    shot_plans: List[Dict[str, Any]] = field(default_factory=list)

    @classmethod
    def create(
        cls,
        project_name: str,
        audio_path: Optional[str] = None,
        prng_seed: int = 20260401,
        width: int = 3840,
        height: int = 2160,
        fps: int = 60,
        duration_sec: float = 10.0,
        enable_true_10bit_input: bool = True,
        shot_plans: Optional[List[Dict[str, Any]]] = None,
    ) -> "DeterministicProjectManifest":
        return cls(
            project_name=project_name,
            audio_path=audio_path,
            audio_sha256=compute_file_sha256(audio_path),
            prng_seed=int(prng_seed),
            width=int(width),
            height=int(height),
            fps=int(fps),
            duration_sec=float(duration_sec),
            enable_true_10bit_input=bool(enable_true_10bit_input),
            shot_plans=list(shot_plans or []),
        )

    def save(self, manifest_path: str) -> Path:
        p = Path(manifest_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")
        return p

    @classmethod
    def load(cls, manifest_path: str) -> "DeterministicProjectManifest":
        data = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
        return cls(**data)


class Headless4KRenderWorker:
    """
    零 Qt 依賴的獨立離線 4K 渲染執行器：
    - 嚴格鎖定 PRNG 種子（np.random.RandomState(manifest.prng_seed)）
    - 透過 DeterministicTimeStepClock 步進每一幀
    - 每 qc_stride 幀自動抽檢 ArtDirectorSentinel 並回傳 active_trims 閉環微調
    - 透過 SAVAPEventBus 發布 render.frame / render.complete 事件供 UI 非阻塞訂閱
    """

    def __init__(
        self,
        manifest: DeterministicProjectManifest,
        event_bus: Optional[SAVAPEventBus] = None,
        qc_stride: int = 30,
    ):
        self.manifest = manifest
        self.event_bus = event_bus or get_global_event_bus()
        self.qc_stride = max(1, int(qc_stride))
        self.cancelled = False

    def _active_shot_at(self, t_sec: float) -> Optional[Dict[str, Any]]:
        for sp in self.manifest.shot_plans:
            st = float(sp.get("start_time", 0.0))
            dur = float(sp.get("duration", 0.0))
            if st <= t_sec < st + dur:
                return sp
        return None

    def run(
        self,
        frame_renderer: Callable[[int, float, np.random.RandomState, Dict[str, Any]], np.ndarray],
        frame_sink: Optional[Callable[[np.ndarray], bool]] = None,
        sentinel: Optional[Any] = None,
    ) -> Dict[str, Any]:
        clock = DeterministicTimeStepClock(
            fps=self.manifest.fps,
            total_duration_seconds=self.manifest.duration_sec,
        )
        rng = np.random.RandomState(self.manifest.prng_seed)
        active_trims: Dict[str, Any] = {
            "shadow_boost": 0.0,
            "soft_knee_factor": 0.90,
            "geom_boost": 1.0,
            "circuit_breaker": False,
        }
        frames_completed = 0
        last_qc_score = None

        while not self.cancelled:
            frame_idx, t_sec, is_done = clock.step()
            shot = self._active_shot_at(t_sec)
            rupture_token = shot.get("rupture_token") if isinstance(shot, dict) else None

            frame = frame_renderer(frame_idx, t_sec, rng, active_trims)

            if sentinel is not None and (frame_idx % self.qc_stride == 0):
                rgb_u8 = (
                    np.clip(frame[:, :, :3] * 255.0, 0, 255).astype(np.uint8)
                    if frame.dtype != np.uint8
                    else frame[:, :, :3]
                )
                qc_rec = sentinel.inspect_frame(
                    rgb_u8,
                    frame_idx=frame_idx,
                    total_frames=clock.total_frames,
                    track_name=self.manifest.project_name,
                    rupture_token=rupture_token,
                )
                last_qc_score = qc_rec.get("total_score")
                active_trims = dict(sentinel.active_trims)
                self.event_bus.publish("sentinel.trim", {
                    "frame_idx": frame_idx,
                    "score": last_qc_score,
                    "active_trims": active_trims,
                })
                if active_trims.get("circuit_breaker"):
                    break

            if frame_sink is not None:
                ok = frame_sink(frame)
                if not ok:
                    break

            frames_completed += 1
            self.event_bus.publish("render.progress", {
                "frame_idx": frame_idx,
                "total_frames": clock.total_frames,
                "t_sec": round(t_sec, 4),
            })
            if is_done:
                break

        summary = {
            "project_name": self.manifest.project_name,
            "frames_completed": frames_completed,
            "total_frames": clock.total_frames,
            "prng_seed": self.manifest.prng_seed,
            "audio_sha256": self.manifest.audio_sha256,
            "last_qc_score": last_qc_score,
            "circuit_breaker_tripped": bool(active_trims.get("circuit_breaker", False)),
        }
        self.event_bus.publish("render.complete", summary)
        return summary
