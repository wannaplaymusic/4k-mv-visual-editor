# 4K MV Visual Integration Editor (v3.1)

[![Release](https://img.shields.io/badge/Release-v3.1.0-dc2626.svg)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/Python-3.10%20|%203.11-blue.svg)](https://www.python.org/)
[![PyQt6](https://img.shields.io/badge/GUI-PyQt6%20+%20Isolated%20WebEngine-green.svg)](https://www.riverbankcomputing.com/software/pyqt/)

專為創作者與視覺藝術家打造的 **4K / 9:16 音畫整合與視覺模組智能進化工作站**。
本專案以 **下載的 p5.js / WebGL / GLSL 視覺模組庫 (`custom_visuals/`)** 為核心，結合 **SQLite 基因索引庫**、**三層模組智能進化引擎**、**本機隔離沙盒 (`127.0.0.1`)** 與 **原生 4K / 9:16 確定性母帶渲染管線**，實現從親本策展、模組進化、音訊分鏡編排到商業級母帶輸出的完整閉環。

---

## 核心架構（v3.1）

### 1. 📦 基因模組庫與策展 (`custom_visuals_library_tab.py` + `core/module_vault_db.py`)
- 透過 SQLite (`assets_cache/module_genome.db`) 增量索引 4,500+ 下載視覺模組，毫秒級檢索與 `Tier-S / A / B / Archive` 分級。
- 支援一鍵 **「🧬 送去智能進化實驗室」**、星標收藏、縮圖預覽與代碼檢視。

### 2. 🧬 三層視覺模組智能進化引擎 (`core/module_evolution_engine.py` + `module_evolution_lab_tab.py`)
- **Level 1（零崩潰・自動音畫賦能與參數突變）**：自動將靜態／滑鼠互動模組的 `mouseX/mouseY` 安全轉接至統一契約 `window.SAVAP_AUDIO`，注入 `@wizard` 推子與 Canvas 級調色濾鏡，離線即可秒產 4 格候選子代，支援 Gen 1 → Gen 2+ 連續進化。
- **Level 2（定向美學突變）& Level 3（跨模組基因雜交 Crossover）**：結合本地 Ollama 或雲端大模型進行定向突變與雙親雜交，所有子代強制通過 `node --check` 語法與結構活體閘門。
- **2×2 視覺選種台**：直接送右側隔離沙盒即時動態預覽（完整繼承親本 `custom_html / inline_assets`），由創作者點擊「💎 收編入庫 (Tier-S)」並自動寫入世代血統 `lineage`。

### 3. 🛡️ 隔離沙盒與誠實技術把關 (`core/sandbox_server.py` + `art_director_sentinel.py` + `tools/preview_gate.py`)
- **嚴格白名單本機 HTTP 沙盒**：僅開放 `custom_visuals/libs/`、`custom_visuals/assets/`、`js_cache/`、`shaders/` 與 `ambient_color_guard.js`（真 OKLCH 護色鎖），禁止目錄列表與敏感憑證存取（403 攔截）。
- **誠實像素遙測與 Fail-Closed 閘門**：`ArtDirectorSentinel` 與 `distribution_quality_gate.py` 採用確定性像素統計防黑屏／凍幀／曝光異常，嚴禁 0 幀偽造高分；搭配 Pillow CJK 6 格聯排預覽帶（`tools/preview_gate.py`）供人工審美終審。

### 4. 🎞️ 音訊導演編排與 4K / 原生 9:16 母帶工廠 (`main.py` + `audio_analyzer.py` + `llm_director.py` + `post_processor.py`)
- 多頻段聲學分析（BPM、節拍、能量包絡、SSM 曲式切分）+ AI 導演分鏡編排 + 可拖曳多軌時間軸 (`timeline_widget.py`)。
- 原生支援 **4K (3840×2160)** 與 **9:16 Shorts (1080×1920)** 動態畫布比例算繪，絕不橫向拉伸變形。

### 5. 獨立解耦工具 (`standalone_tools/`)
- **YouTube 合規發布與頻道維護**：`python standalone_tools/youtube_distribution/launch_youtube_distribution.py`（單專案 ToS 合規 OAuth、縮圖／隱私批次維護、Shorts 匯出）。
- **復古像素模組生成器**：`standalone_tools/pixel_generator/`。

---

## 快速啟動

```bash
# 建議使用內建 .venv (Python 3.10)
.venv/bin/python main.py
# 或直接雙擊 Launch.command
```

## 執行自動化測試

```bash
.venv/bin/python -m unittest \
  tests/test_v2_audit_hardening.py \
  tests/test_p0_contracts_and_closed_loop.py \
  tests/test_p1_all_tracks.py \
  tests/test_art_director_sentinel.py \
  tests/test_row9_adversarial_fx_matrix.py \
  tests/test_cinedance_compiler.py
```

詳細版本演進請見 [CHANGELOG.md](CHANGELOG.md)。
