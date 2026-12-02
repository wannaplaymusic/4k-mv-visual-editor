# -*- coding: utf-8 -*-
"""
SENTINEL: Semantic Queue & Database Manager
負責持久化隊列、狀態追蹤 (pending/running/completed/failed) 與代碼 SHA256 去重。
"""

import os
import json
import time
import fcntl
from typing import List, Dict, Any, Optional

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUEUE_FILE = os.path.join(WORKSPACE_DIR, "semantic_ingestion", "semantic_queue.json")
EXPRESSIVE_DB_FILE = os.path.join(WORKSPACE_DIR, "module_expressive_db.json")
_LOCK_FILE = os.path.join(WORKSPACE_DIR, "semantic_ingestion", ".semantic_queue.lock")

class SemanticQueueManager:
    @staticmethod
    def normalize_key(module_key: str) -> str:
        k = (module_key or "").strip()
        return k[:-5] if k.endswith(".json") else k

    @staticmethod
    def _with_lock(fn):
        os.makedirs(os.path.dirname(_LOCK_FILE), exist_ok=True)
        with open(_LOCK_FILE, "a+", encoding="utf-8") as lf:
            fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
            try:
                return fn()
            finally:
                fcntl.flock(lf.fileno(), fcntl.LOCK_UN)

    @staticmethod
    def _load_json(file_path: str, default: Any) -> Any:
        if not os.path.exists(file_path):
            return default
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default

    @staticmethod
    def _save_json(file_path: str, data: Any):
        temp_path = f"{file_path}.{os.getpid()}.tmp"
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(temp_path, file_path)

    @classmethod
    def enqueue_modules(cls, module_keys: List[str], priority: str = "normal") -> int:
        """
        將模組名稱/鍵值加入待處理佇列 (統一移除 .json 後綴，支援跨行程檔案鎖)
        回傳成功入隊數量
        """
        def _op():
            queue_data = cls._load_json(QUEUE_FILE, {"pending": [], "running": [], "failed": []})
            pending_set = set(cls.normalize_key(x) for x in queue_data.get("pending", []))
            running_set = set(cls.normalize_key(x) for x in queue_data.get("running", []))
            db = cls.load_expressive_db()

            added = 0
            for raw_k in module_keys:
                k = cls.normalize_key(raw_k)
                if not k:
                    continue
                if k in db and db[k].get("hydration_level", 0) >= 2:
                    continue
                if k not in pending_set and k not in running_set:
                    if priority == "high":
                        queue_data["pending"].insert(0, k)
                    else:
                        queue_data["pending"].append(k)
                    pending_set.add(k)
                    added += 1

            if added > 0:
                cls._save_json(QUEUE_FILE, queue_data)
            return added

        return cls._with_lock(_op)

    @classmethod
    def recover_stale_running(cls) -> int:
        """將先前崩潰殘留在 running 的任務重新放回 pending"""
        def _op():
            queue_data = cls._load_json(QUEUE_FILE, {"pending": [], "running": [], "failed": []})
            running = queue_data.get("running", [])
            if not running:
                return 0
            pending = queue_data.get("pending", [])
            recovered = 0
            for task in running:
                nt = cls.normalize_key(task)
                if nt and nt not in pending:
                    pending.append(nt)
                    recovered += 1
            queue_data["pending"] = pending
            queue_data["running"] = []
            cls._save_json(QUEUE_FILE, queue_data)
            return recovered

        return cls._with_lock(_op)

    @classmethod
    def pop_next_task(cls) -> Optional[str]:
        """ 取出下一個待處理任務並標記為 running """
        def _op():
            queue_data = cls._load_json(QUEUE_FILE, {"pending": [], "running": [], "failed": []})
            pending = queue_data.get("pending", [])
            if not pending:
                return None
            task = cls.normalize_key(pending.pop(0))
            queue_data["pending"] = pending
            if task not in queue_data["running"]:
                queue_data["running"].append(task)
            cls._save_json(QUEUE_FILE, queue_data)
            return task

        return cls._with_lock(_op)

    @classmethod
    def mark_completed(cls, module_key: str, profile_dict: Dict[str, Any]):
        """ 標記任務完成，並寫入全局 Expressive DB """
        nk = cls.normalize_key(module_key)
        def _op():
            queue_data = cls._load_json(QUEUE_FILE, {"pending": [], "running": [], "failed": []})
            queue_data["running"] = [x for x in queue_data.get("running", []) if cls.normalize_key(x) != nk]
            cls._save_json(QUEUE_FILE, queue_data)

            db = cls.load_expressive_db()
            profile_dict["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            db[nk] = profile_dict
            cls._save_json(EXPRESSIVE_DB_FILE, db)

        cls._with_lock(_op)

    @classmethod
    def mark_failed(cls, module_key: str, reason: str):
        """ 標記任務失敗 """
        nk = cls.normalize_key(module_key)
        def _op():
            queue_data = cls._load_json(QUEUE_FILE, {"pending": [], "running": [], "failed": []})
            queue_data["running"] = [x for x in queue_data.get("running", []) if cls.normalize_key(x) != nk]
            failed_list = queue_data.get("failed", [])
            failed_list.append({"module_key": nk, "reason": reason, "time": time.strftime("%Y-%m-%d %H:%M:%S")})
            queue_data["failed"] = failed_list[-500:]
            cls._save_json(QUEUE_FILE, queue_data)

        cls._with_lock(_op)

    @classmethod
    def load_expressive_db(cls) -> Dict[str, Any]:
        return cls._load_json(EXPRESSIVE_DB_FILE, {})

    @classmethod
    def get_queue_status(cls) -> Dict[str, int]:
        queue_data = cls._load_json(QUEUE_FILE, {"pending": [], "running": [], "failed": []})
        db = cls.load_expressive_db()
        return {
            "pending_count": len(queue_data.get("pending", [])),
            "running_count": len(queue_data.get("running", [])),
            "failed_count": len(queue_data.get("failed", [])),
            "total_indexed_in_db": len(db)
        }
