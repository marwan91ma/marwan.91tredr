import numpy as np
import pandas as pd
import pytest

from quant.macro_pressure import analyze_macro_pressure


def test_macro_pressure_returns_bounded_transparent_score():
    n = 260
    rng = np.random.default_rng(12)
    real_yield = np.cumsum(rng.normal(0, 0.02, n))
    usd = 100 * np.exp(np.cumsum(rng.normal(0, 0.001, n)))
    breakeven = 2 + np.cumsum(rng.normal(0, 0.01, n))
    frame = pd.DataFrame({
        "date_utc": pd.date_range("2025-01-01", periods=n, freq="D", tz="UTC"),
        "real_yield_10y": real_yield,
        "usd_index": usd,
        "inflation_breakeven": breakeven,
    })
    result = analyze_macro_pressure(frame)
    assert -100 <= result["macro_pressure_score"] <= 100
    assert result["factor_count"] == 3
    assert result["is_trade_signal"] is False


def test_macro_pressure_requires_aligned_history_and_all_factor_columns():
    with pytest.raises(ValueError):
        analyze_macro_pressure(pd.DataFrame({"real_yield_10y": [1]}))
    with pytest.raises(ValueError):
        analyze_macro_pressure(pd.DataFrame({
            "real_yield_10y": [1] * 100, "usd_index": [100] * 100,
            "inflation_breakeven": [2] * 100,
        }))
