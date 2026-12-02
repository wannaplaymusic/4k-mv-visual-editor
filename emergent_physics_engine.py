# -*- coding: utf-8 -*-
"""
Emergent Physics & Nonlinear Dynamics Engine for Real-Time Audiovisual Interaction
對齊《即時音畫互動的審美表達、物理模擬與世界設計全維度技術研究》第 3 節規範：
1. CurlNoiseFluidField:
   - Bridson (SIGGRAPH 2007) 散度自由 3D 速度場 v = curl(A(x) * psi(x, t))
   - 支援距離場障礙物邊界斜坡投影 psi_c = alpha * psi + (1 - alpha) * n * (n · psi)，使粒子沿表面滑動不穿模
2. GrayScottReactionDiffusion:
   - 雙場耦合 PDE，精確九點各向同性拉普拉斯模板 (-1.00 / 0.20 / 0.05) + 多子步前向歐拉
   - 音訊頻譜質心與和聲張力驅動 (F, k) 遊走於斑點分裂、蟲狀生長與迷宮條紋相圖
3. AudioBifurcationAttractor:
   - Lorenz / Aizawa / Thomas / Halvorsen 奇異吸引子向量化 RK2 求解器
   - 音訊特徵直接調變微分方程分岔參數，將吸引子轉化為可演奏的即時視覺樂器
4. ParticleLifeSwarmalator:
   - 多物種非對稱吸引矩陣 + 短程核心排斥 (Tom Mohr Particle Life)
   - 融合 Swarmalators (O'Keeffe et al., 2017) 相位耦合同步，支援以 12 音 Chroma 寫入生態吸引矩陣
"""

import math
from typing import Callable, Dict, Literal, Optional, Tuple
import numpy as np


# ==============================================================================
# 1. Bridson Curl Noise (Divergence-Free Fluid + SDF Obstacle Boundary)
# ==============================================================================

class CurlNoiseFluidField:
    """
    散度自由流體力場 (Robert Bridson, SIGGRAPH 2007)
    使用平滑可微三角諧波合成 3D 向量位能場 psi(x, t)，於取旋度前套用空間音訊調變 A(x)
    與固體障礙物距離場斜坡投影，從數學上確保 div(v) == 0。
    """
    def __init__(self, freq: float = 1.0, seed: int = 42):
        self.freq = float(freq)
        rng = np.random.default_rng(seed)
        # 3 個獨立偏移位能通道，各由 6 組隨機方向波向量疊加（平滑 C^inf 可微，純 NumPy 極速）
        self._dirs = rng.normal(0.0, 1.0, size=(3, 6, 3)).astype(np.float32)
        self._dirs /= (np.linalg.norm(self._dirs, axis=-1, keepdims=True) + 1e-6)
        self._phases = rng.uniform(0.0, 2.0 * math.pi, size=(3, 6)).astype(np.float32)
        self._weights = np.array([0.42, 0.25, 0.14, 0.09, 0.06, 0.04], dtype=np.float32)
        self._octaves = np.array([1.0, 1.7, 2.6, 3.8, 5.1, 6.9], dtype=np.float32)
        self._offsets = np.array([
            [0.0, 0.0, 0.0],
            [31.416, -17.321, 11.832],
            [-23.719, 41.204, -29.511],
        ], dtype=np.float32)

    @staticmethod
    def _smooth_ramp(r: np.ndarray) -> np.ndarray:
        """Bridson 平滑斜坡函數: [-1, 1] 映射到 [-1, 1] 且邊界導數為 0"""
        r_c = np.clip(r, -1.0, 1.0)
        return (15.0 / 8.0) * r_c - (10.0 / 8.0) * (r_c ** 3) + (3.0 / 8.0) * (r_c ** 5)

    def _raw_potential(self, pts: np.ndarray, t: float) -> np.ndarray:
        """評估未約束 3D 向量位能場 psi(x, t), pts: (N, 3) -> (N, 3)"""
        p = np.asarray(pts, dtype=np.float32) * self.freq
        out = np.empty((p.shape[0], 3), dtype=np.float32)
        for ch in range(3):
            shifted = p + self._offsets[ch]
            # (N, 3) @ (3, 6) -> (N, 6)
            proj = (shifted @ self._dirs[ch].T) * self._octaves[None, :] + self._phases[ch][None, :] + t * (0.35 + 0.12 * ch)
            out[:, ch] = np.sin(proj) @ self._weights
        return out

    def potential(
        self,
        pts: np.ndarray,
        t: float = 0.0,
        audio_modulation_fn: Optional[Callable[[np.ndarray], np.ndarray]] = None,
        obstacle_sdf_fn: Optional[Callable[[np.ndarray], Tuple[np.ndarray, np.ndarray]]] = None,
        boundary_width: float = 0.35,
    ) -> np.ndarray:
        """
        計算經過空間音訊調變 A(x) 與障礙物距離場斜坡投影約束之位能場：
        psi_mod = A(x) * psi(x, t)
        psi_constrained = alpha * psi_mod + (1 - alpha) * n * (n · psi_mod)
        """
        psi = self._raw_potential(pts, t)
        if audio_modulation_fn is not None:
            amp = np.asarray(audio_modulation_fn(pts), dtype=np.float32)
            if amp.ndim == 1:
                amp = amp[:, None]
            psi = psi * amp

        if obstacle_sdf_fn is not None:
            dist, normal = obstacle_sdf_fn(pts)
            d0 = max(1e-4, float(boundary_width))
            alpha = np.abs(self._smooth_ramp(np.asarray(dist, dtype=np.float32) / d0))[:, None]
            n = np.asarray(normal, dtype=np.float32)
            n = n / (np.linalg.norm(n, axis=-1, keepdims=True) + 1e-6)
            n_dot_psi = np.sum(n * psi, axis=-1, keepdims=True)
            psi = alpha * psi + (1.0 - alpha) * (n * n_dot_psi)

        return psi

    def velocity(
        self,
        pts: np.ndarray,
        t: float = 0.0,
        eps: float = 1e-3,
        audio_modulation_fn: Optional[Callable[[np.ndarray], np.ndarray]] = None,
        obstacle_sdf_fn: Optional[Callable[[np.ndarray], Tuple[np.ndarray, np.ndarray]]] = None,
        boundary_width: float = 0.35,
    ) -> np.ndarray:
        """以中央差分計算精確旋度 v = curl(psi)，保證不可壓縮無散度"""
        p = np.asarray(pts, dtype=np.float32)
        e = float(eps)
        ex = np.array([e, 0.0, 0.0], dtype=np.float32)
        ey = np.array([0.0, e, 0.0], dtype=np.float32)
        ez = np.array([0.0, 0.0, e], dtype=np.float32)

        def _eval(q):
            return self.potential(q, t, audio_modulation_fn, obstacle_sdf_fn, boundary_width)

        dpsi_dx = (_eval(p + ex) - _eval(p - ex)) / (2.0 * e)
        dpsi_dy = (_eval(p + ey) - _eval(p - ey)) / (2.0 * e)
        dpsi_dz = (_eval(p + ez) - _eval(p - ez)) / (2.0 * e)

        vx = dpsi_dy[:, 2] - dpsi_dz[:, 1]
        vy = dpsi_dz[:, 0] - dpsi_dx[:, 2]
        vz = dpsi_dx[:, 1] - dpsi_dy[:, 0]
        return np.stack([vx, vy, vz], axis=-1).astype(np.float32)


# ==============================================================================
# 2. Gray-Scott 9-Point Isotropic Reaction-Diffusion
# ==============================================================================

class GrayScottReactionDiffusion:
    """
    Gray-Scott 雙場耦合反應擴散系統
    dU/dt = Du * lap(U) - U*V^2 + F*(1 - U)
    dV/dt = Dv * lap(V) + U*V^2 - (F + k)*V
    採用精確九點各向同性拉普拉斯模板：中心 -1.00、軸向四鄰居 0.20、對角四鄰居 0.05。
    """
    def __init__(
        self,
        height: int = 128,
        width: int = 128,
        Du: float = 0.16,
        Dv: float = 0.08,
        feed: float = 0.037,
        kill: float = 0.060,
        boundary: Literal["wrap", "reflect"] = "wrap",
        seed: int = 7,
    ):
        self.height = int(height)
        self.width = int(width)
        self.Du = float(Du)
        self.Dv = float(Dv)
        self.feed = float(feed)
        self.kill = float(kill)
        self.boundary = boundary
        self.rng = np.random.default_rng(seed)

        self.U = np.ones((self.height, self.width), dtype=np.float32)
        self.V = np.zeros((self.height, self.width), dtype=np.float32)
        self.seed_center_perturbation()

    def seed_center_perturbation(self, radius: int = 8) -> None:
        cy, cx = self.height // 2, self.width // 2
        r = max(2, int(radius))
        y0, y1 = max(0, cy - r), min(self.height, cy + r)
        x0, x1 = max(0, cx - r), min(self.width, cx + r)
        self.U[y0:y1, x0:x1] = 0.50
        self.V[y0:y1, x0:x1] = 0.25
        self.U += self.rng.uniform(-0.02, 0.02, size=self.U.shape).astype(np.float32)
        self.V += self.rng.uniform(0.0, 0.02, size=self.V.shape).astype(np.float32)
        np.clip(self.U, 0.0, 1.0, out=self.U)
        np.clip(self.V, 0.0, 1.0, out=self.V)

    def _laplacian_9pt(self, grid: np.ndarray) -> np.ndarray:
        """精確 9 點各向同性拉普拉斯算子 (中心 -1.00, 軸向 0.20, 對角 0.05)"""
        mode = "wrap" if self.boundary == "wrap" else "edge"
        p = np.pad(grid, 1, mode=mode)
        axial = p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]
        diag = p[:-2, :-2] + p[:-2, 2:] + p[2:, :-2] + p[2:, 2:]
        return (-1.00 * grid) + (0.20 * axial) + (0.05 * diag)

    def audio_modulate_fk(self, spectral_centroid_norm: float, harmonic_tension: float) -> Tuple[float, float]:
        """
        將頻譜質心與和聲張力微調至穩定相圖區間：
        - 低張力 -> 斑點分裂 (Mitosis: F≈0.029, k≈0.057)
        - 中張力 -> 迷宮條紋 (Labyrinth: F≈0.037, k≈0.060)
        - 高張力 -> 蟲狀與螺旋波 (Worms/Coral: F≈0.054, k≈0.062)
        """
        c = max(0.0, min(1.0, float(spectral_centroid_norm)))
        h = max(0.0, min(1.0, float(harmonic_tension)))
        self.feed = 0.026 + 0.030 * h
        self.kill = 0.055 + 0.008 * c
        return self.feed, self.kill

    def step(self, substeps: int = 8, dt: float = 1.0) -> Tuple[np.ndarray, np.ndarray]:
        """每幀執行多計算子步前向歐拉積分並裁切至 [0, 1]"""
        F = self.feed
        k = self.kill
        Du = self.Du
        Dv = self.Dv
        step_dt = max(0.05, min(1.0, float(dt)))

        for _ in range(max(1, int(substeps))):
            lap_u = self._laplacian_9pt(self.U)
            lap_v = self._laplacian_9pt(self.V)
            uvv = self.U * self.V * self.V
            self.U = np.clip(self.U + (Du * lap_u - uvv + F * (1.0 - self.U)) * step_dt, 0.0, 1.0)
            self.V = np.clip(self.V + (Dv * lap_v + uvv - (F + k) * self.V) * step_dt, 0.0, 1.0)

        return self.U, self.V


# ==============================================================================
# 3. Audio-Bifurcation Strange Attractors (Lorenz / Aizawa / Thomas / Halvorsen)
# ==============================================================================

class AudioBifurcationAttractor:
    """
    音訊分岔奇異吸引子求解器
    直接將低頻能量、和聲張力與頻譜質心寫入微分方程分岔參數，
    使混沌軌跡拓撲結構隨音樂即時重組。
    """
    def __init__(
        self,
        model: Literal["lorenz", "aizawa", "thomas", "halvorsen"] = "aizawa",
        num_particles: int = 4096,
        seed: int = 108,
    ):
        self.model = model
        self.num_particles = int(num_particles)
        rng = np.random.default_rng(seed)
        scale = 0.6 if model in ("aizawa", "thomas") else 4.0
        self.positions = rng.uniform(-scale, scale, size=(self.num_particles, 3)).astype(np.float32)

    def _derivatives(self, pts: np.ndarray, bass: float, harmony: float, centroid: float) -> np.ndarray:
        x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
        b = max(0.0, min(1.0, float(bass)))
        h = max(0.0, min(1.0, float(harmony)))
        c = max(0.0, min(1.0, float(centroid)))

        if self.model == "lorenz":
            sigma = 10.0 + 3.0 * c
            rho = 24.0 + 10.0 * b   # 低頻直接驅動 Lorenz 分岔臨界參數 rho
            beta = 2.6667 + 0.6 * (h - 0.5)
            dx = sigma * (y - x)
            dy = x * (rho - z) - y
            dz = x * y - beta * z
        elif self.model == "thomas":
            b_param = 0.208186 - 0.055 * b  # 越低越具混沌捲繞
            dx = np.sin(y) - b_param * x
            dy = np.sin(z) - b_param * y
            dz = np.sin(x) - b_param * z
        elif self.model == "halvorsen":
            a = 1.4 + 0.45 * (h - 0.5)
            dx = -a * x - 4.0 * y - 4.0 * z - y * y
            dy = -a * y - 4.0 * z - 4.0 * x - z * z
            dz = -a * z - 4.0 * x - 4.0 * y - x * x
        else:  # aizawa
            a = 0.95 + 0.12 * (b - 0.5)
            b_p = 0.70 + 0.10 * (h - 0.5)
            c_p = 0.60
            d = 3.5 + 0.6 * c
            e = 0.25 + 0.08 * b
            f = 0.10
            dx = (z - b_p) * x - d * y
            dy = d * x + (z - b_p) * y
            dz = c_p + a * z - (z ** 3) / 3.0 - (x * x + y * y) * (1.0 + e * z) + f * z * (x ** 3)

        return np.stack([dx, dy, dz], axis=-1).astype(np.float32)

    def step(
        self,
        dt: float = 0.008,
        bass: float = 0.5,
        harmony: float = 0.5,
        centroid: float = 0.5,
    ) -> np.ndarray:
        """RK2 中點法步進並自動重生逃逸粒子"""
        h_dt = float(dt)
        k1 = self._derivatives(self.positions, bass, harmony, centroid)
        mid = self.positions + 0.5 * h_dt * k1
        k2 = self._derivatives(mid, bass, harmony, centroid)
        self.positions = self.positions + h_dt * k2

        # 數值安全防護：重設發散粒子
        bound = 60.0 if self.model in ("lorenz", "halvorsen") else 8.0
        invalid = (~np.isfinite(self.positions).all(axis=1)) | (np.linalg.norm(self.positions, axis=1) > bound)
        if np.any(invalid):
            count = int(np.sum(invalid))
            self.positions[invalid] = np.random.uniform(-0.5, 0.5, size=(count, 3)).astype(np.float32)
        return self.positions


# ==============================================================================
# 4. Particle Life & Swarmalators (Asymmetric Matrix + Phase Synchronization)
# ==============================================================================

class ParticleLifeSwarmalator:
    """
    粒子生命 (Tom Mohr Particle Life) 與相位同步群聚 (Swarmalators, O'Keeffe et al. 2017)
    - 多物種非對稱吸引矩陣 + 短程核心排斥 (r < r_core) 防止坍縮
    - 相位耦合振盪 (theta_i) 與空間吸引力耦合，支援由音樂 12 音 Chroma 即時寫入吸引矩陣
    """
    def __init__(
        self,
        num_particles: int = 256,
        num_species: int = 4,
        r_max: float = 0.35,
        r_core: float = 0.08,
        friction: float = 0.85,
        phase_coupling_K: float = 0.4,
        spatial_phase_J: float = 0.35,
        seed: int = 2026,
    ):
        self.num_particles = int(num_particles)
        self.num_species = int(num_species)
        self.r_max = float(r_max)
        self.r_core = float(r_core)
        self.friction = float(friction)
        self.phase_coupling_K = float(phase_coupling_K)
        self.spatial_phase_J = float(spatial_phase_J)

        rng = np.random.default_rng(seed)
        self.pos = rng.uniform(-1.0, 1.0, size=(self.num_particles, 2)).astype(np.float32)
        self.vel = np.zeros((self.num_particles, 2), dtype=np.float32)
        self.species = rng.integers(0, self.num_species, size=(self.num_particles,))
        self.theta = rng.uniform(0.0, 2.0 * math.pi, size=(self.num_particles,)).astype(np.float32)
        self.omega = rng.uniform(0.5, 1.5, size=(self.num_particles,)).astype(np.float32)
        self.attraction_matrix = rng.uniform(-0.8, 0.8, size=(self.num_species, self.num_species)).astype(np.float32)

    def set_attraction_from_chroma(self, chroma_12: np.ndarray) -> np.ndarray:
        """將 12 音 Chroma 能量結構寫入物種非對稱吸引矩陣，使生態聚合與和聲同步呼吸"""
        ch = np.asarray(chroma_12, dtype=np.float32).ravel()
        if ch.size < 12:
            ch = np.pad(ch, (0, 12 - ch.size))
        ch = ch[:12]
        norm = ch / (np.max(ch) + 1e-6)
        mat = np.zeros((self.num_species, self.num_species), dtype=np.float32)
        for i in range(self.num_species):
            for j in range(self.num_species):
                idx = (i * 3 + j * 2) % 12
                # 同物種偏內聚，跨物種依和聲張力吸引或排斥
                mat[i, j] = (norm[idx] * 2.0 - 0.85) if i != j else (0.2 + 0.6 * norm[idx])
        self.attraction_matrix = np.clip(mat, -1.0, 1.0)
        return self.attraction_matrix

    def step(self, dt: float = 0.016, audio_drive: float = 0.5) -> Tuple[np.ndarray, np.ndarray]:
        """執行粒子生命力場 + Swarmalator 相位同步步進"""
        # 環面最短位移向量 (N, N, 2)
        diff = self.pos[None, :, :] - self.pos[:, None, :]
        diff = diff - 2.0 * np.round(diff * 0.5)  # 環面包裹 [-1, 1]
        dist = np.sqrt(np.sum(diff * diff, axis=-1) + 1e-6)  # (N, N)
        np.fill_diagonal(dist, np.inf)

        # 1. Particle Life 分段力場：r < r_core 強排斥，r_core <= r < r_max 依矩陣吸引/排斥
        r_norm = dist / self.r_max
        beta = self.r_core / self.r_max
        attr = self.attraction_matrix[self.species[:, None], self.species[None, :]]

        # Swarmalator 相位空間調製 (1 + J * cos(theta_j - theta_i))
        dtheta = self.theta[None, :] - self.theta[:, None]
        phase_mod = 1.0 + self.spatial_phase_J * np.cos(dtheta)

        force_mag = np.where(
            r_norm < beta,
            (r_norm / max(1e-4, beta)) - 1.0,
            np.where(
                r_norm < 1.0,
                attr * phase_mod * (1.0 - np.abs(2.0 * r_norm - 1.0 - beta) / max(1e-4, 1.0 - beta)),
                0.0,
            ),
        )

        dir_vec = diff / dist[:, :, None]
        acc = np.sum(dir_vec * force_mag[:, :, None], axis=1) * (0.6 + 0.8 * float(audio_drive))

        self.vel = (self.vel + acc * float(dt)) * self.friction
        self.pos = ((self.pos + self.vel * float(dt) + 1.0) % 2.0) - 1.0

        # 2. Swarmalator 相位同步更新
        sin_dtheta = np.sin(dtheta)
        inv_r = np.where(dist < self.r_max, 1.0 / np.maximum(dist, 0.05), 0.0)
        d_phase = self.omega + (self.phase_coupling_K / max(1, self.num_particles)) * np.sum(sin_dtheta * inv_r, axis=1)
        self.theta = (self.theta + d_phase * float(dt)) % (2.0 * math.pi)

        return self.pos, self.theta
