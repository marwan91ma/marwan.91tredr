"""Explicit configurable transaction-cost calculator; no broker assumptions."""
from __future__ import annotations

from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class TradingCosts:
    gross_pnl: float
    spread_points: float
    slippage_points: float
    point_value_per_lot: float
    volume_lots: float
    commission_per_lot_round_turn: float = 0.0
    swap_cash: float = 0.0

    def calculate(self) -> dict:
        values = [self.gross_pnl, self.spread_points, self.slippage_points,
                  self.point_value_per_lot, self.volume_lots,
                  self.commission_per_lot_round_turn, self.swap_cash]
        if any(value < 0 for value in [self.spread_points, self.slippage_points,
                                      self.point_value_per_lot, self.volume_lots,
                                      self.commission_per_lot_round_turn]):
            raise ValueError("Cost inputs except gross PnL and swap must be non-negative.")
        spread_cost = self.spread_points * self.point_value_per_lot * self.volume_lots
        slippage_cost = self.slippage_points * self.point_value_per_lot * self.volume_lots
        commission = self.commission_per_lot_round_turn * self.volume_lots
        total_cost = spread_cost + slippage_cost + commission - self.swap_cash
        return {
            "gross_pnl": self.gross_pnl,
            "spread_cost": spread_cost,
            "slippage_cost": slippage_cost,
            "commission": commission,
            "swap_credit_or_debit": self.swap_cash,
            "total_cost": total_cost,
            "net_pnl": self.gross_pnl - total_cost,
            "contract_assumptions_required": True,
        }
