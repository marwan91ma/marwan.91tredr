from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from quant.gold_intelligence import (
    active_sessions, analyze_gold_ohlc, classify_regime, previous_day_levels,
)


def make_ohlc(n=320, freq="5min", seed=11):
    rng = np.random.default_rng(seed)
    returns = rng.normal(0, 0.0008, n)
    close = 2300 * np.exp(np.cumsum(returns))
    open_ = np.r_[close[0], close[:-1]]
    high = np.maximum(open_, close) + rng.uniform(0.05, 0.8, n)
    low = np.minimum(open_, close) - rng.uniform(0.05, 0.8, n)
    return pd.DataFrame({
        "time": pd.date_range("2026-01-01", periods=n, freq=freq, tz="UTC"),
        "open": open_, "high": high, "low": low, "close": close,
    })


def test_gold_volatility_is_positive_and_price_band_is_symmetric():
    report = analyze_gold_ohlc(make_ohlc(), "M5", lookback=50, horizon_bars=12)
    assert report["symbol_scope"] == "XAUUSD"
    assert report["realized_volatility_pct_per_bar"] > 0
    assert report["expected_move_1sigma"] > 0
    assert report["one_sigma_high"] > report["last_price"]
    assert report["one_sigma_low"] < report["last_price"]
    assert report["one_sigma_high"] - report["last_price"] == pytest.approx(
        report["last_price"] - report["one_sigma_low"]
    )


def test_gold_volatility_requires_sufficient_history():
    with pytest.raises(ValueError):
        analyze_gold_ohlc(make_ohlc(n=20), "M5")


def test_previous_day_levels_exclude_latest_in_progress_calendar_day():
    frame = make_ohlc(n=72, freq="1h")
    frame.loc[frame["time"].dt.date == frame["time"].dt.date.max(), "high"] += 100
    levels = previous_day_levels(frame)
    assert levels["date_utc"] == str(frame["time"].dt.date.unique()[-2])
    assert levels["high"] < 2400
    assert levels["low"] is not None
    assert levels["high"] >= levels["low"]


def test_regime_detector_is_labeled_heuristic_not_signal():
    result = classify_regime(make_ohlc(n=320))
    assert result["regime"] in {
        "HIGH_VOLATILITY", "LOW_VOLATILITY", "TRENDING_UP", "TRENDING_DOWN", "RANGING_OR_UNCERTAIN"
    }
    assert result["is_trade_signal"] is False


def test_sessions_require_timezone_aware_time():
    assert isinstance(active_sessions(datetime.now(timezone.utc)), list)
    with pytest.raises(ValueError):
        active_sessions(datetime(2026, 1, 1))
