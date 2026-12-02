---
name: art-director-sentinel
description: 4K MV AI 數位藝術總監與實時品質把關引擎 (Art Director & QC Sentinel)。包含 DOVER/VBench 六維美學量化評估、Oklab 色彩和聲、Arnheim 視覺力矩平衡、直方圖分區曝光防死黑死白、實時閉環動態自癒微調、非阻塞幀抽樣與即時 Web 看板監控。
---

# Art Director Sentinel (4K MV AI 數位藝術總監與即時閉環 QC 技能)

本 Skill 專門用於在 4K 原生純特效與生成式世界模型（Genie 4 / 3D 體積粒子與流體）的生成與渲染過程中，安置一位具備高階藝術品味、計算美學與工業級容錯機制的「AI 數位藝術總監」。

---

## 1. 核心評估維度（The Six QC Dimensions）

藝術總監每隔 $N$ 幀（建議每 30 幀 / 1 秒）無感抽檢當前渲染畫面的縮圖，並即時運算六大維度計量指標：

### 1.1 動態曝光與分區直方圖（Zone System & Dynamic Range）
- **死黑攔截（Crushed Blacks Guard）**：
  - 檢測灰階亮度 $Y < 6$ 的像素比例 $R_{crush}$。
  - 容忍閾值：$\le 15\%$。若 $> 20\%$，判定為「暗部死黑塌陷」或「2D 剪影遮蔽破綻」。
- **死白防護（Blown-out Highlights Guard）**：
  - 檢測灰階亮度 $Y > 250$ 的像素比例 $R_{blown}$。
  - 容忍閾值：$\le 2.0\%$。若 $> 3.0\%$，判定為「粒子過量簇聚爆白」。
- **明暗對照比（Chiaroscuro Ratio）**：高光點與中暗部維持 $8:1 \sim 16:1$，維持巴洛克繪畫般的雕塑感。

### 1.2 3D 具象點雲與幾何顯著性（Geometry Prominence）
- **主要主體識別率（Prominence Ratio $P_{geom}$）**：
  - 檢測 3D 具象模型（如山脈、星盤、大教堂）的法向量邊緣與微粒密度在視網膜投影上的佔比。
  - 黃金區間：$25\% \sim 55\%$。
  - 隱形告警：若 $< 15\%$，判定為「實體幾何被背景波浪吞沒」，觸發幾何亮度補償。

### 1.3 視知覺力矩平衡（Arnheim Visual Torque Balance）
- **阿恩海姆視覺重量與力矩**：
  - 依像素顯著性計算視覺重心偏離幾何中心的距離 $\|\vec{T}\|$。
  - 容忍閾值：偏移量不得超過短邊的 $8\%$，防止畫面左重右輕或頭重腳輕導致的人眼生理焦慮。

### 1.4 Oklab 感知均勻色彩和聲（Oklab Harmonic Palette）
- **色度純淨度（Chroma Purity in $a^*b^*$）**：
  - 剔除背景暗空後，平均色度值需維持在 $0.12 \sim 0.28$，嚴防混濁灰泥色。
- **導演和聲角度集中度（Hue Spread $\sigma_\theta$）**：
  - 色相角分佈需符合預設的補色對（$180^\circ$）或三方和聲（$120^\circ$），離散度 $\sigma_\theta \le 25^\circ$。

### 1.5 音畫動力學共振（Audio-Visual Dynamic Coherence）
- **重低音熱對流響應（Sub-bass Buoyancy Correlation）**：
  - 重低音爆發與微粒熱對流上升加速度相關係數需 $\ge 0.65$。
- **極致靜謐期速凍鎖定（Stillness Crystal Freeze Check）**：
  - 樂曲低能段落微粒速度必須衰減至常態的 $15\%$ 以下，形成絕對零度般的懸浮凝結美學。

### 1.6 運鏡連續性與防閃爍（Optical Flow & Anti-Flicker）
- **6-DOF 運鏡加速度二階導數**：$\frac{d^2\vec{a}_{cam}}{dt^2} \approx 0$，無單幀跳幀與畫面抽搐。

---

## 2. 實時閉環動態干預（Closed-Loop Remediation Engine）

藝術總監不僅負責打分，更具備實時回饋調節權限：

| 檢測異常 | 嚴重程度 | 自動微調動作 (Remediation Action) |
| :--- | :---: | :--- |
| **暗部死黑過多 ($R_{crush} > 20\%$)** | 🟡 黃燈 | 自動反饋增加下一組幀的 Fresnel 輪廓光與環境光補光 $+15\%$。 |
| **局部爆白 ($R_{blown} > 3\%$)** | 🟡 黃燈 | 自動動態加深保彩軟膝（Soft-Knee）壓縮係數至 $1.40$。 |
| **幾何顯著性過低 ($P_{geom} < 15\%$)** | 🟠 橙燈 | 將烘焙點雲資產的 `intensity_scale` 上調 $+20\%$。 |
| **黑屏/死機連續 90 幀** | 🔴 紅燈 | **觸發熔斷器（Circuit Breaker）**：掛起進程、保存崩潰現場快照並告警。 |

---

## 3. 非阻塞監看與即時看板（Zero-Cost Telemetry）

1. **4K 零開銷幀分流**：
   - 採用無鎖環形佇列，主渲染進程每 30 幀僅推送 1 次記憶體指針（耗時 $< 0.1\text{ ms}$）。
   - 背景獨立執行緒執行 720p 快速降採樣評估，單幀分析耗時 $< 8\text{ ms}$。
2. **即時 Web 看板**：
   - 瀏覽器開啟 `art_director_dashboard.html`，即時呈現：
     - 當前渲染曲目與幀數進度
     - 720p 抽樣預覽圖與直方圖
     - 六維雷達圖（動態曝光、幾何、力矩、色彩、音畫、流動）
     - 歷史曲線與動態自癒日誌
3. **終檢驗收認證書**：
   - 每首曲目導出完成後，自動生成 `[TrackName]_Art_Director_Certificate.md`。
   - 包含四大幕次代表關鍵幀、六維雷達分、綜合得分（$0 \sim 100$）與「✨ Studio Master Grade」認證章。
