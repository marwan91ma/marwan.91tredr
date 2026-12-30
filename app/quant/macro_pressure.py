"""Transparent macro-pressure proxy for gold using supplied historical data.

This is a descriptive standardized-change composite, not a causal model or
investment signal. Signs encode hypotheses that must be revalidated by regime.
"""
from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd


FACTOR_DIRECTION = {
    "real_yield_10y": -1.0,       # rising real yields: usually a headwind for gold
    "usd_index": -1.0,            # rising USD: usually a headwind for USD-priced gold
    "inflation_breakeven": 1.0,   # rising breakevens: inflation-risk proxy, not a stable causal rule
}


def analyze_macro_pressure(frame: pd.DataFrame, change_window: int = 20,
                           history_window: int = 120, minimum_history: int = 60) -> Dict[str, Any]:
    if change_window < 1 or history_window < minimum_history or minimum_history < 20:
        raise ValueError("Invalid macro pressure windows.")
    required = set(FACTOR_DIRECTION) | {"date_utc"}
    if not isinstance(frame, pd.DataFrame) or not required.issubset(frame.columns):
        raise ValueError(f"Macro data must contain: {', '.join(sorted(required))}.")
    data = frame.copy()
    for column in required:
        data[column] = pd.to_numeric(data[column], errors="coerce")
    data = data.replace([np.inf, -np.inf], np.nan).dropna(subset=list(required))
    data["date_utc"] = pd.to_datetime(data["date_utc"], utc=True, errors="coerce")
    data = data.dropna(subset=["date_utc"]).sort_values("date_utc").drop_duplicates(subset=["date_utc"], keep="last")
    if len(data) < minimum_history + change_window + 1:
        raise ValueError(
            f"Need at least {minimum_history + change_window + 1} aligned macro rows; got {len(data)}."
        )

    changes = pd.DataFrame(index=data.index)
    changes["real_yield_10y"] = data["real_yield_10y"].diff(change_window)
    changes["usd_index"] = data["usd_index"].pct_change(change_window) * 100.0
    changes["inflation_breakeven"] = data["inflation_breakeven"].diff(change_window)

    latest: Dict[str, Any] = {}
    signed_zscores = []
    for factor, direction in FACTOR_DIRECTION.items():
        valid = changes[factor].dropna()
        if len(valid) < minimum_history + 1:
            continue
        current_change = float(valid.iloc[-1])
        reference = valid.iloc[:-1].tail(history_window)
        if len(reference) < minimum_history:
            continue
        mean = float(reference.mean())
        std = float(reference.std(ddof=1))
        if not np.isfinite(std) or std <= 1e-12:
            continue
        z = (current_change - mean) / std
        signed_z = float(np.clip(z, -3.0, 3.0) * direction)
        signed_zscores.append(signed_z)
        latest[factor] = {
            "change": current_change,
            "historical_zscore": float(z),
            "gold_pressure_zscore": signed_z,
            "direction": "يدعم الذهب نسبياً" if signed_z > 0 else "يضغط على الذهب نسبياً" if signed_z < 0 else "محايد",
        }

    if len(signed_zscores) < 2:
        raise ValueError("At least two macro factors need sufficient non-constant history.")
    score = float(np.mean(signed_zscores) / 3.0 * 100.0)
    label = "دعم كلي نسبي للذهب" if score >= 20 else "ضغط كلي نسبي على الذهب" if score <= -20 else "إشارات كلية مختلطة/محايدة"
    last_date = None
    last_date = data["date_utc"].iloc[-1].isoformat()
    return {
        "macro_pressure_score": score,
        "label": label,
        "factors": latest,
        "factor_count": len(signed_zscores),
        "observations": int(len(data)),
        "last_observation_utc": last_date,
        "method": "equal-weight mean of clipped, direction-signed historical z-scores of changes",
        "is_trade_signal": False,
        "warning": "Descriptive heuristic only; factor signs and weights are not causal or stable across regimes.",
    }
