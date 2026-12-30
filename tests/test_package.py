from pathlib import Path
import ast

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "app" / "mits_v6_hardened.py"

def test_source_compiles():
    compile(SOURCE.read_text(encoding="utf-8"), str(SOURCE), "exec")

def test_no_embedded_credentials():
    text = SOURCE.read_text(encoding="utf-8")
    assert 'OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")' in text
    assert 'TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")' in text
    assert "sk-proj-" not in text
    assert "8801533549:" not in text

def test_v8_alpha_has_explicit_demo_only_execution_gate():
    text = SOURCE.read_text(encoding="utf-8")
    gate = (ROOT / "app" / "quant" / "alpha_execution_gate.py").read_text(encoding="utf-8")
    assert 'MITS_V8_ENABLE_DEMO_ORDERS", "0"' in text
    assert 'TRADING_ENABLED = os.getenv("MITS_V8_ENABLE_DEMO_ORDERS", "0")' in text
    assert "is_demo_account" in text
    assert "REAL accounts remain blocked" in text
    assert '"ACCOUNT_TRADE_MODE_DEMO"' in gate

def test_main_guard_is_at_end():
    text = SOURCE.read_text(encoding="utf-8")
    assert text.rstrip().endswith('if __name__ == "__main__":\n    main()')


def test_alpha_mt5_connection_rejects_non_demo_accounts():
    text = SOURCE.read_text(encoding="utf-8")
    assert "يسمح هذا الإصدار بحسابات DEMO فقط" in text
    assert "mt5.shutdown()" in text

def test_account_mode_constants_are_correctly_mapped():
    text = SOURCE.read_text(encoding="utf-8")
    assert 'demo_mode = getattr(mt5, "ACCOUNT_TRADE_MODE_DEMO", 0)' in text
    assert 'real_mode = getattr(mt5, "ACCOUNT_TRADE_MODE_REAL", 2)' in text

def test_account_guard_uses_50_percent_equity_drawdown():
    text = SOURCE.read_text(encoding="utf-8")
    assert "AccountDrawdownGuard(limit=0.50)" in text
    assert "drawdown >= self.limit" in text
    assert "self.scheduler.stop()" in text

def test_eighteen_ai_providers_available():
    text = SOURCE.read_text(encoding="utf-8")
    providers_block = text.split("AI_PROVIDERS = {",1)[1].split("\n}",1)[0]
    assert providers_block.count('"base_url"') >= 18
    assert "_test_ai_provider(provider, model, api_key, base_url)" in text

def test_telegram_credentials_use_secure_store():
    text = SOURCE.read_text(encoding="utf-8")
    assert '_secure_set_secret("telegram:bot_token",token)' in text
    assert '_secure_set_secret("ai:" + provider, api_key)' in text


def test_local_agent_is_integrated_into_desktop_and_system():
    text = SOURCE.read_text(encoding="utf-8")
    assert "from local_agent import LocalAgent" in text
    assert "self.agent = LocalAgent()" in text
    assert 'self.main_notebook.add(self.agent_tab_shell, text="وكيل MITS المحلي")' in text
    assert "def _build_agent_tab(self):" in text


def test_v73_modules_and_controls_are_packaged():
    required = ["local_agent.py", "whatsapp_cloud.py", "market_analyst.py", "system_doctor.py", "performance_report.py", "pnl_guard.py"]
    assert all((ROOT / "app" / name).exists() for name in required)
    text = SOURCE.read_text(encoding="utf-8")
    assert 'self.main_notebook.add(self.whatsapp_tab_shell, text="WhatsApp")' in text
    assert "def _send_whatsapp_custom_message(self):" in text
    assert "Daily PnL Governor blocked entry" in text
    assert "explain_local_market_report" in text
