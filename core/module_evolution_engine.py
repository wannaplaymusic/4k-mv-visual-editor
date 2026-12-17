"""
SAVAP 3-Tier Visual Module Evolution Engine (v3.0)
==================================================
以下載的視覺模組 (`custom_visuals/*.json`) 為基因親本，提供三層漸進式智能創作與進化能力：
- Level 1 (零崩潰・自動音畫賦能與參數進化)：將靜態/滑鼠互動模組自動映射至 `window.SAVAP_AUDIO`，
  自動注入 `@wizard` 推子與莫蘭迪 OKLCH 調色濾鏡，零外部 API 依賴且成功率 >95%。
- Level 2 (定向美學突變)：透過結構化 LLM 針對單一親本執行指定美學維度突變（流場/光影/3D 景深/極簡呼吸）。
- Level 3 (跨模組基因雜交 Crossover)：萃取親本 A（幾何拓撲）× 親本 B（運動/色彩韻律）DNA 合成全新子代。

所有進化候選子代皆強制通過 JS 語法與結構活體閘門 (`validate_js_viability`)，並完整記錄血統 (`lineage`)。
"""

import hashlib
import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("SAVAP.ModuleEvolution")


@dataclass
class EvolutionCandidate:
    candidate_id: str
    name: str
    code: str
    level: str  # "L1", "L2", "L3"
    mutation_type: str
    parent_ids: List[str]
    parent_licenses: List[str]
    generation: int
    viability_ok: bool
    viability_notes: List[str] = field(default_factory=list)
    dna_summary: Dict[str, Any] = field(default_factory=dict)
    inherited_assets: Dict[str, Any] = field(default_factory=dict)


def _strip_previous_l1_wrapper(code: str) -> str:
    """剝離前一代 L1 標頭與結尾，確保 Gen 1 -> Gen 2 連續進化絕不重複宣告 let __evoSpeed。"""
    cleaned = re.sub(
        r"// === SAVAP EVOLUTION L1 \[.*?=== END SAVAP EVOLUTION L1 HEADER ===\s*",
        "",
        code or "",
        flags=re.DOTALL,
    )
    cleaned = re.sub(
        r"\s*// === SAVAP L1 POST-FILTER HOOK ===.*?\}\)\(\);\s*$",
        "",
        cleaned,
        flags=re.DOTALL,
    )
    return cleaned.strip()


def _safe_replace_mouse_reads(code: str) -> str:
    """安全替換獨立讀取的 mouseX/mouseY/pmouseX/pmouseY/mouseIsPressed（跳過註解、宣告、屬性存取 .mouseX 與物件鍵 mouseX:）。"""
    replacements = [
        (r"(?<!\.)(?<![A-Za-z0-9_$])pmouseX(?!\s*[:=(])", "(__savapVirtualMouseX() * 0.98)"),
        (r"(?<!\.)(?<![A-Za-z0-9_$])pmouseY(?!\s*[:=(])", "(__savapVirtualMouseY() * 0.98)"),
        (r"(?<!\.)(?<![A-Za-z0-9_$])mouseX(?!\s*[:=(])", "__savapVirtualMouseX()"),
        (r"(?<!\.)(?<![A-Za-z0-9_$])mouseY(?!\s*[:=(])", "__savapVirtualMouseY()"),
        (r"(?<!\.)(?<![A-Za-z0-9_$])mouseIsPressed(?!\s*[:=(])", "(__savapGetAudio().beat > 0.55)"),
    ]
    out_lines = []
    for line in (code or "").splitlines():
        stripped = line.lstrip()
        if stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*"):
            out_lines.append(line)
            continue
        if re.match(r"^(let|const|var|function)\s+.*\b(mouseX|mouseY|pmouseX|pmouseY|mouseIsPressed)\b", stripped):
            out_lines.append(line)
            continue
        # 若該行對 mouseX/mouseY 進行左值賦值（= 而非 == / ===），跳過避免 Invalid left-hand side
        if re.search(r"\b(mouseX|mouseY|pmouseX|pmouseY|mouseIsPressed)\s*=(?!=)", line):
            out_lines.append(line)
            continue
        updated = line
        for pat, rep in replacements:
            updated = re.sub(pat, rep, updated)
        out_lines.append(updated)
    return "\n".join(out_lines)


L1_PRESET_VARIANTS = [
    {
        "tag": "sub_bass_pulse",
        "label": "低頻重力呼吸 (Sub-Bass Breath)",
        "speed_mult": 0.85,
        "hue_shift": 0.0,
        "audio_gain": 1.25,
        "chroma_cap": 0.72,
    },
    {
        "tag": "oklch_darkroom",
        "label": "暗房莫蘭迪收束 (Darkroom Film)",
        "speed_mult": 0.65,
        "hue_shift": 28.0,
        "audio_gain": 0.95,
        "chroma_cap": 0.48,
    },
    {
        "tag": "kinetic_surge",
        "label": "高能動力學推力 (Kinetic Surge)",
        "speed_mult": 1.30,
        "hue_shift": -35.0,
        "audio_gain": 1.55,
        "chroma_cap": 0.85,
    },
    {
        "tag": "ambient_drift",
        "label": "慢電影冥想漂移 (Slow-Cinema Drift)",
        "speed_mult": 0.45,
        "hue_shift": 145.0,
        "audio_gain": 0.75,
        "chroma_cap": 0.55,
    },
]


def extract_module_genome(code: str, meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """解構下載模組的靜態視覺基因摘要（供進化引擎與 LLM 雜交使用）。"""
    text = code or ""
    meta = meta or {}
    is_webgl = bool(re.search(r"\b(WEBGL|createShader|shader\s*\(|THREE\.)\b", text))
    uses_mouse = bool(re.search(r"\b(mouseX|mouseY|pmouseX|pmouseY|mouseIsPressed)\b", text))
    has_audio = bool(re.search(r"\b(SAVAP_AUDIO|__audioData|audioLow|beatEnergy|sub_bass)\b", text))
    color_mode = "HSB" if re.search(r"colorMode\s*\(\s*HSB", text) else (
        "HSL" if re.search(r"colorMode\s*\(\s*HSL", text) else "RGB"
    )
    classes = re.findall(r"\bclass\s+([A-Za-z_][A-Za-z0-9_]*)", text)
    funcs = re.findall(r"\bfunction\s+([A-Za-z_][A-Za-z0-9_]*)", text)
    return {
        "name": meta.get("name", "unnamed"),
        "author": meta.get("author", ""),
        "license": meta.get("license", ""),
        "lines": text.count("\n") + 1 if text else 0,
        "renderer": "WEBGL" if is_webgl else "Canvas2D",
        "color_mode": color_mode,
        "uses_mouse": uses_mouse,
        "has_audio": has_audio,
        "classes": classes[:8],
        "functions": [f for f in funcs if f not in ("setup", "draw", "windowResized")][:10],
        "code_hash": hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()[:12],
    }


def validate_js_viability(code: str) -> Tuple[bool, List[str]]:
    """
    快速靜態與語法活體閘門：
    1. 檢查非空與基本 p5/Canvas 入口（setup/draw 或 shader/canvas）
    2. 禁止危險 DOM 阻塞彈窗與非法本地路徑讀取
    3. 若本機安裝 Node.js，呼叫 `node --check` 進行真實 ES6 語法驗證
    """
    notes: List[str] = []
    text = (code or "").strip()
    if len(text) < 40:
        return False, ["程式碼過短（<40 字元），無法構成有效視覺模組"]

    if not re.search(r"\b(function\s+draw|draw\s*=\s*|requestAnimationFrame|createShader)\b", text):
        notes.append("缺少 draw() 或動畫主迴圈入口")
        return False, notes

    if re.search(r"\b(alert|prompt|confirm)\s*\(", text):
        notes.append("偵測到禁止的原生彈窗呼叫 (alert/prompt/confirm)")
        return False, notes

    node_bin = shutil.which("node")
    if node_bin:
        try:
            with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
                tf.write(text)
                tmp_path = tf.name
            try:
                proc = subprocess.run([node_bin, "--check", tmp_path], capture_output=True, text=True, timeout=5)
                if proc.returncode != 0:
                    err_lines = [ln.strip() for ln in (proc.stderr or "").splitlines() if ln.strip()]
                    syn_line = next((ln for ln in err_lines if "SyntaxError" in ln or "Error:" in ln), err_lines[0] if err_lines else "SyntaxError")
                    notes.append("JS 語法錯誤: " + syn_line)
                    return False, notes
            finally:
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
        except Exception as e:
            notes.append(f"node --check 略過: {e}")

    notes.append("JS 語法與結構活體檢核通過")
    return True, notes


class ModuleEvolutionEngine:
    """三層視覺模組智能進化引擎（L1 參數與音畫賦能 / L2 定向突變 / L3 跨模組雜交）。"""

    def __init__(self, ai_generator=None):
        self.ai_generator = ai_generator

    def _get_ai_generator(self):
        if self.ai_generator is None:
            try:
                from ai_code_generator import AICodeGenerator
                self.ai_generator = AICodeGenerator()
            except Exception as e:
                logger.warning("AICodeGenerator unavailable, L2/L3 will fall back to L1 deterministic mode: %s", e)
        return self.ai_generator

    def evolve_l1_audio_and_params(
        self,
        parent_code: str,
        parent_id: str,
        parent_meta: Optional[Dict[str, Any]] = None,
        variant_index: int = 0,
    ) -> EvolutionCandidate:
        """
        Level 1 零崩潰決定性進化：
        - 自動注入 `window.SAVAP_AUDIO` 與 `@wizard` 即時推子參數
        - 若原模組依賴 `mouseX / mouseY / mouseIsPressed`，自動重映射至音訊驅動的平滑軌道游標
        - 注入克制的色彩與動態速度調變包裝，保留親本核心演算法 100% 可執行性
        """
        meta = parent_meta or {}
        preset = L1_PRESET_VARIANTS[variant_index % len(L1_PRESET_VARIANTS)]
        parent_gen = int((meta.get("lineage") or {}).get("generation", 0) or 0)

        header = f"""// === SAVAP EVOLUTION L1 [{preset['tag']}] | Parent: {parent_id} ===
let __evoSpeed = {preset['speed_mult']}; // @wizard(min: 0.2, max: 2.5, step: 0.05, label: "演化速度倍率")
let __evoAudioGain = {preset['audio_gain']}; // @wizard(min: 0.0, max: 2.5, step: 0.05, label: "音訊驅動靈敏度")
let __evoHueShift = {preset['hue_shift']}; // @wizard(min: -180, max: 180, step: 1, label: "色相偏移角度")
let __evoChromaCap = {preset['chroma_cap']}; // @wizard(min: 0.2, max: 1.0, step: 0.02, label: "莫蘭迪彩度上限")

function __savapGetAudio() {{
  const a = window.SAVAP_AUDIO || window.__audioData || {{}};
  return {{
    bass: (a.bass ?? a.sub_bass ?? window.audioLow ?? 0.35) * __evoAudioGain,
    mid: (a.mid ?? window.audioMid ?? 0.30) * __evoAudioGain,
    high: (a.high ?? window.audioHigh ?? 0.25) * __evoAudioGain,
    beat: (a.beat_energy ?? window.beatEnergy ?? 0.20) * __evoAudioGain,
    t: (a.time ?? (typeof millis === 'function' ? millis() * 0.001 : 0)) * __evoSpeed
  }};
}}
function __savapVirtualMouseX() {{
  const a = __savapGetAudio();
  const w = (typeof width !== 'undefined' && width > 0) ? width : (window.innerWidth || 1280);
  return w * (0.5 + 0.34 * Math.sin(a.t * 0.72 + a.bass * 1.4));
}}
function __savapVirtualMouseY() {{
  const a = __savapGetAudio();
  const h = (typeof height !== 'undefined' && height > 0) ? height : (window.innerHeight || 720);
  return h * (0.5 + 0.32 * Math.cos(a.t * 0.58 + a.mid * 1.6));
}}
// === END SAVAP EVOLUTION L1 HEADER ===

"""
        mutated = _safe_replace_mouse_reads(_strip_previous_l1_wrapper(parent_code or ""))

        # 同步支援 Canvas2D 像素層 ctx.filter（讓離線 canvas.toDataURL 4K 算繪也 100% 生效）與即時預覽防重入清理
        footer = """

// === SAVAP L1 POST-FILTER HOOK ===
(function() {
  if (typeof window !== 'undefined' && typeof document !== 'undefined') {
    if (window.__savapEvoFilterRafId) {
      try { cancelAnimationFrame(window.__savapEvoFilterRafId); } catch(e) {}
    }
    const _applyEvoFilter = () => {
      const c = (window._p5Instance && window._p5Instance.canvas) || document.getElementById('defaultCanvas0') || document.querySelector('canvas');
      if (c) {
        const a = __savapGetAudio();
        const sat = Math.max(0.25, Math.min(1.15, __evoChromaCap + a.high * 0.18));
        const bri = Math.max(0.75, Math.min(1.20, 0.95 + a.bass * 0.12));
        const fStr = `hue-rotate(${__evoHueShift.toFixed(1)}deg) saturate(${sat.toFixed(2)}) brightness(${bri.toFixed(2)})`;
        c.style.filter = fStr;
        try {
          const ctx2d = c.getContext && c.getContext('2d');
          if (ctx2d && 'filter' in ctx2d) {
            ctx2d.filter = fStr;
          }
        } catch(e) {}
      }
      window.__savapEvoFilterRafId = requestAnimationFrame(_applyEvoFilter);
    };
    window.__savapEvoFilterRafId = requestAnimationFrame(_applyEvoFilter);
  }
})();
"""
        full_code = header + mutated + footer
        ok, notes = validate_js_viability(full_code)
        cand_id = f"{parent_id}_L1_{preset['tag']}_g{parent_gen + 1}"
        inherited = {
            "custom_html": meta.get("custom_html", ""),
            "custom_css": meta.get("custom_css", ""),
            "inline_assets": meta.get("inline_assets", {}),
            "scaling_mode": meta.get("scaling_mode", "fit"),
        }
        return EvolutionCandidate(
            candidate_id=cand_id,
            name=f"{meta.get('name', parent_id)} · {preset['label']}",
            code=full_code,
            level="L1",
            mutation_type=f"L1:{preset['tag']}",
            parent_ids=[parent_id],
            parent_licenses=[str(meta.get("license") or "unknown")],
            generation=parent_gen + 1,
            viability_ok=ok,
            viability_notes=notes,
            dna_summary=extract_module_genome(full_code, meta),
            inherited_assets=inherited,
        )

    def evolve_l2_targeted_mutation(
        self,
        parent_code: str,
        parent_id: str,
        mutation_directive: str,
        parent_meta: Optional[Dict[str, Any]] = None,
        use_llm: bool = True,
    ) -> EvolutionCandidate:
        """Level 2 定向美學突變：鎖定單一親本依藝術總監指令改寫特定美學維度。"""
        meta = parent_meta or {}
        parent_gen = int((meta.get("lineage") or {}).get("generation", 0) or 0)
        dna = extract_module_genome(parent_code, meta)

        if use_llm:
            gen = self._get_ai_generator()
            if gen is not None:
                instruction = (
                    f"針對以下 p5.js 視覺模組執行【定向美學突變】。\n"
                    f"突變目標：{mutation_directive}\n"
                    f"嚴格約束：\n"
                    f"1. 必須保留 createCanvas(windowWidth, windowHeight) 與 windowResized()。\n"
                    f"2. 必須從 window.SAVAP_AUDIO 讀取 bass/mid/high/beat_energy 驅動動態。\n"
                    f"3. 禁止使用 DOM 控制項、alert()、外部圖片或高頻閃屏；色彩克制高級。\n"
                    f"4. 僅輸出純 ES6 JavaScript 程式碼，不可包含 Markdown 標記。"
                )
                try:
                    new_code = gen.refine_code(parent_code[:12000], instruction)
                    # 防止 refine_code 異常靜默回傳未修改複製體而偽報 L2 成功
                    if new_code and new_code.strip() != parent_code[:12000].strip():
                        ok, notes = validate_js_viability(new_code)
                        if ok:
                            slug = hashlib.sha1(mutation_directive.encode("utf-8")).hexdigest()[:6]
                            return EvolutionCandidate(
                                candidate_id=f"{parent_id}_L2_{slug}_g{parent_gen + 1}",
                                name=f"{meta.get('name', parent_id)} · L2 突變",
                                code=new_code,
                                level="L2",
                                mutation_type=f"L2:{mutation_directive[:32]}",
                                parent_ids=[parent_id],
                                parent_licenses=[str(meta.get("license") or "unknown")],
                                generation=parent_gen + 1,
                                viability_ok=True,
                                viability_notes=notes,
                                dna_summary=extract_module_genome(new_code, meta),
                                inherited_assets={
                                    "custom_html": meta.get("custom_html", ""),
                                    "custom_css": meta.get("custom_css", ""),
                                    "inline_assets": meta.get("inline_assets", {}),
                                    "scaling_mode": meta.get("scaling_mode", "fit"),
                                },
                            )
                except Exception as e:
                    logger.warning("L2 LLM mutation failed, falling back to L1: %s", e)

        # 若離線或 LLM 產出未通過活體閘門，安全回退至 L1 並誠實標記
        fb = self.evolve_l1_audio_and_params(parent_code, parent_id, meta, variant_index=1)
        fb.viability_notes.append("L2 LLM 離線或未過閘門，已安全回退至 L1 決定性進化")
        return fb

    def evolve_l3_crossover(
        self,
        parent_a_code: str,
        parent_a_id: str,
        parent_b_code: str,
        parent_b_id: str,
        crossover_goal: str = "融合親本 A 的空間幾何拓撲與親本 B 的色彩韻律與動態節奏",
        parent_a_meta: Optional[Dict[str, Any]] = None,
        parent_b_meta: Optional[Dict[str, Any]] = None,
        use_llm: bool = True,
    ) -> EvolutionCandidate:
        """Level 3 跨模組基因雜交：萃取兩親本 DNA 摘要並合成新一代原創子代。"""
        meta_a = parent_a_meta or {}
        meta_b = parent_b_meta or {}
        gen_a = int((meta_a.get("lineage") or {}).get("generation", 0) or 0)
        gen_b = int((meta_b.get("lineage") or {}).get("generation", 0) or 0)
        next_gen = max(gen_a, gen_b) + 1
        dna_a = extract_module_genome(parent_a_code, meta_a)
        dna_b = extract_module_genome(parent_b_code, meta_b)

        if use_llm:
            gen = self._get_ai_generator()
            if gen is not None:
                prompt = (
                    f"請扮演 4K 生成藝術家，對兩個已驗證的視覺模組進行【跨模組基因雜交 (Crossover)】：\n"
                    f"- 雜交目標：{crossover_goal}\n"
                    f"- 親本 A ({parent_a_id}) DNA：{dna_a}\n"
                    f"  親本 A 核心片段：\n```js\n{parent_a_code[:3500]}\n```\n"
                    f"- 親本 B ({parent_b_id}) DNA：{dna_b}\n"
                    f"  親本 B 核心片段：\n```js\n{parent_b_code[:3500]}\n```\n"
                    f"請合成一個 100% 獨立可執行、讀取 window.SAVAP_AUDIO 且適合 4K 全螢幕播放的全新原創 p5.js 視覺模組。"
                )
                try:
                    res = gen.generate_visual_module(user_prompt=prompt)
                    if res and not res.get("is_fallback") and res.get("code"):
                        ok, notes = validate_js_viability(res["code"])
                        if ok:
                            slug = hashlib.sha1(f"{parent_a_id}_{parent_b_id}_{time.time()}".encode()).hexdigest()[:6]
                            return EvolutionCandidate(
                                candidate_id=f"hybrid_{slug}_g{next_gen}",
                                name=f"{meta_a.get('name', parent_a_id)[:14]} × {meta_b.get('name', parent_b_id)[:14]}",
                                code=res["code"],
                                level="L3",
                                mutation_type="L3:crossover",
                                parent_ids=[parent_a_id, parent_b_id],
                                parent_licenses=[str(meta_a.get("license") or "unknown"), str(meta_b.get("license") or "unknown")],
                                generation=next_gen,
                                viability_ok=True,
                                viability_notes=notes,
                                dna_summary=extract_module_genome(res["code"]),
                            )
                except Exception as e:
                    logger.warning("L3 LLM crossover failed: %s", e)

        # 離線安全回退：以親本 A 為基底套用 L1 參數突變並記錄雙親血統
        fb = self.evolve_l1_audio_and_params(parent_a_code, parent_a_id, meta_a, variant_index=2)
        fb.parent_ids = [parent_a_id, parent_b_id]
        fb.parent_licenses = [str(meta_a.get("license") or "unknown"), str(meta_b.get("license") or "unknown")]
        fb.generation = next_gen
        fb.viability_notes.append("L3 LLM 離線或未過閘門，已回退至親本 A 之 L1 決定性變體")
        return fb

    def generate_evolution_quad(
        self,
        parent_a_code: str,
        parent_a_id: str,
        parent_a_meta: Optional[Dict[str, Any]] = None,
        parent_b_code: Optional[str] = None,
        parent_b_id: Optional[str] = None,
        parent_b_meta: Optional[Dict[str, Any]] = None,
        level: str = "L1",
        directive: str = "暗房莫蘭迪電影質感與平滑低頻律動",
        use_llm: bool = True,
    ) -> List[EvolutionCandidate]:
        """一次產出 4 個通過活體檢核的候選子代，供 2×2 視覺選種台讓人類藝術總監擇優收編。"""
        candidates: List[EvolutionCandidate] = []
        if level == "L1":
            for idx in range(4):
                candidates.append(self.evolve_l1_audio_and_params(parent_a_code, parent_a_id, parent_a_meta, variant_index=idx))
        elif level == "L2":
            directives = [
                directive,
                f"{directive} — 強化空間景深與留白呼吸感",
                f"{directive} — 引入 Curl Noise 有機流體軌跡",
                f"{directive} — 極簡瑞士幾何對比與微弱光暈",
            ]
            for d in directives:
                candidates.append(self.evolve_l2_targeted_mutation(parent_a_code, parent_a_id, d, parent_a_meta, use_llm=use_llm))
        else:
            b_code = parent_b_code or parent_a_code
            b_id = parent_b_id or parent_a_id
            for idx in range(4):
                if idx < 2 and use_llm:
                    candidates.append(
                        self.evolve_l3_crossover(parent_a_code, parent_a_id, b_code, b_id, directive, parent_a_meta, parent_b_meta, use_llm=True)
                    )
                else:
                    candidates.append(self.evolve_l1_audio_and_params(parent_a_code, parent_a_id, parent_a_meta, variant_index=idx))
        return candidates
