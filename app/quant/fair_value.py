"""Calibrated, local regression fair-value estimator for gold.

The model is intentionally unavailable until supplied with aligned historical
market/macro observations. Its output is an estimate, not an intrinsic value.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Sequence

import json
from pathlib import Path

import numpy as np
import pandas as pd


DEFAULT_FEATURES = ("real_yield_10y", "usd_index", "inflation_breakeven")


@dataclass
class FairValueModel:
    features: Sequence[str] = DEFAULT_FEATURES
    min_samples: int = 120

    def __post_init__(self) -> None:
        self.mean_: np.ndarray | None = None
        self.scale_: np.ndarray | None = None
        self.coef_: np.ndarray | None = None
        self.residual_std_: float | None = None
        self.validation_mae_: float | None = None
        self.validation_r2_: float | None = None
        self.trained_samples_: int = 0
        self.last_training_time_: str | None = None
        self.last_observation_time_utc_: str | None = None

    def fit(self, frame: pd.DataFrame) -> Dict[str, Any]:
        required = set(self.features) | {"gold_close", "date_utc"}
        if not required.issubset(frame.columns):
            raise ValueError(f"Missing fair-value columns: {sorted(required - set(frame.columns))}")
        data = frame[list(self.features) + ["gold_close", "date_utc"]].copy()
        data["date_utc"] = pd.to_datetime(data["date_utc"], utc=True, errors="coerce")
        for column in list(self.features) + ["gold_close"]:
            data[column] = pd.to_numeric(data[column], errors="coerce")
        data = data.replace([np.inf, -np.inf], np.nan).dropna().sort_values("date_utc")
        data = data.drop_duplicates(subset=["date_utc"], keep="last")
        if len(data) < self.min_samples:
            raise ValueError(f"Need at least {self.min_samples} aligned observations; got {len(data)}.")
        x = data[list(self.features)].to_numpy(dtype=float)
        y = data["gold_close"].to_numpy(dtype=float)
        split = max(int(len(data) * 0.8), self.min_samples - 1)
        split = min(split, len(data) - 20)
        if split < 50 or len(data) - split < 20:
            raise ValueError("Insufficient chronological validation sample.")
        train_x, valid_x = x[:split], x[split:]
        train_y, valid_y = y[:split], y[split:]
        mean = train_x.mean(axis=0)
        scale = train_x.std(axis=0, ddof=1)
        scale = np.where(scale > 1e-12, scale, 1.0)
        z_train = (train_x - mean) / scale
        z_valid = (valid_x - mean) / scale
        design = np.column_stack([np.ones(len(z_train)), z_train])
        # Mild ridge penalty excludes the intercept to reduce unstable coefficients.
        penalty = np.eye(design.shape[1]) * 1.0
        penalty[0, 0] = 0.0
        beta = np.linalg.solve(design.T @ design + penalty, design.T @ train_y)
        valid_pred = np.column_stack([np.ones(len(z_valid)), z_valid]) @ beta
        errors = valid_y - valid_pred
        mae = float(np.mean(np.abs(errors)))
        denominator = float(np.sum((valid_y - valid_y.mean()) ** 2))
        r2 = float(1.0 - np.sum(errors ** 2) / denominator) if denominator > 0 else None

        # Refit the deployment coefficients on all rows after reporting chronological validation.
        z_all = (x - mean) / scale
        design_all = np.column_stack([np.ones(len(z_all)), z_all])
        beta_all = np.linalg.solve(design_all.T @ design_all + penalty, design_all.T @ y)
        self.mean_, self.scale_, self.coef_ = mean, scale, beta_all
        # Use chronological holdout residuals for the displayed approximate band,
        # not optimistic in-sample residuals from the deployment refit.
        self.residual_std_ = float(np.std(errors, ddof=1))
        self.validation_mae_ = mae
        self.validation_r2_ = r2
        self.trained_samples_ = int(len(data))
        self.last_training_time_ = pd.Timestamp.utcnow().isoformat()
        self.last_observation_time_utc_ = data["date_utc"].iloc[-1].isoformat()
        return self.status()

    def predict(self, features: Dict[str, float]) -> Dict[str, Any]:
        if self.mean_ is None or self.scale_ is None or self.coef_ is None or self.residual_std_ is None:
            raise RuntimeError("Fair-value model has not been trained.")
        missing = [name for name in self.features if name not in features]
        if missing:
            raise ValueError(f"Missing prediction features: {missing}")
        values = np.array([float(features[name]) for name in self.features], dtype=float)
        if not np.isfinite(values).all():
            raise ValueError("Fair-value features must be finite.")
        z = (values - self.mean_) / self.scale_
        estimate = float(self.coef_[0] + z @ self.coef_[1:])
        # Approximate residual band, not a formal prediction interval.
        margin = 1.96 * self.residual_std_
        return {
            "estimated_fair_value": estimate,
            "residual_band_low": estimate - margin,
            "residual_band_high": estimate + margin,
            "band_type": "approximate_residual_band",
            "validation_mae": self.validation_mae_,
            "validation_r2": self.validation_r2_,
            "trained_samples": self.trained_samples_,
        }

    def save(self, path: str | Path) -> None:
        if self.coef_ is None or self.mean_ is None or self.scale_ is None:
            raise RuntimeError("Cannot save an untrained fair-value model.")
        payload = {
            "features": list(self.features), "min_samples": self.min_samples,
            "mean": self.mean_.tolist(), "scale": self.scale_.tolist(),
            "coefficients": self.coef_.tolist(), "residual_std": self.residual_std_,
            "validation_mae": self.validation_mae_, "validation_r2": self.validation_r2_,
            "trained_samples": self.trained_samples_, "last_training_time": self.last_training_time_,
            "last_observation_time_utc": self.last_observation_time_utc_,
        }
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(target.suffix + ".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(target)

    def load(self, path: str | Path) -> bool:
        target = Path(path)
        if not target.exists():
            return False
        payload = json.loads(target.read_text(encoding="utf-8"))
        if tuple(payload.get("features", [])) != tuple(self.features):
            raise ValueError("Stored fair-value model feature schema does not match this version.")
        mean = np.asarray(payload["mean"], dtype=float)
        scale = np.asarray(payload["scale"], dtype=float)
        coef = np.asarray(payload["coefficients"], dtype=float)
        expected = len(self.features)
        if mean.shape != (expected,) or scale.shape != (expected,) or coef.shape != (expected + 1,):
            raise ValueError("Stored fair-value model has an invalid coefficient shape.")
        if not (np.isfinite(mean).all() and np.isfinite(scale).all() and np.isfinite(coef).all()):
            raise ValueError("Stored fair-value model contains non-finite parameters.")
        self.mean_, self.scale_, self.coef_ = mean, scale, coef
        self.residual_std_ = float(payload["residual_std"])
        self.validation_mae_ = float(payload["validation_mae"])
        r2 = payload.get("validation_r2")
        self.validation_r2_ = float(r2) if r2 is not None else None
        self.trained_samples_ = int(payload.get("trained_samples", 0))
        self.last_training_time_ = str(payload.get("last_training_time", "")) or None
        self.last_observation_time_utc_ = str(payload.get("last_observation_time_utc", "")) or None
        return True

    def status(self) -> Dict[str, Any]:
        return {
            "trained": self.coef_ is not None,
            "features": list(self.features),
            "trained_samples": self.trained_samples_,
            "validation_mae": self.validation_mae_,
            "validation_r2": self.validation_r2_,
            "residual_std": self.residual_std_,
            "last_training_time": self.last_training_time_,
            "last_observation_time_utc": self.last_observation_time_utc_,
            "disclaimer": "Model estimate, not a universally observable intrinsic gold price.",
        }
