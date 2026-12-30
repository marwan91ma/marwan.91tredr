"""Read-only diagnostics plus narrowly-scoped runtime recovery actions."""
from __future__ import annotations

import importlib.util
import logging
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List


class SystemDoctor:
    def __init__(self, project_root: str | None = None, logger: logging.Logger | None = None):
        self.project_root = Path(project_root) if project_root else Path(__file__).resolve().parent.parent
        self.logger = logger or logging.getLogger("MITS.Doctor")

    def diagnose(self, system: Any = None) -> Dict[str, Any]:
        checks: List[Dict[str, str]] = []
        checks.append({"name": "Python", "status": "OK" if sys.version_info >= (3, 10) else "WARNING",
                       "detail": sys.version.split()[0]})
        for module in ("MetaTrader5", "pandas", "numpy", "requests", "keyring"):
            present = importlib.util.find_spec(module) is not None
            checks.append({"name": f"Dependency {module}", "status": "OK" if present else "ERROR",
                           "detail": "مثبتة" if present else "غير مثبتة"})
        app_dir = self.project_root / "app"
        for source in sorted(app_dir.glob("*.py")) if app_dir.exists() else []:
            try:
                compile(source.read_text(encoding="utf-8"), str(source), "exec")
                checks.append({"name": f"Python syntax {source.name}", "status": "OK", "detail": "لا توجد أخطاء ترجمة"})
            except Exception as exc:
                checks.append({"name": f"Python syntax {source.name}", "status": "ERROR",
                               "detail": f"{exc.__class__.__name__}: {str(exc)[:180]}"})
        if system is not None:
            connected = bool(getattr(getattr(system, "mt5", None), "connected", False))
            checks.append({"name": "MT5", "status": "OK" if connected else "WARNING",
                           "detail": "متصل" if connected else "غير متصل"})
            running = bool(getattr(system, "running", False))
            checks.append({"name": "Trading Engine", "status": "OK" if running else "INFO",
                           "detail": "يعمل" if running else "متوقف"})
            guard = getattr(system, "account_guard", None)
            tripped = bool(getattr(guard, "tripped", False))
            checks.append({"name": "Risk Governor", "status": "ERROR" if tripped else "OK",
                           "detail": "HALTED بسبب قاطع المخاطر" if tripped else "لا يوجد قفل طوارئ"})
            agent = getattr(system, "agent", None)
            if agent is not None:
                ok, detail = agent.check_ollama()
                checks.append({"name": "Local Ollama", "status": "OK" if ok else "INFO", "detail": detail[:200]})
        for db in ("mits_agent_memory.db", "mits_memory_v6.db"):
            path = self.project_root / db
            if path.exists():
                checks.append(self._check_sqlite(path))
            else:
                checks.append({"name": db, "status": "INFO", "detail": "لم يُنشأ الملف بعد"})
        log_files = sorted((self.project_root / "logs").glob("*.log")) if (self.project_root / "logs").exists() else []
        errors = 0
        if log_files:
            try:
                tail = log_files[-1].read_text(encoding="utf-8", errors="replace")[-250_000:]
                errors = sum(1 for line in tail.splitlines() if "ERROR" in line or "CRITICAL" in line)
            except OSError:
                pass
        checks.append({"name": "Recent Logs", "status": "WARNING" if errors else "OK",
                       "detail": f"{errors} أسطر ERROR/CRITICAL في ذيل أحدث سجل"})
        counts = {key: sum(1 for c in checks if c["status"] == key) for key in ("OK", "INFO", "WARNING", "ERROR")}
        return {"checks": checks, "counts": counts, "generated_at": __import__("datetime").datetime.now().isoformat(timespec="seconds")}

    @staticmethod
    def _check_sqlite(path: Path) -> Dict[str, str]:
        try:
            with sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2) as conn:
                row = conn.execute("PRAGMA quick_check").fetchone()
            healthy = bool(row and row[0] == "ok")
            return {"name": path.name, "status": "OK" if healthy else "ERROR",
                    "detail": "قاعدة البيانات سليمة" if healthy else f"SQLite: {row[0] if row else 'unknown'}"}
        except Exception as exc:
            return {"name": path.name, "status": "ERROR", "detail": f"فشل الفحص: {exc.__class__.__name__}"}

    def safe_repair(self, system: Any = None) -> Dict[str, Any]:
        """Only attempt reconnect when the trading engine is stopped; never edit source files."""
        actions: List[Dict[str, str]] = []
        if system is None:
            return {"success": False, "actions": [{"name": "runtime", "status": "SKIPPED", "detail": "لا يوجد كائن نظام"}]}
        if bool(getattr(system, "running", False)):
            actions.append({"name": "MT5 reconnect", "status": "SKIPPED",
                            "detail": "لم تتم إعادة الاتصال لأن محرك التداول يعمل حالياً؛ تجنباً لقطع دورة تنفيذ نشطة."})
        elif not bool(getattr(getattr(system, "mt5", None), "connected", False)):
            try:
                ok = bool(system.connect_mt5())
                actions.append({"name": "MT5 reconnect", "status": "OK" if ok else "FAILED",
                                "detail": "نجحت إعادة الاتصال" if ok else "فشلت إعادة الاتصال؛ راجع منصة MT5 والسجل."})
            except Exception as exc:
                actions.append({"name": "MT5 reconnect", "status": "FAILED", "detail": f"{exc.__class__.__name__}"})
        else:
            actions.append({"name": "MT5 reconnect", "status": "NOT_NEEDED", "detail": "الاتصال قائم بالفعل."})
        actions.append({"name": "Source code repair", "status": "MANUAL_REVIEW",
                        "detail": "لم يتم تعديل ملفات Python تلقائياً. إصلاح الكود يتطلب Patch منفصلاً مع نسخة احتياطية واختبارات."})
        return {"success": all(a["status"] in {"OK", "NOT_NEEDED", "MANUAL_REVIEW"} for a in actions), "actions": actions}

    @staticmethod
    def format_report(result: Dict[str, Any]) -> str:
        counts = result.get("counts", {})
        lines = ["تقرير تشخيص MITS", f"OK: {counts.get('OK', 0)} | INFO: {counts.get('INFO', 0)} | WARNING: {counts.get('WARNING', 0)} | ERROR: {counts.get('ERROR', 0)}"]
        for item in result.get("checks", []):
            lines.append(f"[{item['status']}] {item['name']}: {item['detail']}")
        return "\n".join(lines)
