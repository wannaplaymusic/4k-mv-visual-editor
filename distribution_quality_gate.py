"""
SAVAP Distribution Quality Gate & Saliency-Driven 9:16 Smart Framing (P2-B)
===========================================================================
打通「導演 ShotPlanIR -> 真實像素 Saliency BBox -> Sentinel QC/Vendi Score ->
Shorts 9:16 / 三方向封面 / YouTube 發行」的端到端品質與美學閉環：
1. select_climax_window_from_shot_plans(): 依 ShotPlanIR 張力峰值與 Murch 評分選出最佳 Shorts 高潮區間。
2. compute_smart_9_16_crop_window(): 依據 SaliencyEyeTraceBridge.compute_frame_saliency() 的真實重心
   與外接框計算 16:9 -> 9:16 安全水平裁切視窗，杜絕盲目居中裁切將主體切出畫外。
3. evaluate_release_quality_gate(): 在 YouTube 上傳前檢查 Sentinel 總分、熔斷標記與 Vendi Score 同質化警報，
   低於門檻者自動攔截（保留 manual_override 人工覆寫清單）。
"""

from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional
import numpy as np

from saliency_eyetrace_bridge import SaliencyEyeTraceBridge


@dataclass
class ReleaseGateDecision:
    approved: bool
    reason: str
    total_score: Optional[float] = None
    vendi_score: Optional[float] = None
    manual_override: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def select_climax_window_from_shot_plans(
    shot_plans: List[Dict[str, Any]],
    clip_duration_sec: float = 30.0,
) -> Dict[str, Any]:
    """
    從統一 ShotPlanIR 分鏡列表中自動鎖定最具商業破圈張力的高潮片段（供 Shorts 9:16 與封面擷取使用）。
    評分公式：0.65 * composite_tension + 0.25 * murch_score + 0.10 * (1 if Drop/Climax/Chorus else 0)
    """
    if not shot_plans:
        return {
            "start_time": 0.0,
            "end_time": float(clip_duration_sec),
            "duration": float(clip_duration_sec),
            "section_name": "Fallback",
            "score": 0.0,
        }

    best_shot = shot_plans[0]
    best_score = -1.0
    for sp in shot_plans:
        sec = str(sp.get("section_name") or sp.get("section") or "").lower()
        tension = float(sp.get("composite_tension", sp.get("cinematic_meta", {}).get("composite_tension", 0.5)))
        murch = float(sp.get("murch_score", sp.get("cinematic_meta", {}).get("murch_score", 0.8)))
        climax_bonus = 0.10 if any(k in sec for k in ("drop", "climax", "chorus", "peak")) else 0.0
        score = 0.65 * tension + 0.25 * murch + climax_bonus
        if score > best_score:
            best_score = score
            best_shot = sp

    st = max(0.0, float(best_shot.get("start_time", 0.0)))
    return {
        "start_time": round(st, 3),
        "end_time": round(st + float(clip_duration_sec), 3),
        "duration": float(clip_duration_sec),
        "section_name": str(best_shot.get("section_name") or best_shot.get("section") or "Climax"),
        "score": round(best_score, 4),
    }


def compute_smart_9_16_crop_window(
    frame_rgb: np.ndarray,
    target_aspect: float = 9.0 / 16.0,
) -> Dict[str, Any]:
    """
    以真實像素顯著性計算 16:9 -> 9:16 智慧裁切框 (crop_x, crop_y, crop_w, crop_h) 與 FFmpeg crop 濾鏡字串。
    """
    h, w = frame_rgb.shape[:2]
    crop_h = h
    crop_w = min(w, max(2, int(round(h * target_aspect)) & ~1))  # 偶數寬度相容 H.264/HEVC

    sal = SaliencyEyeTraceBridge.compute_frame_saliency(frame_rgb)
    cx = float(sal.get("cx", 0.5))
    bbox = sal.get("saliency_bbox")
    if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
        bbox_cx = 0.5 * (float(bbox[0]) + float(bbox[2]))
        focus_x = 0.65 * bbox_cx + 0.35 * cx
    else:
        focus_x = cx
    center_px = int(round(focus_x * w))
    crop_x = max(0, min(w - crop_w, center_px - crop_w // 2))
    crop_y = 0

    return {
        "crop_x": int(crop_x),
        "crop_y": int(crop_y),
        "crop_w": int(crop_w),
        "crop_h": int(crop_h),
        "ffmpeg_crop_filter": f"crop={crop_w}:{crop_h}:{crop_x}:{crop_y}",
        "saliency": sal,
    }


def evaluate_release_quality_gate(
    qc_report: Optional[Dict[str, Any]],
    min_score: float = 75.0,
    min_vendi_score: float = 1.10,
    manual_override: bool = False,
) -> ReleaseGateDecision:
    """
    發行前品質閘門（YouTube / Shorts 自動上傳守門員）：
    - 若 manual_override=True，直接放行並記錄人工覆寫。
    - 若 qc_report 顯示觸發安全熔斷、總分低於 min_score、或 Vendi Score 同質化警報，自動阻斷上傳。
    """
    if manual_override:
        return ReleaseGateDecision(approved=True, reason="人工覆寫核准放行 (manual_override=True)", manual_override=True)
    if not isinstance(qc_report, dict) or not qc_report:
        return ReleaseGateDecision(
            approved=False,
            reason="⛔ 品質閘門攔截（Fail-Closed）：未提供有效 QC 檢核報告，禁止未檢核放行",
        )
    if qc_report.get("inspected_frames") == 0:
        return ReleaseGateDecision(
            approved=False,
            reason="⛔ 品質閘門攔截（Fail-Closed）：抽檢影格數為 0，禁止放行",
            total_score=0.0,
        )

    trims = qc_report.get("active_trims") or {}
    if trims.get("circuit_breaker"):
        return ReleaseGateDecision(
            approved=False,
            reason="⛔ 品質閘門攔截：ArtDirectorSentinel 已觸發全黑死機熔斷 (circuit_breaker=True)",
            total_score=qc_report.get("total_score"),
        )

    total_score = qc_report.get("total_score")
    if total_score is not None and float(total_score) < float(min_score):
        return ReleaseGateDecision(
            approved=False,
            reason=f"⛔ 品質閘門攔截：美學總分 {float(total_score):.1f} 低於發行門檻 {min_score:.1f}",
            total_score=float(total_score),
        )

    vendi_meta = qc_report.get("vendi_diversity") or {}
    vendi_score = vendi_meta.get("vendi_score")
    if vendi_meta.get("is_homogenized") or (
        vendi_score is not None and vendi_meta.get("sample_count", 0) >= 4 and float(vendi_score) < float(min_vendi_score)
    ):
        return ReleaseGateDecision(
            approved=False,
            reason=f"⛔ 品質閘門攔截：Vendi Score ({vendi_score}) 過低，偵測到高平滑同質化 AI Slop 風險",
            total_score=float(total_score) if total_score is not None else None,
            vendi_score=float(vendi_score) if vendi_score is not None else None,
        )

    return ReleaseGateDecision(
        approved=True,
        reason="✅ 品質閘門通過：符合發行美學與多樣性標準",
        total_score=float(total_score) if total_score is not None else None,
        vendi_score=float(vendi_score) if vendi_score is not None else None,
    )
