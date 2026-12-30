"""Transparent trade-log statistics and bootstrap path stress tests."""
from __future__ import annotations

from typing import Any, Dict, Iterable, Optional

import numpy as np


def _max_drawdown(pnls: np.ndarray, initial_balance: float) -> float:
    equity = initial_balance + np.cumsum(pnls)
    peaks = np.maximum.accumulate(np.r_[initial_balance, equity])[1:]
    if len(equity) == 0:
        return 0.0
    drawdowns = (peaks - equity) / np.maximum(peaks, 1e-12)
    return float(np.max(drawdowns))


def summarize_trade_pnls(pnls: Iterable[float], initial_balance: float = 1000.0) -> Dict[str, Any]:
    values = np.asarray(list(pnls), dtype=float)
    if values.ndim != 1 or len(values) == 0 or not np.isfinite(values).all():
        raise ValueError("Trade PnLs must be a non-empty finite one-dimensional sequence.")
    if initial_balance <= 0:
        raise ValueError("Initial balance must be positive.")
    wins = values[values > 0]
    losses = values[values < 0]
    gross_profit = float(wins.sum())
    gross_loss = float(abs(losses.sum()))
    win_rate = float(len(wins) / len(values))
    n = len(values)
    # Wilson interval for a binomial win-rate estimate.
    z = 1.959963984540054
    denominator = 1 + z*z/n
    center = (win_rate + z*z/(2*n)) / denominator
    margin = z * np.sqrt((win_rate*(1-win_rate)/n) + z*z/(4*n*n)) / denominator
    std = float(values.std(ddof=1)) if n > 1 else 0.0
    equity_final = float(initial_balance + values.sum())
    return {
        "trades": int(n), "wins": int(len(wins)), "losses": int(len(losses)),
        "win_rate": win_rate, "win_rate_wilson_95": [max(0.0, center-margin), min(1.0, center+margin)],
        "gross_profit": gross_profit, "gross_loss": gross_loss,
        "profit_factor": gross_profit / gross_loss if gross_loss > 0 else None,
        "expectancy_per_trade": float(values.mean()),
        "average_win": float(wins.mean()) if len(wins) else None,
        "average_loss": float(losses.mean()) if len(losses) else None,
        "max_drawdown_pct": _max_drawdown(values, initial_balance) * 100.0,
        "ending_balance": equity_final,
        "trade_return_sharpe_like": float(values.mean() / std) if std > 0 else None,
        "annualized": False,
        "sample_warning": "Trade-log statistics are descriptive and do not establish future profitability.",
    }


def bootstrap_trade_paths(pnls: Iterable[float], initial_balance: float = 1000.0,
                          simulations: int = 2000, seed: int = 17) -> Dict[str, Any]:
    values = np.asarray(list(pnls), dtype=float)
    if len(values) < 20 or not np.isfinite(values).all():
        raise ValueError("At least 20 finite trade outcomes are required for bootstrap stress testing.")
    if simulations < 100 or simulations > 50_000:
        raise ValueError("simulations must be between 100 and 50000")
    if initial_balance <= 0:
        raise ValueError("Initial balance must be positive.")
    rng = np.random.default_rng(seed)
    final_balances = np.empty(simulations)
    max_drawdowns = np.empty(simulations)
    for index in range(simulations):
        sampled = rng.choice(values, size=len(values), replace=True)
        final_balances[index] = initial_balance + sampled.sum()
        max_drawdowns[index] = _max_drawdown(sampled, initial_balance) * 100.0
    return {
        "method": "bootstrap_with_replacement_trade_sequence",
        "simulations": simulations,
        "ending_balance_p05": float(np.quantile(final_balances, 0.05)),
        "ending_balance_median": float(np.quantile(final_balances, 0.50)),
        "ending_balance_p95": float(np.quantile(final_balances, 0.95)),
        "max_drawdown_pct_p95": float(np.quantile(max_drawdowns, 0.95)),
        "not_a_forecast": True,
    }
