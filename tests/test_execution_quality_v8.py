import pytest

from quant.execution_quality import ExecutionQualityMonitor
from quant.alpha_execution_gate import demo_orders_allowed, is_demo_account


def test_spread_and_slippage_metrics():
    monitor = ExecutionQualityMonitor()
    for spread in [0.20, 0.25, 0.30, 0.22, 0.24, 0.26, 0.21, 0.23, 0.27, 0.28, 0.29, 0.24,
                   0.21, 0.22, 0.23, 0.24, 0.25, 0.26, 0.27, 0.28]:
        report = monitor.observe_spread(2300.0, 2300.0 + spread, point=0.01)
    assert report["spread_points"] == pytest.approx(28)
    slip = monitor.observe_slippage(2300.0, 2300.1, point=0.01, side="BUY")
    assert slip == pytest.approx(10)
    assert monitor.summary()["slippage_samples"] == 1


def test_alpha_demo_gate_never_allows_live_mode():
    assert demo_orders_allowed("0", 0, 0) is False
    assert demo_orders_allowed("1", 2, 0) is False
    assert demo_orders_allowed("1", 0, 0) is True


def test_alpha_account_mode_is_demo_only():
    assert is_demo_account(0, 0) is True
    assert is_demo_account(1, 0) is False
    assert is_demo_account(None, 0) is False
    assert is_demo_account(0, None) is False
