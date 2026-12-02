import math
import zlib
import logging
from typing import Dict, Any, Tuple, Optional, List

try:
    import numpy as np
except ImportError:
    np = None

logger = logging.getLogger("StandaloneInjector.SaliencyEyeTraceBridge")

class SaliencyEyeTraceBridge:
    """
    視線引導 (Eye-Trace Continuity) 與視覺質心連續性橋接模組
    - 依據 Walter Murch「Rule of Six」之第 4 法則：尊重觀眾視線焦點位置與移動軌跡
    - 計算畫面顯著性/亮度/高頻拉普拉斯質心 (Centroid Cx, Cy) 與動勢慣性向量 (Vx, Vy)
    - 提供接鏡初始相機錨定補償、方向性光流置換轉場 (Displacement Direction) 與反對稱震撼切 (Shock Cut)
    """

    @classmethod
    def compute_frame_saliency(cls, img_rgb: Any) -> Dict[str, Any]:
        """
        真實像素級視覺顯著性計算 (Pixel-Level Saliency + Saliency BBox)：
        結合亮度對比、色彩飽和度與 2D 拉普拉斯高頻結構梯度，計算真實視線重心 (cx, cy)
        與歸一化主體外接框 saliency_bbox [x0, y0, x1, y1]（供 9:16 Shorts 智慧裁切與封面構圖使用）。
        """
        if np is None or img_rgb is None or getattr(img_rgb, "size", 0) == 0:
            return {
                "cx": 0.5, "cy": 0.5, "confidence": 0.0,
                "mode": "pixel_unavailable",
                "saliency_bbox": [0.25, 0.25, 0.75, 0.75],
            }

        arr = np.asarray(img_rgb)
        if arr.ndim == 2:
            arr = np.stack([arr, arr, arr], axis=-1)
        if arr.shape[2] > 3:
            arr = arr[:, :, :3]

        # 降採樣至 <= 160px 寬度以確保 < 1ms 實時耗時
        h, w = arr.shape[:2]
        stride = max(1, w // 160)
        small = arr[::stride, ::stride, :].astype(np.float32)
        if small.max() > 1.5:
            small = small / 255.0

        sh, sw = small.shape[:2]
        luma = 0.2126 * small[:, :, 0] + 0.7152 * small[:, :, 1] + 0.0722 * small[:, :, 2]
        luma_contrast = np.abs(luma - float(np.mean(luma)))

        # 色彩飽和度
        max_c = np.max(small, axis=2)
        min_c = np.min(small, axis=2)
        sat = (max_c - min_c) / np.maximum(1e-4, max_c)

        # 2D 離散拉普拉斯高頻結構能量
        lap = np.zeros_like(luma)
        if sh >= 3 and sw >= 3:
            lap[1:-1, 1:-1] = np.abs(
                4.0 * luma[1:-1, 1:-1]
                - luma[:-2, 1:-1] - luma[2:, 1:-1]
                - luma[1:-1, :-2] - luma[1:-1, 2:]
            )

        sal_map = 0.45 * luma_contrast + 0.35 * lap + 0.20 * (sat * luma)
        total_w = float(np.sum(sal_map))
        if total_w < 1e-6:
            return {
                "cx": 0.5, "cy": 0.5, "confidence": 0.1,
                "mode": "pixel_flat",
                "saliency_bbox": [0.25, 0.25, 0.75, 0.75],
            }

        sx = np.sum(sal_map, axis=0)
        sy = np.sum(sal_map, axis=1)
        cx = float(np.dot(np.arange(sw, dtype=np.float32), sx) / (total_w * max(1, sw - 1)))
        cy = float(np.dot(np.arange(sh, dtype=np.float32), sy) / (total_w * max(1, sh - 1)))

        # 擷取顯著高於背景之焦點區域構成主體 BBox（避免小面積主體被 80% 分位數納入全背景）
        thresh = max(
            float(np.percentile(sal_map, 90)),
            float(np.mean(sal_map)) + 1.5 * float(np.std(sal_map)),
            1e-5,
        )
        ys, xs = np.where(sal_map >= thresh)
        if len(xs) > 0 and len(ys) > 0:
            bbox = [
                round(float(xs.min()) / max(1, sw - 1), 4),
                round(float(ys.min()) / max(1, sh - 1), 4),
                round(float(xs.max()) / max(1, sw - 1), 4),
                round(float(ys.max()) / max(1, sh - 1), 4),
            ]
        else:
            bbox = [max(0.0, round(cx - 0.2, 4)), max(0.0, round(cy - 0.2, 4)),
                    min(1.0, round(cx + 0.2, 4)), min(1.0, round(cy + 0.2, 4))]

        peak_ratio = float(np.max(sal_map)) / (float(np.mean(sal_map)) + 1e-6)
        confidence = round(min(0.99, max(0.35, peak_ratio / 8.0)), 3)

        return {
            "cx": round(float(np.clip(cx, 0.0, 1.0)), 4),
            "cy": round(float(np.clip(cy, 0.0, 1.0)), 4),
            "confidence": confidence,
            "mode": "pixel_saliency_laplacian",
            "saliency_bbox": bbox,
        }

    @classmethod
    def estimate_module_saliency_centroid(
        cls,
        module_id: str,
        psychological_state: str = "hypnotic_trance",
        section_index: int = 0,
        tension: float = 0.5,
        preview_frame_rgb: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        若提供真實預覽幀 preview_frame_rgb，優先執行真實像素級顯著性運算；
        否則退化為根據模組形態學關鍵字與黃金分割相空間的離線預測。
        """
        if preview_frame_rgb is not None:
            px_res = cls.compute_frame_saliency(preview_frame_rgb)
            if px_res.get("confidence", 0.0) >= 0.35:
                return px_res
        mid_lower = str(module_id or "").lower()
        mid_crc = zlib.crc32(mid_lower.encode('utf-8'))
        # 1. 中心對稱隧道/旋渦/萬花筒/引力場 -> 強中心匯聚，帶微小動態偏心
        if any(k in mid_lower for k in ("tunnel", "vortex", "mandala", "sphere", "orb", "blackhole", "torus", "radial")):
            phase = (mid_crc % 360) * (math.pi / 180.0) + section_index * 1.1
            r = 0.06 + 0.08 * tension
            return {
                "cx": round(0.5 + r * math.cos(phase), 4),
                "cy": round(0.5 + r * math.sin(phase), 4),
                "confidence": 0.88,
                "mode": "radial_convergence"
            }
        # 2. 地形/水平線/波浪/山脈 -> 視覺重心偏下黃金分割線 (cy ~ 0.618)
        if any(k in mid_lower for k in ("terrain", "wave", "landscape", "horizon", "ocean", "sea", "mountain", "grid")):
            h_hash = ((mid_crc >> 4) % 100) / 100.0
            cx = 0.35 + 0.30 * h_hash
            cy = 0.58 + 0.08 * math.sin(section_index * 1.7)
            return {
                "cx": round(cx, 4),
                "cy": round(cy, 4),
                "confidence": 0.82,
                "mode": "horizon_thirds"
            }
        # 3. 依據黃金分割四焦點與心理張力進行確定性相空間分佈
        golden_anchors = [
            (0.382, 0.382),
            (0.618, 0.382),
            (0.618, 0.618),
            (0.382, 0.618),
            (0.280, 0.500),
            (0.720, 0.500),
        ]
        combo_crc = zlib.crc32(f"{mid_lower}_{psychological_state}".encode('utf-8'))
        anchor_idx = (combo_crc + section_index * 2) % len(golden_anchors)
        base_cx, base_cy = golden_anchors[anchor_idx]
        jitter_angle = (mid_crc % 628) / 100.0
        spread = 0.04 + 0.12 * tension
        cx = max(0.15, min(0.85, base_cx + spread * math.cos(jitter_angle)))
        cy = max(0.15, min(0.85, base_cy + spread * math.sin(jitter_angle)))
        return {
            "cx": round(cx, 4),
            "cy": round(cy, 4),
            "confidence": 0.76,
            "mode": "golden_ratio_trajectory"
        }

    @classmethod
    def compute_cut_transition_continuity(
        cls,
        prev_centroid: Dict[str, Any],
        next_target_centroid: Optional[Dict[str, Any]] = None,
        is_high_tension_drop: bool = False
    ) -> Dict[str, Any]:
        """
        計算兩個連續鏡頭切換時的視線平滑過渡補償向量與推薦轉場樣式
        """
        p_cx = prev_centroid.get("cx", 0.5)
        p_cy = prev_centroid.get("cy", 0.5)

        if is_high_tension_drop:
            # 震撼切 (Shock Cut): 故意反轉質心，產生視神經電位反衝
            target_cx = round(1.0 - p_cx, 4)
            target_cy = round(1.0 - p_cy, 4)
            transition_style = "glitch_displacement_flash"
            camera_compensation = [round((0.5 - target_cx) * 0.35, 4), round((0.5 - target_cy) * 0.35, 4)]
            continuity_score = 0.35  # 刻意降低連續性以最大化情緒衝擊
        else:
            # 平滑動勢導引 (Smooth Eye-Trace Follow)
            if next_target_centroid:
                target_cx = next_target_centroid.get("cx", 0.5)
                target_cy = next_target_centroid.get("cy", 0.5)
            else:
                # 若未提供下一鏡頭質心，使用黃金分割對偶位移估算
                target_cx = round(0.382 if p_cx >= 0.5 else 0.618, 4)
                target_cy = round(0.382 if p_cy >= 0.5 else 0.618, 4)

            dx = target_cx - p_cx
            dy = target_cy - p_cy
            dist = math.sqrt(dx * dx + dy * dy)
            continuity_score = max(0.0, 1.0 - dist * 1.5)

            # 相機補償向量 (將新鏡頭初始 LookAt 朝上一鏡頭焦點微調偏移)
            camera_compensation = [round(-dx * 0.4, 4), round(-dy * 0.4, 4)]
            
            # 根據運動方向推薦轉場風格
            if dist > 0.3:
                transition_style = "directional_wipe"
            elif dist > 0.15:
                transition_style = "zoom_blur"
            else:
                transition_style = "luma_matte"

        return {
            "source_centroid": [p_cx, p_cy],
            "target_centroid": [target_cx, target_cy],
            "camera_lookat_offset": camera_compensation,
            "recommended_transition": transition_style,
            "continuity_score": round(continuity_score, 3),
            "is_shock_cut": is_high_tension_drop
        }
