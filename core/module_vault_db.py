"""
SAVAP Module Vault SQLite Index & Genome Registry (v3.0)
========================================================
取代啟動時同步 `json.load()` 4,594 檔的主執行緒凍結問題，並為「下載模組提純 + 智能進化」
提供毫秒級檢索、Tier-S/A/B/Archive 分級、授權追蹤與世代血統 (Lineage) 持久化儲存。
"""

import hashlib
import json
import logging
import os
import re
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("SAVAP.ModuleVaultDB")

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "assets_cache" / "module_genome.db"

_RE_WEBGL = re.compile(r"\b(WEBGL|createShader|shader\s*\(|THREE\.|gl_FragColor|gl_Position)\b")
_RE_AUDIO = re.compile(r"\b(SAVAP_AUDIO|__audioData|audioLow|audioMid|audioHigh|beatEnergy|sub_bass)\b")
_RE_MOUSE = re.compile(r"\b(mouseX|mouseY|pmouseX|pmouseY|mouseIsPressed)\b")


def analyze_js_traits(code: str) -> Dict[str, Any]:
    """輕量靜態基因特徵掃描（無需啟動瀏覽器即可辨識 WebGL、音訊綁定、滑鼠依賴與行數）。"""
    text = code or ""
    return {
        "code_hash": hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()[:16],
        "code_lines": text.count("\n") + 1 if text else 0,
        "has_webgl": 1 if _RE_WEBGL.search(text) else 0,
        "has_audio_binding": 1 if _RE_AUDIO.search(text) else 0,
        "uses_mouse": 1 if _RE_MOUSE.search(text) else 0,
    }


class ModuleVaultDB:
    """下載視覺模組與進化子代的 SQLite 基因索引庫。"""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self):
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS modules (
                    module_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    thumbnail_path TEXT DEFAULT '',
                    author TEXT DEFAULT '',
                    license TEXT DEFAULT '',
                    url TEXT DEFAULT '',
                    tags_json TEXT DEFAULT '[]',
                    code_hash TEXT DEFAULT '',
                    code_lines INTEGER DEFAULT 0,
                    has_webgl INTEGER DEFAULT 0,
                    has_audio_binding INTEGER DEFAULT 0,
                    uses_mouse INTEGER DEFAULT 0,
                    tier TEXT DEFAULT 'B',
                    generation INTEGER DEFAULT 0,
                    parent_ids_json TEXT DEFAULT '[]',
                    mutation_type TEXT DEFAULT 'downloaded',
                    lineage_json TEXT DEFAULT '{}',
                    expressive_score REAL DEFAULT 0.0,
                    starred INTEGER DEFAULT 0,
                    file_mtime REAL DEFAULT 0.0,
                    updated_at REAL DEFAULT 0.0
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_modules_tier ON modules(tier)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_modules_gen ON modules(generation)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_modules_starred ON modules(starred)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_modules_audio ON modules(has_audio_binding)")

    def sync_from_disk(
        self,
        custom_visuals_dir: str,
        expressive_db_path: Optional[str] = None,
        quarantine_ids: Optional[set] = None,
    ) -> Dict[str, int]:
        """
        增量同步 `custom_visuals/*.json` 至 SQLite（僅重新解析新增或修改過的檔案）。
        並自動依 `module_expressive_db.json` 與靜態品質特徵完成初始 Tier-S/A/B/Archive 分級。
        """
        cv_dir = Path(custom_visuals_dir)
        if not cv_dir.exists():
            return {"scanned": 0, "updated": 0, "removed": 0}

        expressive_map: Dict[str, Dict[str, Any]] = {}
        if expressive_db_path and os.path.exists(expressive_db_path):
            try:
                with open(expressive_db_path, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                if isinstance(raw, dict):
                    expressive_map = raw
            except Exception as e:
                logger.warning("Failed to read expressive DB %s: %s", expressive_db_path, e)

        quarantine_set = set(quarantine_ids or ())
        thumbs_dir = cv_dir / "thumbnails"

        with self._connect() as conn:
            existing_mtimes = {
                row["module_id"]: row["file_mtime"]
                for row in conn.execute("SELECT module_id, file_mtime FROM modules")
            }

            disk_ids = set()
            updated = 0
            now = time.time()
            batch_rows: List[Tuple] = []

            for entry in os.scandir(cv_dir):
                if not entry.is_file() or not entry.name.endswith(".json"):
                    continue
                if entry.name.startswith(".") or entry.name == "module_usage_history.json":
                    continue
                mod_id = entry.name[:-5]
                disk_ids.add(mod_id)
                mtime = entry.stat().st_mtime
                if mod_id in existing_mtimes and abs(existing_mtimes[mod_id] - mtime) < 1e-3:
                    continue

                try:
                    with open(entry.path, "r", encoding="utf-8", errors="ignore") as jf:
                        data = json.load(jf)
                except Exception:
                    continue
                if not isinstance(data, dict):
                    continue

                code = data.get("code", "") or ""
                traits = analyze_js_traits(code)
                lineage = data.get("lineage") if isinstance(data.get("lineage"), dict) else {}
                generation = int(lineage.get("generation", 0) or 0)
                parent_ids = lineage.get("parent_ids", []) if isinstance(lineage.get("parent_ids"), list) else []
                mutation_type = str(lineage.get("mutation_type", "downloaded"))

                thumb_path = ""
                for ext in (".png", ".jpg", ".jpeg", ".webp"):
                    cand = thumbs_dir / f"{mod_id}{ext}"
                    if cand.exists():
                        thumb_path = str(cand)
                        break

                exp_entry = expressive_map.get(mod_id) or expressive_map.get(entry.name) or {}
                exp_score = float(
                    exp_entry.get("confidence_score")
                    or exp_entry.get("aesthetic_score")
                    or exp_entry.get("score")
                    or 0.0
                )
                if exp_score <= 0.0 and exp_entry:
                    exp_score = 0.65

                is_starred = bool(data.get("is_starred") or data.get("starred"))
                # 初始分級：已隔離 -> Archive；星標 / 進化子代 / 高信心 WebGL 或音畫模組 -> S；其餘已驗證 -> A/B
                explicit_tier = data.get("tier")
                if mod_id in quarantine_set or traits["code_lines"] < 5:
                    tier = "Archive"
                elif explicit_tier in ("S", "A", "B", "Archive"):
                    tier = explicit_tier
                elif is_starred or generation >= 1 or (exp_score >= 0.72 and traits["has_webgl"]) or (exp_score >= 0.78 and traits["has_audio_binding"]):
                    tier = "S"
                elif exp_score >= 0.5 or traits["has_audio_binding"] or traits["has_webgl"]:
                    tier = "A"
                else:
                    tier = "B"

                tags = data.get("tags", [])
                if not isinstance(tags, list):
                    tags = [str(tags)]

                batch_rows.append((
                    mod_id,
                    str(data.get("name") or mod_id),
                    entry.path,
                    thumb_path,
                    str(data.get("author") or ""),
                    str(data.get("license") or ""),
                    str(data.get("url") or ""),
                    json.dumps(tags, ensure_ascii=False),
                    traits["code_hash"],
                    traits["code_lines"],
                    traits["has_webgl"],
                    traits["has_audio_binding"],
                    traits["uses_mouse"],
                    tier,
                    generation,
                    json.dumps(parent_ids, ensure_ascii=False),
                    mutation_type,
                    json.dumps(lineage, ensure_ascii=False),
                    exp_score,
                    1 if is_starred else 0,
                    mtime,
                    now,
                ))
                updated += 1

            if batch_rows:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO modules (
                        module_id, name, file_path, thumbnail_path, author, license, url,
                        tags_json, code_hash, code_lines, has_webgl, has_audio_binding, uses_mouse,
                        tier, generation, parent_ids_json, mutation_type, lineage_json,
                        expressive_score, starred, file_mtime, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    batch_rows,
                )

            stale_ids = set(existing_mtimes.keys()) - disk_ids
            if stale_ids:
                conn.executemany("DELETE FROM modules WHERE module_id = ?", [(sid,) for sid in stale_ids])

        return {"scanned": len(disk_ids), "updated": updated, "removed": len(stale_ids)}

    def query_modules(
        self,
        tier: Optional[str] = None,
        search: str = "",
        only_audio_reactive: bool = False,
        only_evolved: bool = False,
        exclude_archive: bool = True,
        limit: int = 48,
        offset: int = 0,
    ) -> Tuple[List[Dict[str, Any]], int]:
        """毫秒級分頁查詢模組基因庫。"""
        where = []
        params: List[Any] = []

        if tier and tier != "ALL":
            where.append("tier = ?")
            params.append(tier)
        elif exclude_archive:
            where.append("tier != 'Archive'")

        if only_audio_reactive:
            where.append("has_audio_binding = 1")
        if only_evolved:
            where.append("generation >= 1")
        if search.strip():
            like = f"%{search.strip()}%"
            where.append("(name LIKE ? OR module_id LIKE ? OR author LIKE ? OR tags_json LIKE ?)")
            params.extend([like, like, like, like])

        where_sql = ("WHERE " + " AND ".join(where)) if where else ""
        with self._connect() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM modules {where_sql}", params).fetchone()[0]
            rows = conn.execute(
                f"""
                SELECT * FROM modules {where_sql}
                ORDER BY starred DESC,
                         CASE tier WHEN 'S' THEN 0 WHEN 'A' THEN 1 WHEN 'B' THEN 2 ELSE 3 END,
                         generation DESC,
                         expressive_score DESC,
                         name ASC
                LIMIT ? OFFSET ?
                """,
                params + [limit, offset],
            ).fetchall()
        return [dict(r) for r in rows], int(total)

    def get_module(self, module_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM modules WHERE module_id = ?", (module_id,)).fetchone()
        return dict(row) if row else None

    def set_tier(self, module_id: str, tier: str) -> bool:
        if tier not in ("S", "A", "B", "Archive"):
            return False
        with self._connect() as conn:
            cur = conn.execute("UPDATE modules SET tier = ?, updated_at = ? WHERE module_id = ?", (tier, time.time(), module_id))
            return cur.rowcount > 0

    def set_starred(self, module_id: str, starred: bool) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE modules SET starred = ?, tier = CASE WHEN ? = 1 THEN 'S' ELSE tier END, updated_at = ? WHERE module_id = ?",
                (1 if starred else 0, 1 if starred else 0, time.time(), module_id),
            )
            return cur.rowcount > 0

    def register_evolved_module(
        self,
        custom_visuals_dir: str,
        module_id: str,
        name: str,
        code: str,
        parent_ids: List[str],
        mutation_type: str,
        generation: int,
        parent_licenses: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        ssim_vs_parent: Optional[float] = None,
        tier: str = "S",
        inherited_assets: Optional[Dict[str, Any]] = None,
    ) -> str:
        """將進化後的新子代模組落盤為標準 JSON（含完整血統 Lineage 與親本依賴繼承）並同步註冊進 SQLite。"""
        safe_id = re.sub(r"[^A-Za-z0-9_\-]", "_", module_id)[:64] or f"evolved_{int(time.time())}"
        out_path = Path(custom_visuals_dir) / f"{safe_id}.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)

        lineage = {
            "parent_ids": list(parent_ids),
            "parent_licenses": list(parent_licenses or []),
            "mutation_type": mutation_type,
            "generation": int(generation),
            "ssim_vs_parent": round(float(ssim_vs_parent), 4) if ssim_vs_parent is not None else None,
            "is_derivative_warning": bool(ssim_vs_parent is not None and ssim_vs_parent > 0.85),
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }

        extra = inherited_assets or {}
        payload = {
            "name": name,
            "code": code,
            "frequency": "all",
            "storyboard_weight": 1.0,
            "post_fx_intensity": 0.45,
            "custom_html": extra.get("custom_html", ""),
            "custom_css": extra.get("custom_css", ""),
            "inline_assets": extra.get("inline_assets", {}),
            "scaling_mode": extra.get("scaling_mode", "fit"),
            "author": "SAVAP Evolution Engine",
            "license": "Derivative / Check Parent Lineage",
            "tags": list(tags or ["evolved", mutation_type, f"gen{generation}"]),
            "tier": tier,
            "starred": tier == "S",
            "is_starred": tier == "S",
            "lineage": lineage,
        }
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

        traits = analyze_js_traits(code)
        mtime = out_path.stat().st_mtime
        now = time.time()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO modules (
                    module_id, name, file_path, thumbnail_path, author, license, url,
                    tags_json, code_hash, code_lines, has_webgl, has_audio_binding, uses_mouse,
                    tier, generation, parent_ids_json, mutation_type, lineage_json,
                    expressive_score, starred, file_mtime, updated_at
                ) VALUES (?, ?, ?, '', ?, ?, '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0.9, ?, ?, ?)
                """,
                (
                    safe_id, name, str(out_path), payload["author"], payload["license"],
                    json.dumps(payload["tags"], ensure_ascii=False),
                    traits["code_hash"], traits["code_lines"], traits["has_webgl"],
                    traits["has_audio_binding"], traits["uses_mouse"],
                    tier, int(generation), json.dumps(parent_ids, ensure_ascii=False),
                    mutation_type, json.dumps(lineage, ensure_ascii=False),
                    1 if tier == "S" else 0, mtime, now,
                ),
            )
        return str(out_path)

    def get_stats(self) -> Dict[str, int]:
        with self._connect() as conn:
            rows = conn.execute("SELECT tier, COUNT(*) FROM modules GROUP BY tier").fetchall()
            by_tier = {r[0]: r[1] for r in rows}
            evolved = conn.execute("SELECT COUNT(*) FROM modules WHERE generation >= 1").fetchone()[0]
            audio_ready = conn.execute("SELECT COUNT(*) FROM modules WHERE has_audio_binding = 1").fetchone()[0]
            total = sum(by_tier.values())
        return {
            "total": total,
            "tier_S": by_tier.get("S", 0),
            "tier_A": by_tier.get("A", 0),
            "tier_B": by_tier.get("B", 0),
            "tier_Archive": by_tier.get("Archive", 0),
            "evolved": evolved,
            "audio_reactive": audio_ready,
        }
