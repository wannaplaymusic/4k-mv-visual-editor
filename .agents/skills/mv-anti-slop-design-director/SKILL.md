---
name: mv-anti-slop-design-director
description: 專為「4K MV 視覺整合編輯器 (SAVAP)」量身定制的高端反 AI 味 (Anti-Slop) 設計與審美總監技能。融合 taste-skill、impeccable、huashu-design、diagram-design、hallmark、frontend-design 與 claude-artisan 七大開源設計技能之精華，針對 4K MV 的三大核心場景：(1) Web 遙測看板與 PyQt6 專業宿主介面、(2) YouTube 4K 封面 / Shorts 9:16 社群圖卡與專輯包裝、(3) 4K 3D 運鏡預算制與程序化視覺，提供「去模板化」、「設計行話精準調控」與「三方向實拍打磨環」的完整工作流。
---

# 4K MV Anti-Slop Design Director (SAVAP 專屬高端審美與去 AI 味總監引擎)

本 Skill 將 GitHub 八大頂流審美技能（`taste-skill`、`impeccable`、`huashu-design`、`diagram-design`、`hallmark`、`awesome-claude-design`、`frontend-design`、`claude-artisan`）的核心設計系統，與本專案的 **SAVAP 4K 純特效管線**、**36 大超現實大師風格 (`surreal_36_styles.py`)** 及 **數位藝術總監 (`art_director_sentinel.py`)** 深度耦合。

---

## 一、 專案「反 AI 味 (Anti-Slop)」十條鐵律 (The SAVAP Craft Floor)

> 汲取自 `hallmark` (The Floor)、`impeccable` (Craft Floor)、`taste-skill` 與 `frontend-design`。在編寫任何專案 HTML 看板、PyQt6 QSS 介面、YouTube 封面模板或 4K 視覺疊加層時，**以下禁令不可豁免**：

1. **嚴禁廉價紫藍漸層與螢光字 (`No AI Purple-Cyan Slop`)**：
   - 禁止在標題或背景使用預設的 `linear-gradient(135deg, #00f0ff, #b026ff)` 搭配 `-webkit-background-clip: text` 漸層文字，或無意義的毛玻璃發光卡片（例如早期 `art_director_dashboard.html` 的典型 AI 模板味）。
   - **替代方案**：層級靠**字重 (Font Weight)**、**字級比例 (Modular Scale)** 與**高反差純色/Oklab 單一強調色**建立。
2. **Token-First 唯一真實來源 (`Zero Hardcoded Hex Outside :root`)**：
   - 所有顏色、字體、圓角與間距必須定義於 `:root` CSS 變數（或 PyQt 主題字典）中，組件內嚴禁散落硬編碼色碼。
3. **拒絕無意義的 Kicker / 假工程標籤 (`No Fake Telemetry & Eyebrow Slop`)**：
   - 嚴禁在每個標題上方加全大寫小標籤（如 `// INTELLIGENCE LAYER`）、禁止用中點連接偽標籤（`A · B · C`）、禁止在按鈕尾部硬塞 `→`，禁止用 Emoji（🏛️📊🎥⚡）代替專業單色矢量圖標或排印符號。
4. **誠實數據與雙語微排印 (`Content Discipline & Tabular Numerics`)**：
   - 介面上的每一串數字與文字必須對應真實遙測數據（如真實 FPS、DOVER TQE/AQE、BPM、Oklab 色度值），未載入時顯示明確的 `--` 或 `Idle`，嚴禁編造假數據充場面。
   - 所有計時器、幀數、BPM、分貝與雷達分值必須強制啟用等寬數字對齊：`font-variant-numeric: tabular-nums; font-feature-settings: "tnum" 1;`。
   - 中英數混排嚴守「盤谷之妙」（中文與半形英數間保留半形空格，行高 1.65~1.8）。
5. **拒絕卡片套卡片 (`No Nested Ghost Cards`)**：
   - 禁止在圓角卡片內再套一層帶邊框與陰影的小卡片，也禁止「左側一條彩色粗邊框 (`border-left: 3px solid cyan`)」的 AI 招牌偷懶寫法。使用 **1px 髮絲分割線 (`hairline grid`)** 或底色明度差來區分區塊。
6. **八大美學錨點鎖定，禁止混血四不像 (`Anchor Fidelity`)**：
   - 每次設計介面或圖卡時，必須從指定錨點（如 `Data-Dense Pro`、`Swiss Editorial`、`Industrial Terminal`、`Cinematic Dark`）中鎖定**唯一一種**並徹底貫徹，禁止將瑞士網格、賽博霓虹與圓角毛玻璃混在同一畫面。
7. **瀏覽器與宿主原生細節接管 (`Theme Browser & Host Surfaces`)**：
   - 捲軸 (`::-webkit-scrollbar`)、文字反白選取 (`::selection`)、焦點外框 (`:focus-visible`) 必須與主題色一致，消除預設瀏覽器白邊與原生粗糙感。
8. **架構圖與視覺化減法法則 (`Diagram Density 4/10 & Orthogonal Connectors`)**：
   - 繪製音訊架構圖、渲染管線圖或節點圖時（參考 `diagram-design`）：單圖節點數 $\le 9$，連接線一律使用**正交直角圓弧 (`r=8` orthogonal elbows)**，嚴禁斜線交叉與無遮罩壓線文字；珊瑚紅/強調色全圖最多只給 1~2 個核心瓶頸節點。
9. **動效克制與硬體加速 (`Motion Discipline`)**：
   - 嚴禁 `transition: all`，嚴禁對 `width`、`height`、`top`、`left` 做動畫；只允許 `transform` 與 `opacity`，並採用指數緩出 (`cubic-bezier(0.16, 1, 0.3, 1)`)。
10. **先看截圖再交付 (`Render-and-Look Polish Loop`)**：
    - 任何視覺或 UI 改動完成後，必須透過截圖或抽幀親眼檢視「最傷畫面的三處缺陷」，修正後才算完成。

---

## 二、 4K MV 專案四大工作表面模式路由 (Surface Mode Routing)

借鑑 `impeccable` 的 **Modes** 與 `awesome-claude-design` 的美學家族，根據本專案的不同產出物自動切換審美策略：

| 專案表面 (Surface) | 對應專案檔案 / 模組 | 鎖定審美模式與流派錨點 | 核心設計準則 |
| :--- | :--- | :--- | :--- |
| **1. 專業遙測看板與編輯器 UI**<br>*(Operate Mode)* | `art_director_dashboard.html`<br>`realtime_watchdog_dashboard.html`<br>`visual_studio.py` (PyQt6 Tabs) | **Data-Dense Pro / Industrial**<br>*(對標 ClickHouse / Linear / Teenage Engineering)* | 純黑或深曜石底 (`#090A0D`)、1px 髮絲網格、零光暈、全等寬數值 (`tabular-nums`)、單一高能訊號色（琥珀金 `#FFB800` 或青綠 `#00E676`）、高掃描效率。 |
| **2. YouTube 4K 封面與 Shorts 圖卡**<br>*(Persuade Mode)* | `shorts_exporter_tab.py`<br>`youtube_video_optimizer_tab.py`<br>社群輪播與專輯封面 | **Swiss Editorial / Brutalist / Auteur**<br>*(結合 `swiss-editorial-typography` 與 `huashu-design`)* | **三方向門 (3-Direction Gate)**：先出 3 張不同構圖與配色的封面候選板（大字報極簡 / 黃金幀劇照滿版 / 瑞士網格技術卡）；0px 直角、極端字級反差 (`clamp(64px, 8vw, 120px)`)。 |
| **3. 4K MV 3D 場景與流體渲染**<br>*(Experience Mode)* | `ambient_chronos_director.py`<br>`cinedance_compiler.py`<br>`surreal_36_styles.py`<br>`staging_engine.py` | **Cinematic Auteur & Camera Budget**<br>*(結合 `huashu-design` 運鏡預算制 + `3d-cinematic-staging`)* | 界面完全退場；嚴格執行**運鏡舒適預算**、**Oklab 感知色彩和聲**與 **DOVER TQE/AQE 雙軌把關**。 |
| **4. 管線架構圖與驗收認證書**<br>*(Read Mode)* | `*_Art_Director_Certificate.md`<br>`docs/` 技術架構圖与報告 | **Editorial Schematic**<br>*(結合 `diagram-design`)* | 暖白紙底 (`#F5F5F3`) 或深色編輯風、Instrument Serif 標題 + Geist Sans 節點 + Geist Mono 參數、正交折線、密度 4/10。 |

---

## 三、 運鏡預算制與 4K 電影級動態規範 (Camera Budget & Motion Grammar)

將 `huashu-design/references/camera-language.md` 的「運鏡預算制」引入本專案的 4K 渲染引擎 (`ambient_chronos_director.py` 與 `director_choreographer.py`)，根治 AI 視覺常見的「無動機亂晃、死板等速縮放與頻繁切鏡眩暈感」：

1. **A1 可見性不變量 (Visibility Invariant)**：
   - 核心 3D 具象資產（Hero Prop）任何時刻必須保持在可視安全區（含 8% 安全邊距）內，且幾何顯著性 $P_{geom} \in [25\%, 55\%]$。
2. **A2 注意力舒適預算 (Attention Comfort Budget)**：
   - **相鄰大運鏡變化間隔**：Ambient / Drone 曲風 $\ge 5.0\text{s}$（克制檔）；Techno / 律動曲風 $\ge 2.6\text{s}$。
   - **15 秒窗口內運鏡轉折**：最多 $\le 3 \sim 4$ 次。超出預算時寧可保持靜止凝視（Stillness Crystal Freeze），不可無故晃動。
   - **推進倍率門檻**：低於 $1.25\times$ 的無意義微幅縮放一律砍掉（定場微呼吸 $1.06\times$ 除外）；上限 $\le 2.3\times$ 以保護 4K 點雲與材質銳利度。
   - **禁止「出-進-出」往復泵動 (No Yo-Yo Pumping)**：兩段聚焦之間若間隔極短，直接平滑平移 (`pan`) 銜接下一焦點，不退回 $1.0\times$ 全景。
3. **速度感來自非對稱加速度，而非均速 (Asymmetric Ballistic Easing)**：
   - 嚴禁線性運動。所有聲學驅動與鏡頭推進必須走對數時長或二階質量-彈簧-阻尼（瞬態 15ms 衝擊 + 450ms 黏滯沉降）。

---

## 四、 設計行話指令集 (Impeccable Design Verbs for SAVAP)

借鑑 `pbakaus/impeccable`，你可以直接在對話中對 Agent 下達以下精準設計指令，Agent 將自動對應執行：

- **`/impeccable critique [目標]`**：使用 UX 與計算美學雙重標準（對比度、視覺力矩、AI 模板味指紋）對指定看板、UI 或 MV 抽檢幀進行毒舌評審與量化打分。
- **`/impeccable polish [目標]`**：出貨前終極打磨——統一 `:root` Token、對齊 `tabular-nums`、清除邊緣溢位、修復焦點狀態與文字孤行 (`text-wrap: balance`)。
- **`/impeccable bolder [目標]`**：打破平庸安全牌——放大主視覺比例、拉開字級極端反差（Hero 大字 vs 11px 元數據）、加深明暗對照比（Chiaroscuro $12:1$）。
- **`/impeccable quieter [目標]`**：降噪與收斂——刪除多餘裝飾框、砍掉發光陰影與漸層色、將同時競爭的強調色收斂為唯一 1 種、放慢運鏡頻率。
- **`/impeccable distill [目標]`**：極簡提純——刪除所有不承載核心資訊的次要面板、Kicker 標籤與冗餘連接線，讓核心畫面或數據獨佔視覺中心。
- **`/huashu 3-directions [目標]`**：啟動花叔「三方向門」——在正式生成封面、看板或新視覺主題前，先用「最佳設計師思維」、「現實標竿參照」、「風格庫抽籤」產出 3 個截然不同的真實 HTML/畫面初稿供你挑選。

---

## 五、 跨全局頂級設計資源調用指南 (Installed Skill Cross-References)

當執行具體設計與視覺任務時，可按需調用已安裝於全局 (`~/.gemini/config/skills/`) 的八大原始技能資源庫：

1. **需要查詢 199 種完整流派 CSS Tokens 與組件規範**：
   - 讀取 `/Users/unclerm/.gemini/config/skills/claude-artisan/references/00-flagship-implementation-specs/<slug>.md`
   - 或執行 `python3 /Users/unclerm/.gemini/config/skills/claude-artisan/scripts/generate_tokens.py --list`
2. **需要對標 Linear / RunwayML / ClickHouse / The Verge 等頂級產品的 `DESIGN.md`**：
   - 讀取 `/Users/unclerm/.gemini/config/skills/awesome-claude-design/design-md/<family>/<brand>.md`
3. **需要繪製雜誌級 SVG 系統架構圖、流程圖、桑基圖、雷達圖（51 種圖表）**：
   - 讀取 `/Users/unclerm/.gemini/config/skills/diagram-design/SKILL.md` 與對應的 `references/type-*.md`
4. **需要執行前端 Anti-Slop 自動化檢測 (`sloplint` / `design_lint` / `consistency_audit`)**：
   - `node /Users/unclerm/.gemini/config/skills/hallmark/scripts/sloplint.mjs <file>`
   - `python3 /Users/unclerm/.gemini/config/skills/huashu-design/scripts/design_lint.py check <file>`
   - `python3 /Users/unclerm/.gemini/config/skills/claude-artisan/scripts/consistency_audit.py <dir> --tokens <css>`
5. **需要調用 Impeccable 的 20+ 個專項設計子命令 (`bolder`, `quieter`, `distill`, `typeset`, `colorize`, `animate`)**：
   - 讀取 `/Users/unclerm/.gemini/config/skills/impeccable/reference/<command>.md`
