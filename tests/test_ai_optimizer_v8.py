from datetime import datetime, timezone

from quant.ai_request_optimizer import AIRequestOptimizer


def test_ai_cache_deduplicates_exact_context(tmp_path):
    optimizer = AIRequestOptimizer(tmp_path / "ai.sqlite3", daily_budget=2, monthly_budget=5)
    key = optimizer.make_key("Gemini", "model-x", "analyze", {"close": 2300})
    optimizer.store_cached(key, "result")
    assert optimizer.get_cached(key) == "result"
    assert optimizer.get_cached(optimizer.make_key("Gemini", "model-x", "analyze", {"close": 2301})) is None


def test_ai_daily_monthly_budget_is_persistent(tmp_path):
    path = tmp_path / "ai.sqlite3"
    optimizer = AIRequestOptimizer(path, daily_budget=2, monthly_budget=3)
    now = datetime(2026, 12, 30, 10, tzinfo=timezone.utc)
    assert optimizer.reserve_request("Gemini", "x", "analysis", now)[0]
    assert optimizer.reserve_request("DeepSeek", "y", "analysis", now)[0]
    assert optimizer.reserve_request("OpenAI", "z", "analysis", now)[0] is False
    assert optimizer.usage(now)["daily_used"] == 2
    restarted = AIRequestOptimizer(path, daily_budget=2, monthly_budget=3)
    assert restarted.usage(now)["monthly_used"] == 2
