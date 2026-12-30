"""Local OHLC market-analysis engine for MITS.

Uses closed MT5 candles when available and falls back to locally cached CSV data.
No network calls are made by this module. It provides descriptive analysis, not
an autonomous buy/sell signal.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, Optional
import re

import pandas as pd


TIMEFRAME_NAMES = {
    "M5": "TIMEFRAME_M5",
    "M15": "TIMEFRAME_M15",
    "H1": "TIMEFRAME_H1",
    "H4": "TIMEFRAME_H4",
    "D1": "TIMEFRAME_D1",
}


@dataclass
class MarketDataResult:
    symbol: str
    timeframe: str
    source: str
    bars: int
    last_bar_time: str
    report: Dict[str, Any]


class MarketAnalyst:
    def __init__(self, mt5_module: Any = None, cache_dir: Optional[str] = None):
        self.mt5 = mt5_module
        self.cache_dir = Path(cache_dir) if cache_dir else Path(__file__).resolve().parent.parent / "data" / "market_cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _safe_symbol(symbol: str) -> str:
        value = re.sub(r"[^A-Za-z0-9_.-]", "", str(symbol or "").upper())
        if not value:
            raise ValueError("اسم الرمز غير صالح.")
        return value[:40]

    def _resolve_symbol(self, requested: str) -> str:
        requested = self._safe_symbol(requested)
        if self.mt5 is None or not hasattr(self.mt5, "symbols_get"):
            return requested
        try:
            all_symbols = self.mt5.symbols_get() or []
            mapping = {str(getattr(item, "name", "")).upper(): str(getattr(item, "name", "")) for item in all_symbols}
            if requested in mapping:
                return mapping[requested]
            root = requested.split(".", 1)[0]
            matches = [name for name in mapping if name == root or name.startswith(root + ".")]
            if len(matches) == 1:
                return mapping[matches[0]]
            preferred = [root + ".M", root + ".PRO", root + ".ECN"]
            for candidate in preferred:
                if candidate in mapping:
                    return mapping[candidate]
        except Exception:
            pass
        return requested

    def _cache_path(self, symbol: str, timeframe: str) -> Path:
        safe = self._safe_symbol(symbol).replace(".", "_")
        return self.cache_dir / f"{safe}_{timeframe}.csv"

    def _fetch_mt5(self, symbol: str, timeframe: str, bars: int) -> Optional[pd.DataFrame]:
        if self.mt5 is None or not hasattr(self.mt5, "copy_rates_from_pos"):
            return None
        const_name = TIMEFRAME_NAMES.get(timeframe)
        timeframe_const = getattr(self.mt5, const_name, None) if const_name else None
        if timeframe_const is None:
            return None
        try:
            # start_pos=1 intentionally excludes the currently forming candle.
            rates = self.mt5.copy_rates_from_pos(symbol, timeframe_const, 1, bars)
            if rates is None or len(rates) < 30:
                return None
            frame = pd.DataFrame(rates)
            if "time" in frame.columns:
                frame["time"] = pd.to_datetime(frame["time"], unit="s", errors="coerce")
            frame = self._validate_frame(frame)
            if frame is not None:
                frame.to_csv(self._cache_path(symbol, timeframe), index=False, encoding="utf-8")
            return frame
        except Exception:
            return None

    @staticmethod
    def _validate_frame(frame: pd.DataFrame) -> Optional[pd.DataFrame]:
        required = {"open", "high", "low", "close"}
        if frame is None or not required.issubset(frame.columns):
            return None
        clean = frame.copy()
        for col in required:
            clean[col] = pd.to_numeric(clean[col], errors="coerce")
        clean = clean.dropna(subset=list(required))
        clean = clean[(clean["high"] >= clean[["open", "close", "low"]].max(axis=1)) &
                      (clean["low"] <= clean[["open", "close", "high"]].min(axis=1))]
        if "time" in clean.columns:
            clean = clean.sort_values("time")
        clean = clean.reset_index(drop=True)
        return clean if len(clean) >= 30 else None

    def _load_cache(self, symbol: str, timeframe: str) -> Optional[pd.DataFrame]:
        path = self._cache_path(symbol, timeframe)
        if not path.exists():
            # Try unsuffixed cache for broker suffix mismatch.
            root = symbol.split(".", 1)[0]
            alternatives = list(self.cache_dir.glob(f"{root}*_{timeframe}.csv"))
            if not alternatives:
                return None
            path = max(alternatives, key=lambda item: item.stat().st_mtime)
        try:
            frame = pd.read_csv(path)
            if "time" in frame.columns:
                frame["time"] = pd.to_datetime(frame["time"], errors="coerce")
            return self._validate_frame(frame)
        except Exception:
            return None

    @staticmethod
    def _pivots(frame: pd.DataFrame, left: int = 2, right: int = 2):
        highs, lows = [], []
        # A pivot is included only after its right-side confirmation candles exist.
        for idx in range(left, len(frame) - right):
            h = float(frame["high"].iloc[idx])
            l = float(frame["low"].iloc[idx])
            if h >= float(frame["high"].iloc[idx-left:idx+right+1].max()) and \
               int((frame["high"].iloc[idx-left:idx+right+1] == h).sum()) == 1:
                highs.append((idx, h))
            if l <= float(frame["low"].iloc[idx-left:idx+right+1].min()) and \
               int((frame["low"].iloc[idx-left:idx+right+1] == l).sum()) == 1:
                lows.append((idx, l))
        return highs, lows

    @staticmethod
    def analyze_frame(frame: pd.DataFrame, symbol: str, timeframe: str, source: str) -> MarketDataResult:
        data = MarketAnalyst._validate_frame(frame)
        if data is None:
            raise ValueError("بيانات الشموع غير كافية أو غير صالحة للتحليل.")
        close = data["close"].astype(float)
        high = data["high"].astype(float)
        low = data["low"].astype(float)
        prev_close = close.shift(1)
        tr = pd.concat([(high-low), (high-prev_close).abs(), (low-prev_close).abs()], axis=1).max(axis=1)
        atr_series = tr.rolling(14).mean()
        delta = close.diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = (-delta.clip(upper=0)).rolling(14).mean()
        rs = gain / loss.replace(0, pd.NA)
        rsi = 100 - (100 / (1 + rs))
        ema20 = close.ewm(span=20, adjust=False).mean()
        ema50 = close.ewm(span=50, adjust=False).mean()
        last = data.iloc[-1]
        last_close = float(last["close"])
        atr_value = float(atr_series.iloc[-1]) if pd.notna(atr_series.iloc[-1]) else None
        rsi_value = float(rsi.iloc[-1]) if pd.notna(rsi.iloc[-1]) else None
        if last_close > float(ema20.iloc[-1]) > float(ema50.iloc[-1]):
            trend = "صاعد"
        elif last_close < float(ema20.iloc[-1]) < float(ema50.iloc[-1]):
            trend = "هابط"
        elif last_close > float(ema20.iloc[-1]):
            trend = "ميل صاعد"
        elif last_close < float(ema20.iloc[-1]):
            trend = "ميل هابط"
        else:
            trend = "محايد"

        piv_hi, piv_lo = MarketAnalyst._pivots(data)
        recent_high = piv_hi[-1][1] if piv_hi else None
        recent_low = piv_lo[-1][1] if piv_lo else None
        prior_high = piv_hi[-2][1] if len(piv_hi) >= 2 else recent_high
        prior_low = piv_lo[-2][1] if len(piv_lo) >= 2 else recent_low
        structure_bias = "غير محسوم"
        if len(piv_hi) >= 2 and len(piv_lo) >= 2:
            higher_high = piv_hi[-1][1] > piv_hi[-2][1]
            higher_low = piv_lo[-1][1] > piv_lo[-2][1]
            lower_high = piv_hi[-1][1] < piv_hi[-2][1]
            lower_low = piv_lo[-1][1] < piv_lo[-2][1]
            if higher_high and higher_low:
                structure_bias = "صاعد (HH + HL)"
            elif lower_high and lower_low:
                structure_bias = "هابط (LH + LL)"

        structure = "لا يوجد كسر بنية مؤكد في آخر إغلاق"
        structure_event = "NONE"
        if recent_high is not None and last_close > recent_high:
            if structure_bias.startswith("هابط"):
                structure = "CHOCH صاعد محتمل — إغلاق فوق آخر قمة في بنية هابطة"
                structure_event = "BULLISH_CHOCH"
            else:
                structure = "BOS صاعد — إغلاق فوق آخر قمة محورية مؤكدة"
                structure_event = "BULLISH_BOS"
        elif recent_low is not None and last_close < recent_low:
            if structure_bias.startswith("صاعد"):
                structure = "CHOCH هابط محتمل — إغلاق تحت آخر قاع في بنية صاعدة"
                structure_event = "BEARISH_CHOCH"
            else:
                structure = "BOS هابط — إغلاق تحت آخر قاع محوري مؤكد"
                structure_event = "BEARISH_BOS"

        # Candidate order block: last opposite-colour candle before a confirmed structure break.
        # This is a transparent heuristic, not a discretionary/institutional OB classifier.
        order_block = {"status": "غير محدد", "type": None, "low": None, "high": None}
        if structure_event in ("BULLISH_BOS", "BULLISH_CHOCH"):
            window = data.iloc[max(0, len(data) - 13):len(data) - 1]
            for _, candle in window.iloc[::-1].iterrows():
                if float(candle["close"]) < float(candle["open"]):
                    order_block = {"status": "مرشح يحتاج تحققاً", "type": "Bullish OB candidate",
                                   "low": float(candle["low"]), "high": float(candle["open"])}
                    break
        elif structure_event in ("BEARISH_BOS", "BEARISH_CHOCH"):
            window = data.iloc[max(0, len(data) - 13):len(data) - 1]
            for _, candle in window.iloc[::-1].iterrows():
                if float(candle["close"]) > float(candle["open"]):
                    order_block = {"status": "مرشح يحتاج تحققاً", "type": "Bearish OB candidate",
                                   "low": float(candle["open"]), "high": float(candle["high"])}
                    break

        sweep = "لا يوجد Sweep مؤكد في آخر شمعة مكتملة"
        if recent_high is not None and float(last["high"]) > recent_high and last_close < recent_high:
            sweep = "احتمال سحب سيولة أعلى آخر قمة ثم إغلاق أسفلها"
        elif recent_low is not None and float(last["low"]) < recent_low and last_close > recent_low:
            sweep = "احتمال سحب سيولة أسفل آخر قاع ثم إغلاق أعلاه"

        fvg = "لا توجد فجوة FVG صاعدة/هابطة وفق اختبار الشموع الثلاث"
        if len(data) >= 3:
            c0, c2 = data.iloc[-3], data.iloc[-1]
            if float(c2["low"]) > float(c0["high"]):
                fvg = f"FVG صاعدة بين {float(c0['high']):.5f} و{float(c2['low']):.5f}"
            elif float(c2["high"]) < float(c0["low"]):
                fvg = f"FVG هابطة بين {float(c2['high']):.5f} و{float(c0['low']):.5f}"

        supports = [price for _, price in piv_lo if price < last_close]
        resistances = [price for _, price in piv_hi if price > last_close]
        supports = sorted(supports, key=lambda x: abs(last_close-x))[:3]
        resistances = sorted(resistances, key=lambda x: abs(last_close-x))[:3]
        time_val = last.get("time")
        last_time = str(time_val) if pd.notna(time_val) else "غير متاح"
        report = {
            "trend": trend,
            "last_close": last_close,
            "atr14": atr_value,
            "rsi14": rsi_value,
            "ema20": float(ema20.iloc[-1]),
            "ema50": float(ema50.iloc[-1]),
            "last_swing_high": recent_high,
            "last_swing_low": recent_low,
            "previous_swing_high": prior_high,
            "previous_swing_low": prior_low,
            "market_structure": structure,
            "market_structure_bias": structure_bias,
            "market_structure_event": structure_event,
            "order_block_candidate": order_block,
            "liquidity_sweep": sweep,
            "fvg": fvg,
            "support_levels": supports,
            "resistance_levels": resistances,
            "last_candle": {"open": float(last["open"]), "high": float(last["high"]),
                            "low": float(last["low"]), "close": last_close},
            "disclaimer": "تحليل وصفي مبني على آخر شمعة مكتملة؛ ليس إشارة تنفيذ أو ضماناً لاتجاه السعر.",
        }
        return MarketDataResult(symbol=symbol, timeframe=timeframe, source=source,
                                bars=len(data), last_bar_time=last_time, report=report)

    def analyze(self, symbol: str, timeframes: Iterable[str] = ("D1", "H4", "H1", "M15", "M5"),
                bars: int = 400, prefer_cache: bool = False) -> Dict[str, Any]:
        requested_symbol = self._safe_symbol(symbol)
        resolved = self._resolve_symbol(requested_symbol)
        result = {"symbol": resolved, "timeframes": {}, "generated_at": datetime.now().isoformat(timespec="seconds"),
                  "data_mode": "local", "success": True}
        for tf in timeframes:
            timeframe = str(tf).upper().strip()
            if timeframe not in TIMEFRAME_NAMES:
                result["timeframes"][timeframe] = {"error": "إطار زمني غير مدعوم."}
                continue
            frame = None
            source = "cache"
            if not prefer_cache:
                frame = self._fetch_mt5(resolved, timeframe, max(60, min(int(bars), 2000)))
                if frame is not None:
                    source = "MT5 closed candles"
                    result["data_mode"] = "MT5 + local computation"
            if frame is None:
                frame = self._load_cache(resolved, timeframe)
                source = "local cache"
            if frame is None:
                result["timeframes"][timeframe] = {"error": "لا توجد بيانات كافية في MT5 أو ذاكرة الشموع المحلية."}
                result["success"] = False
                continue
            try:
                item = self.analyze_frame(frame.tail(max(60, min(int(bars), 2000))), resolved, timeframe, source)
                result["timeframes"][timeframe] = {
                    "source": item.source, "bars": item.bars, "last_bar_time": item.last_bar_time, **item.report
                }
            except Exception as exc:
                result["timeframes"][timeframe] = {"error": f"تعذر التحليل: {exc.__class__.__name__}"}
                result["success"] = False
        result["summary"] = self.format_report(result)
        return result

    @staticmethod
    def format_report(result: Dict[str, Any]) -> str:
        lines = [f"تحليل محلي: {result.get('symbol', 'غير معروف')}",
                 f"وقت إعداد التقرير: {result.get('generated_at', '')}",
                 f"مصدر البيانات: {result.get('data_mode', 'local')}"]
        for tf, data in result.get("timeframes", {}).items():
            lines.append(f"\n[{tf}]")
            if data.get("error"):
                lines.append("النتيجة: " + data["error"])
                continue
            lines.extend([
                f"الاتجاه: {data.get('trend')} | الإغلاق الأخير: {data.get('last_close')}",
                f"EMA20: {data.get('ema20')} | EMA50: {data.get('ema50')} | ATR14: {data.get('atr14')} | RSI14: {data.get('rsi14')}",
                f"انحياز البنية: {data.get('market_structure_bias')}",
                f"البنية: {data.get('market_structure')}",
                f"مرشح Order Block: {data.get('order_block_candidate')}",
                f"السيولة: {data.get('liquidity_sweep')}",
                f"FVG: {data.get('fvg')}",
                f"الدعم الأقرب: {data.get('support_levels')} | المقاومة الأقرب: {data.get('resistance_levels')}",
                f"آخر شمعة مكتملة: {data.get('last_bar_time')} | عدد الشموع: {data.get('bars')}",
            ])
        lines.append("\nملاحظة: التحليل وصفي، ولا يفتح صفقة أو يوصي بالتنفيذ تلقائياً.")
        return "\n".join(lines)
