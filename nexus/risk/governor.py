"""Deterministic fail-closed pre-trade policy gate. It never places orders."""
from __future__ import annotations

from datetime import datetime, timezone
import math

from nexus.domain import (
    AccountMode, AccountSnapshot, DecisionStatus, MarketSnapshot,
    OrderIntent, RiskDecision, RiskPolicy, Side,
)


class RiskGovernor:
    def __init__(self, policy: RiskPolicy) -> None:
        self.policy = policy

    def evaluate(
        self,
        intent: OrderIntent,
        market: MarketSnapshot,
        account: AccountSnapshot,
        *,
        now: datetime | None = None,
    ) -> RiskDecision:
        now = now or datetime.now(timezone.utc)
        if not self.policy.trading_enabled:
            return RiskDecision.reject("TRADING_DISABLED", "Trading is disabled by policy.")
        if account.mode is AccountMode.LIVE and not self.policy.allow_live:
            return RiskDecision.reject("LIVE_NOT_AUTHORIZED", "Live trading is not authorized in this phase.")
        if not intent.symbol or intent.symbol != market.symbol or not intent.strategy_id:
            return RiskDecision.reject("INVALID_INTENT", "Symbol or strategy identity is invalid.")
        if not all(math.isfinite(x) for x in (intent.volume_lots, intent.entry_price, intent.stop_loss, market.bid, market.ask)):
            return RiskDecision.reject("NON_FINITE_INPUT", "Order or market values contain non-finite numbers.")
        if intent.volume_lots <= 0 or intent.entry_price <= 0 or market.bid <= 0 or market.ask < market.bid:
            return RiskDecision.reject("INVALID_MARKET_OR_VOLUME", "Market prices or order volume are invalid.")
        if self.policy.max_spread <= 0 or market.spread > self.policy.max_spread:
            return RiskDecision.reject("SPREAD_LIMIT", "Spread is above the configured limit or the limit is not configured.")
        if market.observed_at.tzinfo is None:
            return RiskDecision.reject("NAIVE_MARKET_TIMESTAMP", "Market timestamp must include a timezone.")
        age = (now - market.observed_at.astimezone(timezone.utc)).total_seconds()
        if age < -1 or age > self.policy.max_data_age_seconds:
            return RiskDecision.reject("STALE_MARKET_DATA", "Market data is stale or timestamp is in the future.")
        if not all(math.isfinite(x) and x > 0 for x in (account.equity, account.day_start_equity, account.peak_equity)):
            return RiskDecision.reject("INVALID_ACCOUNT_STATE", "Account equity values must be finite and positive.")
        if account.equity < account.day_start_equity * (1 - self.policy.max_daily_loss_fraction):
            return RiskDecision.reject("DAILY_LOSS_LIMIT", "Daily loss limit has been reached.")
        if account.equity < account.peak_equity * (1 - self.policy.max_drawdown_fraction):
            return RiskDecision.reject("DRAWDOWN_LIMIT", "Maximum drawdown limit has been reached.")
        if not 0 < self.policy.max_risk_fraction_per_trade <= 0.02:
            return RiskDecision.reject("INVALID_RISK_POLICY", "Per-trade risk fraction must be above zero and at most 2%.")
        if intent.side is Side.BUY and not intent.stop_loss < intent.entry_price:
            return RiskDecision.reject("INVALID_STOP_LOSS", "A BUY stop loss must be below entry.")
        if intent.side is Side.SELL and not intent.stop_loss > intent.entry_price:
            return RiskDecision.reject("INVALID_STOP_LOSS", "A SELL stop loss must be above entry.")
        return RiskDecision.approve()
