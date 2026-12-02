---
name: 3d-cinematic-staging
description: 4K MV 3D 場景空間排演、阿恩海姆視覺力矩平衡、地表物理吸附、電影級三景層次構圖與多頻帶聲學彈道動力學調度引擎。
---

# 3D Cinematic Staging & Spatial Choreography Skill

本 Skill 專門用於為 4K MV 純特效渲染引擎提供頂級電影級的 3D 場景空間排演、動態構圖、地表物理吸附與聲學物理彈道控制。

---

## 一、 核心哲學與審美架構

1. **阿恩海姆視覺力矩平衡（Arnheim Visual Dynamics）**：
   - 杜絕機械式的單一居中，根據當前樂段情緒張力 $\mathcal{U}_{tension}$，將主體智能導航至三分法（Rule of Thirds）交叉點 $(1/3, 2/3)$。
   - 結合負空間（Negative Space）的引力矩，維持畫面整體結構的動態平衡（Dynamic Equilibrium）。

2. **三景層次感排演（Three-Tier Depth Hierarchy / Repoussoir）**：
   - **前景層（Foreground / Repoussoir）**：逆光輪廓、飄浮微塵、地表崩落碎屑，營造大片遮擋與透縮感；
   - **中景層（Midground / Hero Prop）**：核心 3D 資產本體，受動態三點布光與環境遮蔽雕刻；
   - **遠景層（Background / Horizon）**：光場穹頂、低空雲海倒灌、深空星雲，由大氣瑞利散射（Rayleigh Haze）柔化。

3. **地表物理吸附（Ground Snapping & Contact Dynamics）**：
   - 幾何底部最小頂點自動鎖定地平面，消除模型懸空塑料感；
   - 自動生成微米級環境接觸陰影（Ambient Contact Shadow）與地表菲涅耳微反射。

4. **聲學二階質量-彈簧-阻尼彈道（Ballistic Mass-Spring-Damper）**：
   - 音樂打擊點（Kick/Bass）觸發非對稱衝量響應（瞬態 15ms 後仰，黏滯阻尼 450ms 沉降）；
   - 賦予 3D 資產數十噸的真實慣物質感。

5. **四大作者導演風格偏置（L1 Auteur Staging Biases）**：
   - **塔可夫斯基（Tarkovsky）**：低地平線（0.28），70% 天空留白，低速推軌，濕潤地表倒影；
   - **特瑞爾（Turrell）**：光場正中微仰，啞光漫反射，極簡幾何，邊界與大氣光消融；
   - **德·基里科（De Chirico）**：非對稱極端斜角，長焦透視壓縮，長硬邊陰影，玄武岩古典石柱；
   - **庫柏力克（Kubrick）**：嚴密單點透視，垂直中軸對稱，冷峻巨碑（Monolith），微雙折射邊緣。

---

## 二、 核心模組架構

- **`staging_engine.py`**：
  - `CinematicStagingEngine`:
    - `compute_staging_pose(...)`: 輸入點雲、母體類型、相機姿態、聲學特徵與作者世界觀，輸出變換後的世界座標系點雲、法線、地表接觸點與接觸陰影遮罩。
    - `apply_ballistic_spring(...)`: 二階物理阻尼解算。
    - `compute_contact_occlusion(...)`: 幾何接觸陰影計算。
    - `compute_oklab_recoloring(...)`: Oklab 感知色相脫水與導演光場重染。

---

## 三、 調用規範與代碼範例

```python
from staging_engine import CinematicStagingEngine

engine = CinematicStagingEngine()

# 在純特效渲染管線每幀調用：
staged_pts, staged_norms, contact_shadow_info = engine.compute_staging_pose(
    raw_pts=mesh_pts,
    raw_norms=mesh_norms,
    world_matrix=world_matrix,
    cam_pos=cam_pos,
    cam_rot=R,
    fov_deg=52.0,
    target_coverage=0.62,
    t=t,
    audio_feats=audio_feats,
    auteur_worldview="Tarkovsky",
    dialectical_stage="Thesis"
)
```
