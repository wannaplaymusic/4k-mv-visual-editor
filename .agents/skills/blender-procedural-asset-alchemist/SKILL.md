---
name: blender-procedural-asset-alchemist
description: 4K MV Blender 4.5 LTS 幾何煉金術士與 3D 具象點雲管線。透過離線背景模式調度 Tissue、Cell Fracture、Bagapie、A.N.T.Landscape 與 Geometry Nodes，將高精度幾何或開源 CC0 模型轉化為 65,536 泊松表面點雲 (.npz)，並與導演調色盤進行色相脫水與光場重染。
---

# Blender Procedural Asset Alchemist (3D 幾何煉金術士與具象點雲技能)

本 Skill 專門用於為 4K MV 純特效渲染引擎 (`pure_fx_volumetric_3d.py`) 提供高維、具象、極具靈性與人文厚度的 3D 幾何實體。

透過「**離線幾何工坊 (Blender 4.5 Headless) + 執行期超光速點雲直投 (Krakatoa 1px Diamond)**」的雙軌架構，徹底根除過去人工手寫 2D 多邊形硬填色（`fillPoly`）造成的死黑長方形與破圖問題，實現好萊塢級 3D 具象美感與單幀 450ms 極速渲染的完美融合。

---

## 1. 系統已安裝核心擴展矩陣 (Blender 4.5.14 LTS)

本機環境已完成以下頂級程序化外掛與擴展之安裝與驗證：

| 擴展名稱 | 核心領域 | 應用於世界母體 |
| :--- | :--- | :--- |
| **`tissue`** | 運算設計與曲面鑲嵌 (Tessellation) | `SUBTERRANEAN_GEODE` (晶體地洞)、`BIOLUMINESCENT_FUNGAL_GROVE` (生物膜結構) |
| **`cell_fracture`** | 沃羅諾伊 (Voronoi) 物理碎裂 | 四幕辯證之「轉折幕 (Crisis)」低音爆發時的幾何解體 |
| **`Bagapie`** | 建築陣列、外殼細節、藤蔓與地形散佈 | `CYBER_SKYLINE_GRID` (賽博天際線)、`BRUTALIST_LABYRINTH` (粗獷迷宮) |
| **`antlandscape`** | A.N.T. 頂級噪聲程序化山巒與冰川 | `ALPINE_TOPOGRAPHY` (阿爾卑斯山巒)、`PETRIFIED_SEA` (石化海波浪) |
| **`math_art`** | 數學雕塑、極小曲面 (Minimal Surfaces)、扭結 | `SACRED_MANDALA_CATHEDRAL`、`CHRONOS_CLOCKWORK_ASTROLABE` |
| **`fractal_family`** | 高維碎形晶格曲線 | `QUANTUM_FOAM_MATRIX` (量子泡沫)、`COSMIC_NEBULA` |
| **`wfc_3d_generator`** | 波函數塌縮 (WFC) 3D 程序化建築生長 | `CYBER_SKYLINE_GRID`、`GLITCH_METROPOLIS` |
| **`universal_multi_importer`** | 批次多格式資產導入 (glTF, OBJ, FBX, USD) | 導入外部 Poly Haven / Smithsonian CC0 歷史文物 |

---

## 2. 雙軌運作架構與核心規範

### ❌ 審美與架構禁區 (Anti-Patterns)
1. **嚴禁在執行期使用 2D 多邊形填黑遮罩**：
   * 嚴禁調用 `cv2.fillPoly` 或在 2D 畫布上以 Bounding Box 強行填死 `RGB ≈ 0`。所有物體必須具備真實 3D 深度與半透明粒子通透感。
2. **嚴禁在 4K 批次渲染迴圈中啟動 Cycles/EEVEE 即時渲染**：
   * 光追渲染每幀耗時數十秒至數分鐘，且極易爆發 GPU OOM。所有 3D 網格必須在離線預處理為 `.npz` 泊松表面點雲。
3. **嚴禁使用模型原生物理貼圖 RGB 色值**：
   * 外部模型貼圖會破壞氛圍，造成粗糙塑料感。

### ⭕ 最佳實踐：標準化烘焙與光場重染 (Chroma De-hydration)
所有 3D 模型必須透過 [`tools/blender_geometric_alchemist.py`](file:///Users/unclerm/Vibe%20Coding/4K%20MV%20Visual%20Integration%20Editor/tools/blender_geometric_alchemist.py) 進行標準化：
1. **空間座標歸一化**：
   * 幾何中心移動至原點 $(0, 0, 0)$；
   * 最大邊界尺度歸一化至 $1.0\text{m}$；
   * 朝向嚴格對齊 $+Y$ 向上。
2. **分層泊松抽樣 (Stratified Poisson Sampling)**：
   * 沿著網格三角面面積加權抽樣 65,536 ~ 131,072 個表面點；
   * 萃取空間座標 $(X, Y, Z)$、面法向量 $(N_x, N_y, N_z)$ 與邊緣散度曲率 $\kappa$。
3. **光場重染 (Photometric Re-Dyeing)**：
   * 漫反射 $100\%$ 由當前幀之 `light_rig['c_key']` 決定；
   * 邊緣光由菲涅耳公式 $(1 - |\vec{N} \cdot \vec{V}|)^3 \times \text{c\_rim}$ 決定；
   * 高曲率 $\kappa > 0.15$ 處激發 1px 鑽石光芒。

---

## 3. 四幕辯證之動態風化與形態發生學 (Morphogenesis)

在不同幕次中，3D 點雲必須遵循音樂與導演心理結構進行演化：

```text
【起 · Thesis】
  ├── 幾何形態：完備、神聖、清冽的幾何實體矗立於深邃星空
  └── 物理動態：依拉格朗日引力平衡點緩慢自轉（週期 45~90s），取樣率 50% 確保刀鋒銳利

【承 · Antithesis】
  ├── 幾何形態：音樂進入中頻旋律，幾何表面激發克拉尼曼陀羅聲波共振
  └── 物理動態：頂點沿法向產生波浪形微位移 P += N * 0.018 * sin(8θ + t)

【轉 · Crisis】
  ├── 幾何形態：音樂高潮爆發 (Sub-Bass 激增)，實體物體發生「拓撲風化與裂變」
  └── 物理動態：頂點被納維-斯托克斯渦流撕裂，向外解體為萬千懸浮星塵光帶；
                內部暴露出核心的神聖幾何幾何骨架

【合 · Synthesis】
  ├── 幾何形態：高潮退去，進入禪意留白
  └── 物理動態：主動削減 68% 紛繁微粒，被風化的物體重新凝固為極簡剪影碑石，
                在深邃負空間 (L < 0.003) 與一道垂直天頂光中歸於永恆靜止
```

---

## 4. 三級防禦降級機制 (Graceful Fallback)

為保障長時間批次無人值守渲染 100% 零中斷，加載器強制遵循三級協議：
1. **Tier 1 (母體專屬資產)**：載入 `assets_cache/3d_baked_npz/<MATRIX_NAME>_mesh.npz`；
2. **Tier 2 (通用神聖幾何)**：檔案缺失時，自動調用 `UNIVERSAL_SACRED_MONOLITH_mesh.npz`（星狀八面體/Merkabah）；
3. **Tier 3 (純數學解析熔斷)**：若本地目錄為空，0 毫秒由 NumPy 生成解析幾何，**100% 絕不拋出異常、絕不中斷批次渲染**。
