"""Research-only, closed-candle candidate detectors for the three MITS strategies.

Outputs are candidates for evaluation and never call MT5 order APIs.
"""
from __future__ import annotations

from typing import Any, Dict

import pandas as pd

from .gold_intelligence import validate_ohlc


class StrategyEngine:
    STRATEGIES = {
        "trend_pullback": "Trend Pullback",
        "volatility_breakout": "Volatility Breakout",
        "liquidity_sweep": "Liquidity Sweep Reversal",
    }

    def evaluate(self, frame: pd.DataFrame, regime: str = "UNKNOWN") -> Dict[str, Dict[str, Any]]:
        data = validate_ohlc(frame, minimum=60)
        close, high, low = data["close"], data["high"], data["low"]
        ema20 = close.ewm(span=20, adjust=False).mean()
        ema50 = close.ewm(span=50, adjust=False).mean()
        atr = pd.concat([high-low, (high-close.shift(1)).abs(), (low-close.shift(1)).abs()], axis=1).max(axis=1).rolling(14).mean()
        last = data.iloc[-1]
        prev = data.iloc[-2]
        current_close = float(last["close"])
        current_atr = float(atr.iloc[-1]) if pd.notna(atr.iloc[-1]) else None
        results: Dict[str, Dict[str, Any]] = {}

        pullback_direction = None
        pullback_reason = "لا يوجد ارتداد مؤكد إلى EMA20 مع استمرار ترتيب الاتجاه."
        if ema20.iloc[-1] > ema50.iloc[-1] and float(prev["low"]) <= float(ema20.iloc[-2]) and current_close > float(ema20.iloc[-1]):
            pullback_direction = "BUY"
            pullback_reason = "اتجاه EMA20 أعلى EMA50، والشمعة السابقة لامست EMA20 ثم أغلقت الشمعة الأخيرة فوقه."
        elif ema20.iloc[-1] < ema50.iloc[-1] and float(prev["high"]) >= float(ema20.iloc[-2]) and current_close < float(ema20.iloc[-1]):
            pullback_direction = "SELL"
            pullback_reason = "اتجاه EMA20 أسفل EMA50، والشمعة السابقة لامست EMA20 ثم أغلقت الشمعة الأخيرة تحته."
        if not str(regime).startswith(("TRENDING_UP", "TRENDING_DOWN")):
            pullback_direction = None
            pullback_reason = "تم استبعادها لأن تصنيف السوق لا يؤكد اتجاهاً واضحاً."
        results["trend_pullback"] = self._candidate(pullback_direction, pullback_reason, current_atr)

        prior_high = float(high.iloc[-21:-1].max())
        prior_low = float(low.iloc[-21:-1].min())
        breakout_direction = "BUY" if current_close > prior_high else "SELL" if current_close < prior_low else None
        breakout_reason = (f"إغلاق فوق أعلى نطاق العشرين شمعة السابقة ({prior_high:.2f})." if breakout_direction == "BUY"
                           else f"إغلاق دون أدنى نطاق العشرين شمعة السابقة ({prior_low:.2f})." if breakout_direction == "SELL"
                           else "لم يحدث إغلاق خارج نطاق العشرين شمعة السابقة.")
        if not (str(regime).startswith(("HIGH_VOLATILITY", "TRENDING_UP", "TRENDING_DOWN"))):
            breakout_direction = None
            breakout_reason = "تم استبعاد الاختراق لأن حالة السوق لا تدعم نطاق توسع واضحاً."
        results["volatility_breakout"] = self._candidate(breakout_direction, breakout_reason, current_atr)

        pool_high = float(high.iloc[-21:-1].max())
        pool_low = float(low.iloc[-21:-1].min())
        sweep_direction = None
        sweep_reason = "لم يظهر سحب سيولة واضح وإغلاق عكسي داخل النطاق السابق."
        if float(last["high"]) > pool_high and current_close < pool_high:
            sweep_direction = "SELL"
            sweep_reason = f"تجاوزت القمة {pool_high:.2f} ثم عاد الإغلاق إلى أسفلها؛ مرشح سحب سيولة هابط."
        elif float(last["low"]) < pool_low and current_close > pool_low:
            sweep_direction = "BUY"
            sweep_reason = f"كسر القاع {pool_low:.2f} ثم عاد الإغلاق فوقه؛ مرشح سحب سيولة صاعد."
        results["liquidity_sweep"] = self._candidate(sweep_direction, sweep_reason, current_atr)
        return results

    @staticmethod
    def _candidate(direction: str | None, rationale: str, atr: float | None) -> Dict[str, Any]:
        return {
            "status": "RESEARCH_CANDIDATE" if direction else "NO_SETUP",
            "direction": direction,
            "rationale": rationale,
            "atr14": atr,
            "execution_enabled": False,
            "validation_required": "Backtest with realistic costs, out-of-sample and forward testing.",
        }
