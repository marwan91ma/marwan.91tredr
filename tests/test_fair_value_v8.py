import numpy as np
import pandas as pd
import pytest

from quant.fair_value import FairValueModel


def make_training_frame(n=180, seed=7):
    rng = np.random.default_rng(seed)
    real = rng.normal(1.5, 0.5, n)
    usd = rng.normal(102, 4, n)
    breakeven = rng.normal(2.2, 0.3, n)
    noise = rng.normal(0, 4, n)
    gold = 2350 - 22 * real - 3.5 * usd + 14 * breakeven + noise
    return pd.DataFrame({
        "date_utc": pd.date_range("2025-01-01", periods=n, freq="D", tz="UTC"),
        "real_yield_10y": real,
        "usd_index": usd,
        "inflation_breakeven": breakeven,
        "gold_close": gold,
    })


def test_fair_value_model_train_predict_and_round_trip(tmp_path):
    model = FairValueModel(min_samples=120)
    status = model.fit(make_training_frame())
    assert status["trained"] is True
    assert status["trained_samples"] == 180
    prediction = model.predict({
        "real_yield_10y": 1.4,
        "usd_index": 101.5,
        "inflation_breakeven": 2.1,
    })
    assert prediction["residual_band_low"] < prediction["estimated_fair_value"] < prediction["residual_band_high"]
    saved = tmp_path / "model.json"
    model.save(saved)
    restored = FairValueModel(min_samples=120)
    assert restored.load(saved)
    assert restored.predict({
        "real_yield_10y": 1.4,
        "usd_index": 101.5,
        "inflation_breakeven": 2.1,
    })["estimated_fair_value"] == pytest.approx(prediction["estimated_fair_value"])


def test_fair_value_model_refuses_small_or_misaligned_data():
    model = FairValueModel(min_samples=120)
    with pytest.raises(ValueError):
        model.fit(make_training_frame(n=50))
    with pytest.raises(ValueError):
        model.fit(pd.DataFrame({"gold_close": [2000] * 130}))


def test_fair_value_model_refuses_prediction_before_training():
    model = FairValueModel()
    with pytest.raises(RuntimeError):
        model.predict({})
