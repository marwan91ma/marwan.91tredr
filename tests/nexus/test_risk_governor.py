from datetime import datetime, timedelta, timezone

from nexus.domain import AccountMode, AccountSnapshot, DecisionStatus, MarketSnapshot, OrderIntent, RiskPolicy, Side
from nexus.risk.governor import RiskGovernor

NOW = datetime.now(timezone.utc)


def fixtures(mode=AccountMode.DEMO):
    intent = OrderIntent("XAUUSD", Side.BUY, 0.01, 2000.0, 1990.0, "test-strategy-v1")
    market = MarketSnapshot("XAUUSD", NOW, 1999.9, 2000.0)
    account = AccountSnapshot(mode, 1000.0, 1000.0, 1000.0)
    policy = RiskPolicy(trading_enabled=True, max_spread=0.2, max_data_age_seconds=30)
    return intent, market, account, policy


def test_valid_demo_intent_is_approved():
    intent, market, account, policy = fixtures()
    result = RiskGovernor(policy).evaluate(intent, market, account, now=NOW)
    assert result.status is DecisionStatus.APPROVED


def test_disabled_trading_is_rejected_by_default():
    intent, market, account, policy = fixtures()
    policy = RiskPolicy(max_spread=0.2)
    result = RiskGovernor(policy).evaluate(intent, market, account, now=NOW)
    assert result.reason_code == "TRADING_DISABLED"


def test_live_is_rejected_even_when_demo_trading_is_enabled():
    intent, market, account, policy = fixtures(AccountMode.LIVE)
    result = RiskGovernor(policy).evaluate(intent, market, account, now=NOW)
    assert result.reason_code == "LIVE_NOT_AUTHORIZED"


def test_stale_market_data_is_rejected():
    intent, market, account, policy = fixtures()
    market = MarketSnapshot(market.symbol, NOW - timedelta(seconds=31), market.bid, market.ask)
    result = RiskGovernor(policy).evaluate(intent, market, account, now=NOW)
    assert result.reason_code == "STALE_MARKET_DATA"


def test_spread_over_limit_is_rejected():
    intent, market, account, policy = fixtures()
    market = MarketSnapshot(market.symbol, NOW, 1999.0, 2000.0)
    result = RiskGovernor(policy).evaluate(intent, market, account, now=NOW)
    assert result.reason_code == "SPREAD_LIMIT"


def test_daily_loss_limit_is_rejected():
    intent, market, account, policy = fixtures()
    account = AccountSnapshot(AccountMode.DEMO, 970.0, 1000.0, 1000.0)
    result = RiskGovernor(policy).evaluate(intent, market, account, now=NOW)
    assert result.reason_code == "DAILY_LOSS_LIMIT"


def test_drawdown_limit_is_rejected():
    intent, market, account, policy = fixtures()
    account = AccountSnapshot(AccountMode.DEMO, 890.0, 1000.0, 1000.0)
    result = RiskGovernor(policy).evaluate(intent, market, account, now=NOW)
    assert result.reason_code == "DRAWDOWN_LIMIT"


def test_invalid_stop_loss_is_rejected():
    intent, market, account, policy = fixtures()
    intent = OrderIntent(intent.symbol, Side.BUY, intent.volume_lots, intent.entry_price, 2001.0, intent.strategy_id)
    result = RiskGovernor(policy).evaluate(intent, market, account, now=NOW)
    assert result.reason_code == "INVALID_STOP_LOSS"
