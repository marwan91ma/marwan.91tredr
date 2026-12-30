import numpy as np
import pandas as pd
import pytest

from quant.performance_metrics import summarize_trade_pnls, bootstrap_trade_paths
from quant.cost_model import TradingCosts
from quant.portfolio_analytics import correlation_matrix


def test_trade_statistics_are_correct_and_not_annualized():
    report = summarize_trade_pnls([10, -5, 15, -10], initial_balance=100)
    assert report["trades"] == 4
    assert report["wins"] == 2
    assert report["losses"] == 2
    assert report["gross_profit"] == 25
    assert report["gross_loss"] == 15
    assert report["expectancy_per_trade"] == pytest.approx(2.5)
    assert report["annualized"] is False


def test_bootstrap_is_deterministic_with_fixed_seed():
    pnls = list(np.linspace(-5, 8, 40))
    one = bootstrap_trade_paths(pnls, simulations=300, seed=123)
    two = bootstrap_trade_paths(pnls, simulations=300, seed=123)
    assert one == two
    assert one["not_a_forecast"] is True


def test_bootstrap_requires_minimum_sample():
    with pytest.raises(ValueError):
        bootstrap_trade_paths([1, -1] * 5, simulations=100)


def test_cost_model_applies_explicit_costs():
    result = TradingCosts(gross_pnl=100, spread_points=2, slippage_points=1,
                          point_value_per_lot=1.5, volume_lots=0.2,
                          commission_per_lot_round_turn=7, swap_cash=-1).calculate()
    assert result["spread_cost"] == pytest.approx(0.6)
    assert result["slippage_cost"] == pytest.approx(0.3)
    assert result["commission"] == pytest.approx(1.4)
    assert result["total_cost"] == pytest.approx(3.3)
    assert result["net_pnl"] == pytest.approx(96.7)


def test_portfolio_correlation_requires_enough_aligned_observations():
    idx = pd.date_range("2026-01-01", periods=80, freq="h")
    a = pd.Series(np.linspace(2000, 2200, 80), index=idx)
    b = pd.Series(np.linspace(1.1, 1.2, 80) ** 2, index=idx)
    matrix = correlation_matrix({"XAUUSD": a, "EURUSD": b}, min_observations=30)
    assert matrix.shape == (2, 2)
    assert matrix.loc["XAUUSD", "XAUUSD"] == pytest.approx(1.0)
