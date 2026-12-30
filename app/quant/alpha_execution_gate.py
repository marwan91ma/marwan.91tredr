"""Safety gate for V8 Alpha: no live orders; optional explicit DEMO-only unlock."""
from __future__ import annotations

import os
from typing import Any


def demo_orders_allowed(env_value: str | None, account_mode: Any, demo_mode_constant: Any) -> bool:
    """Allow orders only after explicit opt-in and authoritative DEMO-mode check."""
    enabled = str(env_value or "").strip().lower() in {"1", "true", "yes", "on"}
    return bool(enabled and account_mode is not None and demo_mode_constant is not None
                and account_mode == demo_mode_constant)


def is_demo_account(account_mode: Any, demo_mode_constant: Any) -> bool:
    """Return true only when the broker terminal identifies the account as DEMO."""
    return account_mode is not None and demo_mode_constant is not None and account_mode == demo_mode_constant


def current_demo_orders_allowed(mt5_module: Any) -> bool:
    if mt5_module is None:
        return False
    try:
        info = mt5_module.account_info()
        if info is None:
            return False
        demo_mode = getattr(mt5_module, "ACCOUNT_TRADE_MODE_DEMO", None)
        if not is_demo_account(getattr(info, "trade_mode", None), demo_mode):
            return False
        return demo_orders_allowed(
            os.getenv("MITS_V8_ENABLE_DEMO_ORDERS", "0"),
            getattr(info, "trade_mode", None), demo_mode,
        )
    except Exception:
        return False
