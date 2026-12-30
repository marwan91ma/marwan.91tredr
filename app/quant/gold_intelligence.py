"""Gold-only quantitative market metrics.

This module is descriptive: it never creates trading orders or predictions.
Volatility is measured on log returns (not raw price levels) to reduce trend
contamination. All price moves are expressed in the instrument's quote units.
"""
from __future__ import annotations

from datetime import datetime, time as dt_time
from typing import Any, Dict, Iterable, Optional
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd


TIMEFRAME_COLUMNS = {
    "M1": "TIMEFRAME_M1", "M5": "TIMEFRAME_M5", "M15": "TIMEFRAME_M15",
    "M30": "TIMEFRAME_M30", "H1": "TIMEFRAME_H1", "H4": "TIMEFRAME_H4",
    "D1": "TIMEFRAME_D1",
}


def validate_ohlc(frame: pd.DataFrame, minimum: int = 25) -> pd.DataFrame:
    required = {"open", "high", "low", "close"}
    if not isinstance(frame, pd.DataFrame) or not required.issubset(frame.columns):
        raise ValueError("OHLC data must contain open, high, low and close columns.")
    data = frame.copy()
    for column in required:
        data[column] = pd.to_numeric(data[column], errors="coerce")
    data = data.replace([np.inf, -np.inf], np.nan).dropna(subset=list(required))
    valid = (
        (data["high"] >= data[["open", "close", "low"]].max(axis=1))
        & (data["low"] <= data[["open", "close", "high"]].min(axis=1))
        & (data[["open", "high", "low", "close"]] > 0).all(axis=1)
    )
    data = data.loc[valid]
    if "time" in data.columns:
        if pd.api.types.is_numeric_dtype(data["time"]):
            data["time"] = pd.to_datetime(data["time"], unit="s", utc=True, errors="coerce")
        else:
            data["time"] = pd.to_datetime(data["time"], utc=True, errors="coerce")
        data = data.dropna(subset=["time"]).sort_values("time")
    data = data.reset_index(drop=True)
    if len(data) < minimum:
        raise ValueError(f"Insufficient valid candles: {len(data)}; need at least {minimum}.")
    return data


def _percentile_rank(value: float, history: pd.Series) -> Optional[float]:
    clean = pd.to_numeric(history, errors="coerce").dropna()
    if len(clean) < 20:
        return None
    return float((clean <= value).mean() * 100.0)


def analyze_gold_ohlc(
    frame: pd.DataFrame,
    timeframe: str,
    lookback: int = 50,
    percentile_window: int = 250,
    horizon_bars: int = 1,
) -> Dict[str, Any]:
    """Return realized log-return volatility and ATR-derived diagnostics."""
    if lookback < 10 or horizon_bars < 1:
        raise ValueError("lookback must be >= 10 and horizon_bars must be >= 1")
    data = validate_ohlc(frame, minimum=max(lookback + 2, 25))
    close = data["close"].astype(float)
    returns = np.log(close / close.shift(1)).replace([np.inf, -np.inf], np.nan)
    rolling_sd = returns.rolling(lookback, min_periods=lookback).std(ddof=1)
    latest_sd = rolling_sd.iloc[-1]
    if pd.isna(latest_sd):
        raise ValueError("Not enough return observations for volatility calculation.")
    latest_price = float(close.iloc[-1])
    sd_pct = float(latest_sd * 100.0)
    move = float(latest_price * latest_sd * np.sqrt(horizon_bars))

    previous_close = close.shift(1)
    true_range = pd.concat(
        [data["high"] - data["low"],
         (data["high"] - previous_close).abs(),
         (data["low"] - previous_close).abs()], axis=1
    ).max(axis=1)
    atr_series = true_range.rolling(14, min_periods=14).mean()
    atr = float(atr_series.iloc[-1]) if pd.notna(atr_series.iloc[-1]) else None

    history = rolling_sd.dropna().tail(percentile_window)
    percentile = _percentile_rank(float(latest_sd), history)

    last_time = None
    if "time" in data.columns:
        last_time = data["time"].iloc[-1].isoformat()

    return {
        "symbol_scope": "XAUUSD",
        "timeframe": str(timeframe).upper(),
        "bars": int(len(data)),
        "last_bar_utc": last_time,
        "last_price": latest_price,
        "lookback": int(lookback),
        "log_return_sd": float(latest_sd),
        "realized_volatility_pct_per_bar": sd_pct,
        "horizon_bars": int(horizon_bars),
        "expected_move_1sigma": move,
        "one_sigma_low": latest_price - move,
        "one_sigma_high": latest_price + move,
        "atr14": atr,
        "volatility_percentile": percentile,
        "sample_note": "Historical dispersion estimate; not a price target or guaranteed range.",
    }


def previous_day_levels(frame: pd.DataFrame) -> Dict[str, Optional[float]]:
    """Return the latest fully closed UTC calendar day's high and low.

    The caller must supply closed candles only (MT5 start_pos=1).
    """
    data = validate_ohlc(frame, minimum=25)
    if "time" not in data.columns:
        return {"date_utc": None, "high": None, "low": None}
    data["date_utc"] = data["time"].dt.date
    days = sorted(data["date_utc"].dropna().unique())
    if len(days) < 2:
        return {"date_utc": None, "high": None, "low": None}
    # The newest available date is treated as the in-progress day and excluded.
    # MT5 start_pos=1 removes the active candle, not the active calendar day.
    previous = days[-2]
    subset = data[data["date_utc"] == previous]
    return {
        "date_utc": str(previous),
        "high": float(subset["high"].max()),
        "low": float(subset["low"].min()),
    }


def previous_week_levels(frame: pd.DataFrame, now_utc: Optional[datetime] = None) -> Dict[str, Optional[float]]:
    """Return the most recent completed ISO week strictly before the current week."""
    data = validate_ohlc(frame, minimum=25)
    if "time" not in data.columns:
        return {"week": None, "high": None, "low": None}
    now = now_utc or datetime.now(tz=ZoneInfo("UTC"))
    if now.tzinfo is None:
        raise ValueError("now_utc must be timezone-aware")
    current_week = now.astimezone(ZoneInfo("UTC")).date().isocalendar()[:2]
    dates = data["time"].dt.date
    weeks = dates.map(lambda value: value.isocalendar()[:2])
    prior_keys = sorted({key for key in weeks if key < current_week})
    if not prior_keys:
        return {"week": None, "high": None, "low": None}
    previous = prior_keys[-1]
    subset = data.loc[weeks == previous]
    return {"week": f"{previous[0]}-W{previous[1]:02d}",
            "high": float(subset["high"].max()), "low": float(subset["low"].min())}


def session_range(frame: pd.DataFrame, session_name: str, now_utc: Optional[datetime] = None) -> Dict[str, Any]:
    """Return today's high/low for one reference session, respecting local DST."""
    specs = {
        "Asia": ("Asia/Tokyo", dt_time(9, 0), dt_time(15, 0)),
        "London": ("Europe/London", dt_time(8, 0), dt_time(16, 30)),
        "New York": ("America/New_York", dt_time(8, 0), dt_time(17, 0)),
    }
    if session_name not in specs:
        raise ValueError(f"Unsupported session: {session_name}")
    data = validate_ohlc(frame, minimum=25)
    if "time" not in data.columns:
        return {"session": session_name, "bars": 0, "high": None, "low": None, "range": None}
    zone_name, start, end = specs[session_name]
    zone = ZoneInfo(zone_name)
    now = now_utc or datetime.now(tz=ZoneInfo("UTC"))
    if now.tzinfo is None:
        raise ValueError("now_utc must be timezone-aware")
    session_date = now.astimezone(zone).date()
    local = data["time"].dt.tz_convert(zone)
    mask = (local.dt.date == session_date) & (local.dt.time >= start) & (local.dt.time < end)
    subset = data.loc[mask]
    if subset.empty:
        return {"session": session_name, "date": str(session_date), "bars": 0,
                "high": None, "low": None, "range": None}
    high_value = float(subset["high"].max())
    low_value = float(subset["low"].min())
    return {"session": session_name, "date": str(session_date), "bars": int(len(subset)),
            "high": high_value, "low": low_value, "range": high_value - low_value}


def active_sessions(now_utc: Optional[datetime] = None) -> list[str]:
    """Return active reference sessions using exchange-local wall-clock times.

    These are display windows, not claims about official exchange opening hours.
    """
    now = now_utc or datetime.now(tz=ZoneInfo("UTC"))
    if now.tzinfo is None:
        raise ValueError("now_utc must be timezone-aware")
    windows = [
        ("Asia", "Asia/Tokyo", dt_time(9, 0), dt_time(15, 0)),
        ("London", "Europe/London", dt_time(8, 0), dt_time(16, 30)),
        ("New York", "America/New_York", dt_time(8, 0), dt_time(17, 0)),
    ]
    active = []
    for name, zone, start, end in windows:
        local_time = now.astimezone(ZoneInfo(zone)).time().replace(tzinfo=None)
        if start <= local_time < end:
            active.append(name)
    return active


def classify_regime(frame: pd.DataFrame) -> Dict[str, Any]:
    """Transparent heuristic regime label; never a trade signal."""
    data = validate_ohlc(frame, minimum=60)
    close = data["close"].astype(float)
    returns = np.log(close / close.shift(1)).dropna()
    fast = float(close.ewm(span=20, adjust=False).mean().iloc[-1])
    slow = float(close.ewm(span=50, adjust=False).mean().iloc[-1])
    recent_sd = float(returns.tail(20).std(ddof=1))
    long_sd = float(returns.tail(50).std(ddof=1))
    trend_gap = abs(fast - slow) / float(close.iloc[-1])
    vol_ratio = recent_sd / long_sd if long_sd > 0 else 1.0
    if vol_ratio >= 1.8:
        regime = "HIGH_VOLATILITY"
    elif vol_ratio <= 0.55:
        regime = "LOW_VOLATILITY"
    elif trend_gap >= 0.0015:
        regime = "TRENDING_UP" if fast > slow else "TRENDING_DOWN"
    else:
        regime = "RANGING_OR_UNCERTAIN"
    return {
        "regime": regime,
        "trend_gap_pct": trend_gap * 100.0,
        "recent_to_reference_volatility": vol_ratio,
        "method": "EMA20/EMA50 separation + 20/50-return volatility ratio heuristic",
        "is_trade_signal": False,
    }
