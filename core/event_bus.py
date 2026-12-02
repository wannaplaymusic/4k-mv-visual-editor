"""
SAVAP Core EventBus & Unified Director StateStore (P1-B Modular Monolith Foundation)
====================================================================================
將 main.py (19.4k LOC) 的緊耦合呼叫與執行緒重入風險解耦為：
1. SAVAPEventBus：執行緒安全的發布/訂閱事件匯流排（零 Qt 依賴，支援跨執行緒/無頭模式）。
2. DirectorStateStore：基於 SQLite 的單一導演狀態持久化儲存，統一追蹤四條導演軌的
   ShotPlanIR、RuptureToken 與 Sentinel 閉環遙測紀錄。
"""

import json
import sqlite3
import threading
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


class SAVAPEventBus:
    """執行緒安全的輕量領域事件匯流排"""

    def __init__(self):
        self._lock = threading.RLock()
        self._subscribers: Dict[str, List[Callable[[Dict[str, Any]], None]]] = defaultdict(list)
        self._history: List[Dict[str, Any]] = []
        self._max_history = 200

    def subscribe(self, topic: str, handler: Callable[[Dict[str, Any]], None]) -> None:
        with self._lock:
            if handler not in self._subscribers[topic]:
                self._subscribers[topic].append(handler)

    def unsubscribe(self, topic: str, handler: Callable[[Dict[str, Any]], None]) -> None:
        with self._lock:
            if handler in self._subscribers[topic]:
                self._subscribers[topic].remove(handler)

    def publish(self, topic: str, payload: Optional[Dict[str, Any]] = None) -> int:
        event = {
            "topic": topic,
            "timestamp": time.time(),
            "payload": dict(payload) if isinstance(payload, dict) else {"value": payload},
        }
        with self._lock:
            handlers = list(self._subscribers.get(topic, [])) + list(self._subscribers.get("*", []))
            self._history.append(event)
            if len(self._history) > self._max_history:
                self._history = self._history[-self._max_history:]

        delivered = 0
        for h in handlers:
            try:
                h(event)
                delivered += 1
            except Exception:
                pass
        return delivered

    def recent_events(self, topic: Optional[str] = None, limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            items = self._history if topic is None else [e for e in self._history if e["topic"] == topic]
            return list(items[-limit:])


_GLOBAL_BUS = SAVAPEventBus()


def get_global_event_bus() -> SAVAPEventBus:
    return _GLOBAL_BUS


class DirectorStateStore:
    """SQLite 統一導演狀態儲存：消滅多頭導演狀態分裂"""

    def __init__(self, db_path: str = ":memory:"):
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS shot_plans (
                    run_id TEXT NOT NULL,
                    shot_id TEXT NOT NULL,
                    section_name TEXT NOT NULL,
                    start_time REAL NOT NULL,
                    duration REAL NOT NULL,
                    ir_json TEXT NOT NULL,
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (run_id, shot_id)
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS qc_telemetry (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    frame_idx INTEGER NOT NULL,
                    total_score REAL NOT NULL,
                    vendi_score REAL NOT NULL,
                    trims_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
                """
            )
            self._conn.commit()

    def save_shot_plan(self, run_id: str, shot_ir_dict: Dict[str, Any]) -> None:
        shot_id = str(shot_ir_dict.get("shot_id", f"shot_{int(time.time()*1000)}"))
        section_name = str(shot_ir_dict.get("section_name") or shot_ir_dict.get("section") or "Unknown")
        start_time = float(shot_ir_dict.get("start_time", 0.0))
        duration = float(shot_ir_dict.get("duration", 0.0))
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO shot_plans
                (run_id, shot_id, section_name, start_time, duration, ir_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (run_id, shot_id, section_name, start_time, duration, json.dumps(shot_ir_dict, ensure_ascii=False), time.time()),
            )
            self._conn.commit()

    def load_shot_plans(self, run_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            cur = self._conn.execute(
                "SELECT ir_json FROM shot_plans WHERE run_id = ? ORDER BY start_time ASC",
                (run_id,),
            )
            return [json.loads(row[0]) for row in cur.fetchall()]

    def record_qc_frame(
        self,
        run_id: str,
        frame_idx: int,
        total_score: float,
        vendi_score: float,
        active_trims: Dict[str, Any],
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO qc_telemetry (run_id, frame_idx, total_score, vendi_score, trims_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (run_id, int(frame_idx), float(total_score), float(vendi_score), json.dumps(active_trims), time.time()),
            )
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()
