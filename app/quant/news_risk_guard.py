"""Event-risk entry gate. It never closes or modifies existing positions."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Iterable, Optional, Tuple

from .news_intelligence import parse_utc


class NewsRiskGuard:
    def __init__(self, *, enabled: bool = True, minutes_before: int = 30,
                 minutes_after: int = 15, post_stabilization_minutes: int = 120,
                 stabilize_samples: int = 3, stabilize_sample_interval_seconds: int = 30,
                 spread_multiple: float = 1.5, volatility_multiple: float = 1.5,
                 relevant_currencies: Optional[Dict[str, set[str]]] = None):
        if (minutes_before < 0 or minutes_after < 0 or post_stabilization_minutes < minutes_after
                or stabilize_samples < 1 or stabilize_sample_interval_seconds < 0):
            raise ValueError("Invalid event-risk timing configuration.")
        if spread_multiple <= 0 or volatility_multiple <= 0:
            raise ValueError("Stability multiples must be positive.")
        self.enabled = bool(enabled)
        self.minutes_before = int(minutes_before)
        self.minutes_after = int(minutes_after)
        self.post_stabilization_minutes = int(post_stabilization_minutes)
        self.stabilize_samples = int(stabilize_samples)
        self.stabilize_sample_interval_seconds = int(stabilize_sample_interval_seconds)
        self.spread_multiple = float(spread_multiple)
        self.volatility_multiple = float(volatility_multiple)
        self.relevant_currencies = relevant_currencies or {"XAUUSD": {"USD"}}
        self._stable_counts: Dict[str, int] = {}
        self._last_stable_sample: Dict[str, datetime] = {}

    def can_open_new_trade(self, *, symbol: str, now: Optional[datetime],
                           events: Iterable[Dict[str, Any]], calendar_fresh: bool,
                           current_spread: Optional[float] = None,
                           baseline_spread: Optional[float] = None,
                           current_volatility: Optional[float] = None,
                           baseline_volatility: Optional[float] = None) -> Tuple[bool, str]:
        if not self.enabled:
            return True, "News event guard disabled."
        if not calendar_fresh:
            return False, "تقويم الأخبار غير متاح أو قديم؛ تم منع الإدخالات الجديدة احتياطياً."
        symbol_key = symbol.upper().split(".", 1)[0]
        currencies = self.relevant_currencies.get(symbol_key, set())
        current = parse_utc(now or datetime.now(timezone.utc))
        for event in events:
            if str(event.get("impact", "")).lower() != "high":
                continue
            if currencies and str(event.get("currency", "")).upper() not in currencies:
                continue
            event_time = parse_utc(event["event_time_utc"])
            minutes_to_event = (event_time - current).total_seconds() / 60.0
            event_id = str(event.get("event_key") or event.get("event_id") or event_time.isoformat())
            if 0 <= minutes_to_event <= self.minutes_before:
                return False, f"خبر عالي التأثير خلال {minutes_to_event:.0f} دقيقة: {event.get('title', 'حدث اقتصادي')}"
            if -self.minutes_after <= minutes_to_event < 0:
                return False, f"نافذة صدور الخبر ما زالت فعالة: {event.get('title', 'حدث اقتصادي')}"
            if -self.post_stabilization_minutes <= minutes_to_event < -self.minutes_after:
                if current_spread is None or baseline_spread is None or current_volatility is None or baseline_volatility is None:
                    self._stable_counts[event_id] = 0
                    self._last_stable_sample.pop(event_id, None)
                    return False, "بانتظار بيانات كافية للتحقق من استقرار السبريد والتقلب بعد الخبر."
                stable = (
                    current_spread <= baseline_spread * self.spread_multiple
                    and current_volatility <= baseline_volatility * self.volatility_multiple
                )
                if not stable:
                    self._stable_counts[event_id] = 0
                    self._last_stable_sample[event_id] = current
                else:
                    last_sample = self._last_stable_sample.get(event_id)
                    due = (last_sample is None or
                           (current - last_sample).total_seconds() >= self.stabilize_sample_interval_seconds)
                    if due:
                        self._stable_counts[event_id] = self._stable_counts.get(event_id, 0) + 1
                        self._last_stable_sample[event_id] = current
                if self._stable_counts.get(event_id, 0) < self.stabilize_samples:
                    return False, (f"السوق لم يؤكد الاستقرار بعد الخبر "
                                   f"({self._stable_counts.get(event_id, 0)}/{self.stabilize_samples})؛ "
                                   f"يلزم تباعد الملاحظات {self.stabilize_sample_interval_seconds} ثانية على الأقل.")
        return True, "لا توجد قيود أخبار عالية التأثير حالياً."

    @staticmethod
    def affects_new_entries(signal: str) -> bool:
        return str(signal).upper() in {"BUY", "SELL", "SCALE_IN"}
