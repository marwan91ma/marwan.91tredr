import numpy as np
import pandas as pd

from quant.strategy_engine import StrategyEngine


def test_three_strategies_return_research_only_candidates():
    rng = np.random.default_rng(9)
    n = 180
    close = 2300 + np.cumsum(rng.normal(0.15, 0.55, n))
    open_ = np.r_[close[0], close[:-1]]
    high = np.maximum(open_, close) + rng.uniform(0.05, 0.5, n)
    low = np.minimum(open_, close) - rng.uniform(0.05, 0.5, n)
    frame = pd.DataFrame({"open": open_, "high": high, "low": low, "close": close})
    results = StrategyEngine().evaluate(frame, regime="TRENDING_UP")
    assert set(results) == {"trend_pullback", "volatility_breakout", "liquidity_sweep"}
    assert all(item["execution_enabled"] is False for item in results.values())
    assert all(item["status"] in {"NO_SETUP", "RESEARCH_CANDIDATE"} for item in results.values())
