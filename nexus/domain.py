"""Typed, broker-agnostic domain contracts for MITS NEXUS."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


class AccountMode(str, Enum):
    DEMO = "DEMO"
    LIVE = "LIVE"


class Side(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class DecisionStatus(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


@dataclass(frozen=True)
class MarketSnapshot:
    symbol: str
    observed_at: datetime
    bid: float
    ask: float

    @property
    def spread(self) -> float:
        return self.ask - self.bid


@dataclass(frozen=True)
class AccountSnapshot:
    mode: AccountMode
    equity: float
    day_start_equity: float
    peak_equity: float


@dataclass(frozen=True)
class OrderIntent:
    symbol: str
    side: Side
    volume_lots: float
    entry_price: float
    stop_loss: float
    strategy_id: str


@dataclass(frozen=True)
class RiskPolicy:
    trading_enabled: bool = False
    allow_live: bool = False
    max_spread: float = 0.0
    max_daily_loss_fraction: float = 0.02
    max_drawdown_fraction: float = 0.10
    max_risk_fraction_per_trade: float = 0.005
    max_data_age_seconds: int = 10


@dataclass(frozen=True)
class RiskDecision:
    status: DecisionStatus
    reason_code: str
    message: str
    checked_at: datetime

    @classmethod
    def reject(cls, code: str, message: str) -> "RiskDecision":
        return cls(DecisionStatus.REJECTED, code, message, datetime.now(timezone.utc))

    @classmethod
    def approve(cls) -> "RiskDecision":
        return cls(DecisionStatus.APPROVED, "RISK_CHECKS_PASSED", "All Phase 1 risk checks passed.", datetime.now(timezone.utc))
