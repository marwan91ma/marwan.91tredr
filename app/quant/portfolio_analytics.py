"""Multi-symbol return alignment and correlation analytics."""
from __future__ import annotations

from typing import Dict

import pandas as pd


def correlation_matrix(closes: Dict[str, pd.Series], min_observations: int = 30) -> pd.DataFrame:
    if len(closes) < 2:
        raise ValueError("At least two symbols are required.")
    returns = {}
    for symbol, series in closes.items():
        values = pd.to_numeric(series, errors="coerce")
        if (values.dropna() <= 0).any():
            raise ValueError(f"Non-positive close price found for {symbol}.")
        returns[symbol] = values.pct_change()
    frame = pd.DataFrame(returns).dropna(how="all")
    if len(frame.dropna()) < min_observations:
        raise ValueError(f"At least {min_observations} aligned return observations are required.")
    result = frame.corr(min_periods=min_observations)
    return result
