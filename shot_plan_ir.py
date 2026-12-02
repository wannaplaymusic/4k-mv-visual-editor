"""
SAVAP Unified Director Intermediate Representation (ShotPlanIR) & RuptureToken
==============================================================================
統一四條導演管線（LLM Director / Director Choreographer / Ambient Chronos /
Ambient World Model Orchestrator）的資料契約，消滅 section/section_name 與
murch_score 鍵名錯位，並將「審美豁免權杖 (RuptureToken)」、「時間壓力積分
(time_pressure_tau)」與「硬性幀算力預算 (frame_budget_ms)」納入強型別治理。
"""

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional


@dataclass
class RuptureToken:
    """
    導演簽發的審美豁免權杖 (Aesthetic Rupture Token)：
    用於區分「技術崩潰黑屏」與「導演刻意授權的留白黑場 / 希翁聲畫對位靜止 / 非對稱張力」，
    防止 ArtDirectorSentinel 的自動自癒將藝術否定性暴力撫平為無靈魂的 AI Slop。
    """
    active: bool = False
    reason: str = ""                     # e.g. "ma_negative_space", "chion_counterpoint_freeze"
    allow_dark_hold: bool = False        # 豁免 shadow_boost 自動提亮
    allow_asymmetric_torque: bool = True # 豁免居中力矩懲罰
    max_duration_sec: float = 8.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "RuptureToken":
        if not isinstance(data, dict):
            return cls()
        return cls(
            active=bool(data.get("active", False)),
            reason=str(data.get("reason", "")),
            allow_dark_hold=bool(data.get("allow_dark_hold", False)),
            allow_asymmetric_torque=bool(data.get("allow_asymmetric_torque", True)),
            max_duration_sec=float(data.get("max_duration_sec", 8.0)),
        )


def infer_rupture_token(section_name: str, composite_tension: float = 0.5) -> RuptureToken:
    """
    依樂段語意與張力自動推斷是否簽發審美豁免權杖：
    - Breakdown / Outro / Intro / Ambient / Sublime / Silence 等留白或凝視段落：
      自動簽發 allow_dark_hold=True，保護東方「間 (Ma)」與德勒茲時間-影像靜止張力。
    """
    sec = (section_name or "").strip().lower()
    dark_hold_keywords = ("breakdown", "ambient", "sublime", "outro", "intro", "silence", "interlude", "bridge")
    if any(k in sec for k in dark_hold_keywords) or composite_tension <= 0.28:
        return RuptureToken(
            active=True,
            reason=f"ma_negative_space:{sec or 'low_tension'}",
            allow_dark_hold=True,
            allow_asymmetric_torque=True,
            max_duration_sec=10.0,
        )
    return RuptureToken(
        active=False,
        reason="",
        allow_dark_hold=False,
        allow_asymmetric_torque=True,
        max_duration_sec=8.0,
    )


@dataclass
class ShotPlanIR:
    """
    全專案統一導演分鏡中間表示 (Schema-First IR)。
    透過 to_legacy_dict() 同時保留 section 與 section_name、murch_score 與
    camera_comfort_budget 等向下相容欄位，確保既有 UI 與渲染模組零破壞升級。
    """
    shot_id: str
    section_name: str
    start_time: float
    duration: float
    composite_tension: float = 0.5
    murch_score: float = 0.8
    camera_comfort_budget: Dict[str, Any] = field(default_factory=dict)
    time_pressure_tau: float = 0.0
    counterpoint_mode: str = "sync"  # "sync" | "restraint" | "phase_lag" | "freeze"
    rupture_token: RuptureToken = field(default_factory=RuptureToken)
    frame_budget_ms: float = 16.6
    palette_hex: List[str] = field(default_factory=list)
    # v2 擴充：Smalley 頻譜層位、六大視覺家族、Fosfora 語意、Warp 預算與 Oklab 錨點
    spectral_strata: str = "centre"          # "root" | "centre" | "canopy"
    visual_family: str = "curl_noise"        # curl_noise | gray_scott | physarum | hala_attractor | ferrofluid | chladni_3dgs
    warp_refraction_budget: float = 0.15     # 硬上限 <= 0.15
    semantic_cue: Dict[str, float] = field(default_factory=dict)
    palette_oklab_anchors: List[List[float]] = field(default_factory=list)
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_legacy_dict(self) -> Dict[str, Any]:
        """輸出與既有 storyboard / director_choreographer / pure_fx_genome 完全相容的字典"""
        payload: Dict[str, Any] = dict(self.extra)
        payload.update({
            "shot_id": self.shot_id,
            "section": self.section_name,
            "section_name": self.section_name,
            "start_time": round(float(self.start_time), 4),
            "duration": round(float(self.duration), 4),
            "end_time": round(float(self.start_time + self.duration), 4),
            "composite_tension": round(float(self.composite_tension), 4),
            "murch_score": round(float(self.murch_score), 4),
            "camera_comfort_budget": dict(self.camera_comfort_budget),
            "time_pressure_tau": round(float(self.time_pressure_tau), 4),
            "counterpoint_mode": self.counterpoint_mode,
            "rupture_token": self.rupture_token.to_dict(),
            "frame_budget_ms": round(float(self.frame_budget_ms), 2),
            "spectral_strata": self.spectral_strata,
            "visual_family": self.visual_family,
            "warp_refraction_budget": round(min(0.15, max(0.0, float(self.warp_refraction_budget))), 4),
            "semantic_cue": dict(self.semantic_cue),
            "palette_oklab_anchors": [list(a) for a in self.palette_oklab_anchors],
        })
        if self.palette_hex:
            payload["palette_hex"] = list(self.palette_hex)
        return payload

    @classmethod
    def from_legacy_dict(cls, data: Dict[str, Any], default_idx: int = 0) -> "ShotPlanIR":
        """從既有各種異質分鏡字典無損還原為統一 ShotPlanIR"""
        meta = data.get("director_meta") if isinstance(data.get("director_meta"), dict) else {}
        section_name = str(
            data.get("section_name")
            or data.get("section")
            or data.get("label")
            or f"Section_{default_idx}"
        )
        start_time = float(data.get("start_time", data.get("start", 0.0)))
        if "duration" in data:
            duration = float(data["duration"])
        else:
            duration = max(0.1, float(data.get("end_time", data.get("end", start_time + 4.0))) - start_time)

        tension = float(data.get("composite_tension", meta.get("composite_tension", 0.5)))
        murch = float(data.get("murch_score", meta.get("murch_score", 0.8)))
        budget = data.get("camera_comfort_budget") or meta.get("camera_comfort_budget") or {}
        rt_raw = data.get("rupture_token") or meta.get("rupture_token")
        rupture = RuptureToken.from_dict(rt_raw) if isinstance(rt_raw, dict) else infer_rupture_token(section_name, tension)

        return cls(
            shot_id=str(data.get("shot_id", f"shot_{default_idx:03d}")),
            section_name=section_name,
            start_time=start_time,
            duration=duration,
            composite_tension=tension,
            murch_score=murch,
            camera_comfort_budget=dict(budget) if isinstance(budget, dict) else {},
            time_pressure_tau=float(data.get("time_pressure_tau", 0.0)),
            counterpoint_mode=str(data.get("counterpoint_mode", "sync")),
            rupture_token=rupture,
            frame_budget_ms=float(data.get("frame_budget_ms", 16.6)),
            palette_hex=list(data.get("palette_hex", [])) if isinstance(data.get("palette_hex"), list) else [],
            extra={k: v for k, v in data.items() if k not in (
                "shot_id", "section", "section_name", "start_time", "duration",
                "composite_tension", "murch_score", "camera_comfort_budget",
                "time_pressure_tau", "counterpoint_mode", "rupture_token",
                "frame_budget_ms", "palette_hex",
            )},
        )
