"""Local spread/slippage quality measurements; no trading actions."""
from __future__ import annotations

from collections import deque
from statistics import median
from typing import Any, Dict, Optional


class ExecutionQualityMonitor:
    def __init__(self, max_samples: int = 500):
        if max_samples < 20:
            raise ValueError("max_samples must be at least 20")
        self.spreads = deque(maxlen=max_samples)
        self.slippages = deque(maxlen=max_samples)

    def observe_spread(self, bid: float, ask: float, point: float = 1.0) -> Dict[str, Any]:
        if point <= 0 or bid <= 0 or ask < bid:
            raise ValueError("Invalid bid/ask/point values")
        spread_price = float(ask - bid)
        spread_points = spread_price / float(point)
        self.spreads.append(spread_points)
        ordered = sorted(self.spreads)
        rank = (sum(value <= spread_points for value in ordered) / len(ordered)) * 100
        return {"spread_price": spread_price, "spread_points": spread_points,
                "samples": len(self.spreads), "self_percentile": rank,
                "median_spread_points": median(ordered)}

    def observe_slippage(self, requested_price: float, fill_price: float, point: float = 1.0,
                         side: str = "BUY") -> float:
        if point <= 0 or requested_price <= 0 or fill_price <= 0:
            raise ValueError("Invalid execution prices")
        raw = (fill_price - requested_price) / point
        signed = raw if side.upper() == "BUY" else -raw
        self.slippages.append(float(signed))
        return float(signed)

    def summary(self) -> Dict[str, Optional[float]]:
        return {
            "samples": len(self.spreads),
            "median_spread_points": median(self.spreads) if self.spreads else None,
            "median_slippage_points": median(self.slippages) if self.slippages else None,
            "slippage_samples": len(self.slippages),
        }
