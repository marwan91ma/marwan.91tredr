"""Persistent cache and quota controller for optional external AI requests."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple


class AIRequestOptimizer:
    def __init__(self, db_path: str | Path, daily_budget: int = 3, monthly_budget: int = 30,
                 cache_ttl_hours: int = 24):
        if min(daily_budget, monthly_budget, cache_ttl_hours) < 0:
            raise ValueError("Budgets and cache TTL cannot be negative.")
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.daily_budget = int(daily_budget)
        self.monthly_budget = int(monthly_budget)
        self.cache_ttl_hours = int(cache_ttl_hours)
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._connect() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS ai_cache (cache_key TEXT PRIMARY KEY, response TEXT NOT NULL, created_at_utc TEXT NOT NULL)")
            conn.execute("CREATE TABLE IF NOT EXISTS ai_requests (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at_utc TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL, purpose TEXT NOT NULL)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_ai_requests_time ON ai_requests(created_at_utc)")

    @staticmethod
    def make_key(provider: str, model: str, prompt: str, context: Any = None) -> str:
        payload = json.dumps({"provider": provider, "model": model, "prompt": prompt, "context": context},
                             ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get_cached(self, cache_key: str, now: Optional[datetime] = None) -> Optional[str]:
        current = now or datetime.now(timezone.utc)
        with self._connect() as conn:
            row = conn.execute("SELECT response,created_at_utc FROM ai_cache WHERE cache_key=?", (cache_key,)).fetchone()
            if not row:
                return None
            created = datetime.fromisoformat(row["created_at_utc"])
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            if (current - created).total_seconds() > self.cache_ttl_hours * 3600:
                conn.execute("DELETE FROM ai_cache WHERE cache_key=?", (cache_key,))
                return None
            return str(row["response"])

    def store_cached(self, cache_key: str, response: str, now: Optional[datetime] = None) -> None:
        created = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute("INSERT INTO ai_cache(cache_key,response,created_at_utc) VALUES(?,?,?) ON CONFLICT(cache_key) DO UPDATE SET response=excluded.response,created_at_utc=excluded.created_at_utc",
                         (cache_key, str(response), created))

    def reserve_request(self, provider: str, model: str, purpose: str,
                        now: Optional[datetime] = None) -> Tuple[bool, str]:
        current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        day_start = current.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
        month_start = current.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()
        now_iso = current.isoformat()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            day_count = conn.execute("SELECT COUNT(*) FROM ai_requests WHERE created_at_utc >= ?", (day_start,)).fetchone()[0]
            month_count = conn.execute("SELECT COUNT(*) FROM ai_requests WHERE created_at_utc >= ?", (month_start,)).fetchone()[0]
            if day_count >= self.daily_budget:
                return False, "Daily AI request budget reached."
            if month_count >= self.monthly_budget:
                return False, "Monthly AI request budget reached."
            conn.execute("INSERT INTO ai_requests(created_at_utc,provider,model,purpose) VALUES(?,?,?,?)",
                         (now_iso, provider, model, purpose))
        return True, "AI request budget reserved."

    def usage(self, now: Optional[datetime] = None) -> Dict[str, int]:
        current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        day_start = current.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
        month_start = current.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()
        with self._connect() as conn:
            day = conn.execute("SELECT COUNT(*) FROM ai_requests WHERE created_at_utc >= ?", (day_start,)).fetchone()[0]
            month = conn.execute("SELECT COUNT(*) FROM ai_requests WHERE created_at_utc >= ?", (month_start,)).fetchone()[0]
        return {"daily_used": int(day), "daily_budget": self.daily_budget,
                "monthly_used": int(month), "monthly_budget": self.monthly_budget}
