from datetime import datetime, timedelta
from pathlib import Path
import sys
from types import SimpleNamespace

import pandas as pd

APP_DIR = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP_DIR))

from market_analyst import MarketAnalyst
from system_doctor import SystemDoctor
from performance_report import build_daily_report, format_daily_report
from whatsapp_cloud import WhatsAppCloudNotifier


def sample_frame(rows=240):
    data = []
    base = 2000.0
    start = datetime(2026, 1, 1)
    for i in range(rows):
        o = base
        c = base + (0.25 if i % 4 else -0.08)
        data.append({
            "time": start + timedelta(minutes=15 * i),
            "open": o,
            "high": max(o, c) + 0.18,
            "low": min(o, c) - 0.16,
            "close": c,
            "tick_volume": 100 + i,
        })
        base = c
    return pd.DataFrame(data)


def test_market_analyst_computes_closed_candle_metrics():
    result = MarketAnalyst.analyze_frame(sample_frame(), "XAUUSD", "M15", "fixture")
    assert result.symbol == "XAUUSD"
    assert result.bars == 240
    assert result.report["trend"] in {"صاعد", "هابط", "ميل صاعد", "ميل هابط", "محايد"}
    assert result.report["atr14"] is not None
    assert result.report["ema20"] > 0
    assert "ليس إشارة تنفيذ" in result.report["disclaimer"]
    assert "market_structure_event" in result.report or "market_structure_event" in result.report.keys()
    assert "order_block_candidate" in result.report


def test_market_analyst_uses_local_cache_when_no_mt5(tmp_path):
    analyst = MarketAnalyst(mt5_module=None, cache_dir=str(tmp_path))
    sample_frame().to_csv(tmp_path / "XAUUSD_M15.csv", index=False)
    result = analyst.analyze("XAUUSD", ["M15"], bars=200)
    assert result["timeframes"]["M15"]["source"] == "local cache"
    assert result["timeframes"]["M15"]["bars"] >= 60


def test_market_analyst_excludes_forming_candle_from_mt5():
    class FakeMT5:
        TIMEFRAME_M15 = 15
        def symbols_get(self):
            return [SimpleNamespace(name="XAUUSD.m")]
        def copy_rates_from_pos(self, symbol, timeframe, start_pos, count):
            assert symbol == "XAUUSD.m"
            assert timeframe == 15
            assert start_pos == 1
            assert count == 100
            return sample_frame(count).assign(time=lambda d: d["time"].astype("int64") // 10**9).to_dict("records")
    analyst = MarketAnalyst(FakeMT5(), str(Path("/tmp") / "mits-test-cache"))
    result = analyst.analyze("XAUUSD", ["M15"], bars=100)
    assert result["timeframes"]["M15"]["source"] == "MT5 closed candles"


def test_system_doctor_safe_repair_does_not_reconnect_during_trading(tmp_path):
    class FakeSystem:
        running = True
        mt5 = SimpleNamespace(connected=False)
        def connect_mt5(self):
            raise AssertionError("must not reconnect while running")
    doctor = SystemDoctor(str(tmp_path))
    result = doctor.safe_repair(FakeSystem())
    assert result["actions"][0]["status"] == "SKIPPED"


def test_daily_report_separates_realized_and_floating_pnl():
    class FakeMT5:
        def account_info(self):
            return SimpleNamespace(balance=100.0, equity=101.0)
        def positions_get(self):
            return [SimpleNamespace(magic=123456, profit=1.25, swap=-0.05), SimpleNamespace(magic=55, profit=900, swap=0)]
        def history_deals_get(self, start, end):
            return [SimpleNamespace(magic=123456, profit=2.0, commission=-0.2, swap=-0.1, fee=0.0),
                    SimpleNamespace(magic=77, profit=500.0, commission=0.0, swap=0.0, fee=0.0)]
    system = SimpleNamespace(mt5=SimpleNamespace(magic=123456), account_guard=SimpleNamespace(high_water=105.0))
    report = build_daily_report(FakeMT5(), system, datetime(2026, 12, 20, 12, 0))
    assert report["daily_realized"] == 1.7
    assert report["floating_pnl"] == 1.20
    assert report["managed_positions"] == 1
    assert "MITS Magic Number only" in report["scope"]
    assert "1.70" in format_daily_report(report)


def test_whatsapp_cloud_api_template_payload_is_versioned(monkeypatch):
    notifier = WhatsAppCloudNotifier()
    notifier.configure(access_token="test-token", phone_number_id="123456", recipient="9647700000000",
                       api_version="v27.0", template_name="mits_alert", language_code="ar")
    calls = {}
    class Response:
        status_code = 200
        text = "ok"
        def json(self):
            return {"messages": [{"id": "wamid.test"}]}
    def fake_post(url, **kwargs):
        calls["url"] = url
        calls["payload"] = kwargs["json"]
        return Response()
    monkeypatch.setattr("whatsapp_cloud.requests.post", fake_post)
    ok, detail = notifier.send_template("تقرير اختبار")
    assert ok
    assert calls["url"] == "https://graph.facebook.com/v27.0/123456/messages"
    assert calls["payload"]["template"]["name"] == "mits_alert"
    assert calls["payload"]["template"]["components"][0]["parameters"][0]["text"] == "تقرير اختبار"
    assert "wamid.test" in detail

from pnl_guard import DailyPnLGuard


def test_daily_pnl_guard_blocks_and_persists_loss_limit(tmp_path):
    guard = DailyPnLGuard(str(tmp_path / "risk.db"))
    guard.bind_account(123, "Broker-Demo")
    guard.configure(daily_loss_limit=25, daily_profit_target=0)
    report = {"account_connected": True, "daily_realized": -20, "floating_pnl": -6}
    state = guard.evaluate(report, datetime(2026, 12, 20, 14, 0))
    assert state["halted"] is True
    assert state["blocked"] is True
    assert "حد الخسارة اليومية" in state["reason"]
    reloaded = DailyPnLGuard(str(tmp_path / "risk.db"))
    saved = reloaded.bind_account(123, "Broker-Demo", datetime(2026, 12, 20, 14, 0))
    assert saved["halted"] is True
    assert saved["daily_loss_limit"] == 25


def test_daily_pnl_guard_profit_target_resets_next_day(tmp_path):
    guard = DailyPnLGuard(str(tmp_path / "risk.db"))
    guard.bind_account(456, "Broker-Real")
    guard.configure(daily_loss_limit=0, daily_profit_target=30)
    state = guard.evaluate({"account_connected": True, "daily_realized": 20, "floating_pnl": 11},
                           datetime(2026, 12, 20, 14, 0))
    assert state["halted"] is True
    next_day = guard.evaluate({"account_connected": True, "daily_realized": 0, "floating_pnl": 0},
                               datetime(2026, 12, 21, 9, 0))
    assert next_day["halted"] is False
    assert next_day["blocked"] is False


def test_daily_pnl_guard_fails_closed_when_active_but_data_missing(tmp_path):
    guard = DailyPnLGuard(str(tmp_path / "risk.db"))
    guard.bind_account(789, "Broker-Demo")
    guard.configure(daily_loss_limit=10, daily_profit_target=0)
    state = guard.evaluate({"account_connected": False, "daily_realized": None, "floating_pnl": None})
    assert state["blocked"] is True
    assert state["halted"] is False


def test_daily_pnl_guard_zero_limits_disable_gate(tmp_path):
    guard = DailyPnLGuard(str(tmp_path / "risk.db"))
    guard.bind_account(321, "Broker-Demo")
    guard.configure(0, 0)
    state = guard.evaluate({"account_connected": False})
    assert state["blocked"] is False


def test_market_analysis_includes_structure_and_candidate_order_block():
    result = MarketAnalyst.analyze_frame(sample_frame(), "EURUSD", "M15", "fixture")
    assert result.report["market_structure_event"] in {"NONE", "BULLISH_BOS", "BEARISH_BOS", "BULLISH_CHOCH", "BEARISH_CHOCH"}
    candidate = result.report["order_block_candidate"]
    assert set(candidate) == {"status", "type", "low", "high"}
