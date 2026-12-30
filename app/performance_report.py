"""Account PnL reporting helpers for MITS."""
from __future__ import annotations

from datetime import datetime, time as dt_time
from typing import Any, Dict, Optional


def build_daily_report(mt5_module: Any, system: Any = None, now: Optional[datetime] = None) -> Dict[str, Any]:
    now = now or datetime.now()
    report: Dict[str, Any] = {
        "created_at": now.isoformat(timespec="seconds"),
        "account_connected": False,
        "balance": None,
        "equity": None,
        "daily_realized": None,
        "floating_pnl": None,
        "managed_positions": 0,
        "drawdown": None,
        "scope": "MITS Magic Number only",
        "warnings": [],
    }
    if mt5_module is None:
        report["warnings"].append("وحدة MT5 غير متاحة.")
        return report
    try:
        account = mt5_module.account_info()
        if account is None:
            report["warnings"].append("لا يوجد اتصال أو تعذر قراءة الحساب من MT5.")
            return report
        report["account_connected"] = True
        report["balance"] = float(getattr(account, "balance", 0.0))
        report["equity"] = float(getattr(account, "equity", 0.0))
        magic = int(getattr(getattr(system, "mt5", None), "magic", 123456))
        raw_positions = mt5_module.positions_get() or []
        managed = [p for p in raw_positions if int(getattr(p, "magic", -1)) == magic]
        report["managed_positions"] = len(managed)
        report["floating_pnl"] = sum(
            float(getattr(p, "profit", 0.0) or 0.0) + float(getattr(p, "swap", 0.0) or 0.0)
            for p in managed
        )
        start = datetime.combine(now.date(), dt_time.min)
        try:
            deals = mt5_module.history_deals_get(start, now) or []
            realized = 0.0
            for deal in deals:
                if int(getattr(deal, "magic", -1)) != magic:
                    continue
                realized += sum(float(getattr(deal, field, 0.0) or 0.0)
                                for field in ("profit", "commission", "swap", "fee"))
            report["daily_realized"] = realized
        except Exception as exc:
            report["daily_realized"] = None
            report["warnings"].append(f"تعذر قراءة سجل الصفقات المغلقة: {exc.__class__.__name__}.")
        guard = getattr(system, "account_guard", None) if system is not None else None
        hwm = float(getattr(guard, "high_water", 0.0) or 0.0)
        if hwm > 0:
            report["drawdown"] = max(0.0, (hwm - report["equity"]) / hwm)
        daily_guard = getattr(system, "daily_pnl_guard", None) if system is not None else None
        if daily_guard is not None:
            report["daily_pnl_guard"] = daily_guard.status()
    except Exception as exc:
        report["warnings"].append(f"تعذر إعداد التقرير: {exc.__class__.__name__}.")
    return report


def format_daily_report(report: Dict[str, Any]) -> str:
    def fmt(value):
        return "غير متاح" if value is None else f"{value:,.2f}"
    drawdown = report.get("drawdown")
    drawdown_text = "غير متاح" if drawdown is None else f"{float(drawdown):.2%}"
    lines = [
        "MITS — تقرير الأداء اليومي",
        f"التاريخ/الوقت: {report.get('created_at', '')}",
        f"اتصال MT5: {'متصل' if report.get('account_connected') else 'غير متصل'}",
        f"Balance: {fmt(report.get('balance'))}",
        f"Equity: {fmt(report.get('equity'))}",
        f"الربح/الخسارة المحققة اليوم: {fmt(report.get('daily_realized'))}",
        f"الربح/الخسارة العائمة لصفقات MITS: {fmt(report.get('floating_pnl'))}",
        f"عدد صفقات MITS المفتوحة: {report.get('managed_positions', 0)}",
        f"التراجع من High-Water Mark: {drawdown_text}",
        f"صافي PnL التقريبي اليومي (المحقق اليوم + العائم الحالي): {fmt(None if report.get('daily_realized') is None or report.get('floating_pnl') is None else report['daily_realized'] + report['floating_pnl'])}",
        "النطاق: صفقات Magic Number الخاص بـ MITS؛ لا يشمل الصفقات اليدوية أو أنظمة أخرى.",
    ]
    daily_guard = report.get("daily_pnl_guard") or {}
    if daily_guard:
        lines.append(f"حد الخسارة اليومية: {fmt(daily_guard.get('daily_loss_limit'))} | هدف الربح اليومي: {fmt(daily_guard.get('daily_profit_target'))}")
        lines.append("حالة Daily PnL Governor: " + ("إيقاف فتح صفقات جديدة حتى اليوم التالي" if daily_guard.get("halted") else "غير محظور"))
    if report.get("warnings"):
        lines.append("ملاحظات: " + " ".join(report["warnings"]))
    return "\n".join(lines)
