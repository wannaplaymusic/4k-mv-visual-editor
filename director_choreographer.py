# -*- coding: utf-8 -*-
import math
import logging
from typing import Dict, Any, List, Optional, Tuple
from saliency_eyetrace_bridge import SaliencyEyeTraceBridge
from cinedance_compiler import CinedanceShotCompiler
from expressive_modulator import ExpressiveModulator
from semantic_soft_projector import SemanticSoftProjector
try:
    from psychoacoustic_control_factors import DirectorPivotDispatcher, TakensRQAAnalyzer
except Exception:
    DirectorPivotDispatcher = None
    TakensRQAAnalyzer = None

logger = logging.getLogger("StandaloneInjector.DirectorChoreographer")

class DirectorChoreographer:
    """
    L2 微觀動態編舞器 (Micro Dynamic Choreographer)
    - 落地好萊塢大師 Walter Murch「Rule of Six」剪輯六法則心靈評估模型 (Emotion 51% 實質心靈語義對齊)
    - 彈道生理阻尼濾波調變 (ExpressiveModulator: u_tension, u_chaos, u_sublime)
    - 零顯存時間軸微移 J-Cut / L-Cut 視聽錯位非對稱剪輯
    - 視線引導連續性 (Eye-Trace Centroid Continuity) 與動態光學構圖
    """

    # Walter Murch 剪輯權重矩陣
    W_EMOTION = 0.51
    W_STORY = 0.23
    W_RHYTHM = 0.10
    W_EYE_TRACE = 0.07
    W_PLANAR_2D = 0.05
    W_SPATIAL_3D = 0.04

    # ── 花叔 (Huashu) 運鏡舒適預算制 (Camera Language Budget System) ──
    # A1 可見性不變量: 8% 視口安全邊距 (Safe Viewport Margin)
    CAMERA_SAFE_MARGIN_RATIO = 0.08
    # A2 注意力舒適預算: 最小動鏡間隔、15 秒窗口最大變換次數、有效推進倍率區間
    MIN_CAMERA_MOVE_INTERVAL_RESTRAINED = 5.0   # Ambient / 慢歌克制檔 (s)
    MIN_CAMERA_MOVE_INTERVAL_STANDARD = 2.6     # 常规律動檔 (s)
    MAX_MOVES_PER_15S_RESTRAINED = 3
    MAX_MOVES_PER_15S_STANDARD = 4
    ZOOM_DEADZONE_LOW = 1.25                    # < 1.25x 無感晃動禁區 (定場 1.06x 除外)
    ZOOM_ESTABLISHING_BREATH = 1.06             # 定場微呼吸唯一合法低倍率
    ZOOM_CEILING_RESTRAINED = 1.80
    ZOOM_CEILING_STANDARD = 2.30

    def __init__(self):
        self.modulator = ExpressiveModulator()
        self.pivot_dispatcher = DirectorPivotDispatcher() if DirectorPivotDispatcher is not None else None
        self.rqa_analyzer = TakensRQAAnalyzer(window_len=48) if TakensRQAAnalyzer is not None else None

    @classmethod
    def enforce_camera_comfort_budget(
        cls,
        shot_idx: int,
        start_time: float,
        duration: float,
        tension: float,
        is_ambient: bool,
        is_climax: bool,
        prev_focus: Dict[str, float],
        next_focus: Tuple[float, float],
        move_timestamps: List[float],
        prev_zoom: float = 1.0
    ) -> Dict[str, Any]:
        """
        執行花叔運鏡預算制 (A1 可見性不變量 + A2 注意力舒適預算 + 防出-進-出往復泵動):
        1. A1 安全邊距夾持: 確保目標焦點落於 [0.08, 0.92] 安全可視區內。
        2. A2 15 秒滑動窗口與最小間隔預算: 超出預算時自動降級為「靜止凝視 (still_hold)」。
        3. 倍率死區過濾: 剔除 1.07x ~ 1.24x 的廉價微晃，定場鎖定 1.06x，推進至少 >= 1.25x。
        4. 禁「出-進-出」泵動 (Anti Yo-Yo Pumping) 與雙頻正弦斜向平移 (Dual-Sine Oblique Pan)。
        """
        margin = cls.CAMERA_SAFE_MARGIN_RATIO
        safe_cx = max(margin, min(1.0 - margin, float(next_focus[0])))
        safe_cy = max(margin, min(1.0 - margin, float(next_focus[1])))

        dx = safe_cx - float(prev_focus.get("cx", 0.5))
        dy = safe_cy - float(prev_focus.get("cy", 0.45))
        focus_dist = math.sqrt(dx * dx + dy * dy)

        min_interval = cls.MIN_CAMERA_MOVE_INTERVAL_RESTRAINED if is_ambient else cls.MIN_CAMERA_MOVE_INTERVAL_STANDARD
        max_moves_15s = cls.MAX_MOVES_PER_15S_RESTRAINED if is_ambient else cls.MAX_MOVES_PER_15S_STANDARD
        zoom_ceiling = cls.ZOOM_CEILING_RESTRAINED if is_ambient else cls.ZOOM_CEILING_STANDARD

        # 統計過去 15 秒內的動鏡次數與距離上次動鏡間隔
        recent_moves = [t for t in move_timestamps if (start_time - t) <= 15.0]
        time_since_last_move = (start_time - move_timestamps[-1]) if move_timestamps else 999.0

        budget_exhausted = (len(recent_moves) >= max_moves_15s) or (time_since_last_move < min_interval)

        # 決策運鏡動作與倍率
        if shot_idx == 0:
            camera_action = "establishing_breath"
            target_zoom = cls.ZOOM_ESTABLISHING_BREATH
            move_timestamps.append(start_time)
        elif budget_exhausted:
            # 預算花完時，寧可靜止凝視，絕不勉強晃動
            camera_action = "still_hold"
            target_zoom = prev_zoom if prev_zoom >= cls.ZOOM_DEADZONE_LOW else 1.0
        else:
            # 預算充足：根據焦點轉移距離與張力選擇 push_in / oblique_pan / pull_out
            raw_zoom = 1.0 + tension * (zoom_ceiling - 1.0)
            if raw_zoom < cls.ZOOM_DEADZONE_LOW:
                target_zoom = cls.ZOOM_ESTABLISHING_BREATH if is_ambient else cls.ZOOM_DEADZONE_LOW
            else:
                target_zoom = min(zoom_ceiling, round(raw_zoom, 2))

            if 0.22 <= focus_dist <= 0.45:
                # 兩個中距焦點轉移：直接斜向平移銜接，禁止退回 1.0x 再推近 (防 Yo-Yo 泵動)
                camera_action = "oblique_dual_sine_pan"
                target_zoom = max(cls.ZOOM_DEADZONE_LOW, prev_zoom, target_zoom)
            elif focus_dist > 0.45:
                # 焦點距離 > 0.45 禁止對角硬平移，改為拉遠揭示或定點推進
                camera_action = "push_in" if is_climax else "pull_out_reveal"
                target_zoom = target_zoom if is_climax else 1.0
            else:
                # 防 Yo-Yo 泵動：若上一鏡已經處於特寫推進，且當前仍為高能段落，維持或微推進，不回退 1x
                if prev_zoom >= cls.ZOOM_DEADZONE_LOW and tension >= 0.55:
                    camera_action = "continuous_relay_focus"
                    target_zoom = max(prev_zoom, target_zoom)
                else:
                    camera_action = "push_in" if tension >= 0.50 else "still_hold"

            if camera_action != "still_hold":
                move_timestamps.append(start_time)

        # 對數運鏡時長公式 (Logarithmic Move Duration, 寧慢勿快)
        zoom_delta = abs(target_zoom - prev_zoom) + focus_dist
        log_move_duration = round(min(duration * 0.85, max(1.2, 1.45 + 1.8 * math.log1p(zoom_delta))), 2)

        return {
            "camera_action": camera_action,
            "target_zoom": round(target_zoom, 2),
            "safe_focus_ndc": [round(safe_cx, 3), round(safe_cy, 3)],
            "focus_transfer_dist": round(focus_dist, 3),
            "log_move_duration_sec": log_move_duration,
            "lead_in_anticipation_sec": 0.15 if camera_action == "push_in" else 0.0,
            "dual_sine_pan_freq_ratio": [0.22, 0.35],
            "budget_window_15s_moves": len(recent_moves),
            "budget_exhausted_clamped": budget_exhausted,
            "anti_yoyo_relay": prev_zoom >= cls.ZOOM_DEADZONE_LOW and target_zoom >= cls.ZOOM_DEADZONE_LOW
        }

    def evaluate_murch_cut_score(
        self,
        emotion_score: float,
        story_score: float,
        rhythm_score: float,
        eye_trace_score: float,
        planar_score: float = 0.9,
        spatial_score: float = 0.85
    ) -> float:
        """
        計算單一切點的 Walter Murch 加權綜合得分
        """
        return (
            self.W_EMOTION * emotion_score +
            self.W_STORY * story_score +
            self.W_RHYTHM * rhythm_score +
            self.W_EYE_TRACE * eye_trace_score +
            self.W_PLANAR_2D * planar_score +
            self.W_SPATIAL_3D * spatial_score
        )

    def calculate_composite_tension(
        self, 
        section_name: str, 
        bpm: float = 120.0,
        energy_hint: float = 0.5,
        time_pos: float = 0.0,
        duration: float = 180.0
    ) -> float:
        """
        合成音軌複合張力指數 (0.0 ~ 1.0)
        結合曲式結構、BPM 速度因數、時間推進動能與能量提示
        """
        sec = section_name.lower()
        base_tension = 0.35
        if "drop" in sec or "climax" in sec:
            base_tension = 0.95
        elif "build" in sec or "pre" in sec:
            base_tension = 0.75
        elif "chorus" in sec:
            base_tension = 0.82
        elif "verse" in sec:
            base_tension = 0.45
        elif "bridge" in sec:
            base_tension = 0.60
        elif "intro" in sec:
            base_tension = 0.20
        elif "outro" in sec:
            base_tension = 0.15

        # 融入 BPM 影響 (速度越快基礎張力微幅提升)
        bpm_factor = min(0.15, max(-0.1, (bpm - 120.0) / 400.0))
        # 融入全曲進程累積
        progress_factor = math.sin((time_pos / max(1.0, duration)) * math.pi) * 0.08

        tension = base_tension * 0.7 + energy_hint * 0.2 + bpm_factor + progress_factor
        return max(0.05, min(1.0, tension))

    def plan_cinematic_shots(
        self,
        storyboard_sections: List[Dict[str, Any]],
        audio_telemetry: Dict[str, Any],
        assigned_modules: List[Dict[str, Any]]
    ) -> Tuple[List[Dict[str, Any]], List[float]]:
        """
        依據 L1 心靈概念與音訊特徵，微觀規劃全曲分鏡、轉場、構圖與張力曲線
        """
        bpm = float(audio_telemetry.get("bpm", 120.0))
        total_duration = float(audio_telemetry.get("duration", 180.0))
        beat_duration = 60.0 / max(40.0, bpm)
        bar_duration = beat_duration * 4.0

        shot_list = []
        intensity_curve = []
        prev_centroid = {"cx": 0.5, "cy": 0.45}
        accumulated_time = 0.0
        prev_psy_state = "alienation_void"
        camera_move_timestamps: List[float] = []
        prev_camera_zoom = 1.0

        for idx, sec in enumerate(storyboard_sections):
            sec_name = sec.get("section", "Verse")
            sec_duration = float(sec.get("duration", bar_duration * 4))
            
            assigned = assigned_modules[idx] if idx < len(assigned_modules) else {}
            mod_id = assigned.get("assigned_module_id") or assigned.get("module_name") or "default_module"
            curr_psy_state = assigned.get("psychological_state", "hypnotic_trance")

            tension = self.calculate_composite_tension(
                section_name=sec_name,
                bpm=bpm,
                energy_hint=assigned.get("target_energy", 0.5),
                time_pos=accumulated_time,
                duration=total_duration
            )

            is_climax = "drop" in sec_name.lower() or "climax" in sec_name.lower() or "chorus" in sec_name.lower()
            is_build = "build" in sec_name.lower() or "pre" in sec_name.lower()
            genre_str = str(audio_telemetry.get("genre", "")).lower()
            is_ambient = "ambient" in genre_str or "drone" in genre_str
            is_hard_techno = any(ht in genre_str for ht in ("hard techno", "hard_techno", "schranz", "industrial techno"))

            if is_ambient:
                tension = min(0.35, tension * 0.4)
            elif is_hard_techno:
                tension = min(1.0, max(0.55, tension * 1.25))

            # 1. 計算有機心靈著色器參數 (注入彈道阻尼平滑)
            expressive_uniforms = self.modulator.update_expressive_uniforms(
                raw_bass=tension * 0.95 if is_hard_techno else tension * 0.9,
                raw_energy=0.95 if is_hard_techno and is_climax else (assigned.get("target_energy", 0.5) if not is_ambient else 0.25),
                section_tension_base=tension,
                section_progress=accumulated_time / max(1.0, total_duration),
                is_climax_or_drop=(is_climax or is_hard_techno) and not is_ambient
            )

            # 2. 零顯存時間軸微移 J-Cut / L-Cut / Strobe Cut 錯位剪輯判定
            cut_offset_sec = 0.0
            if is_ambient:
                prev_assigned = assigned_modules[idx - 1] if idx > 0 and idx - 1 < len(assigned_modules) else {}
                prev_id = prev_assigned.get("assigned_module_id") or prev_assigned.get("module_name")
                if idx > 0 and mod_id == prev_id:
                    cut_style = "seamless_continuous_drift"
                else:
                    cut_style = "ambient_slow_dissolve"
            elif is_hard_techno:
                # ⚡ Hard Techno 四拍重擊剪輯協議：Drop 採用極速頻閃跳接 (Strobe Jump Cut)
                if is_climax:
                    cut_offset_sec = -min(0.12, max(0.04, round(beat_duration * 0.25, 3)))
                    cut_style = "strobe_jump_cut"
                elif is_build:
                    cut_offset_sec = min(0.15, max(0.05, round(beat_duration * 0.25, 3)))
                    cut_style = "machine_ratchet_cut"
                else:
                    cut_style = "four_on_floor_hard_cut"
            elif is_climax:
                cut_offset_sec = -min(0.35, max(0.15, round(beat_duration * 0.5, 3)))
                cut_style = "j_cut_anticipation"
            elif is_build:
                cut_offset_sec = min(0.25, max(0.10, round(beat_duration * 0.25, 3)))
                cut_style = "l_cut_suspense"
            else:
                cut_style = "standard_cut"

            # 構圖模式動態選擇
            if "intro" in sec_name.lower() or "outro" in sec_name.lower():
                framing_mode = "contain"
            elif is_climax:
                framing_mode = "fill" if idx % 4 != 0 else "contain"
            else:
                framing_mode = "fill"

            # 視線引導連續性評估 (預測當前模組焦點質心並計算與上一鏡頭的視覺動勢向量)
            predicted_next_centroid = SaliencyEyeTraceBridge.estimate_module_saliency_centroid(
                module_id=mod_id,
                psychological_state=curr_psy_state,
                section_index=idx,
                tension=tension
            )
            continuity_info = SaliencyEyeTraceBridge.compute_cut_transition_continuity(
                prev_centroid=prev_centroid,
                next_target_centroid=predicted_next_centroid,
                is_high_tension_drop=is_climax and tension > 0.88
            )

            # 3. 升級 Walter Murch 得分: 融入心靈狀態連續性或戲劇性反差
            # 如果是平緩樂段，情緒連續性越高得分越高；如果是 Drop，戲劇性跳躍越大得分越高
            psy_continuity = SemanticSoftProjector.calculate_semantic_affinity(
                target_state=prev_psy_state,
                target_archetype="",
                module_profile={"primary_psychological_state": curr_psy_state}
            )
            
            if is_climax:
                # 高潮樂段追求心靈爆發反差 (Contrast Catharsis)
                emotion_cut_score = (1.0 - psy_continuity) * 0.5 + tension * 0.5
            else:
                # 鋪陳樂段追求心靈沉浸連續性
                emotion_cut_score = psy_continuity * 0.5 + tension * 0.5

            murch_score = self.evaluate_murch_cut_score(
                emotion_score=emotion_cut_score,
                story_score=0.92 if is_climax else 0.78,
                rhythm_score=0.94,
                eye_trace_score=continuity_info["continuity_score"]
            )

            target_fx = round(tension * 0.95, 3)
            intensity_curve.append(target_fx)

            # 4. 執行花叔運鏡舒適預算制 (A1 可見性邊距 + A2 15s 注意力預算 + 防 Yo-Yo 泵動)
            target_c = continuity_info.get("target_centroid", [0.5, 0.5])
            camera_budget_meta = self.enforce_camera_comfort_budget(
                shot_idx=idx,
                start_time=accumulated_time,
                duration=sec_duration,
                tension=tension,
                is_ambient=is_ambient,
                is_climax=is_climax,
                prev_focus=prev_centroid,
                next_focus=(target_c[0], target_c[1]),
                move_timestamps=camera_move_timestamps,
                prev_zoom=prev_camera_zoom
            )
            prev_camera_zoom = camera_budget_meta["target_zoom"]

            # CINEDANCE 鏡頭光學與幾何編譯 (接入 camera_comfort_budget 執行 Critique-Clamp)
            is_counterpoint = is_climax and (framing_mode == "contain")
            cinedance_meta = CinedanceShotCompiler.compile_cinematic_shot(
                section_name=sec_name,
                duration=sec_duration,
                composite_tension=tension,
                framing_mode=framing_mode,
                camera_lookat_offset=continuity_info["camera_lookat_offset"],
                energy_hint=assigned.get("target_energy", 0.5),
                is_shock_counterpoint=is_counterpoint,
                camera_comfort_budget=camera_budget_meta
            )

            # 簽發審美豁免權杖 (RuptureToken)：保護留白/低張力樂段不被 QC 暴力提亮
            try:
                from shot_plan_ir import infer_rupture_token
                rupture_token_dict = infer_rupture_token(sec_name, tension).to_dict()
            except Exception:
                rupture_token_dict = {"active": False, "allow_dark_hold": False, "allow_asymmetric_torque": True}

            if is_hard_techno:
                trans_style = "strobe_invert" if (is_climax or idx % 2 == 1) else "hard_cut"
            else:
                trans_style = continuity_info["recommended_transition"]

            # 5. 心理聲學雙尺度導演支點與 Takens RQA 迴圈/新奇度評估 (安全降級)
            director_pivot_meta = {
                "director_state": "CALM_FLOW",
                "pivot_events": [],
                "recommended_feedback_decay": 0.14,
                "rqa_entropy": 0.3,
                "loop_stability": 0.5,
            }
            try:
                rqa_metrics = self.rqa_analyzer.update(tension) if self.rqa_analyzer is not None else {}
                if self.pivot_dispatcher is not None:
                    pivot_tel = {
                        "hcdf": float(assigned.get("hcdf", 0.0)),
                        "roughness_norm": float(assigned.get("roughness_norm", expressive_uniforms.get("u_chaos", 0.0))),
                        "inharmonicity": float(assigned.get("inharmonicity", 0.0)),
                        "stereo_width": float(assigned.get("stereo_width", 0.4)),
                        "foote_novelty": float(assigned.get("foote_novelty", 0.8 if is_climax else 0.2)),
                        "rqa_entropy": float(rqa_metrics.get("rqa_entropy", 0.3)),
                    }
                    director_pivot_meta = self.pivot_dispatcher.evaluate(accumulated_time, pivot_tel)
                    director_pivot_meta["rqa_entropy"] = rqa_metrics.get("rqa_entropy", 0.3)
                    director_pivot_meta["loop_stability"] = rqa_metrics.get("loop_stability", 0.5)
            except Exception as _pe:
                logger.debug(f"DirectorPivotDispatcher fallback: {_pe}")

            shot_list.append({
                "section_index": idx,
                "section": sec_name,
                "section_name": sec_name,
                "start_time": round(accumulated_time, 2),
                "duration": round(sec_duration, 2),
                "assigned_module_id": mod_id,
                "psychological_state": curr_psy_state,
                "symbolic_metaphors": assigned.get("symbolic_metaphors", []),
                "framing_mode": framing_mode,
                "target_fx_intensity": target_fx,
                "transition_style": trans_style,
                "expressive_uniforms": expressive_uniforms,
                "rupture_token": rupture_token_dict,
                "murch_score": round(murch_score, 3),
                "director_pivot_meta": director_pivot_meta,
                "cinematic_meta": {
                    "cut_style": cut_style,
                    "timeline_nudge_sec": cut_offset_sec,
                    "murch_score": round(murch_score, 3),
                    "composite_tension": round(tension, 3),
                    "camera_lookat_offset": continuity_info["camera_lookat_offset"],
                    "is_shock_cut": continuity_info["is_shock_cut"],
                    "camera_comfort_budget": camera_budget_meta,
                    "rupture_token": rupture_token_dict,
                    "director_pivot_meta": director_pivot_meta
                },
                "cinedance_optical_meta": cinedance_meta
            })

            target_c = continuity_info.get("target_centroid", [0.5, 0.5])
            prev_centroid = {"cx": target_c[0], "cy": target_c[1]}
            prev_psy_state = curr_psy_state
            accumulated_time += sec_duration

        return shot_list, intensity_curve
