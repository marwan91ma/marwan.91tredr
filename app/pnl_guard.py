"""Daily MITS PnL guard: optional daily stop for new entries, per account."""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional


class DailyPnLGuard:
    """Blocks new entries after configured daily net-PnL limit/target is reached.

    Amounts use the trading account's deposit currency. A zero threshold disables
    that side. Existing positions are not closed by this guard; it only blocks
    new BUY/SELL and scale-in actions. The daily latch clears on the next local
    calendar date.
    """

    def __init__(self, db_path: str = "mits_memory_v6.db") -> None:
        self.db_path = str(db_path)
        self.login: Optional[int] = None
        self.server = ""
        self.daily_loss_limit = 0.0
        self.daily_profit_target = 0.0
        self.halted_date = ""
        self.halted_reason = ""
        self._lock = threading.RLock()
        self._ensure_schema()

    def _connect(self):
        return sqlite3.connect(self.db_path, timeout=5)

    def _ensure_schema(self):
        with self._connect() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS daily_pnl_guard (
                login INTEGER NOT NULL, server TEXT NOT NULL,
                loss_limit REAL NOT NULL DEFAULT 0,
                profit_target REAL NOT NULL DEFAULT 0,
                halted_date TEXT NOT NULL DEFAULT '',
                halted_reason TEXT NOT NULL DEFAULT '',
                updated_at TEXT,
                PRIMARY KEY(login, server))""")

    def bind_account(self, login: int, server: str, now: Optional[datetime] = None) -> Dict[str, Any]:
        now = now or datetime.now()
        with self._lock, self._connect() as conn:
            self.login, self.server = int(login), str(server or "")
            row = conn.execute(
                "SELECT loss_limit,profit_target,halted_date,halted_reason FROM daily_pnl_guard WHERE login=? AND server=?",
                (self.login, self.server),
            ).fetchone()
            if row:
                self.daily_loss_limit = max(0.0, float(row[0]))
                self.daily_profit_target = max(0.0, float(row[1]))
                self.halted_date = str(row[2] or "")
                self.halted_reason = str(row[3] or "")
            else:
                self._persist(conn)
            self._clear_if_new_day(now.date().isoformat(), conn)
            return self.status(now)

    def configure(self, daily_loss_limit: float, daily_profit_target: float) -> Dict[str, Any]:
        loss = float(daily_loss_limit)
        target = float(daily_profit_target)
        if loss < 0 or target < 0:
            raise ValueError("حدود الربح والخسارة يجب أن تكون صفراً أو أرقاماً موجبة.")
        if loss > 1_000_000_000 or target > 1_000_000_000:
            raise ValueError("القيمة المدخلة كبيرة بصورة غير صالحة.")
        if self.login is None:
            raise RuntimeError("اتصل بحساب MT5 أولاً حتى تحفظ الحدود لهذا الحساب.")
        with self._lock, self._connect() as conn:
            self.daily_loss_limit = loss
            self.daily_profit_target = target
            self._persist(conn)
        return self.status()

    def _persist(self, conn=None):
        if self.login is None:
            return
        own = conn is None
        if own:
            conn = self._connect()
        conn.execute("""INSERT INTO daily_pnl_guard
            (login,server,loss_limit,profit_target,halted_date,halted_reason,updated_at)
            VALUES(?,?,?,?,?,?,?)
            ON CONFLICT(login,server) DO UPDATE SET
            loss_limit=excluded.loss_limit,profit_target=excluded.profit_target,
            halted_date=excluded.halted_date,halted_reason=excluded.halted_reason,
            updated_at=excluded.updated_at""",
            (self.login, self.server, self.daily_loss_limit, self.daily_profit_target,
             self.halted_date, self.halted_reason, datetime.now().isoformat(timespec="seconds")))
        if own:
            conn.commit()
            conn.close()

    def _clear_if_new_day(self, day: str, conn=None):
        if self.halted_date and self.halted_date != day:
            self.halted_date = ""
            self.halted_reason = ""
            self._persist(conn)

    def evaluate(self, report: Dict[str, Any], now: Optional[datetime] = None) -> Dict[str, Any]:
        now = now or datetime.now()
        with self._lock:
            day = now.date().isoformat()
            self._clear_if_new_day(day)
            if self.halted_date == day:
                return self.status(now)
            if self.daily_loss_limit <= 0 and self.daily_profit_target <= 0:
                return self.status(now)
            realized = report.get("daily_realized")
            floating = report.get("floating_pnl")
            if not report.get("account_connected") or realized is None or floating is None:
                return {**self.status(now), "blocked": True,
                        "reason": "حدود PnL مفعلة لكن بيانات الحساب أو PnL غير مكتملة؛ تم منع فتح صفقات جديدة احتياطياً."}
            net_pnl = float(realized) + float(floating)
            reason = ""
            if self.daily_loss_limit > 0 and net_pnl <= -self.daily_loss_limit:
                reason = f"تجاوز حد الخسارة اليومية: صافي PnL {net_pnl:.2f}"
            elif self.daily_profit_target > 0 and net_pnl >= self.daily_profit_target:
                reason = f"تحقق هدف الربح اليومي: صافي PnL {net_pnl:.2f}"
            if reason:
                self.halted_date = day
                self.halted_reason = reason
                self._persist()
                return self.status(now)
            return {**self.status(now), "net_pnl": net_pnl}

    def status(self, now: Optional[datetime] = None) -> Dict[str, Any]:
        now = now or datetime.now()
        day = now.date().isoformat()
        return {
            "login": self.login,
            "server": self.server,
            "daily_loss_limit": self.daily_loss_limit,
            "daily_profit_target": self.daily_profit_target,
            "halted": self.halted_date == day,
            "halted_date": self.halted_date,
            "reason": self.halted_reason if self.halted_date == day else "",
            "blocked": self.halted_date == day,
        }
